#requires -Version 7.0
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ProjectPath,
  [Parameter(Mandatory)][string[]]$ModulePath,
  [Parameter(Mandatory)][ValidateSet('Changed','Unchanged','Unverified')][string]$ApiChange,
  [string]$DocumentPath,
  [string[]]$Endpoint,
  [string[]]$RemovedEndpoint,
  [string]$GatewayPrefix,
  [string[]]$ModelModulePath,
  [switch]$IncludeRequestFields,
  [switch]$IncludeResponseFields,
  [switch]$Json,
  [string[]]$FilePath,
  [switch]$ChangedOnly,
  [string]$ExpectedBranch,
  [string[]]$ExpectedCall,
  [object]$ReusePlan,
  [switch]$RequireMethodMatch,
  [switch]$RememberPlan,
  [string[]]$BehaviorCommand,
  [string[]]$ReviewedTestPath=@(),
  [hashtable]$CaseMap=@{},
  [string[]]$JUnitPath=@(),
  [switch]$RequireBehavior,
  [ValidateSet('Unknown','MySQL','PostgreSQL')][string]$Dialect='Unknown'
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'backend-common.ps1')
. (Join-Path $PSScriptRoot 'delivery-scope.ps1')
. (Join-Path $PSScriptRoot 'delivery-decision.ps1')
if ($RememberPlan) { $RequireMethodMatch=$true }
$result = [ordered]@{
  schemaVersion = 1
  status = 'partial'
  apiChange = $ApiChange
  scope = [ordered]@{mode='module';modules=$ModulePath;selected=@();unresolved=@()}
  backend = $null
  reuse = @{status='not-triggered';evidence=@();unresolved=@()}
  fileBatch = @{status='not-triggered'}
  reuseCoverage = @{uncovered=@();uncoveredMethods=@();required=[bool]$RequireMethodMatch}
  standardReview = [ordered]@{status='not-indexed';routes=@();findings=@();requiredCases=@();behavior=@{status='not-run';passed=@();pending=@()}}
  database = @{status='not-triggered';findings=@();unresolved=@()}
  apiDocument = [ordered]@{status='not-checked'; path=$DocumentPath; endpoints=@($Endpoint | Where-Object {$_}); removedEndpoints=@($RemovedEndpoint | Where-Object {$_})}
  limitations = @('本结果汇总静态候选和已指定的接口文档对照。权限、字段语义、校验分组、实际网关、构建和联调须独立核对。')
}
$code = 2
try {
  $root=(Get-Item -LiteralPath $ProjectPath).FullName
  $narrow=$ChangedOnly -or $PSBoundParameters.ContainsKey('FilePath')
  $backendExit=0
  $dbExit=0
  $backend=@{status='not-triggered';candidates=@();unresolved=@();selectedFiles=@()}
  $extra=@{}
  if ($narrow) {
    if ($ChangedOnly -and $PSBoundParameters.ContainsKey('FilePath')) {throw 'ChangedOnly 和 FilePath 只选一项'}
    if (!$ChangedOnly -and !$FilePath.Count) {throw '文件列表不能为空'}
    $apiDoc=if ($ApiChange -eq 'Changed' -and $DocumentPath) {
      [IO.Path]::GetRelativePath($root,[IO.Path]::GetFullPath($DocumentPath,$root)).Replace('\','/')
    }
    $scope=Get-DeliveryScope $root $ModulePath $FilePath $ChangedOnly $apiDoc $ReviewedTestPath
    $result.scope.mode=if($ChangedOnly){'changes'}else{'files'}
    $result.scope.selected=$scope.selected
    $result.scope.unresolved=$scope.unresolved
    $extra.FilePath=$scope.rules
    if ($scope.sql.Count) {
      $result.database = & (Join-Path $PSScriptRoot 'inspect-database-changes.ps1') -ProjectPath $root -FilePath $scope.sql -Dialect $Dialect -Json | ConvertFrom-Json -AsHashtable
      $dbExit=$LASTEXITCODE
    }
  }
  if (!$narrow -or $extra.FilePath.Count) {
    $backend = & (Join-Path $PSScriptRoot 'check-backend-rules.ps1') -ProjectPath $root -ModulePath $ModulePath @extra -Json | ConvertFrom-Json -AsHashtable
    $backendExit = $LASTEXITCODE
  }
  $result.backend = [ordered]@{
    status = $backend.status
    candidateCount = @($backend.candidates).Count
    unresolvedCount = @($backend.unresolved).Count
    candidates = @($backend.candidates)
    unresolved = @($backend.unresolved)
    selectedFiles = @($backend.selectedFiles)
    capabilityReferences = @($backend.capabilityReferences | Where-Object { $_ })
    reviewFocus = @($backend.reviewFocus | Where-Object { $_ })
    requiredSemanticReview = @($backend.requiredSemanticReview | Where-Object { $_ })
  }
  if ($backendExit -eq 1) {throw $backend.unresolved[0].reason}
  if ($narrow) { Set-DeliveryLineOrigin $root $result.backend.candidates }
  $reuseExit=0
  $batchExit=0
  $java=@($backend.selectedFiles | Where-Object { $_ -like '*.java' -and $_ -notmatch '(^|/)src/test/' })
  if ($java.Count) {
    $reuseArgs=@{ExpectedCall=$ExpectedCall}
    if ($PSBoundParameters.ContainsKey('ReusePlan')) { $reuseArgs.ReusePlan=$ReusePlan }
    $result.reuse = & (Join-Path $PSScriptRoot 'inspect-reuse.ps1') -ProjectPath $root -ModulePath $ModulePath -FilePath $java @reuseArgs -Delivery -Json | ConvertFrom-Json -AsHashtable
    $reuseExit=$LASTEXITCODE
    # A match in one service must not silently cover a second production file.
    $bound=@($result.reuse.evidence | Where-Object { $_.expected -and $_.target } | ForEach-Object path)
    $result.reuseCoverage.uncovered=@($java | Where-Object { $_ -cnotin $bound })
    $result.reuseCoverage.uncoveredMethods=@($result.reuse.uncoveredMethods | Where-Object { $_ })
    if ($RequireMethodMatch -and $reuseExit -eq 0 -and
        ($result.reuse.assurance -ne 'method-matched' -or $result.reuseCoverage.uncovered.Count)) {
      $result.reuse.unresolved+=@{reason='缺少业务方法级复用证据，请核对未覆盖文件及改前依据。'}
      $result.reuse.status='unverified'
      $reuseExit=2
    }
    # Persist only matched method selections. Later sessions re-run all checks on the actual files.
    if ($RememberPlan -and $reuseExit -eq 0 -and $result.reuse.assurance -eq 'method-matched') {
      $homePath=if ($env:CODEX_HOME) {$env:CODEX_HOME} else {Join-Path $HOME '.codex'}
      $cache=Join-Path $homePath 'cache/aura-backend-plans'
      [void][IO.Directory]::CreateDirectory($cache)
      foreach ($rel in @($bound | Sort-Object -Unique)) {
        $hash=(Get-FileHash -LiteralPath (Join-Path $root $rel) -Algorithm SHA256).Hash.ToLowerInvariant()
        $key=[Text.Encoding]::UTF8.GetBytes("$root|$rel|$hash")
        $id=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($key)).ToLowerInvariant()
        $content=@{schema=1;root=$root;sources=$ReusePlan.sources;rules=@($ReusePlan.rules | Where-Object path -CEQ $rel)}
        $destination=Join-Path $cache "$id.json"
        if (Test-Path -LiteralPath $destination) {
          $prior=[IO.File]::ReadAllText($destination) | ConvertFrom-Json -AsHashtable
          foreach ($oldRule in $prior.rules) {
            $same=@($content.rules | Where-Object { $_.caller -ceq $oldRule.caller -and $_.target -ceq $oldRule.target })
            if (!$same.Count -or @($oldRule.avoid | Where-Object { $_ -cnotin $same.avoid }).Count) {
              throw "同一份源码已有更完整的复用依据，保留原记录。请补查 $($oldRule.caller) → $($oldRule.target) 和禁止旁路项"
            }
          }
        }
        $temp=Join-Path $cache ([guid]::NewGuid().ToString('N')+'.tmp')
        [IO.File]::WriteAllText($temp,($content | ConvertTo-Json -Depth 15))
        [IO.File]::Move($temp,$destination,$true)
      }
      $result.reuseCoverage.remembered=@($bound | Sort-Object -Unique)
    }
    if ($narrow) {
      $result.fileBatch=& (Join-Path $PSScriptRoot 'inspect-file-batch.ps1') -ProjectPath $root -FilePath $java -Json | ConvertFrom-Json -AsHashtable
      $batchExit=$LASTEXITCODE
    }
  } elseif ($ExpectedCall.Count -or $PSBoundParameters.ContainsKey('ReusePlan')) {
    $result.reuse=@{status='unverified';evidence=@();unresolved=@(@{reason='要求核对复用，但范围中没有生产 Java 文件'})}
    $reuseExit=2
  }
  switch ($ApiChange) {
    'Unchanged' {
      if ($Endpoint -or $RemovedEndpoint -or $DocumentPath) { throw '接口范围或文档已指定，请按实际契约影响使用 Changed 或 Unverified。' }
      $result.apiDocument.status = 'not-applicable'
    }
    'Unverified' {
      $result.apiDocument.reason = '尚未核实本次契约影响，保留待核对。'
    }
    'Changed' {
      if (-not $DocumentPath -or -not ($Endpoint -or $RemovedEndpoint)) {
        $result.apiDocument.status = 'failed'
        $result.apiDocument.reason = '契约有变更，须提供现行模块文档及受影响的接口方法和 Controller 路径。'
        break
      }
      $root = (Resolve-Path -LiteralPath $ProjectPath).Path
      $path = [IO.Path]::GetFullPath($DocumentPath, $root)
      $result.apiDocument.path = $path
      if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        $result.apiDocument.status = 'failed'
        $result.apiDocument.reason = '指定的现行模块接口文档不存在。'
        break
      }
      $inventoryModules = @($ModulePath + $ModelModulePath | Where-Object { $_ } | Sort-Object -Unique)
      $inventory = & (Join-Path $PSScriptRoot 'inventory-api-contracts.ps1') -ProjectPath $root -ModulePath $inventoryModules -IncludeRequestFields:$IncludeRequestFields -IncludeResponseFields:$IncludeResponseFields -Json | ConvertFrom-Json -AsHashtable
      if ($LASTEXITCODE -eq 1) {throw '接口盘点失败，请核对模块目录及模型范围'}
      $document = & (Join-Path $PSScriptRoot 'check-api-document.ps1') -DocumentPath $path -Inventory $inventory -Endpoint $Endpoint -RemovedEndpoint $RemovedEndpoint -GatewayPrefix $GatewayPrefix -Json | ConvertFrom-Json -AsHashtable
      $result.apiDocument.status = $document.status
      $result.apiDocument.summary = $document.summary
      $result.apiDocument.issues = $document.issues
    }
  }
  $review=$result.standardReview
  if ($result.reuse.standards) {
    $review.chains=@($result.reuse.standards.chains | Where-Object {$_})
    $review.status=$result.reuse.standards.status
    $review.routes=@($result.reuse.standards.routes)
    $review.findings=@($result.reuse.standards.findings)
  }
  Resolve-StaticCandidates $result
  [string[]]$additional=@(
    if ($dbExit -ne 0 -or $result.database.status -ne 'not-triggered') {'sql'}
    if ($result.database.migrations.Count -or $result.database.findings.ruleId -match 'DATA-01[45]') {'migration'}
    if ($ApiChange -eq 'Changed') {'endpoint'}
    if (@($result.fileBatch.candidates | Where-Object { $_.ruleId -match 'RUNTIME-01[679]' -and $_.decision -ne 'historical' }).Count) {'file'}
    if ($result.fileBatch.candidates.ruleId -match 'BE-053') {'batch'}
  ) | Where-Object {$_ -notin $review.routes.area}
  if ($additional) {
    $extraRoutes=& python -I -B -X utf8 (Join-Path $PSScriptRoot 'standard-catalog.py') --areas @additional | ConvertFrom-Json -AsHashtable
    if ($LASTEXITCODE -or !$extraRoutes) {throw '规范清单读取失败'}
    $review.routes+=@($extraRoutes)
    if ($review.status -ne 'review') {$review.status=if($dbExit){'unverified'}else{'static-only'}}
  }
  $review.findings+=@($result.database.findings)+@($result.backend.candidates)+@($result.fileBatch.candidates | Where-Object {$_})
  $review.apiIssues=@($result.apiDocument.issues | Where-Object {$_})
  if ($result.changeReview.counts.failed) {$review.status='failed'}
  elseif ($result.changeReview.counts.review) {$review.status='review'}
  elseif ($result.changeReview.counts.unverified) {$review.status='unverified'}
  $testPaths=@($result.scope.unresolved | Where-Object { $_.code -eq 'test-review' -and $_.path -match '\.java$' } | ForEach-Object path)
  $review.reviewedTests=@()
  foreach ($test in $ReviewedTestPath) {
    $relative=$test.Replace('\','/')
    if ($relative -cnotin $testPaths) {throw 'ReviewedTestPath 必须逐项对应本次选择的 Java 测试源码'}
    $review.reviewedTests+=@($relative)
  }
  if ($backendExit -eq 1 -or $reuseExit -eq 1 -or $dbExit -eq 1 -or $batchExit -eq 1 -or $result.apiDocument.status -eq 'failed') {
    $result.status = 'failed'
    $code = 1
  }
  $review.requiredCases=@($review.routes | ForEach-Object { $_.cases } | Where-Object { $_ } | Sort-Object -Unique)
  $extraCases=@($result.changeReview.items | ForEach-Object { $_.requiredEvidence } | Where-Object {$_})
  $extraCases+=@($result.exportReview | ForEach-Object { $_.cases } | Where-Object {$_})
  if ($extraCases) {$review.requiredCases=@(($review.requiredCases+$extraCases) | Sort-Object -Unique)}
  $review.behavior=@{status='not-run' ;passed=@();pending=$review.requiredCases}
  if ($code -ne 1 -and $PSBoundParameters.ContainsKey('BehaviorCommand')) {
    if (!$BehaviorCommand.Count) {throw '行为测试命令不能为空'}
    $req=@{root=$root;command=$BehaviorCommand;mapping=$CaseMap;junit=$JUnitPath;cases=$review.requiredCases
      inputs=@($review.chains.sources | Where-Object { $_ })+@($result.scope.selected)+@($result.backend.selectedFiles)+@($ReusePlan.sources | ForEach-Object {if($_){$_.path}})}
    $OutputEncoding=[Text.UTF8Encoding]::new($false)
    $review.behavior=$req | ConvertTo-Json -Depth 10 -Compress | & python -I -B -X utf8 (Join-Path $PSScriptRoot 'verify-behavior.py') | ConvertFrom-Json -AsHashtable
    if ($LASTEXITCODE -or !$review.behavior.status) {throw '行为验证工具未返回有效结果'}
    if ($review.behavior.status -eq 'failed') { $result.status='failed';$code=1 }
  }
  if ($review.behavior.status -eq 'passed' -and $review.reviewedTests.Count) {
    $result.scope.unresolved=@($result.scope.unresolved | Where-Object {
      $_.code -ne 'test-review' -or $_.path -cnotin $review.reviewedTests
    })
  }
  Complete-EndpointReview $result
  $ready=((Test-StaticSectionReady $result.backend $backendExit) -and $reuseExit -eq 0 -and $dbExit -eq 0 -and
      (Test-StaticSectionReady $result.fileBatch $batchExit) -and !$result.changeReview.blocking -and $result.apiDocument.status -in 'passed','not-applicable')
  if ($result.changeReview.counts.failed) { $code=1; $result.status='failed' }
  if ($code -ne 1 -and $ready -and !$result.scope.unresolved.Count -and
      ((!$RequireBehavior -and !$BehaviorCommand) -or $review.behavior.status -eq 'passed')) {
    $result.status='checked';$code=0
  }
} catch {
  $result.status = 'failed'
  $result.error = $_.Exception.Message
  $code = 1
}
# Keep the combined exit code strict, even for installations with only the backend skill.
$needsReview=($result.changeReview.counts.review -gt 0)
$result.development = [ordered]@{
  status=$result.status
  decision=if ($code -eq 1) {'failed'} elseif ($needsReview) {'review'} elseif ($code -eq 2) {'unverified'} else {'checked'}
  matchedMethods=@($result.reuse.evidence | Where-Object { $_.expected -and $_.target } |
    ForEach-Object { "$($_.path) $($_.caller)" } | Sort-Object -CaseSensitive -Unique).Count
}
$versionCheck = Join-Path $PSScriptRoot '../../aura-version-development/scripts/check-worktree.ps1'
$result.versionReview = @{status='unverified'; reasonCode='missing-version-tool'; summary='缺少配套技能 aura-version-development 的 check-worktree.ps1。可继续研发自测，提交或构建前须从团队获准渠道补齐版本技能并重新检查。'}
if (Test-Path -LiteralPath $versionCheck -PathType Leaf) {
  try {
    $versionPaths = if ($FilePath.Count) { $FilePath } else { $ModulePath }
    $result.versionReview = & $versionCheck -ProjectPath $ProjectPath -ExpectedBranch $ExpectedBranch -Paths @(@($versionPaths) + $ModelModulePath | Where-Object { $_ })
  } catch {
    $result.versionReview=@{status='unverified';reasonCode='version-tool-error';summary="版本检查执行失败，请核对版本技能及仓库环境。$($_.Exception.Message)"}
  }
}
if ($code -eq 0 -and $result.versionReview.status -ne 'inspected') {
  $result.status='partial'
  $code=2
}
$result.decision=if ($code -eq 1) {'failed'}
  elseif ($result.versionReview.status -eq 'review' -or $needsReview) {'review'}
  elseif ($code -eq 2) {'unverified'}
  else {'checked'}
if ($Json) {
  $result | ConvertTo-Json -Depth 15
} else {
  "研发静态检查 [$($result.development.decision)] 后端=$($result.backend.status)，数据库=$($result.database.status)，接口文档=$($result.apiDocument.status)"
  if ($result.reuse.status -ne 'not-triggered') {
    "业务方法复用 已匹配 $($result.development.matchedMethods) 个，未绑定方法 $($result.reuseCoverage.uncoveredMethods.Count) 个，未覆盖文件 $($result.reuseCoverage.uncovered.Count) 个"
  }
  "版本检查 [$($result.versionReview.status)] $($result.versionReview.summary)"
  $counts=$result.changeReview.counts
  if ($counts) { "静态判定 违规 $($counts.failed)，待复核 $($counts.review)，缺证 $($counts.unverified)，历史保留 $($counts.historical)，已验证 $([int]$counts.verified)" }
  foreach ($export in $result.exportReview) {
    "导出 $($export.caller) 方式=$($export.kind) 列=$($export.columns) 缺口=$($export.gaps -join ', ') 需验证=$($export.cases -join ', ')"
  }
  foreach ($api in $result.httpReview) {
    "接口 $($api.caller)  协议=$($api.protocol)  绑定=$($api.binding)  参数名=$($api.parameterNames)  查询上限=$($api.queryLimit)  变化=$($api.changes -join ',')"
  }
  "合并结论 [$($result.decision)] $($result.status)"
  "行为验证 [$($result.standardReview.behavior.status)] 已验证 $($result.standardReview.behavior.passed -join ', ') 待验证 $($result.standardReview.behavior.pending -join ', ')"
  if ($result.standardReview.behavior.reason) {$result.standardReview.behavior.reason}
  foreach($route in $result.standardReview.routes) {"需实测 $($route.area)  $($route.behavior)"}
  if ($result.reuseCoverage.uncovered.Count) {"未核实业务方法复用 $($result.reuseCoverage.uncovered -join ', ')"}
  if ($result.fileBatch.status -ne 'not-triggered') {"文件批处理 [$($result.fileBatch.status)] $($result.fileBatch.summary.candidates) 个候选"}
  if ($result.reuse.status -ne 'not-triggered') {
    "复用检查 [$($result.reuse.status) $($result.reuse.assurance)] $($result.reuse.evidence.Count) 条源码线索，实际调用语义另核。"
  }
  $items=@($result.reuse.unresolved)+@($result.scope.unresolved)+@($result.backend.candidates)+@($result.backend.unresolved)+@($result.database.findings)+@($result.database.unresolved)+@($result.apiDocument.issues)
  $items+=@($result.changeReview.items | Where-Object { $_.code -in 'http-contract-drift','http-parameter-name','export-columns','export-factory' })
  $items+=@($result.fileBatch.candidates)+@($result.fileBatch.unresolved)
  $items=@($items|Where-Object {$_ -and $_.decision -notin 'historical','verified'})
  foreach($item in ($items|Select-Object -First 5)){
    "$($item.path):$($item.line) $($item.ruleId) $($item.code) $($item.reason)$($item.message) $($item.review)"
  }
  if($items.Count -gt 5){"共 $($items.Count) 项，使用 -Json 查看全部。"}
  if ($result.apiDocument.reason) { $result.apiDocument.reason }
  if ($result.database.message) { $result.database.message }
  if ($result.error) { $result.error }
}
exit $code
