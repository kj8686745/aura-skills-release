"""Build the execution inventory from the bundled, source-bound headings. No project files needed."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
# Area -> (assigned rules, minimum evidence scenarios). IDs use the shipped AURA-BASE namespace.
AREAS={
    "authorization": ("SEC-004 SEC-005", {"denied":"无权请求必须被拒绝，包括缓存命中路径"}),
    "tenant": ("SEC-006", {"isolation":"不同租户使用相同资源 ID 不串读、不串写"}),
    "transaction": ("DATA-005 DATA-006", {"rollback":"写失败回滚，副作用不提前执行"}),
    "cache": ("DATA-009 DATA-010 DATA-018 DATA-019 DATA-020", {
        "cache-hit":"命中、过期策略与回源次数符合预期", "cache-failure":"缓存故障时按约定降级，恢复首读符合一致性要求"}),
    "database": ("DATA-001 DATA-003 DATA-004", {"data-boundary":"验证查询范围、空结果或写入影响行"}),
    "write": ("DATA-004 DATA-007", {"write-conflict":"并发或重复写入时校验冲突与零行结果"}),
    "delete": ("DATA-008", {"delete-linked":"关联资源、无效状态或重复删除"}),
    "batch": ("BE-036 BE-053", {"batch-partial":"空批、超限和批量部分失败"}),
    "outbound": ("BE-020 BE-023 BE-038 BE-039", {"remote-failure":"超时、远端失败及重复请求的副作用"}),
    "privacy": ("OBS-007 SEC-008", {"redaction":"验证日志与公开结果不含明文，覆盖空值、短值、异常路径"}),
    "time": ("BE-033", {"time-zone":"固定时钟验证业务时区、跨日和临界点"}),
    "absence": ("BE-032 TYPE-003", {"missing-value":"分别验证未提供、无结果、显式空值与合法零值的契约"}),
    "pagination": ("BE-018 API-017", {"page-boundary":"验证缺省、越界、最大页、末页与稳定排序"}),
    "endpoint": ("API-002 API-003 API-005 API-012 API-020 BE-007", {"contract":"验证 HTTP 方法、非法参数、权限、错误返回及旧客户端兼容"}),
    "scope": ("SEC-001 SEC-006", {"isolation":"伪造身份、跨组织同 ID 和无范围请求不得越权"}),
    "failure": ("BE-028 OBS-002 OBS-004 RUNTIME-011", {"error-path":"失败保留定位原因，不能静默成功或向调用方泄露内部信息"}),
    "message": ("ASYNC-001 ASYNC-004 ASYNC-012", {"retry":"重复消息只生效一次，失败可观察且按约定重投或终止"}),
    "async_task": ("ASYNC-007 ASYNC-010", {"async-limit":"饱和拒绝、超时取消和资源回收"}),
    "schedule": ("ASYNC-003 ASYNC-008", {"retry":"重复执行、失败重试及任务终态"}),
    "sql": ("DATA-003 DATA-016", {"sql-scope":"按实际方言验证参数、范围、稳定排序和执行计划"}),
    "cache-write": ("DATA-010", {"cache-refresh":"写入成功、失败及缓存恢复后首读"}),
    "money": ("BE-034", {"amount-precision":"小数舍入、累计误差和边界金额"}),
    "proxy": ("BE-010", {"rollback":"验证代理路径中的真实回滚"}),
    "exception": ("BE-011", {"rollback":"验证错误传播和事务回滚"}),
    "volume": ("BE-018 RUNTIME-018", {"query-count":"大数据量下的查询次数、行数上限与分页"}),
    "file": ("RUNTIME-016 RUNTIME-017 RUNTIME-019 BE-026 SEC-015", {"file-limit":"验证权限、超限、流关闭、异常清理与输出规模"}),
    "migration": ("DATA-014 DATA-015", {"migration-recovery":"验证空库初始化、增量升级、约束和恢复"}),
}
EXECUTORS={
    "standard-check.py": "SEC-004 SEC-005 SEC-006 DATA-001 DATA-004 DATA-005 DATA-007 DATA-010 DATA-020 BE-010 BE-011 BE-018 BE-034 RUNTIME-018 "
                         "OBS-007 SEC-008 BE-032 TYPE-003 BE-033 API-017 BE-026 SEC-015 BE-020 BE-023 BE-038 BE-039 "
                         "API-002 API-012 API-020 BE-007 BE-028 SEC-001 OBS-002 OBS-004 RUNTIME-011 ASYNC-001 ASYNC-004 ASYNC-007 ASYNC-010 ASYNC-012",
    "semantic-flows.py": "SEC-004 SEC-005 SEC-006 OBS-007 DATA-010 RUNTIME-018",
    "check-backend-rules.ps1": "BE-001 BE-004 BE-006 BE-022 BE-040 BE-044 API-014 API-026 CONF-001",
    "inspect-database-changes.ps1": "DATA-002 DATA-003 DATA-014 DATA-015 DATA-016",
    "inspect-file-batch.ps1": "BE-053 RUNTIME-016 RUNTIME-017 RUNTIME-019",
}
SPECIAL={
    "check-database-module.ps1": "DATA-001 DATA-017",
    "check-api-document.ps1":"API-DOC-001 API-DOC-002 API-DOC-003 API-DOC-010",
    "aura-version-development/scripts/check-action.py":"VC-001 VC-007 VC-011 VC-015 VC-016 VC-017 VC-018 SELF-013",
    "check-backend-project-init.ps1":"STRUCT-001 DOC-001",
}


def inventory():
    manifest=json.loads((ROOT/"references/source.json").read_text("utf-8-sig"))
    docs=[]
    records={}
    for item in manifest["documents"]:
        path=item["snapshot"]
        body=(ROOT/path).read_text(encoding="utf-8-sig")
        if hashlib.sha256(body.encode()).hexdigest()!=item["snapshotSha256Lf"]:
            raise ValueError("规范快照与来源不一致 "+path)
        ids=[]
        for line,text in enumerate(body.splitlines(),1):
            m=re.match(r"^#{1,6}\s+(AURA-(?:[A-Z0-9]+-)+\d{3})[：:]\s*(.+)",text)
            if not m:
                continue
            rid,title=m.groups()
            if rid in records:
                raise ValueError("重复规范编号 "+rid)
            code=rid.removeprefix("AURA-BASE-")
            areas=[area for area,(codes,_) in AREAS.items() if code in codes.split()]
            checks=[file for file,codes in EXECUTORS.items() if code in codes.split()]
            extra=[file for file,codes in SPECIAL.items() if code in codes.split()]
            level=("candidate" if checks else "conditional" if extra else "scenario" if areas else "manual")
            records[rid]=dict(id=rid,title=title,source=path,line=line,level=level,checks=checks,
                              conditional=extra,areas=areas,tests=sorted({k for a in areas for k in AREAS[a][1]}))
            ids.append(rid)
        docs.append(dict(source=path,ruleIds=ids,mode="headings" if ids else "reference"))
    for codes in list(EXECUTORS.values())+list(SPECIAL.values())+[a[0] for a in AREAS.values()]:
        for code in codes.split():
            if "AURA-BASE-"+code not in records:
                raise ValueError("规范未绑定 "+code)
    supplement=next(x for x in manifest["skillResources"] if x["path"]=="references/研发补充/复用与类型.md")
    text=(ROOT/supplement["path"]).read_text(encoding="utf-8-sig")
    if hashlib.sha256(text.encode()).hexdigest()!=supplement["sha256Lf"]:
        raise ValueError("研发补充规范与来源不一致")
    extra_rules={}
    for line,value in enumerate(text.splitlines(),1):
        match=re.match(r"^### (AURA-BASE-TYPE-00[56])：(.+)", value)
        if match:
            rid,title=match.groups()
            extra_rules[rid]=dict(id=rid,title=title,source=supplement["path"],line=line,
                                  level="candidate",checks=["check-backend-rules.ps1"])
    if len(extra_rules)!=2:
        raise ValueError("缺少 Java 类型补充规范")
    return dict(summary=dict(documents=len(docs),headings=len(records),supplemental=len(extra_rules),
                             levels=Counter(x["level"] for x in records.values())),
                documents=docs,rules=records,supplemental=extra_rules)


def routes(areas, rules=None):
    if not areas:
        return []
    if rules is None:
        rules=inventory()["rules"]
    result=[]
    for name,(codes,cases) in AREAS.items():
        if name not in areas:
            continue
        ids=["AURA-BASE-"+c for c in codes.split()]
        sources=list(dict.fromkeys(rules[i]["source"] for i in ids))
        result.append(dict(area=name,ruleIds=ids,source=sources[0],sources=sources,
                           behavior="；".join(cases.values()),cases=list(cases)))
    return result


if __name__=="__main__":
    data=inventory()
    if "--areas" in sys.argv:
        names=set(sys.argv[sys.argv.index("--areas")+1:])
        if not names or names-AREAS.keys():
            raise ValueError("缺少或无法识别的规范场景")
        result=routes(names,data["rules"])
    else:
        result=routes({"sql"},data["rules"])[0] if "--sql" in sys.argv else data if "--list" in sys.argv else data["summary"]
    print(json.dumps(result,ensure_ascii=False,indent=2))
