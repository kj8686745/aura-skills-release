# 真实 Git 临时仓库回归，不替代技能语义验收。
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$runner = Join-Path $PSScriptRoot 'Get-ReviewChanges.ps1'
$tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$temp = Join-Path $tempBase ('aura-review-scope-' + [Guid]::NewGuid().ToString('N'))
$passed = 0
function Assert-True([bool]$Value, [string]$Message) {
    if (-not $Value) { throw $Message }
    $script:passed++
}
function Write-Fixture([string]$Relative, [string]$Text) {
    $path = Join-Path $temp $Relative
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force
    [IO.File]::WriteAllText($path, $Text, (New-Object Text.UTF8Encoding($false)))
}
function Invoke-FixtureGit([string[]]$GitArguments) {
    $output = & git -C $temp @GitArguments
    if ($LASTEXITCODE -ne 0) { throw "测试 Git 命令失败：$GitArguments" }
    return $output
}
function Assert-Rejected([scriptblock]$Operation, [string]$Message) {
    $rejected = $false
    try { & $Operation | Out-Null } catch { $rejected = $true }
    Assert-True $rejected $Message
}
try {
    $null = New-Item -ItemType Directory -Path $temp
    Assert-True ((& $runner -ProjectRoot $temp).status -eq 'NotGit') '非 Git 不猜范围'
    Assert-Rejected { & $runner -ProjectRoot $temp -CompareBase HEAD } '非 Git 指定基线不能误报空比较'
    $null = Invoke-FixtureGit @('init', '-q')
    # 隔离个人 Git 忽略规则，保证中文未跟踪文件与合成配置稳定进入候选。
    $null = Invoke-FixtureGit @('config', 'core.excludesFile', (Join-Path $temp '.git/info/exclude'))
    $null = Invoke-FixtureGit @('config', 'user.email', 'scope-test@example.invalid')
    $null = Invoke-FixtureGit @('config', 'user.name', 'Scope Fixture')
    Write-Fixture 'packages/app/page.ts' 'initial page'
    $unborn = & $runner -ProjectRoot $temp
    Assert-True ($unborn.status -eq 'Unborn' -and $unborn.untracked.Count -eq 1) '无 HEAD 保留未跟踪事实'
    Assert-Rejected { & $runner -ProjectRoot $temp -CompareBase HEAD } '无 HEAD 比较拒绝'
    foreach ($file in @('mixed.ts', 'deleted.ts', 'old name 中文.ts', 'outgoing.ts')) { Write-Fixture ('packages/app/' + $file) ('unique original ' + $file) }
    Write-Fixture 'packages/other/incoming.ts' 'unique incoming source'
    Write-Fixture 'packages/app-other/sibling.ts' 'sibling original'
    $null = Invoke-FixtureGit @('add', '.')
    $null = Invoke-FixtureGit @('commit', '-q', '-m', 'initial')
    $first = [string](Invoke-FixtureGit @('rev-parse', 'HEAD'))
    $project = Join-Path $temp 'packages/app'
    $clean = & $runner -ProjectRoot $project
    Assert-True ($clean.worktree.Count -eq 0 -and $clean.untracked.Count -eq 0 -and $clean.committed.Count -eq 0) '干净仓库不改审最后提交'
    Write-Fixture 'packages/app/page.ts' 'committed second version'
    $null = Invoke-FixtureGit @('add', '.')
    $null = Invoke-FixtureGit @('commit', '-q', '-m', 'second')
    Write-Fixture 'packages/app/mixed.ts' 'staged mixed'
    $null = Invoke-FixtureGit @('add', 'packages/app/mixed.ts')
    Write-Fixture 'packages/app/mixed.ts' 'unstaged mixed'
    $null = Invoke-FixtureGit @('rm', '-q', 'packages/app/deleted.ts')
    $null = Invoke-FixtureGit @('mv', 'packages/app/old name 中文.ts', 'packages/app/new name 中文.ts')
    $null = Invoke-FixtureGit @('mv', 'packages/app/outgoing.ts', 'packages/other/outgoing.ts')
    $null = Invoke-FixtureGit @('mv', 'packages/other/incoming.ts', 'packages/app/incoming.ts')
    Write-Fixture 'packages/app/new dir/未跟踪 空格.ts' 'untracked'
    Write-Fixture 'packages/app/.env.local' 'SYNTHETIC-NEVER-READ'
    Write-Fixture 'packages/app/backend/api.ts' 'backend'
    Write-Fixture 'packages/app/审查结果包-old/证据/log.ts' 'report'
    Write-Fixture 'packages/app-other/sibling.ts' 'sibling changed'
    $before = [string](Invoke-FixtureGit @('status', '--porcelain=v1', '-z', '--untracked-files=all'))
    $result = & $runner -ProjectRoot $project -CompareBase $first
    Assert-True ($result.committed.Count -eq 1 -and $result.committed[0].path -eq 'page.ts') '提交差异基线到 HEAD'
    Assert-True ($result.compareBase -eq $first -and $result.head -ne $first) '保留验证后的比较端点'
    Assert-True (@($result.worktree | Where-Object { $_.path -eq 'mixed.ts' })[0].status -eq 'MM') '保留完整 XY'
    Assert-True (@($result.worktree | Where-Object { $_.path -eq 'deleted.ts' })[0].status -eq 'D ') '保留删除状态'
    $rename = @($result.worktree | Where-Object { $_.path -eq 'new name 中文.ts' })
    Assert-True ($rename.Count -eq 1 -and $rename[0].originalPath -eq 'old name 中文.ts') 'porcelain 重命名目标来源顺序与 UTF-8 NUL'
    $incoming = @($result.worktree | Where-Object { $_.path -eq 'incoming.ts' })
    Assert-True ($incoming.Count -eq 1 -and $null -eq $incoming[0].originalPath -and $incoming[0].outsideProjectSide) '跨包迁入只返回包内目标'
    $outgoing = @($result.worktree | Where-Object { $_.originalPath -eq 'outgoing.ts' })
    Assert-True ($outgoing.Count -eq 1 -and $null -eq $outgoing[0].path -and $outgoing[0].outsideProjectSide) '跨包迁出只返回包内来源'
    Assert-True ($result.untracked.Count -eq 1 -and $result.untracked[0].path -eq 'new dir/未跟踪 空格.ts') '未跟踪目录按文件分层'
    Assert-True ($result.excludedCount -eq 3 -and $result.limitations.Count -gt 0 -and -not ($result.worktree.path -match 'sibling')) '凭据/后端/结果包排除且 app-other 不属于 app'
    $json = & $runner -ProjectRoot $project -Json
    Assert-True (-not ($json -match 'SYNTHETIC-NEVER-READ') -and ($json | ConvertFrom-Json).untracked.Count -eq 1) 'JSON 不含文件内容且保留数组'
    Assert-Rejected { & $runner -ProjectRoot $temp -CompareBase 'does-not-exist' } '无效基线不回退'
    Assert-Rejected { & $runner -ProjectRoot $temp -CompareBase '--all' } '选项状基线不能成为选项'
    Assert-Rejected { & $runner -ProjectRoot $temp -CompareBase '' } '空基线拒绝'
    $after = [string](Invoke-FixtureGit @('status', '--porcelain=v1', '-z', '--untracked-files=all'))
    Assert-True ($before -eq $after) '脚本不改变项目状态'
    $same = & $runner -ProjectRoot $project -CompareBase HEAD
    Assert-True ($same.committed.Count -eq 0 -and $same.worktree.Count -gt 0) '空提交差异不混入工作区变化'
    $null = Invoke-FixtureGit @('add', '.')
    $null = Invoke-FixtureGit @('commit', '-q', '-m', 'renames')
    $committed = & $runner -ProjectRoot $project -CompareBase HEAD~1
    $rename = @($committed.committed | Where-Object { $_.path -eq 'new name 中文.ts' })
    Assert-True ($rename.Count -eq 1 -and $rename[0].originalPath -eq 'old name 中文.ts' -and $committed.worktree.Count -eq 0) 'diff 来源目标顺序与 porcelain 区分'
    Write-Fixture 'packages/app/.env.local' 'excluded only change'
    $onlyExcluded = & $runner -ProjectRoot $project
    Assert-True ($onlyExcluded.worktree.Count -eq 0 -and $onlyExcluded.untracked.Count -eq 0 -and $onlyExcluded.excludedCount -eq 1 -and $onlyExcluded.limitations.Count -gt 0) '仅排除项时不能冒充没有变更'
    Write-Output "PASS: $passed assertions (real Git fixtures)"
} finally {
    # 仅删除本次创建的绝对临时目录，不接受通配符或外部路径。
    $resolved = [IO.Path]::GetFullPath($temp)
    if (-not $resolved.StartsWith($tempBase.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetFileName($resolved) -notmatch '^aura-review-scope-[a-f0-9]{32}$') { throw '临时清理路径越界。' }
    if (Test-Path -LiteralPath $resolved) { Remove-Item -LiteralPath $resolved -Recurse -Force }
}
