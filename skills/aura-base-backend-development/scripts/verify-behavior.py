"""Run only an explicitly supplied local test command. No commands are read from reports."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def local(root,name):
    path=root/name
    if Path(name).is_absolute() or path.resolve()!=path or not path.is_relative_to(root):
        raise ValueError("测试证据路径必须位于目标仓内且不能是链接")
    return path


def fingerprint(paths):
    h=hashlib.sha256()
    for p in sorted(set(paths)):
        if not p.is_file():
            raise ValueError("待验证文件缺失")
        with p.open("rb") as stream:
            h.update(str(p).encode()+b"\0"+hashlib.file_digest(stream,"sha256").digest())
    return h.hexdigest()


def run(data):
    root=Path(data["root"]).resolve()
    command=data["command"]
    cases=sorted(set(data["cases"]))
    mapping=data["mapping"]
    reports=[local(root,p) for p in data["junit"]]
    files=[local(root,p) for p in data["inputs"] if p]
    if not files or not isinstance(command,list) or not command or not all(isinstance(x,str) for x in command):
        raise ValueError("缺少测试命令或检查范围")
    if (mapping and not reports) or set(mapping)-set(cases) or len(set(mapping.values()))!=len(mapping):
        raise ValueError("测试映射必须逐项对应本次要求的场景")
    state=dict(status="partial",passed=[],pending=cases,failed=[],skipped=[],sourceHash=fingerprint(files),
               evidenceType="junit" if reports else "markers",
               commandHash=hashlib.sha256(json.dumps(command).encode()).hexdigest())
    def fail(reason):
        return dict(state,status="failed",reason=reason)

    def stamp(p):
        return (p.stat().st_mtime_ns,p.stat().st_size,fingerprint([p])) if p.is_file() else None

    prior={p:stamp(p) for p in reports}
    outcomes={case:[] for case in cases}
    with tempfile.TemporaryFile() as log:
        process=subprocess.run(command,cwd=root,stdin=subprocess.DEVNULL,stdout=log,
                               stderr=subprocess.STDOUT,timeout=600,shell=False)
        state["testExit"]=process.returncode
        if fingerprint([local(root,p.relative_to(root)) for p in files])!=state["sourceHash"]:
            return fail("测试期间检查范围内文件发生变化，需重新核对")
        if not reports:
            log.seek(0)
            for raw in log:
                match=re.fullmatch(rb"AURA-CASE ([a-z][a-z0-9-]*) (PASS|FAIL|SKIP)",raw.strip())
                if match and match[1].decode() in outcomes:
                    outcomes[match[1].decode()].append(match[2].decode())
    failed_report=False
    incomplete=False
    by_name={mapping.get(case,case):case for case in cases}
    if len(by_name)!=len(cases):
        raise ValueError("不同场景不能共用同一测试标识")
    for report in reports:
        if local(root,report.relative_to(root))!=report:
            return fail("测试报告路径发生变化")
        if not report.is_file() or stamp(report)==prior[report]:
            incomplete=True
            continue
        if report.stat().st_size>32*1024*1024:
            return fail("测试报告过大，请按模块核对")
        doc=ET.parse(report).getroot()
        for node in doc.iter():
            node.tag=node.tag.split("}")[-1]
        if doc.tag not in ("testsuite","testsuites") or not any(True for _ in doc.iter("testcase")):
            incomplete=True
        for suite in (n for n in doc.iter() if n.tag in ("testsuite","testsuites")):
            failed_report |= any(int(suite.get(key,"0"))>0 for key in ("failures","errors"))
        for node in doc.iter("testcase"):
            identity=node.get("classname","")+"#"+node.get("name","")
            status=node.get("status","").lower()
            failed=node.find("failure") is not None or node.find("error") is not None or status in ("failed","failure","error")
            failed_report |= failed
            if identity in by_name:
                skipped=node.find("skipped") is not None or status not in ("","run","passed","success","ok")
                outcomes[by_name[identity]].append("FAIL" if failed else "SKIP" if skipped else "PASS")
    state["passed"]=[c for c,v in outcomes.items() if v==["PASS"]]
    state["failed"]=[c for c,v in outcomes.items() if "FAIL" in v]
    state["skipped"]=[c for c,v in outcomes.items() if "SKIP" in v]
    state["pending"]=[c for c in cases if c not in state["passed"]+state["failed"]]
    if process.returncode or failed_report or state["failed"]:
        return fail("测试命令或用例失败，请查看原测试输出")
    if state["pending"] or not cases or incomplete:
        state["reason"]="缺少本轮逐项通过的唯一证据，空清单、旧报告、重复或跳过均需复核"
    else:
        state["status"]="passed"
    return state


if __name__=="__main__":
    try:
        result=run(json.load(sys.stdin.buffer))
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired,ET.ParseError) as error:
        result={"status":"failed","reason":"测试执行或报告无效 "+type(error).__name__}
    print(json.dumps(result,ensure_ascii=False))
