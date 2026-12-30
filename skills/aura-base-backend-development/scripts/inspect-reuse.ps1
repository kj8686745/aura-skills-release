#requires -Version 7.0
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ProjectPath,
  [string[]]$ModulePath = @('.'),
  [string]$Query = '',
  [ValidateRange(1,100)][int]$Limit = 15,
  [string[]]$FilePath,
  [string[]]$Symbol = @(),
  [string[]]$ExpectedCall = @(),
  [switch]$Index,
  [object[]]$Bind,
  [object]$ReusePlan,
  [switch]$Delivery,
  [switch]$Json
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'backend-common.ps1')
. (Join-Path $PSScriptRoot 'reuse-plan.ps1')
$result=[ordered]@{
  status='unverified'; assurance='discovery-only'; javaFiles=0; evidence=@(); unresolved=@()
  limits='仅列出 Java 源码线索。核对实际类型、版本、方法语义、分支可达性和测试。静态导入、方法引用、反射或间接封装需沿调用链人工确认。'
}
try {
  if ($PSBoundParameters.ContainsKey('FilePath') -and !$FilePath.Count) {throw '指定文件不能为空'}
  $scope=Get-BackendScope $ProjectPath $ModulePath $FilePath
  foreach($file in $scope.skipped){$result.unresolved+=@{path=$file;reason='已跳过链接，必要时核对实际来源'}}
  if ($Query -or $Index -or $PSBoundParameters.ContainsKey('Bind') -or $PSBoundParameters.ContainsKey('ReusePlan')) {
    if ($ExpectedCall.Count -or $Symbol.Count -or ($Bind.Count -and $ReusePlan) -or
        ($PSBoundParameters.ContainsKey('Bind') -and !$Bind.Count) -or
        ($PSBoundParameters.ContainsKey('ReusePlan') -and !$ReusePlan)) {throw '索引、改前绑定或改后验证请单独使用，不可传空计划或混入旧式调用参数'}
    try { Invoke-ReusePlan $scope $result $Bind $ReusePlan $Query $Limit }
    catch { $result.unresolved+=@{reason=$_.Exception.Message} }
  } else {
  $id='[\p{L}_$][\p{L}\p{N}_$]*'
  $calls=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach($pair in $ExpectedCall){
    if($pair -cnotmatch "^$id\.$id$"){throw 'ExpectedCall 需要实际的 接收者.方法名，例如 RedisUtils.get'}
    [void]$calls.Add($pair)
  }
  foreach($name in $Symbol){if($name -cnotmatch "^$id$"){throw 'Symbol 仅接受 Java 标识符'}}
  $names=@('RedisUtils','RedisTemplate','StringRedisTemplate','SecurityUtils','TenantContextHolder','HasPermission','FileTemplate','RemoteFileService','BaseEntity','BaseMapper','ServiceImpl','PageResult','R','ObjectMapper')+$Symbol
  $lookup=[Collections.Generic.HashSet[string]]::new([string[]]$names,[StringComparer]::Ordinal)
  $hits=[Collections.Generic.List[object]]::new()
  $found=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  $qualified=[regex]::new("(?<![\w$])(?<owner>$id)\s*\.\s*(?<method>$id)\s*\(")
  $definition=[regex]::new("\b(?:class|interface|record|enum)\s+(?<name>$id)")
  $hasCalls=$false
  $needsIndex=$false
  foreach($file in $scope.files){
    $path=[IO.Path]::GetRelativePath($scope.root,$file).Replace('\','/')
    if($path -notlike '*.java' -or $path -match '(^|/)src/test/'){continue}
    $result.javaFiles++
    $mask=Get-BackendMask ([IO.File]::ReadAllText($file))
    if ($mask -match '\b(?:Files|Optional\w*|LocalDate\w*|LocalTime|ZonedDateTime|ZoneId|TimeZone|OffsetDateTime|System\.out|System\.err|log|logger|setConnectTimeout|setReadTimeout|setSoTimeout|setRequestTimeout|pageSize|openStream)\b|\breturn\s+null\b') {$needsIndex=$true}
    if ($mask -match '\b(?:catch|CompletableFuture|DataScope|DataPermission|TenantScope|TenantIgnore|IgnoreTenant|IgnoreDataPermission|InterceptorIgnore|Async|XxlJob|FutureTask)\b') {$needsIndex=$true}
    # A neutral wrapper name must not hide downstream effects when there is no saved plan.
    if ($mask -match '\breturn\s+([\w$]+\s*\.\s*)*[\w$]+\s*\(|\b[\w$]+\s*\.\s*[\w$]+\s*\(') {$needsIndex=$true}
    if ($mask -match '(?:Service(?:Impl)?|Controller|Application|Dao|Mapper|Repository|Cache|Client|Template|Mapping|Transactional|Scheduled|Listener|PreAuthorize|HasPermission|JobHandler|Store|EntityManager|RedisOperations)\b|\b(?:float|double)\s+\w*(?:amount|price|money|balance|fee)') {$needsIndex=$true}
    $mask=[regex]::Replace($mask,'(?m)\b(?:package|import)\s+[^;]+;', {param($match) $match.Value -replace '[^\r\n]',' '})
    foreach($m in $definition.Matches($mask)){
      $name=$m.Groups['name'].Value
      if($lookup.Contains($name) -or $name -cmatch '(CommonUtil|Helper|Cache|Adapter|Utils|Support|Facade|Keys|Resolver)$'){
        $hits.Add([ordered]@{kind='definition';symbol=$name;path=$path;line=Get-BackendLine $mask $m.Index})
      }
    }
    foreach($m in $qualified.Matches($mask)){
      $owner=$m.Groups['owner'].Value
      $method=$m.Groups['method'].Value
      $pair="$owner.$method"
      $expected=$calls.Contains($pair)
      if($expected){[void]$found.Add($pair)}
      if($expected -or $lookup.Contains($owner) -or $lookup.Contains($method) -or $owner -match '(CommonUtil|Helper|Cache|Adapter|Utils|Support|Facade|Keys|Resolver|Template|Dao|Mapper|Repository|Service|Client|Gateway|Access|UnitOfWork)$'){
        $hasCalls=$true
        $hits.Add([ordered]@{kind='call';symbol=$pair;path=$path;line=Get-BackendLine $mask $m.Index;expected=$expected})
      }
    }
    foreach($m in [regex]::Matches($mask,'\b(?:extends|implements)\s+([\w$.]+)')){
      $hits.Add([ordered]@{kind='base';symbol=$m.Groups[1].Value;path=$path;line=Get-BackendLine $mask $m.Index})
    }
  }
  $result.evidence=@($hits.ToArray())
  if(!$result.javaFiles){$result.unresolved+=@{reason='没有可供核对的生产 Java 文件'}}
  if ($ExpectedCall.Count -and $result.javaFiles -gt 1) {
    foreach($hit in $hits){if($hit.expected){$hit.expected=$false}}
    $result.unresolved+=@{reason='多个生产文件不能共用无调用方的 ExpectedCall，请用改前绑定和 ReusePlan 分别验证业务方法'}
  } elseif ($ExpectedCall.Count) {
    $result.assurance='file-syntax-only'
  } elseif ($Delivery -and $hasCalls) {
    $result.unresolved+=@{reason='发现调用但未指定复用依据。按改前计划核对业务方法，无法解析时保留人工复核。'}
  }
  foreach($pair in $ExpectedCall){
    if(!$found.Contains($pair)){$result.unresolved+=@{symbol=$pair;reason="没有找到预期调用 $pair，核对业务路径或实际替代实现"}}
  }
  }
  if ($Delivery) {
    # A missing pre-edit plan must not hide risks in a brand-new endpoint or service.
    if (!$ReusePlan -and !$result.standards -and $result.javaFiles -and ($needsIndex -or $hasCalls)) {
      $files=@($scope.files | Where-Object {$_ -like '*.java' -and $_.Replace('\','/') -notmatch '(^|/)src/test/'})
      $selected=@($files | ForEach-Object {[IO.Path]::GetRelativePath($scope.root,$_).Replace('\','/')})
      try {
        $audit=Get-ReuseIndex $scope.root $files $false '' 0 $null $selected
        $result.standards=$audit.standards
        $result.unresolved+=@($result.standards.findings)
      } catch { $result.unresolved+=@{reason=$_.Exception.Message} }
    }
    # Check only the submitted production scope, even when the plan reads extra type declarations.
    foreach ($file in $scope.files) {
      $rel=[IO.Path]::GetRelativePath($scope.root,$file).Replace('\','/')
      if ($rel -notlike '*.java' -or $rel -match '(^|/)src/test/') {continue}
      $code=Get-BackendMask ([IO.File]::ReadAllText($file))
      $checks=@(
        @{context='\b(?:InputStream|MultipartFile)\b';signal='\.\s*readAllBytes\s*\('
          reason='检查整流读入的大小上限和重复缓冲，优先已有流式或受控暂存能力。补测关流失败后的存储状态。'}
        @{context='\b(?:\w*Cache|RedisUtils|RedisTemplate)\s*\.\s*\w+\s*\(';signal='\bstatic\s+(?:final\s+)?(?:[\w$.]+\.)?(?:Concurrent)?(?:Hash)?(?:Map|Set)\s*<'
          reason='缓存路径含进程内静态集合。核对重启、跨进程和容量边界，不能以单机待重试标记证明共享失效。'}
      )
      foreach ($check in $checks) {
        if ($code -cnotmatch $check.context) {continue}
        $hit=[regex]::Match($code,$check.signal)
        if ($hit.Success) {
          $result.unresolved+=@{path=$rel;line=Get-BackendLine $code $hit.Index;reason=$check.reason}
        }
      }
    }
  }
  if(!$result.unresolved.Count){$result.status='inspected'}
} catch {
  $result.status='failed'
  $result.unresolved+=@{reason=$_.Exception.Message}
}
if($Json){$result|ConvertTo-Json -Depth 16}
else {
  "复用检查 [$($result.status)] $($result.javaFiles) 个生产文件，$($result.evidence.Count) 条线索"
  foreach($route in $result.standards.routes) { "$($route.ruleIds -join ' ')  $($route.behavior)" }
  foreach($m in $result.capabilities) {
    "$($m.module)  JDK $($m.jdk)  已分析 $($m.sources) 个源文件"
    if ($m.exports) {
      "Excel 来源 $($m.exports.responseExcel)  未解析 $($m.exports.missing -join ', ')  冲突 $($m.exports.conflicts -join ', ')"
      foreach ($api in @($m.exports.facades)+@($m.exports.factories)) {"导出入口 $($api.target) $($api.referencePath)"}
    }
    foreach($c in $m.candidates) {"$($c.target)  $($c.referencePath)  已用 $($c.uses) 处"}
    foreach($warning in $m.warnings) {"待核实 $warning"}
  }
  foreach($hit in ($result.evidence|Select-Object -First 20)){"$($hit.path):$($hit.line) $($hit.kind) $($hit.caller) $($hit.symbol) $($hit.target)"}
  if($result.evidence.Count -gt 20){'更多线索请用 -Json 或缩小模块范围。'}
  foreach($item in $result.unresolved){$item.reason}
  $result.limits
}
if($result.status -eq 'failed'){exit 1}
if($result.status -eq 'unverified'){exit 2}
exit 0
