# AURA 综合端只读识别与任务分流

[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [string]$ProjectPath,
  [string]$TaskDescription = '',
  [string[]]$AvailableSkills = @(),
  [switch]$Json
)

$ErrorActionPreference = 'Stop'
$resolvedProjectPath = (Resolve-Path -LiteralPath $ProjectPath).Path
$availableSkillSet = @($AvailableSkills | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })

. (Join-Path $PSScriptRoot 'aura-project-identity.ps1')
$identity = Get-AuraProjectIdentity -Manifest (Join-Path $resolvedProjectPath 'package.json') -ReadEvidence {
  param($relative)
  $path = Join-Path $resolvedProjectPath $relative
  if (Test-Path -LiteralPath $path -PathType Leaf) { Get-Content -LiteralPath $path -Raw -Encoding UTF8 }
}

# 仅在输出边界保留旧类型名和中文证据，供既有脚本与调用方使用。
$projectType = if ($identity.projectType -eq 'NotAura') { 'NotPIGX' } else { $identity.projectType }
$frontendStackIssue = $identity.stackIssue
$hasAuraEvidence = $identity.hasAuraEvidence
$labels = @{
  currentRemoteConfig = 'currentRemoteConfig 综合端基础配置'
  exposeModules = 'exposeModules 标准聚合入口'
  runtimeBinding = 'config/aura/federation 公共包运行时绑定'
  viteFederation = '@module-federation/vite 的 federation() 配置'
}
$matched = @($identity.matched | ForEach-Object { $labels[$_] })
$missing = @($identity.missing | ForEach-Object { $labels[$_] })

$normalizedTask = $TaskDescription.ToLowerInvariant()
# 脚本按用户要做的事给出提示。审查对象可以是已有修改，少量领域术语也不足以确认专项任务。
$federationPattern = '(模块联邦|联邦(?:配置|基线)|module\s+federation|\bmf-manifest\.json\b|远程菜单|\b(?:remotes?|exposes?)\s*(?:配置|模块)|\bshared\s+singleton\b|远程\s*(?:\S{0,12}模块\s*)?(?:remote|manifest)\b)'
$resolverContext = '(?:vite|组件|自动导入)'
$prebuildPattern = "(预构建|\b(?:optimizeDeps|auraAutoOptimizeDeps)\b|$resolverContext.{0,12}\bresolver\b|\bresolver\b.{0,12}$resolverContext|(?:调整|修改|配置|检查)\s*(?:resolver\s*配置|自动导入)|(?:新增|升级)\s*公共(?:组件|依赖))"
$firstVisitPattern = '(?:首次|第一次)(?:访问|进(?:入)?|打开|点击|切换)'
$firstMenuReload = ($normalizedTask -match "$firstVisitPattern.{0,12}菜单|菜单.{0,12}$firstVisitPattern") -and
  ($normalizedTask -match '刷新|重载|full-reload')
$reviewPattern = '(审查|审计|评审|快速(?:过一遍|看一下|看看|看下).{0,18}(?:问题|改动|变更|代码)|\b(?:audit|review)\b)'
$inspectionPattern = '(检查|核查|验收|看(?:一?下|看)?|\b(?:check|inspect)\b)'
$reviewObjectPattern = '(前端|代码|实现|(?:这|本)次改动|规范|全部项目|全项目|六文件|结果包|\bdiff\b|这次变更|本次变更|这次修改|本次修改|\b(?:files|changes)\b)'
$frontendReviewScopePattern = '(前端\s*(?:代码|规范)|代码(?:和|与)?规范|全部项目|全项目|六文件|结果包|\bdiff\b|这次变更|本次变更|这次修改|本次修改|\b(?:files|changes)\b)'
$candidateReviewPattern = '(前端.{0,12}规范|代码.{0,6}规范|完整规范|正式审查|六文件|全项目前端)'
$consultationPattern = '(怎么拆|如何拆|要不要拆|是否(?:要|需要)拆|拆分建议|(?:结构|拆分|测试).{0,12}(?:合理|建议)|(?:看|评估).{0,12}结构|先给建议)'
$diagnosisPattern = '(排查|诊断|白屏|查.{0,5}原因|定位.{0,12}(?:故障|问题|原因)|为什么|为何|什么原因|\b(?:debug|diagnose|troubleshoot|why)\b)'
$writeActionPattern = '(?:新增|增加|添加|加一(?:个|项)|调整|修改|改动|改[大小为成]|修复|接入|实现|开发|删除|补齐|补中文注释|重构|升级|\b(?:add|change|fix|implement|update|remove|refactor)\b)'
$writeRequestPattern = "(?:^\s*(?:(?:请|帮我|帮忙)\s*)?(?:给.{1,24}?)?|(?<![不勿])(?:再|然后|并且?|后再|[，,；;])\s*)(?:仅|只)?\s*$writeActionPattern"
$mapPattern = '(地图|\b(?:fxftmap|geojson)\b|轨迹回放|热力图|电子围栏)'
$videoPattern = '(监控视频|(?:接入|集成)\s*视频|视频(?:页面|监控|直播|回放|点播|播放|分屏|模块)|摄像头|录像回放|\b(?:fxftwebvideo|fxftwebmultivideo|ptz)\b|云台|点播)'
$isFederationTask = ($normalizedTask -match "$federationPattern|$prebuildPattern") -or $firstMenuReload
# 仅提示可能的动作。否定条件先于领域推荐，避免把“别动代码”里的代码误认成审查对象。
# “不改其他文件”“不改配置之外的文件”限定范围，仍保留请求中明确的修改动作。
$negativeWritePattern = '(?:不(?:再|要|得|用|需要)?|不能|无需|勿|别|禁止)\s*(?:修改|改动|修复|整改|改|动|修|写)(?:(?:源码|代码|配置|文件)(?!(?:之|以)?外)|(?!\p{L}))'
$reviewScopeText = $normalizedTask -replace $negativeWritePattern, ''
$limitedReadActionPattern = '(?:仅|只)(?:做)?(?:检查|核对|核查|审查|审计|排查|复检|报告|给建议|看)'
$readOnlyPattern = "(只读|$limitedReadActionPattern|\bread[- ]only\b|\breport\s+only\b)"
# 审阅意见中的“修改建议”和等待确认的后续动作不代表当前实施请求。
$deferredWrite = $normalizedTask -match '(?:确认|同意|批准)(?:之|以)?后再|等我(?:确认|同意)|先给建议'
$hasReadOnlyConstraint = $deferredWrite -or ($normalizedTask -match "$readOnlyPattern|$negativeWritePattern|(?:不(?:要)?|别)(?:改动|修改|改|动)业务")
$writeMatch = [regex]::Match($normalizedTask, $writeRequestPattern)
$reviewMatch = [regex]::Match($normalizedTask, $reviewPattern)
$hasWriteRequest = $writeMatch.Success -and -not $deferredWrite -and
  ($normalizedTask -notmatch $negativeWritePattern) -and
  ($normalizedTask -notmatch '(?:修改|调整|修复|优化)(?:建议|方案)') -and
  ($normalizedTask -notmatch '只读' -or ($reviewMatch.Success -and ($normalizedTask -match '先只读.{0,30}(?:然后|再)' -or $writeMatch.Index -lt $reviewMatch.Index)))
$isCandidateReview = ($normalizedTask -match $candidateReviewPattern) -and ($normalizedTask -match "$reviewPattern|$inspectionPattern")

# isAuditOnly 仅标记专项只读意图。单问原因、基线、复检均不移交为修复。
$isExplicitFederationScope = $normalizedTask -match "$limitedReadActionPattern\s*(?:$federationPattern|$prebuildPattern)"
$useFederationCheck = $isFederationTask -and -not $hasWriteRequest -and
  ($isExplicitFederationScope -or ($reviewScopeText -notmatch $frontendReviewScopePattern))
$isAuditOnly = $useFederationCheck -and ($hasReadOnlyConstraint -or $reviewMatch.Success -or
  ($normalizedTask -match "$diagnosisPattern|改前基线|联邦基线|修(?:改|复)前.{0,6}基线|复(?:检|查|核)|先给建议|怎么|如何|建议") -or
  ($normalizedTask -notmatch '检查|核对|核查|\bcheck\b'))

# 结构咨询和业务诊断优先于泛化的“看代码”。明确审查及指定 diff 仍交审查技能选模式。
$isConsultation = -not ($hasWriteRequest -or $useFederationCheck -or $reviewMatch.Success) -and
  ($normalizedTask -match $consultationPattern)
$isFrontendReview = -not ($hasWriteRequest -or $useFederationCheck -or $isConsultation) -and
  ($reviewMatch.Success -or (($reviewScopeText -match $inspectionPattern) -and ($reviewScopeText -match $reviewObjectPattern) -and
    ($reviewScopeText -notmatch $diagnosisPattern -or $reviewScopeText -match '\bdiff\b')))
$isDiagnosis = -not ($hasWriteRequest -or $isFrontendReview -or $useFederationCheck -or $isConsultation) -and
  ($normalizedTask -match $diagnosisPattern)
$isMapTask = $normalizedTask -match $mapPattern
$isVideoTask = $normalizedTask -match $videoPattern
$hasAvailabilityContext = $PSBoundParameters.ContainsKey('AvailableSkills')

$recommendedSkills = @()
$unavailableSkills = @()
# 探针只判断综合端身份，框架仓库的归属由分流技能根据包与源码证据判断。
$workflow = '未识别为 AURA 综合端。已确认的 AURA 框架库按技能入口的框架分支处理，其他项目结束综合端分流。'
if ($frontendStackIssue) {
  $workflow = "$frontendStackIssue $workflow"
} elseif ($projectType -eq 'Integrated') {
  if (-not $normalizedTask.Trim() -or $normalizedTask -match '^(?:仅|只)识别(?:当前)?项目[，,。\s]*$') {
    $workflow = '仅确认项目身份。按本次实际请求选择后续动作。'
  } elseif ($isFrontendReview -or $isConsultation) {
    $recommendedSkills = @('aura-web-review')
    if ($isConsultation) { $workflow = '保留用户所指范围，进入只读结构或测试咨询。' }
    else { $workflow = '传递原请求、明确范围及会话线索，由审查技能选择范围和交付。未指定范围不扩大到全项目。' }
  } elseif ($useFederationCheck) {
    $recommendedSkills = @('aura-module-federation-check')
    if ($isAuditOnly) { $workflow = '保留请求范围，执行只读模块联邦或预构建检查。' }
    else { $workflow = '先做模块联邦专项检查。核对原请求和可修改范围后，按专项约定处理并复检。' }
  } else {
    $recommendedSkills = @('aura-web-develop')
    if ($isMapTask) { $recommendedSkills += 'fmap-2d' }
    if ($isVideoTask) { $recommendedSkills += 'fxft-video' }
    if ($isFederationTask) {
      $recommendedSkills += 'aura-module-federation-check'
    }
    if ($isDiagnosis) {
      $workflow = '按用户范围排查业务故障并给出原因及证据，修复另按用户授权处理。'
    } elseif (-not $hasWriteRequest) {
      if ($hasReadOnlyConstraint) {
        $workflow = '只读分析当前对象，保留原请求限制，不实施修改。'
      } else {
        $workflow = '按原请求判断具体动作和授权。咨询只读，明确编辑按开发技能分级处理。'
      }
    } elseif ($isFederationTask) {
      $workflow = 'Web 开发主导实现；模块联邦检查技能负责改前基线与改后复检。'
    } elseif ($isMapTask -or $isVideoTask) {
      $workflow = 'Web 开发主导业务实现；已命中的可用地图或视频技能提供专项规范。'
    } else {
      $workflow = '进入 AURA 综合端业务开发流程。'
    }
    # 显式审查才串联 Review，修改后自测或检查 diff 由开发者在原范围完成。
    if ($hasWriteRequest -and $reviewMatch.Success) {
      if ($reviewMatch.Index -lt $writeMatch.Index) {
        $recommendedSkills = @('aura-web-review') + $recommendedSkills
        $workflow = '先只读审查指定范围，再按原授权实施修改。' + $workflow
      } else {
        $recommendedSkills += 'aura-web-review'
        $workflow += ' 修改后只读审查本次指定范围。'
      }
    } elseif ($hasWriteRequest -and ($normalizedTask -match "$inspectionPattern|$diagnosisPattern")) {
      $workflow += ' 按原请求保留明确的排查、检查或验收阶段。'
    }
  }
} elseif ($projectType -eq 'IncompleteCandidate') {
  if ($isFrontendReview -and $isCandidateReview -and $hasAuraEvidence) {
    $recommendedSkills = @('aura-web-review')
    $workflow = '已有 Aura 专有证据且明确要求规范审查；传递原请求和范围，由审查技能按所选模式取证并报告缺项。'
  } else {
    $workflow = '仅报告缺失证据；业务开发仍需确认完整综合端身份，不因单一模块联邦特征接管。'
  }
}

if ($hasAvailabilityContext -and $recommendedSkills.Count -gt 0) {
  $desiredSkills = @($recommendedSkills)
  $recommendedSkills = @($desiredSkills | Where-Object { $availableSkillSet -contains $_ })
  $unavailableSkills = @($desiredSkills | Where-Object { $availableSkillSet -notcontains $_ })
  if ($unavailableSkills.Count -gt 0) {
    $workflow += " 缺少技能：$($unavailableSkills -join '、')。可选能力按随包规范继续，未经明确授权不得安装。"
    if ($unavailableSkills | Where-Object { $_ -notin @('fmap-2d', 'fxft-video') }) {
      $workflow += ' 仅暂停缺少必需能力的阶段，确需安装恢复时提示用户是否安装。'
    }
  }
}

$unavailableSpecializedSkills = @($unavailableSkills | Where-Object { $_ -in @('fmap-2d', 'fxft-video') })

$result = [pscustomobject]@{
  projectType = $projectType
  frontendStackIssue = $frontendStackIssue
  matchedEvidence = @($matched)
  missingEvidence = @($missing)
  isFederationTask = $isFederationTask
  isAuditOnly = $isAuditOnly
  isMapTask = $isMapTask
  isVideoTask = $isVideoTask
  recommendedSkills = $recommendedSkills
  unavailableSkills = $unavailableSkills
  unavailableSpecializedSkills = $unavailableSpecializedSkills
  workflow = $workflow
}

if ($Json) { $result | ConvertTo-Json -Depth 4; exit 0 }

Write-Host "项目类型：$projectType"
Write-Host "已命中：$($matched -join '；')"
if ($missing.Count -gt 0) { Write-Host "缺失：$($missing -join '；')" }
Write-Host "建议：$workflow"
if ($recommendedSkills.Count -gt 0) { Write-Host "加载技能：$($recommendedSkills -join '、')" }
