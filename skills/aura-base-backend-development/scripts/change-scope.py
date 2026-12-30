"""Pre-edit member evidence. No source snippets or parameter values in persisted plans."""
from collections import defaultdict
import hashlib
import json


def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def compiler_names(root,path):
    """Conservative signal. Follow only matching local Maven parents, never invoke a build."""
    from xml.etree import ElementTree as xml
    if not root:return "unknown"
    p=next((p/"pom.xml" for p in (root/path).parents if p.is_relative_to(root) and (p/"pom.xml").is_file()),None)
    seen=set()
    parent=None
    while p and p not in seen and p.is_relative_to(root) and p.is_file() and p.resolve()==p:
        seen.add(p)
        try:doc=xml.parse(p).getroot()
        except (OSError,xml.ParseError):return "unknown"
        for el in doc.iter():el.tag=el.tag.split("}")[-1]
        if parent is not None and any(parent.findtext(k)!= (doc.findtext(k) or doc.findtext("parent/"+k)) for k in ("artifactId","groupId","version")):
            return "unknown"
        options=[(el.text or "").strip() for el in doc.findall("properties/maven.compiler.parameters")]
        for plugin in doc.findall("build/plugins/plugin"):
            if plugin.findtext("artifactId")!="maven-compiler-plugin":continue
            if plugin.findtext("groupId","org.apache.maven.plugins")!="org.apache.maven.plugins":return "unknown"
            if plugin.find("executions/execution/configuration") is not None:return "unknown"
            if parent is not None and plugin.findtext("inherited")=="false":return "unknown"
            cfg=plugin.find("configuration")
            if cfg is None:continue
            if cfg.find("parameters") is not None:options.append(cfg.findtext("parameters"))
            if any((a.text or "").strip()=="-parameters" for a in cfg.findall("compilerArgs/*")):options.append("true")
            if cfg.get("combine.self")=="override" and not options:return "unknown"
        if doc.find(".//profile//parameters") is not None or doc.find(".//profile//maven.compiler.parameters") is not None:return "unknown"
        if options:return "declared" if all(x=="true" for x in options) else "unknown"
        parent=doc.find("parent")
        if parent is None or parent.findtext("relativePath","../pom.xml")!="../pom.xml":break
        p=p.parent.parent/"pom.xml"
    return "unknown"


def http_snapshot(m,models,calls):
    facts=m["facts"]
    parts={k[4:].lower():v for k,v in (s.partition(":")[::2] for s in facts)
           if k.startswith("http") and k!="httpModel"}
    types={s.split(":",1)[1] for s in facts if s.startswith("httpModel:")}
    parts["schema"]=digest(sorted((n,h) for n in types|{"*"} for h in models.get(n,[])))
    if parts.get("limit","unknown")!="unknown":
        # A similarly named application method is not evidence of an SQL limit.
        mp=[sig for sig,_ in calls if sig.startswith("com.baomidou.mybatisplus.")]
        parts["limitproof"]="mapper" if (any("#list(" in x for x in mp)
            and any("#last(" in x and ".conditions." in x for x in mp)) else "unresolved"
    return parts


def http_delta(prev,m):
    old=(prev or {}).get("http",{})
    now=m["http"]
    delta=[k for k in ("mapping","parameters","response","schema","envelope","limit","compiler")
           if old.get(k)!=now.get(k)] if old else []
    # Track legacy download transport independently of the new workbook columns.
    transport=bool(now.get("carrier") and old.get("carrier")==now["carrier"] and
        not set(delta).difference({"response","limit"}) and "ambiguous" not in now)
    return dict(excelTransport=transport,compatible=bool(old.get("mapping") and not delta and "ambiguous" not in now),
                changes=delta, binding="inferred" if "inferred" in now else "declared",
                protocol="excel" if "excel" in now else "raw-r" if "envelope" in now else "other",
                proof=now.get("limitproof","n/a"),compiler=now.get("compiler","n/a"),bound=now.get("limit","n/a"))


def snapshots(rows, files, root=None):
    models=defaultdict(list)
    if root:
        wanted={s.split(":",1)[1] for r in rows if r["path"] in files for s in r.get("facts",[]) if s.startswith("httpModel:")}
        for path in {r["path"] for r in rows if r["kind"]=="definition"}:
            f=root/path
            if f.stem in wanted or "Advice" in f.stem:
                models[f.stem if f.stem in wanted else "*"].append(hashlib.sha256(f.read_bytes()).hexdigest())
    methods={}
    calls=defaultdict(list)
    by_target=defaultdict(list)
    result={p:dict(version=1,members=[],declarations=[]) for p in files}
    for r in rows:
        path=r["path"]
        key=(path,r["caller"])
        if r["kind"]=="method":
            methods[key]=r
            if r["definitionId"]:by_target[r["definitionId"]].append(key)
        elif r["kind"]=="call":
            calls[key].append((r["target"],r["symbol"]))
        elif path in files and r["kind"]=="localVar":
            result[path]["declarations"].append(dict(kind="var",owner=r["caller"],line=r["line"],
                name=r["nameHash"],value=r["declarationHash"],offset=r["offset"],limit=r["offset"]+3))
        elif path in files and r.get("recordInfo"):
            end,value,_=r["recordInfo"].split(":")
            result[path]["declarations"].append(dict(kind="record",owner=r["symbol"],line=r["line"],
                end=int(end),name=digest(r["symbol"]),value=value,offset=r["offset"],limit=r["limit"]))

    def closure(root):
        pending=[root]
        seen={}
        while pending:
            key=pending.pop()
            if key in seen:continue
            if len(seen)>=256:return ""
            m=methods[key]
            seen[key]=(m["memberInfo"].split(":",1)[-1],m["methodHash"],calls[key])
            for signature,_ in calls[key]:
                matches=by_target.get(signature,[])
                if len(matches)>1:return ""
                pending.extend(matches)
        return digest(sorted(seen.items()))

    params={}
    for key,m in methods.items():
        if key[0] not in result or not m.get("memberInfo"):continue
        end,body,_=m["memberInfo"].split(":")
        item=dict(owner=key[1],line=m["line"],end=int(end),source=body,compiled=m["methodHash"])
        if "mappedEndpoint" in m["facts"]:
            item["closure"]=closure(key)
            item["http"]=http_snapshot(m,models,calls[key])
            if "names" in item["http"]:
                if key[0] not in params:params[key[0]]=compiler_names(root,key[0])
                item["http"]["compiler"]=params[key[0]]
        result[key[0]]["members"].append(item)
    return [dict(path=path,evidence=e,seal=digest([path,e])) for path,e in result.items()]


def compare(current,request,review):
    baseline={s["path"]:s for s in request.get("snapshots",[]) if s}
    selected={(x["path"],x["caller"]) for x in request.get("targets",[])}
    changed={(x["path"],x["caller"]) for x in review["methods"]}|selected
    out=[]
    for record in current:
        path=record["path"]
        old=baseline.get(path,{})
        before=old.get("evidence") or {}
        if before.get("version")!=1 or old.get("seal")!=digest([path,before]):continue
        after=record["evidence"]
        prior={m["owner"]:m for m in before["members"]}
        stable=set()
        for m in after["members"]:
            owner=m["owner"]
            prev=prior.get(owner)
            if prev and prev["source"]==m["source"] and prev["compiled"]==m["compiled"] and (path,owner) not in changed:
                stable.add(owner)
            if "closure" in m:
                http=http_delta(prev,m)
                same=bool(owner in stable and prev.get("http")==m["http"] and m["closure"] and m["closure"]==prev.get("closure"))
                out.append(dict(path=path,kind="endpoint",http=http,owner=owner,line=m["line"],end=m["end"],
                    origin="historical" if same else "affected" if prev else "new"))
        mapped={m["owner"] for m in after["members"] if "closure" in m}
        for owner,prev in prior.items():
            if "closure" in prev and owner not in mapped:
                out.append(dict(path=path,kind="missingEndpoint",owner=owner,line=prev["line"],origin="removed"))
        # Match by containing signature and declaration, with multiplicity. Shifting lines
        # is harmless, copying a line to a new method cannot inherit a historic exemption.
        def identity(d):
            return d["kind"],d["owner"],d["name"]
        remaining=defaultdict(list)
        for item in before["declarations"]:remaining[identity(item)].append(item["value"])
        for item in after["declarations"]:
            values=remaining[identity(item)]
            owner=item["owner"]
            if item["value"] in values:
                values.remove(item["value"])
                origin="historical" if item["kind"]=="record" or owner in stable else "affected"
            else:
                origin="changed" if values else "new"
            out.append(dict(path=path,owner=owner,kind=item["kind"],line=item["line"],
                            end=item.get("end",item["line"]),offset=item["offset"],limit=item["limit"],origin=origin))
    return out
