# Export evidence is method-local. A lexical match, a case name shared by
# several exports, or a factory found only in a different module cannot release it.
function Add-ExportChecks($Result,$Issues,$Trusted) {
    $exports=@($Result.reuse.standards.exports | Where-Object {$_})
    $Result.exportReview=$exports
    foreach ($e in $exports) {
        $base=@{path=$e.path;caller=$e.caller;line=$e.line;ruleId='AURA-BASE-RUNTIME-019'
            origin='affected';decision='review';blocking=$true}
        $only=$exports.Count -eq 1
        if ($e.kind -eq 'list') {
            $entity=@($Issues | Where-Object {$_.ruleId -eq 'AURA-BASE-BE-006' -and $_.caller -ceq $e.caller -and
                $_.path -ceq $e.path -and $_.message -like 'HTTP 签名包含 Entity*'})
            $http=@($Result.httpReview | Where-Object {$_.caller -ceq $e.caller -and $_.path -ceq $e.path})
            $legacy=$only -and $http.Count -eq 1 -and $http[0].excelTransport -and $e.source -and
                $Result.reuse.bindingsMatched -and !$Result.reuseCoverage.uncoveredMethods.Count -and
                !$Result.reuseCoverage.uncovered.Count -and $http[0].single
            if ($legacy) {
                # Verify the old carrier and binding separately. Never clear the API change.
                foreach ($record in $Issues) {
                    if ($record.caller -cne $e.caller -or $record.path -cne $e.path) {continue}
                    if ($record.reason -like '存在未明确参数绑定位置*' -and $http[0].binding -eq 'inferred' -and $http[0].parameterNames -ne 'unknown') {
                        $record.requiredEvidence=@('contract','http-binding')
                    } elseif ($record.ruleId -eq 'AURA-BASE-BE-006' -and $record.message -like 'HTTP 返回签名*') {
                        $record.requiredEvidence=$http[0].cases
                    } elseif ($record.ruleId -eq 'AURA-BASE-RUNTIME-019' -and $e.rejectAbove) {
                        $record.review="已识别查询限制 $($e.queryLimit) 和超出 $($e.rejectAbove) 条拒绝，仍需核实实际 SQL 和文件容量"
                    }
                }
            }
            $ok=($legacy -or $Trusted) -and $only -and $e.columns -eq 'literal' -and $http.Count -eq 1 -and
                ($legacy -or $http[0].compatible) -and $e.source -and $http[0].protocol -eq 'excel'
            if (!$entity) {
                $base.code='export-columns'
                $base.message='核对正向字段选择、实际工作簿列、授权与敏感字段排除'
                if ($ok) {$base.requiredEvidence=@($http[0].cases)+@('export-columns')}
                $base
            } elseif ($ok) {
                foreach ($item in $entity) {$item.requiredEvidence=@($http[0].cases)+@('export-columns')}
            }
            continue
        }
        $raw=@($Issues | Where-Object {$_.path -ceq $e.path -and $_.line -eq $e.line -and
            $_.ruleId -eq 'AURA-BASE-RUNTIME-019' -and $_.message -match '^(分页单Excel|分片ZIP)'})
        if ($raw.Count -eq 1) {$item=$raw[0]} else {
            $item=$base
            $item.code='export-factory'
            $item.message='核对导出工厂、数据源和交付边界'
        }
        $item.caller=$e.caller
        $bound=@($Result.reuse.evidence | Where-Object { $_.expected -and $_.path -ceq $e.path -and
            $_.caller -ceq $e.caller -and $_.target -ceq $e.target -and $_.line -eq $e.line })
        $reader=@($Result.reuse.evidence | Where-Object { $_.expected -and $_.path -ceq $e.path -and
            $_.caller -ceq $e.caller -and $_.target -and $_.target -ceq $e.pageTarget })
        $e.pageBound=($reader.Count -eq 1)
        $e.bound=($bound.Count -eq 1 -and $e.pageBound)
        $item.origin='affected'
        if ($Trusted -and ($only -or $e.entryCase) -and $e.bound -and !$e.gaps.Count) {
            $item.requiredEvidence=$e.cases
        } else {
            $item.review="核对导出缺口 $($e.gaps -join ', ')，方法绑定 $($e.bound)，同范围多个入口分别核实"
        }
        if ($raw.Count -ne 1) {$item}
    }
}

# Only a single affected endpoint can consume generic test case names.
function Get-EndpointChecks($Result,$Scope) {
    $all=@($Scope | Where-Object { $_.kind -in 'endpoint','missingEndpoint' -and $_.origin -ne 'historical' })
    $Result.httpReview=@(foreach($e in $all) {
        $delta=if($e.kind -eq 'missingEndpoint') {@('removed')} else {@($e.http.changes)}
        $checks=@('contract')
        if ($e.http.binding -eq 'inferred') {$checks+='http-binding'}
        if ($e.http.protocol -eq 'excel') {$checks+='file-limit'}
        [ordered]@{path=$e.path;caller=$e.owner;line=$e.line;origin=$e.origin;changes=@($delta)
            excelTransport=[bool]$e.http.excelTransport;compatible=[bool]$e.http.compatible;binding=$e.http.binding;protocol=$e.http.protocol
            parameterNames=$e.http.compiler;limitProof=$e.http.proof;queryLimit=$e.http.bound;cases=$checks;single=($all.Count -eq 1)}
    })
    foreach ($item in $Result.httpReview) {
        if (!$item.changes.Count) {continue}
        if ($item.changes -notcontains 'removed' -and
            @($Result.reuse.standards.findings | Where-Object {$_.code -eq 'contract-drift' -and $_.path -ceq $item.path -and $_.caller -ceq $item.caller}).Count) {continue}
        @{path=$item.path;line=$item.line;caller=$item.caller;origin=$item.origin;ruleId='AURA-BASE-API-020'
          code='http-contract-drift';message="接口证据变化 $($item.changes -join ', ')，核对旧客户端及响应兼容性"
          decision='review';blocking=$true}
    }
}

function Complete-EndpointReview($Result) {
    $review=$Result.standardReview
    if ($review.behavior.status -eq 'passed' -and $review.reviewedTests.Count) {
        foreach ($item in $Result.changeReview.items) {
            if (!$item.requiredEvidence) {continue}
            if (@($item.requiredEvidence | Where-Object {$_ -notin $review.behavior.passed}).Count) {continue}
            $item.decision='verified'
            $item.blocking=$false
        }
    }
    $counts=$Result.changeReview.counts
    foreach ($key in @($counts.Keys)) {
        $counts[$key]=@($Result.changeReview.items | Where-Object decision -EQ $key).Count
    }
    $verified=@($Result.changeReview.items | Where-Object decision -EQ 'verified').Count
    if ($verified) {$counts.verified=$verified}
    $Result.changeReview.blocking=@($Result.changeReview.items | Where-Object blocking).Count
    $review.status=if ($counts.failed) {'failed'} elseif ($counts.review) {'review'} elseif ($counts.unverified) {'unverified'}
                   elseif ($verified) {'verified'} else {$review.status}
}

# Classify only well-defined families. Raw scanner output is retained for audit.
function Resolve-StaticCandidates($Result) {
    $scope=@($Result.reuse.standards.changeScope | Where-Object {$_})
    $trusted=($Result.reuse.assurance -eq 'method-matched' -and
        !$Result.reuseCoverage.uncovered.Count -and !$Result.reuseCoverage.uncoveredMethods.Count)
    $historyReady=$trusted -or ($Result.reuse.bindingsMatched -and $Result.reuse.assurance -eq 'pending' -and
        $Result.reuse.standards.findings.Count -and !$Result.reuseCoverage.uncovered.Count -and
        !$Result.reuseCoverage.uncoveredMethods.Count)
    $issues=@(Get-EndpointChecks $Result $scope)
    foreach ($section in 'backend','fileBatch') {
        foreach ($list in 'candidates','unresolved') {
            foreach ($item in $Result[$section][$list]) {
                if (!$item) {continue}
                $kind=switch ($item.ruleId) {
                    'AURA-BASE-TYPE-005' {'var'}
                    'AURA-BASE-TYPE-006' {'record'}
                    'AURA-BASE-BE-006' {'endpoint'}
                    'AURA-BASE-RUNTIME-019' {if ($item.message -like '表格导出入口*') {'endpoint'}}
                    default {if ($item.reason -like '存在未明确参数绑定位置*') {'endpoint'}}
                }
                $item.origin='unknown'
                $item.decision=if ($list -eq 'unresolved') {'unverified'} else {'review'}
                if ($kind -and $item.path -and $item.line -gt 0) {
                    $matchesAtLine=@($scope | Where-Object { $_.path -ceq $item.path -and $_.kind -eq $kind -and
                        $_.line -le $item.line -and $_.end -ge $item.line -and
                        ($kind -eq 'endpoint' -or ($_.offset -le $item.offset -and $_.limit -gt $item.offset)) })
                    if ($matchesAtLine.Count -eq 1) {
                        $e=$matchesAtLine[0]
                        $item.caller=$e.owner
                        $item.origin=$e.origin
                        if ($e.origin -eq 'historical' -and $historyReady -and $item.lineOrigin -ne 'changed') {
                            $item.decision='historical'
                            $item.lineOrigin='baseline-match'
                        } elseif ($kind -eq 'endpoint' -and $e.origin -eq 'affected' -and $e.http.compatible -and
                                  $trusted -and $Result.httpReview.Count -eq 1) {
                            $http=$Result.httpReview[0]
                            if ($http.caller -ceq $e.owner -and $http.path -ceq $e.path) {
                                $item.protocol=$http.protocol
                                if ($list -eq 'unresolved' -and $http.binding -eq 'inferred' -and $http.parameterNames -ne 'unknown') {
                                    $item.requiredEvidence=@('contract','http-binding')
                                } elseif ($item.ruleId -eq 'AURA-BASE-BE-006' -and
                                          $item.message -like 'HTTP 返回签名*' -and $http.protocol -in 'excel','raw-r') {
                                    $item.requiredEvidence=$http.cases
                                } elseif ($item.ruleId -eq 'AURA-BASE-BE-006' -and $http.protocol -eq 'excel') {
                                    $item.review='核对实际工作簿列与允许公开的字段，行数不能证明列权限。'
                                } elseif ($item.ruleId -eq 'AURA-BASE-RUNTIME-019') {
                                    $item.queryLimit=$http.queryLimit
                                    $item.review='未证实查询在物化前有固定上限。ID 过滤、内存截取和样本回读均不足以证明查询有界。'
                                    if ($http.queryLimit -match '^[1-9][0-9]*$') {
                                        $item.review="检测到查询限制 $($http.queryLimit)，映射证据 $($http.limitProof)，需核实实际 SQL 与文件边界"
                                    }
                                    if ($http.protocol -eq 'excel' -and $http.limitProof -eq 'mapper' -and $http.queryLimit -match '^[1-9][0-9]*$') {
                                        $item.requiredEvidence=@($http.cases)+@('export-boundary','export-file')
                                        $item.review="核对实际查询上限 $($http.queryLimit) 、总记录数、单文件及分片边界，禁止静默截断"
                                    }
                                }
                            }
                        } elseif ($kind -in 'var','record' -and $e.origin -in 'new','changed') {
                            $item.decision='failed'
                        }
                    }
                }
                $item.blocking=$item.decision -ne 'historical'
                $issues+=$item
            }
        }
    }
    foreach ($api in $Result.httpReview) {
        if ($api.parameterNames -notin 'unknown','declared') {continue}
        $existing=@($issues | Where-Object { $_.caller -ceq $api.caller -and $_.path -ceq $api.path -and $_.reason -like '存在未明确参数绑定位置*' })
        if ($existing) {continue}
        $gap=@{path=$api.path;caller=$api.caller;line=$api.line;origin=$api.origin;code='http-parameter-name'
            decision='unverified';blocking=$true;message='参数名依赖编译选项，核对有效编译参数与真实 HTTP 请求'}
        if ($trusted -and $api.single -and $api.compatible -and $api.parameterNames -eq 'declared') {
            $gap.requiredEvidence=@('contract','http-binding')
        }
        $issues+=$gap
    }
    $issues+=@(Add-ExportChecks $Result $issues $trusted)
    $terms=@($Result.reuse.standards.findings)+@($Result.database.findings)
    foreach ($item in $terms) {
        if (!$item) { continue }
        $item.origin='unclassified'
        $item.decision='review'
        $item.blocking=$true
        $issues+=$item
    }
    $counts=[ordered]@{}
    foreach ($key in 'historical','review','unverified','failed') {
        $counts[$key]=@($issues | Where-Object decision -EQ $key).Count
    }
    $Result.changeReview=[ordered]@{
        counts=$counts
        items=$issues
        blocking=@($issues | Where-Object blocking).Count
        baselineVerified=$historyReady -and $scope.Count -gt 0
    }
}

function Test-StaticSectionReady($Section,$ExitCode) {
    if ($ExitCode -eq 0) {return $true}
    if ($ExitCode -ne 2) {return $false}
    $items=@((@($Section.candidates)+@($Section.unresolved)) | Where-Object {$_})
    return ($items.Count -gt 0 -and !@($items | Where-Object { $_.decision -notin 'historical','verified' }).Count)
}
