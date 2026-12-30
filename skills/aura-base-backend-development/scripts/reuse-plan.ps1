# Only the caller's validated production scope and the pre-edit source set are eligible.
function Get-ReuseFingerprint($File) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash
}

function Get-ReuseIndex($Root,$Files,$Binary,$Query,$Limit,$Plan,$Selected,$Bindings=@()) {
    $controls=@(foreach ($src in $Plan.sources) { foreach ($item in $src.controls) { $item } })
    $request=@{root=$Root;files=@($Files);binary=$Binary;query=$Query;limit=$Limit
        selected=@($Selected);controls=$controls;verify=[bool]$Plan
        snapshots=@(foreach($src in $Plan.sources) { if ($src.snapshot) { $src.snapshot } })
        bindingPaths=@(foreach ($item in $Bindings) { $item.path; if ($item.referencePath) { $item.referencePath } })
        targets=@($Plan.rules | Where-Object {$_} | Select-Object path,caller)
        original=@(foreach ($src in $Plan.sources) { foreach($method in $src.methods) {
            @{path=$src.path;caller=$method.caller;methodHash=$method.methodHash}
        }})} | ConvertTo-Json -Depth 12 -Compress
    $OutputEncoding=[Text.UTF8Encoding]::new($false)
    $raw=$request | & python -I -B -X utf8 (Join-Path $PSScriptRoot 'capability-index.py')
    $code=$LASTEXITCODE
    $data=$raw | ConvertFrom-Json -Depth 32
    if ($code -or !$data.modules) {throw "能力索引失败 $($data.error)"}
    return $data
}

function Invoke-ReusePlan($Scope,$Result,$Bind,$Plan,$Query,$Limit) {
    $root=$Scope.root
    $inputs=@($Scope.files | Where-Object {$_ -like '*.java' -and $_.Replace('\','/') -notmatch '(^|/)src/test/'})
    $selected=@($inputs | ForEach-Object {[IO.Path]::GetRelativePath($root,$_).Replace('\','/')})
    $Result.javaFiles=$inputs.Count
    $Result.assurance='index-only'
    $Result.limits='只读分析模块源码和可定位的本地依赖。查看 capabilities.warnings，动态构建及注解生成内容需实测。需测试权限、先后顺序、真实可达性与失败语义。'
    if (!$inputs.Count) {throw '没有生产 Java 源码'}
    if ($Plan) {
        $Result.assurance='pending'
        if ($Plan.schema -ne 1 -or $Plan.root -cne $root -or !$Plan.rules.Count -or !$Plan.sources.Count) {
            throw '复用计划缺失或项目不符，请用改前证据重新核对'
        }
        $context=Get-BackendScope $root @('.') @($Plan.sources.path)
        foreach ($entry in $Plan.sources) {
            $file=[IO.Path]::GetFullPath($entry.path,$root)
            if ($entry.path -cnotin $Plan.rules.path -and (Get-ReuseFingerprint $file) -cne $entry.hash) {
                throw "参考文件或依赖声明已变化，重新核对选择：$($entry.path)"
            }
        }
        $inputs=@(($inputs+@($context.files | Where-Object {$_ -like '*.java'})) | Sort-Object -Unique)
    }
    if ($Plan -or $Bind.Count) { $Limit=0; $Query='' }
    $catalog=Get-ReuseIndex $root $inputs (!$Plan) $Query $Limit $Plan $selected $Bind
    $Result.standards=$catalog.standards
    $Result.capabilities=@($catalog.modules)
    $rows=@($catalog.rows)
    if (!$rows.Count) {throw '没有可解析的定义'}
    $Result.evidence=$rows
    if ($Bind.Count) {
        $rules=foreach($b in $Bind) {
            if (!$b.path -or $b.path -cnotmatch '\.java$' -or $b.path -match '(^|/)(src/test/|\.\./)' -or
                [IO.Path]::IsPathRooted($b.path) -or !$b.caller -or ([bool]$b.call -eq [bool]$b.declaration)) {
                throw '绑定需要目标文件、完整调用方签名，且 call 和 declaration 只选一项'
            }
            $refPath=if ($b.referencePath) {$b.referencePath} else {$b.path}
            $ref=if ($b.reference) {$b.reference} else {$b.caller}
            $owners=@($rows | Where-Object { $_.path -ceq $b.path } | ForEach-Object module | Sort-Object -Unique)
            $owner=@($catalog.modules | Where-Object {
                $_.module -cin $owners -and ($_.module -eq '.' -or $b.path.StartsWith($_.module+'/'))
            } | Sort-Object {$_.module.Length} -Descending | Select-Object -First 1)
            if (!$owner.Count -and !$owners.Count -and $catalog.modules.Count -eq 1) {$owner=@($catalog.modules)}
            if ($owner.Count -ne 1) {throw "无法确定目标模块，请指定目标文件 $($b.path)"}
            $module=$owner[0].module
            if ($b.declaration) {
                if (!$b.referencePath -or $b.reference) {throw '使用声明时指定 referencePath 和完整 declaration，无需 reference'}
                $ref=$b.declaration
                $hits=@($rows | Where-Object { $_.module -ceq $module -and $_.kind -in 'method','abstract','binary' -and $_.path -ceq $refPath -and
                    !$_.deprecated -and $_.target -and $_.target -ceq $ref })
                if ($hits.Count -ne 1) {throw "声明缺失、废弃、不可用或不唯一：$refPath $ref。核对索引中的 target 与有效依赖。"}
            } else {
                $hits=@($rows | Where-Object { $_.module -ceq $module -and $_.kind -eq 'call' -and $_.path -ceq $refPath -and
                    $_.caller -ceq $ref -and !$_.deprecated -and $_.target -and
                    ($_.symbol -ceq $b.call -or $_.target -ceq $b.call) })
            }
            $targets=@($hits.target | Sort-Object -CaseSensitive -Unique)
            if ($targets.Count -ne 1) {throw "参考调用缺失、废弃、重载不唯一或未解析：$refPath $ref $($b.call)。补充声明源码或使用完整目标签名。"}
            [pscustomobject]@{path=$b.path;caller=$b.caller;target=$targets[0];referencePath=$refPath
                module=$module;dependencyHash=$owner[0].dependencyHash
                origin=$hits[0].kind;reference=$ref;line=$hits[0].line;avoid=@($b.avoid | Where-Object {$_})}
        }
        # Narrow Java selections still depend on their module build declarations.
        $buildFiles=foreach ($path in @($rules.path | Sort-Object -Unique)) {
            $folder=[IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($path,$root))
            while ($folder -and $folder.Length -ge $root.Length) {
                foreach ($module in $Scope.modules) {
                    $base=[IO.Path]::GetFullPath($module,$root)
                    $relative=[IO.Path]::GetRelativePath($base,$folder).Replace('\','/')
                    if ($relative -eq '..' -or $relative.StartsWith('../')) {continue}
                    foreach ($fileName in 'pom.xml','build.gradle','build.gradle.kts','gradle.properties') {
                        $candidate=Join-Path $folder $fileName
                        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                            if ((Get-Item -LiteralPath $candidate -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                                throw "构建声明为链接，需核实真实依赖 $candidate"
                            }
                            $candidate
                        }
                    }
                    break
                }
                if ($folder -eq $root) {break}
                $folder=[IO.Path]::GetDirectoryName($folder)
            }
        }
        $refs=@($rules.referencePath | Where-Object {$_ -notlike 'jar:*'} | ForEach-Object {[IO.Path]::GetFullPath($_,$root)})
        $existingTargets=@($rules.path | Sort-Object -Unique | ForEach-Object {
            $target=[IO.Path]::GetFullPath($_,$root)
            if (Test-Path -LiteralPath $target -PathType Leaf) {
                (Get-BackendScope $root $Scope.modules @($_)).files
            }
        })
        $sources=foreach ($file in @(($Scope.files+$refs+$existingTargets+@($buildFiles)) | Sort-Object -CaseSensitive -Unique)) {
            $rel=[IO.Path]::GetRelativePath($root,$file).Replace('\','/')
            if ($rel -cin $selected -or $rel -cin $rules.referencePath -or $rel -cin $rules.path -or $rel -match '(^|/)(pom\.xml|build\.gradle(\.kts)?|gradle\.properties|libs\.versions\.toml)$') {
                $source=[ordered]@{path=$rel;hash=Get-ReuseFingerprint $file}
                if ($rel -cin $rules.path) {
                    $snap=@($catalog.snapshots | Where-Object path -CEQ $rel)
                    if ($snap.Count -eq 1) { $source.snapshot=$snap[0] }
                    $source.typeLines=@(Get-TypeLineHashes $file | ForEach-Object hash)
                    $ownerModule=($rules | Where-Object path -CEQ $rel | Select-Object -First 1).module
                    $source.controls=@($catalog.standards.methods | Where-Object { $_.path -ceq $rel -and $_.module -ceq $ownerModule })
                    $source.methods=@($rows | Where-Object {
                        $_.kind -eq 'method' -and $_.path -ceq $rel -and $_.module -ceq $ownerModule
                    } | Select-Object caller,methodHash)
                }
                [pscustomobject]$source
            }
        }
        $Result.plan=[ordered]@{schema=1;root=$root;sources=@($sources);rules=@($rules)}
        $Result.assurance='prepared'
    }
    if (!$Plan) {return}
    foreach ($rule in $Plan.rules) {
        if ($rule.dependencyHash) {
            $current=@($catalog.modules | Where-Object module -CEQ $rule.module)
            if ($current.Count -ne 1 -or $current[0].dependencyHash -cne $rule.dependencyHash) {
                throw "模块或依赖已变化，重新核对选择 $($rule.module)"
            }
        }
        $site=@($rows | Where-Object { (!$rule.module -or $_.module -ceq $rule.module) -and $_.path -ceq $rule.path -and $_.caller -ceq $rule.caller })
        $matchesAtSite=@($site | Where-Object {$_.kind -eq 'call' -and !$_.deprecated -and $_.target -and $_.target -ceq $rule.target})
        if ($rule.path -cnotin $selected -or @($site | Where-Object kind -eq 'method').Count -ne 1 -or !$matchesAtSite.Count) {
            $Result.unresolved+=@{path=$rule.path;caller=$rule.caller;symbol=$rule.target;reason="指定业务方法未验证 $($rule.caller) → $($rule.target)，参考 $($rule.referencePath):$($rule.line)"}
        } else {
            foreach ($hit in $matchesAtSite) { $hit.expected=$true }
        }
        foreach ($hit in $site) {
            if ($hit.kind -eq 'call' -and ($hit.symbol -cin $rule.avoid -or ($hit.target -and $hit.target -cin $rule.avoid))) {
                $Result.unresolved+=@{path=$hit.path;line=$hit.line;caller=$hit.caller;reason="同时发现需排除的调用 $($hit.symbol)，核实是否绕过适配器"}
            }
        }
    }
    $Result.evidence=@($rows | Where-Object { $_.path -cin $selected })
    # A standards finding still blocks delivery, but does not invalidate resolved calls
    # used to identify historical findings on unrelated, unchanged methods.
    $Result.bindingsMatched=($Plan.rules.Count -gt 0 -and !$Result.unresolved.Count)
    if ($Result.standards.findings.Count) { $Result.unresolved+=@($Result.standards.findings) }
    # A matching caller cannot vouch for another changed method in the same file.
    $Result.uncoveredMethods=@(foreach ($path in @($Plan.rules.path | Sort-Object -CaseSensitive -Unique)) {
        $bindings=@($Plan.rules | Where-Object path -CEQ $path)
        $baseline=@($Plan.sources | Where-Object path -CEQ $path)
        $hashes=[Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
        foreach ($entry in $baseline) {
            foreach ($method in $entry.methods) { $hashes[$method.caller]=$method.methodHash }
        }
        foreach ($row in $Result.evidence) {
            if ($row.kind -ne 'method' -or $row.path -cne $path -or $row.caller -cin $bindings.caller) {continue}
            if ($bindings[0].module -and $row.module -cne $bindings[0].module) {continue}
            if ($row.methodHash -and $hashes[$row.caller] -ceq $row.methodHash) {continue}
            $why=if ($baseline.Count -and $null -eq $baseline[0].methods) {'缺少改前方法指纹'} else {'新增或修改的方法未绑定'}
            [pscustomobject]@{path=$path;line=$row.line;caller=$row.caller;reason="$why $($row.caller)，请从改前依据核对复用需求"}
        }
    })
    if ($Result.uncoveredMethods.Count) {
        $Result.unresolved+=$Result.uncoveredMethods
        $Result.assurance='incomplete'
    } elseif (!$Result.unresolved.Count) {
        $Result.assurance='method-matched'
    }
}
