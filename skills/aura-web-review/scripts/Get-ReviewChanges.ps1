# 只读 Git 范围事实；业务相关性与审查范围由 Agent 根据原请求决定。
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot,
    [string]$CompareBase,
    [switch]$Json
)
$ErrorActionPreference = 'Stop'

function ConvertTo-ProcessArgument([string]$Value) {
    # ProcessStartInfo 不使用 shell；按 Windows argv 规则保护空格、引号及末尾反斜线。
    return '"' + ([regex]::Replace([regex]::Replace($Value, '(\\*)"', '$1$1\"'), '(\\+)$', '$1$1')) + '"'
}
function Invoke-ReadOnlyGit([string]$Directory, [string[]]$GitArguments) {
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = 'git'
    $allArguments = @('--no-optional-locks', '-c', 'core.quotepath=false', '-c', 'status.renames=true', '-C', $Directory) + $GitArguments
    $start.Arguments = ($allArguments | ForEach-Object { ConvertTo-ProcessArgument $_ }) -join ' '
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardOutputEncoding = New-Object Text.UTF8Encoding($false, $true)
    $start.StandardErrorEncoding = New-Object Text.UTF8Encoding($false, $true)
    $process = New-Object Diagnostics.Process
    $process.StartInfo = $start
    try {
        $null = $process.Start()
        $outputTask = $process.StandardOutput.ReadToEndAsync()
        $errorTask = $process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        return [pscustomobject]@{ code = $process.ExitCode; output = $outputTask.Result }
    } finally { $process.Dispose() }
}
$directPaths = @{}
function Assert-DirectPath([string]$Path) {
    $cursor = $Path
    while ($cursor) {
        if ($directPaths.ContainsKey($cursor)) { break }
        if (Test-Path -LiteralPath $cursor) {
            if ((Get-Item -LiteralPath $cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw '范围路径包含链接或 junction；未读取内容。'
            }
        }
        $directPaths[$cursor] = $true
        $parent = [IO.Path]::GetDirectoryName($cursor)
        if ($parent -eq $cursor) { break }
        $cursor = $parent
    }
}
$project = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/')
Assert-DirectPath $project
if (-not (Test-Path -LiteralPath $project -PathType Container)) { throw '项目目录不存在。' }
$rootResult = Invoke-ReadOnlyGit $project @('rev-parse', '--show-toplevel')
if ($rootResult.code -ne 0) {
    if ($PSBoundParameters.ContainsKey('CompareBase')) { throw '非 Git 目录不能比较指定基线；未返回空比较。' }
    $result = [pscustomobject]@{ status = 'NotGit'; projectRoot = $project; repositoryRoot = $null; head = $null; compareBase = $null; committed = @(); worktree = @(); untracked = @(); excludedCount = 0 }
} else {
    $repository = [IO.Path]::GetFullPath($rootResult.output.TrimEnd("`r", "`n")).TrimEnd('\', '/')
    Assert-DirectPath $repository
    $headResult = Invoke-ReadOnlyGit $project @('rev-parse', '--verify', 'HEAD')
    $head = if ($headResult.code -eq 0) { $headResult.output.Trim() } else { $null }
    $script:excludedCount = 0
    function Get-ProjectPath([string]$Relative) {
        if ([string]::IsNullOrEmpty($Relative)) { return $null }
        if ([IO.Path]::IsPathRooted($Relative) -or $Relative -match '[:\x00-\x1f]') { throw 'Git 返回了不支持的路径。' }
        $full = [IO.Path]::GetFullPath((Join-Path $repository $Relative))
        if (-not $full.StartsWith($repository + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Git 路径越界。' }
        if (-not $full.StartsWith($project + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { return $null }
        $localPath = $full.Substring($project.Length + 1).Replace('\', '/')
        if ($localPath -match '^(backend|server)/' -or $localPath -match '(^|/)(审查结果包-[^/]+|node_modules|dist|build|coverage|证据|\.[^/]+)/' -or $localPath -match '(^|/)(\.env[^/]*|\.npmrc|\.yarnrc[^/]*|[^/]*\.(pem|key|pfx|p12)|id_rsa|id_ed25519)$' -or [IO.Path]::GetFileName($full) -match '(?i)(credential|secret|token|password)') {
            $script:excludedCount++
            return $null
        }
        Assert-DirectPath $full
        return $full.Substring($project.Length + 1).Replace('\', '/')
    }
    function New-Change([string]$Status, [string]$Path, [string]$OriginalPath) {
        $local = Get-ProjectPath $Path
        $original = Get-ProjectPath $OriginalPath
        if ($null -eq $local -and $null -eq $original) { return }
        return [pscustomobject]@{ status = $Status; path = $local; originalPath = $original; outsideProjectSide = (($Path -and -not $local) -or ($OriginalPath -and -not $original)) -eq $true }
    }
    $statusResult = Invoke-ReadOnlyGit $project @('status', '--porcelain=v1', '-z', '--untracked-files=all')
    if ($statusResult.code -ne 0) { throw '无法读取 Git 工作区状态；未退回其他范围。' }
    $worktree = @()
    $untracked = @()
    $records = $statusResult.output.Split([char]0)
    for ($i = 0; $i -lt $records.Length; $i++) {
        $record = $records[$i]
        if (-not $record) { continue }
        if ($record.Length -lt 4) { throw 'Git 状态记录不完整。' }
        $xy = $record.Substring(0, 2)
        $path = $record.Substring(3)
        $original = $null
        # porcelain v1 -z 重命名顺序是目标、来源；保留完整 XY，而非仅 index 字符。
        if ($xy -match '[RC]') {
            $i++
            if ($i -ge $records.Length -or -not $records[$i]) { throw 'Git 重命名记录缺少来源。' }
            $original = $records[$i]
        }
        $change = New-Change $xy $path $original
        if ($null -eq $change) { continue }
        if ($xy -eq '??') { $untracked += $change } else { $worktree += $change }
    }
    $baseOid = $null
    $committed = @()
    if ($PSBoundParameters.ContainsKey('CompareBase')) {
        if ([string]::IsNullOrWhiteSpace($CompareBase)) { throw '比较基线不能为空。' }
        $verified = Invoke-ReadOnlyGit $project @('rev-parse', '--verify', '--end-of-options', ($CompareBase + '^{commit}'))
        if ($verified.code -ne 0 -or $verified.output.Trim() -notmatch '^[0-9a-fA-F]{40,64}$') { throw '比较基线无效；未退回 HEAD。' }
        if (-not $head) { throw '没有 HEAD，无法比较提交范围。' }
        $baseOid = $verified.output.Trim()
        $diff = Invoke-ReadOnlyGit $project @('diff', '--no-ext-diff', '--no-textconv', '--name-status', '-z', '-M', $baseOid, $head, '--')
        if ($diff.code -ne 0) { throw '无法读取指定提交差异；未退回其他范围。' }
        $records = $diff.output.Split([char]0)
        for ($i = 0; $i -lt $records.Length; $i++) {
            $status = $records[$i]
            if (-not $status) { continue }
            $i++
            if ($i -ge $records.Length -or -not $records[$i]) { throw 'Git diff 路径记录不完整。' }
            $path = $records[$i]
            $original = $null
            # name-status -z 与 porcelain 的顺序不同：来源、目标。
            if ($status -match '^[RC]') {
                $original = $path
                $i++
                if ($i -ge $records.Length -or -not $records[$i]) { throw 'Git diff 重命名缺少目标。' }
                $path = $records[$i]
            }
            $change = New-Change $status $path $original
            if ($null -ne $change) { $committed += $change }
        }
    }
    $result = [pscustomobject]@{
        status = $(if ($head) { 'Git' } else { 'Unborn' })
        projectRoot = $project; repositoryRoot = $repository; head = $head; compareBase = $baseOid
        committed = @($committed); worktree = @($worktree); untracked = @($untracked)
        excludedCount = $script:excludedCount
        limitations = @($(if ($script:excludedCount -gt 0) { '存在被排除路径，候选为空不代表仓库无变更或审查完成。' }))
    }
}
if ($Json) { $result | ConvertTo-Json -Depth 8 } else { $result }
