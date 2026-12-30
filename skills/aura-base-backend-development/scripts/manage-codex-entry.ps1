#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Check','Install','Remove')][string]$Mode='Check',
    [string]$CodexHome=$(if ($env:CODEX_HOME) {$env:CODEX_HOME} else {Join-Path $HOME '.codex'})
)
$ErrorActionPreference='Stop'
$dir=Get-Item -LiteralPath $CodexHome -Force
if (!$dir.PSIsContainer -or $dir.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw '需要普通 Codex 用户目录'}
$utf8=[Text.UTF8Encoding]::new($false,$true)
$path=Join-Path $dir.FullName 'AGENTS.md'
$override=Join-Path $dir.FullName 'AGENTS.override.md'
foreach ($p in $path,$override) {
    $item=Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.PSIsContainer -or $item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw "不修改目录或链接 $p"}
}
if ([IO.File]::Exists($override) -and [IO.File]::ReadAllText($override).Trim()) {
    if ($Mode -eq 'Install') {throw '用户目录存在优先级更高的 AGENTS.override.md，未覆盖现有指令'}
    if ($Mode -eq 'Check') {return [pscustomobject]@{status='shadowed';path=$override}}
}
$exists=[IO.File]::Exists($path)
$old=if ($exists) {$utf8.GetString([IO.File]::ReadAllBytes($path))} else {''}
$begin='<!-- aura-java-entry:begin -->'
$end='<!-- aura-java-entry:end -->'
$previous=@'
## AURA Java 后端研发

收到实现或修复需求时，按实际目标仓库和文件判断领域。即使只说修空值、翻页、查询变慢、租户串数据或缓存失效，也先从已有项目说明、包名和构建依赖确认归属。目标为 Java 后端且项目说明明确为 AURA，或有 net.fxft.aura 包、AURA 框架依赖等依据时，在首次编辑业务或测试文件前读取本机可用的 aura-base-backend-development 的 SKILL.md，按其研发流程执行，包括已有能力选择、验证与版本联动。无需项目单独登记。找不到入口时说明限制，按仓库约定继续。仅凭 Java、Spring 或目录名不足以判定。
纯前端、只读设计咨询、注释校对、非 AURA 项目及技能自身维护不据此触发。混合任务仅对后端部分适用。尊重项目更具体的规则和用户明确范围，不自动改写项目入口。
'@
$body=@'
## AURA 研发与交付

按实际目标仓库、文件和构建依赖判定。已有说明明确为 AURA、net.fxft.aura 包或框架依赖可以确认归属。仅凭目录、Java 或 Spring 不足以确认。无需项目登记。尊重仓库更具体的规则和用户范围，不自动改写入口。

- AURA Java 实现与修复，包括空值、翻页、慢查询、租户和缓存，读取 aura-base-backend-development 的 SKILL.md。可直接开发，无需先交计划。按场景查实际工具、规范和同模块调用。完成前执行适用的交付检查和测试，发现漏用先修正。若代码已经写好，从改前基线补核，不用成品倒推复用要求。
- AURA 提交、提测、打包、构建镜像、Docker、Jenkins 也是独立入口，即使新会话只说“提交一下”“打个镜像”，也读取 aura-version-development 的 SKILL.md。Java 后端同时进入后端技能，实际提交或构建前执行版本技能 scripts/check-action.py 对应检查。提交看暂存区和消息，镜像看已提交范围、服务有效版本与标签。deploy 还须由团队流水线确认无重复并原子占号。检查缺失、失败或未核实先补证，不能当通过。只要求检查或拟消息时不执行交付动作。
- 纯前端不走 Java 流程，混合任务按模块分开。只读设计咨询、注释校对、非 AURA 及技能自身维护不据此触发。缺少工具时指出未覆盖项，不自行提交、推送或部署。
'@
$eol=if ($old.Contains("`r`n")) {"`r`n"} else {"`n"}
$previousBlock=$begin+$eol+$previous.Replace("`r`n","`n").Replace("`n",$eol)+$eol+$end
$block=$begin+$eol+$body.Replace("`r`n","`n").Replace("`n",$eol)+$eol+$end
$upgrade=$old.Contains($previousBlock)
if ($upgrade -and $Mode -eq 'Remove') {$block=$previousBlock}
$count=[regex]::Matches($old,[regex]::Escape($begin)).Count
if ($count -gt 1 -or $count -ne [regex]::Matches($old,[regex]::Escape($end)).Count -or ($count -and !$upgrade -and !$old.Contains($block))) {
    throw '已有入口块重复、不完整或经过人工修改，已保留原文'
}
$state=if($upgrade){'outdated'}elseif($count){'installed'}else{'absent'}
if ($Mode -eq 'Check') {
    $missing=@(foreach ($file in 'SKILL.md','scripts/check-worktree.ps1','scripts/check-action.py','scripts/invoke-backend-check.ps1') {
        if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot "../../aura-version-development/$file") -PathType Leaf)) { $file }
    })
    return [pscustomobject]@{status=$state;path=$path;changed=$false
        versionTools=if ($missing.Count) {'incomplete'} else {'present'}
        missingVersionFiles=$missing}
}
if (($Mode -eq 'Install' -and $count -and !$upgrade) -or ($Mode -eq 'Remove' -and !$count)) {
    return [pscustomobject]@{status=$state;path=$path;changed=$false}
}
# Own only our block and its separator. Preserve all other bytes including any original BOM.
if ($Mode -eq 'Install' -and $upgrade) {
    $new=$old.Replace($previousBlock,$block)
} elseif ($Mode -eq 'Install') {
    $new=$old+$(if ($old.Length) {$eol+$eol} else {''})+$block+$eol
} else {
    $pos=$old.IndexOf($block,[StringComparison]::Ordinal)
    $left=$old.Substring(0,$pos)
    $right=$old.Substring($pos+$block.Length)
    if ($right.StartsWith($eol)) {$right=$right.Substring($eol.Length)}
    if (!$right.Length -and $left.EndsWith($eol+$eol)) {$left=$left.Substring(0,$left.Length-2*$eol.Length)}
    $new=$left+$right
}
$tmp=Join-Path $dir.FullName ("aura-entry-"+[guid]::NewGuid().ToString("N")+".tmp")
$backup=$null
try {
    [IO.File]::WriteAllBytes($tmp,$utf8.GetBytes($new))
    if ($exists) {
        if ($utf8.GetString([IO.File]::ReadAllBytes($path)) -cne $old) {throw '用户入口已并发修改，停止写入'}
        $backup=$tmp+'.bak'
        [IO.File]::Replace($tmp,$path,$backup)
    } else {
        [IO.File]::Move($tmp,$path)
    }
} finally {
    if ([IO.File]::Exists($tmp)) {[IO.File]::Delete($tmp)}
}
[pscustomobject]@{status=$(if($Mode -eq 'Install'){'installed'}else{'removed'});path=$path;changed=$true;backup=$backup}
