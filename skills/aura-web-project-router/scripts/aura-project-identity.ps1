# 身份规则由 aura-web-project-router 维护，aura-web-review 随包携带同版副本。
# 两个入口各自控制文件访问范围，识别函数只消费声明和指定配置的内容。
function Get-AuraFrontendStackIssue {
  param([string]$Manifest)

  # 在检查 Aura 配置前确认目标是实际的 Vue 3 + Vite 包，避免把相似配置当成项目身份。
  if (-not (Test-Path -LiteralPath $Manifest -PathType Leaf)) { return '缺少前端 package.json。' }
  try {
    $package = Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($null -eq $package -or $package -isnot [pscustomobject]) { return '前端 package.json 不是有效的包清单。' }
  } catch {
    return '无法解析前端 package.json。'
  }

  # 与正式审查的声明口径一致，仅合并直接依赖和开发依赖，不根据目录或间接依赖推断版本。
  $dependencies = @{}
  foreach ($section in @('dependencies', 'devDependencies')) {
    $property = $package.PSObject.Properties[$section]
    if ($null -ne $property -and $null -ne $property.Value) {
      foreach ($dependency in $property.Value.PSObject.Properties) { $dependencies[$dependency.Name] = [string]$dependency.Value }
    }
  }
  if (-not $dependencies.ContainsKey('vue') -or $dependencies.vue -notmatch '^[\^~= ]*3(?:\.|$)' -or
      -not $dependencies.ContainsKey('vite') -or [string]::IsNullOrWhiteSpace($dependencies.vite)) {
    return '无法从依赖声明确认 Vue 3 + Vite。'
  }
  return ''
}

function Get-AuraProjectIdentity {
  param([string]$Manifest, [scriptblock]$ReadEvidence)

  $issue = Get-AuraFrontendStackIssue $Manifest
  $evidence = [ordered]@{}
  # 技术栈未确认时不访问配置，空证据集与“已检查且零命中”由 stackIssue 区分。
  if (-not $issue) {
    $evidence.currentRemoteConfig = [string](& $ReadEvidence 'src/config/moduleFederationBaseConfig.ts') -match '\bcurrentRemoteConfig\b'
    $evidence.exposeModules = [string](& $ReadEvidence 'src/hooks/moduleFederation.ts') -match '\bexposeModules\b'
    $evidence.runtimeBinding = [string](& $ReadEvidence 'src/config/aura/federation.ts') -match '@fxft/aura-web-kit/federation'
    $evidence.viteFederation = $false
    # 导入和调用必须在同一文件内，不能拼接不同配置的半条证据。
    foreach ($extension in @('ts', 'js', 'mts', 'mjs', 'cts', 'cjs')) {
      $config = [string](& $ReadEvidence "vite.config.$extension")
      if ($config -match '@module-federation/vite' -and $config -match '\bfederation\s*\(') {
        $evidence.viteFederation = $true
      }
    }
  }

  $matched = @($evidence.Keys | Where-Object { $evidence[$_] })
  $missing = @($evidence.Keys | Where-Object { -not $evidence[$_] })
  $projectType = if ($matched.Count -eq 0) { 'NotAura' }
    elseif ($missing.Count -eq 0) { 'Integrated' }
    else { 'IncompleteCandidate' }

  [pscustomobject]@{
    projectType = $projectType
    stackIssue = $issue
    matched = $matched
    missing = $missing
    hasAuraEvidence = @($matched | Where-Object { $_ -ne 'viteFederation' }).Count -gt 0
  }
}
