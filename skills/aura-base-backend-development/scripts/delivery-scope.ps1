# Project-relative paths. Never stage files or silently widen an empty selection.
function Set-DeliveryLineOrigin($Root,$Candidates) {
  # A changed line is a hint, never proof of authorship or a reason to dismiss a finding.
  foreach ($entry in $Candidates) { $entry.lineOrigin='unknown' }
  if (!$Candidates.Count -or !(Get-Command git -ErrorAction SilentlyContinue)) {return}
  $argsGit=@('--no-optional-locks','--literal-pathspecs','-C',$Root,'-c','core.fsmonitor=false')
  $head=git @argsGit rev-parse --verify HEAD 2>$null
  if ($LASTEXITCODE) {return}
  foreach ($path in @($Candidates | ForEach-Object path | Sort-Object -Unique)) {
    $null=git @argsGit ls-files --error-unmatch -- $path 2>$null
    if ($LASTEXITCODE) {continue}
    $ranges=@(git @argsGit diff --no-ext-diff --no-textconv --no-color --no-renames --unified=0 $head -- $path 2>$null |
        Where-Object {$_ -match '^@@ |^Binary files '})
    if ($LASTEXITCODE -or ($ranges -match '^Binary files ')) {continue}
    foreach ($item in $Candidates) {
      if ($item.path -cne $path -or $item.line -lt 1) {continue}
      $item.lineOrigin='outside-hunk'
      foreach ($range in $ranges) {
        if ($range -match '^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@') {
          $first=[int]$Matches[1]
          $length=if ($Matches[2]) {[int]$Matches[2]} else {1}
          if ($item.line -ge $first -and $item.line -lt $first+$length) {$item.lineOrigin='changed';break}
        }
      }
    }
  }
}

function Get-DeliveryChanges([string]$Root, [string[]]$Modules) {
  $start = [Diagnostics.ProcessStartInfo]::new()
  $start.FileName = 'git'
  $start.WorkingDirectory = $Root
  $start.UseShellExecute = $false
  $start.RedirectStandardOutput = $true
  $start.RedirectStandardError = $true
  $start.StandardOutputEncoding = [Text.Encoding]::UTF8
  foreach ($arg in @('--no-optional-locks','--literal-pathspecs','-c','core.fsmonitor=false',
      'status','--porcelain=v1','--no-renames','-z','-uall','--') + $Modules) {
    $start.ArgumentList.Add($arg)
  }
  $proc = [Diagnostics.Process]::Start($start)
  try {
    $err = $proc.StandardError.ReadToEndAsync()
    $data = $proc.StandardOutput.ReadToEnd()
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) {throw "Git 差异读取失败，请核对仓库或改用 -FilePath。$($err.Result)"}
  } finally { $proc.Dispose() }
  $prefix = git --no-optional-locks -C $Root rev-parse --show-prefix
  if ($LASTEXITCODE -ne 0) { throw '无法确定 Git 根目录' }
  foreach ($record in $data.Split([char]0)) {
    if (!$record) {continue}
    $name = $record.Substring(3)
    if ($prefix) {
      if (!$name.StartsWith($prefix,[StringComparison]::Ordinal)) {throw 'Git 路径超出项目范围'}
      $name = $name.Substring($prefix.Length)
    }
    [pscustomobject]@{path=$name; state=$record.Substring(0,2)}
  }
}

function Get-DeliveryScope([string]$Root,[string[]]$Modules,[string[]]$Files,[bool]$DiffOnly,[string]$ApiDoc,[string[]]$Reviewed=@()) {
  $todo = [Collections.Generic.List[object]]::new()
  $selected = @()
  if ($DiffOnly) {
    $changes = @(Get-DeliveryChanges $Root $Modules)
    if (!$changes.Count) { $todo.Add(@{reason='所选模块没有 Git 工作区差异。已提交变更请明确指定文件。'}) }
    $Files = @(foreach ($item in $changes) {
      if ($item.state -match 'U|AA|DD') {
        $todo.Add(@{path=$item.path;reason='冲突尚未解决'})
      } elseif ($item.state -match 'D' -or !(Test-Path -LiteralPath (Join-Path $Root $item.path) -PathType Leaf)) {
        $todo.Add(@{path=$item.path;reason='删除或缺失，核对原调用方、契约和迁移'})
      } else {
        if ($item.state -match '^[A-Z][A-Z]$') { $todo.Add(@{path=$item.path;reason='暂存与工作区同时改动，工具只检查当前文件'}) }
        $item.path
      }
    })
  }
  if ($Files.Count) {
    $scope=Get-BackendScope $Root $Modules $Files
    $selected=@($scope.files | ForEach-Object { [IO.Path]::GetRelativePath($Root,$_).Replace('\','/') })
  }
  $rules=@()
  $sql=@()
  foreach ($path in $selected) {
    # The selected Markdown contract is checked by the API tool below.
    if ($ApiDoc -and $path -match '\.md$' -and $path -ceq $ApiDoc) {continue}
    # Standalone tests must be explicitly reviewed, outside production roots, and executable.
    $standalone=$path -cmatch '^qa/[^/]+\.java$' -and $path -cin ($Reviewed -replace '\\','/') -and
      (Get-BackendMask ([IO.File]::ReadAllText((Join-Path $Root $path)))) -match '\bpublic\s+static\s+void\s+main\s*\(\s*String\s*\[\s*\]'
    if ($path -match '(^|/)src/test/' -or $standalone) {
      $todo.Add(@{path=$path;code='test-review';reason='测试代码需核对实际断言和执行结果，核实后用 ReviewedTestPath 与本次行为命令一同检查'})
      continue
    }
    if ($path -match '\.sql$') { $sql+=$path; continue }
    if ($path -match '(Mapper\.xml$|(?:^|/)mappers?/.*\.xml$)') { $sql+=$path }
    if ($path -match '\.(java|properties|yml|yaml|conf|env|json|toml|xml|gradle|kts)$') {
      $rules+=$path
    } else {
      $todo.Add(@{path=$path;reason='该文件类型需另行核对'})
    }
  }
  [ordered]@{selected=$selected;rules=$rules;sql=$sql;unresolved=@($todo.ToArray())}
}
