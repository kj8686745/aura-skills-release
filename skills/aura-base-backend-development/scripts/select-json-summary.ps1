[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,
    [string[]]$PathFilter = @(),
    [string[]]$RuleId = @(),
    [string[]]$ApiPath = @(),
    [ValidateRange(1, 200)]
    [int]$MaxItems = 20
)

$ErrorActionPreference = 'Stop'

function Get-Count([object]$Value) {
    if ($null -eq $Value) { return 0 }
    if ($Value -is [System.Array]) { return $Value.Count }
    return 1
}

function Get-Text([object]$Value) {
    if ($null -eq $Value) { return '' }
    return [string]$Value
}

function Test-Match([object]$Item, [string[]]$Values, [string[]]$Properties) {
    if ($Values.Count -eq 0) { return $true }
    foreach ($property in $Properties) {
        $text = Get-Text $Item.$property
        foreach ($value in $Values) {
            if ($text -like "*$value*") { return $true }
        }
    }
    return $false
}

function Test-RuleMatch([object]$Item, [string[]]$Values) {
    if ($Values.Count -eq 0) { return $true }
    $ids = @()
    if ($null -ne $Item.ruleId) { $ids += [string]$Item.ruleId }
    if ($null -ne $Item.ruleIds) { $ids += @($Item.ruleIds | ForEach-Object { [string]$_ }) }
    foreach ($id in $ids) {
        foreach ($value in $Values) {
            if ($id -like "*$value*") { return $true }
        }
    }
    return $false
}

function Convert-CompactItem([object]$Item) {
    $result = [ordered]@{}
    foreach ($property in @('path', 'source', 'line', 'lineOrigin', 'origin', 'blocking', 'caller', 'symbol', 'code', 'review', 'level', 'method', 'route', 'apiPath', 'ruleId', 'status', 'decision', 'reason', 'signal', 'message')) {
        if ($null -ne $Item.$property -and [string]$Item.$property -ne '') {
            $result[$property] = $Item.$property
        }
    }
    return [pscustomobject]$result
}

$resolved = Resolve-Path -LiteralPath $InputPath
$raw = Get-Content -LiteralPath $resolved.Path -Raw -Encoding UTF8
$document = $raw | ConvertFrom-Json

$collections = @()
foreach ($name in @('routes', 'candidates', 'unresolved', 'issues', 'findings', 'assets', 'files')) {
    $value = $document.$name
    if ($null -ne $value) {
        foreach ($item in @($value)) {
            if ($name -in @('assets', 'files') -and $null -eq $item.path) { continue }
            $collections += [pscustomobject]@{ collection = $name; item = $item }
        }
    }
}

# Delivery envelopes contain nested sections. Keep flat inventories compatible.
$counts = [ordered]@{
    routes = Get-Count $document.routes
    unresolved = Get-Count $document.unresolved
    candidates = Get-Count $document.candidates
    issues = (Get-Count $document.issues) + (Get-Count $document.findings)
    assets = (Get-Count $document.assets) + (Get-Count $document.files)
    capabilitySignals = if ($document.capabilityReuse) { Get-Count $document.capabilityReuse.signals } else { Get-Count $document.capabilityCandidates }
}
$truncated=$false
foreach ($group in 'backend','fileBatch','database','apiDocument','versionReview','scope','reuse') {
    $section=$document.$group
    if (!$section) {continue}
    foreach ($key in 'candidates','unresolved','issues','findings') {
        $items=@($section.$key | Where-Object { $null -ne $_ })
        $count=$items.Count
        if ($group -eq 'backend' -and $key -in 'candidates','unresolved') {
            $total=if($key -eq 'candidates'){$section.candidateCount}else{$section.unresolvedCount}
            if ($total -gt $count) { $count=$total; $truncated=$true }
        }
        $bucket=if($key -eq 'findings'){'issues'}else{$key}
        $counts[$bucket]+=$count
        foreach ($item in $items) {
            $row=if($item -is [string]){[pscustomobject]@{message=$item}}else{$item}
            if ($group -eq 'apiDocument' -and !$row.path) {
                $row | Add-Member -NotePropertyName path -NotePropertyValue $section.path -Force
            }
            $collections += [pscustomobject]@{collection="$group.$key";item=$row}
        }
    }
}
$notes=@($document.error,$document.apiDocument.reason,$document.database.message)
if ($document.versionReview.status -eq 'unverified') {$notes+=$document.versionReview.summary}
foreach ($note in $notes) {
    if(!$note){continue}
    $counts.unresolved++
    $collections += [pscustomobject]@{collection='reason';item=[pscustomobject]@{reason=$note}}
}
$selected = @(
    $collections |
        Where-Object {
            (Test-Match $_.item $PathFilter @('path', 'source', 'file', 'module')) -and
            (Test-RuleMatch $_.item $RuleId) -and
            (Test-Match $_.item $ApiPath @('path', 'apiPath', 'route'))
        } |
        Select-Object -First $MaxItems |
        ForEach-Object {
            $compact = Convert-CompactItem $_.item
            $compact | Add-Member -NotePropertyName collection -NotePropertyValue $_.collection
            $compact
        }
)

$confirmed=@($document.reuse.evidence | Where-Object { $_.expected -and (Test-Match $_ $PathFilter @('path')) })
$summary = [ordered]@{
    status = if ($document.status) { $document.status } else { 'ok' }
    mode = if ($document.mode) { $document.mode } else { 'unknown' }
    schemaVersion = if ($document.schemaVersion) { $document.schemaVersion } else { $null }
    input = [IO.Path]::GetFileName($resolved.Path)
    counts = $counts
    decision = $document.decision
    exportReview = @($document.exportReview | Where-Object {$_})
    exportCapabilities = @($document.capabilities | ForEach-Object {$_.exports} | Where-Object {$_})
    httpReview = @($document.httpReview | Where-Object {$_})
    changeCounts = $document.changeReview.counts
    blockingCount = $document.changeReview.blocking
    chains = @($document.standardReview.chains | Where-Object { $_ })
    standardStatus = $document.standardReview.status
    behavior = $document.standardReview.behavior
    reviewedTests = @($document.standardReview.reviewedTests | Where-Object { $_ })
    requiredCases = @($document.standardReview.requiredCases | Where-Object { $_ })
    standardRoutes = @($document.standardReview.routes | Where-Object { $_ })
    developmentDecision = $document.development.decision
    matchedMethods = $document.development.matchedMethods
    uncoveredMethodCount = Get-Count $document.reuseCoverage.uncoveredMethods
    versionReason = $document.versionReview.reasonCode
    versionStatus = $document.versionReview.status
    reuseStatus = $document.reuse.status
    reuseCount = Get-Count $document.reuse.evidence
    assurance = $document.reuse.assurance
    confirmedSyntax = @($confirmed | ForEach-Object symbol | Sort-Object -CaseSensitive -Unique)
    callSites = @($confirmed | Select-Object -First $MaxItems -Property path,line,caller,symbol,receiverType,target)
    callSitesTruncated = $confirmed.Count -gt $MaxItems
    capabilityReferences = @($document.backend.capabilityReferences | Where-Object { $_ } | Select-Object -First $MaxItems)
    reviewFocus = @($document.backend.reviewFocus | Where-Object { $_ } | Select-Object -First $MaxItems)
    inputTruncated = $truncated
    selectedCount = $selected.Count
    items = $selected
}

$summary | ConvertTo-Json -Depth 8 -Compress
