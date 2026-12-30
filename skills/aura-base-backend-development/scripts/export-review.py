"""Export discovery and bounded checks. Never evaluate project code."""
from collections import defaultdict
import re

CORE="net.fxft.aura.common.download.core."
EXCEL="net.fxft.aura.common.excel.annotation.ResponseExcel"
MONITOR="net.fxft.aura.common.download.annotation.ExportMonitor"
TOOLS={CORE+n+"StreamingExcelExport":kind for n,kind in (("","xlsx"),("Dynamic","dynamic"),("Partitioned","zip"))}
API=re.compile(r"^("+ "|".join(map(re.escape,TOOLS))+r")#(?:<[^>]+>)?(job|dynamicJob|write|writeDynamic)\(")
INTEREST=re.compile(r"导出|下载|白名单|分片|分批|流式|xlsx|excel|export|zip",re.I)


def value(flags,key):
    return next((x.split(":",1)[1] for x in flags if x.startswith(key+":")),None)


def catalog(rows,types,query,files):
    sources={r["symbol"] for r in rows if r["kind"]=="definition"}
    names=set(TOOLS)|{EXCEL,MONITOR}
    conflicts=sorted(names & sources)
    def origin(n):
        artifact="aura-common-excel" if n==EXCEL else "aura-common-download"
        path=types.get(n,"")
        return path if n not in sources and path.startswith("jar:net.fxft:"+artifact+":") else None
    if not INTEREST.search(query) and not any(r["path"] in files and
        ("exportFactory" in r.get("facts",[]) or "httpExcel" in r.get("facts",[])) for r in rows):return None
    tools=[]
    edges=defaultdict(list)
    pages={}
    for r in rows:
        if r["deprecated"]:continue
        target=r["target"]
        if r["kind"]=="binary" and (m:=API.match(target)) and origin(m[1])==r["path"]:
            tools.append(dict(kind=TOOLS[m[1]],target=target,referencePath=r["path"]))
        if r["kind"]=="call" and target:edges[(r["path"],r["caller"])].append(target)
        if r["kind"]=="method" and target and re.search(r"page|batch|cursor",r["symbol"],re.I):
            pages[target]=r["path"]
    direct={r["target"]:(r["path"],r["caller"]) for r in rows if r["kind"]=="method" and r["target"] and r["symbol"]!="main" and not r["deprecated"]}
    wrappers=[]
    for t,node in direct.items():
        for child in edges[node]:
            reached=[child] if API.match(child) else [x for x in edges.get(direct.get(child),[]) if API.match(x)]
            for dest in reached:
                if origin(API.match(dest)[1]):
                    wrappers.append(dict(target=t,referencePath=node[0],delegate=dest,
                        uses=sum(t in calls for calls in edges.values())))
    wrappers.sort(key=lambda x:(-x["uses"],x["target"]))
    return dict(responseExcel=origin(EXCEL),monitor=origin(MONITOR),conflicts=conflicts,
        factories=tools,facades=wrappers[:10],
        pageCandidates=[dict(target=t,referencePath=p) for t,p in sorted(pages.items(),
            key=lambda pair:(pair[1] not in files,not any(pair[0] in edges[n] for n in edges if n[0] in files),pair[0]))[:10]],
        missing=[kind for cls,kind in TOOLS.items() if not origin(cls) or not any(x["kind"]==kind for x in tools)])


def analyze(rows,types,request,review):
    selected=set(request.get("selected",[]))
    methods={(m["path"],m["caller"]):m for m in rows if m["kind"]=="method" and m["path"] in selected}
    active={(m["path"],m["caller"]) for m in review["methods"]+request.get("targets",[])}
    scope={(e["path"],e["owner"]):e["origin"] for e in review.get("changeScope",[]) if e["kind"]=="endpoint"}
    sources={r["symbol"] for r in rows if r["kind"]=="definition"}
    calls=defaultdict(list)
    for c in rows:
        if c["kind"]=="call":calls[c["path"],c["caller"]].append(c)
    result=[]
    for key,m in methods.items():
        flags=set(m["facts"])
        jobs=[r for r in calls[key] if "exportFactory" in r["facts"]]
        if not jobs and "httpExcel" not in flags:continue
        origin=scope.get(key)
        if origin=="historical" or (request.get("verify") and not origin and key not in active):continue
        point=dict(path=key[0],caller=key[1],line=m["line"],module=m["module"])
        if "httpExcel" in flags:
            origin=types.get(EXCEL,"")
            framework=EXCEL not in sources and origin.startswith("jar:net.fxft:aura-common-excel:")
            count=value(flags,"exportInclude")
            matched="exportMatchedFields" in flags and not flags.intersection({"exportExclude","exportSensitive","exportUnknownColumns"})
            columns="literal" if count and matched else "unresolved" if count else "absent"
            gaps=["sensitive-column"] if "exportSensitive" in flags else [] if matched else ["column-policy"]
            if not framework:gaps.append("annotation-source")
            if "exportMismatch" in flags:gaps.append("overflow-check")
            if value(flags,"httpLimit") in (None,"unknown"):gaps.append("query-bound")
            result.append(dict(**point,source=origin if framework else None,queryLimit=value(flags,"httpLimit"),rejectAbove=value(flags,"exportReject"),kind="list",columns=columns,columnCount=int(count or 0),
                cases=["export-columns","file-limit","contract"]+(["export-boundary"] if value(flags,"exportReject") else [])+(["http-binding"] if "httpInferred" in flags else []),gaps=gaps))
        for job in jobs:
            f=set(job["facts"])
            match=API.match(job["target"])
            name=match[1] if match else ""
            ref=types.get(name,"")
            kind="zip" if "exportZip" in f else "xlsx" if "exportStream" in f else "unknown"
            caps=(value(f,"exportCaps") or "").split("/")
            gaps=[]
            if name in sources or not ref.startswith("jar:net.fxft:aura-common-download:") or job["deprecated"] or "exportUnresolved" in f:
                gaps.append("factory-source")
            if len(jobs)!=1:gaps.append("multiple-writers")
            pages=[c for c in calls[key] if "callback" in c["facts"] and c["target"] and
                re.search(r"#(?:<[^>]+>)?(?:\w*page\w*|\w*batch\w*|read|query|fetch|list|load)\(",c["target"],re.I)]
            if "exportForwards" not in f or len(pages)!=1:
                gaps.append("page-forwarding")
            if "exportFullRead" in f or any(re.search(r"#(?:<[^>]+>)?(findAll|listAll|selectAll|list|selectList)\(\)",c["target"]) for c in calls[key]):
                gaps.append("full-read")
            limits={}
            keys=["batch","total"]+(["perFile","parts"] if kind=="zip" else [])
            if len(caps)==len(keys) and all(x.isdigit() and int(x)>0 for x in caps):
                limits=dict(zip(keys,map(int,caps)))
                if kind=="zip" and limits["total"]>limits["perFile"]*limits["parts"]:gaps.append("part-capacity")
                if limits.get("perFile",limits["total"])>1048575:gaps.append("xlsx-rows")
            else:gaps.append("capacity")
            count=value(f,"exportFields") or value(f,"exportHeaders")
            if not count or "exportEntity" in f:gaps.append("column-policy")
            if "exportSensitive" in f:gaps.append("sensitive-column")
            cases=["file-limit","export-columns","export-batch","export-boundary","export-file"]
            if kind=="zip":cases.append("export-parts")
            result.append(dict(**dict(point,line=job["line"]),kind=kind,target=job["target"],source=ref,
                limits=limits,pageTarget=pages[0]["target"] if len(pages)==1 else None,columnCount=int(count or 0),columns="declared" if count else "unresolved",
                cases=cases,gaps=gaps))
    # Generic cases remain mandatory. Distinct methods also need a dedicated
    # workbook assertion for each caller. Do not conflate overloads.
    if len(result)>1:
        suffixes=[e["caller"].split("#",1)[-1].split("(",1)[0].lower() for e in result]
        for item,suffix in zip(result,suffixes):
            if item["kind"]=="list":continue
            if re.fullmatch("[a-z][a-z0-9]*",suffix) and suffixes.count(suffix)==1:
                item["entryCase"]="export-entry-"+suffix
                item["cases"].append(item["entryCase"])
            else:item["gaps"].append("ambiguous-entry")
    return result
