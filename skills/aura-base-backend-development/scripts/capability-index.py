"""Offline, module-scoped Java capability discovery. No build evaluation or class loading."""
import base64
from collections import defaultdict, deque
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def xml(path):
    if path.stat().st_size > 8_000_000:
        raise ValueError("POM 太大 " + path.name)
    obj = ET.parse(path).getroot()
    for node in obj.iter():
        node.tag = node.tag.split("}")[-1]
    return obj


def inside(path, root):
    return path.is_relative_to(root) and path.resolve() == path


def repository(root):
    # Follow existing local settings. Never echo XML contents, credentials or arbitrary JVM arguments.
    default = Path.home() / ".m2/repository"
    config = root / ".mvn/maven.config"
    args = os.environ.get("MAVEN_OPTS", "")
    if config.is_file() and inside(config, root):
        args += " " + config.read_text(encoding="utf-8-sig")
    hits = re.findall(r'-Dmaven\.repo\.local=(?:"([^"]+)"|([^\s"]+))', args)
    if hits:
        loc = hits[-1][0] or hits[-1][1]
        if not loc.startswith(("//", "\\\\")):
            return (root / loc).resolve()
    settings = [Path.home() / ".m2/settings.xml"]
    mvn = shutil.which("mvn")
    if mvn:
        settings.append(Path(mvn).resolve().parents[1] / "conf/settings.xml")
    for f in settings:
        if f.is_file():
            try:
                local = (xml(f).findtext("localRepository") or "").strip().replace("${user.home}", str(Path.home()))
                if local and Path(local).is_absolute() and not local.startswith(("//", "\\\\")):
                    return Path(local).resolve()
            except (ET.ParseError, OSError):
                continue
    return default.resolve()


def subst(value, props):
    for _ in range(12):
        expanded = re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m[1], m[0]), value)
        if expanded == value or len(expanded) > 2048:
            break
        value = expanded
    return value.strip()


def field(node, key, props):
    return subst((node.findtext(key) or "").strip(), props)


def coordinates(node, props):
    return tuple(field(node, key, props) for key in ("groupId", "artifactId", "version"))


def valid(gav):
    return all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", x) for x in gav)


def build_root(source, root):
    conventional = None
    for folder in source.parents:
        if folder.name == "java" and folder.parent.name == "main" and folder.parent.parent.name == "src":
            candidate=folder.parents[2]
            if inside(candidate,root):
                conventional=candidate
        if any((folder / name).is_file() for name in ("pom.xml", "build.gradle", "build.gradle.kts")):
            return folder
        if folder == root:
            break
    return conventional or root


class Graph:
    """Resolve declared compile dependencies conservatively, using only this repository and local caches."""
    def __init__(self, root):
        self.root = root
        self.repo = repository(root)
        self.warnings = set()
        self.models = {}
        self.workspace = {}
        self.modules = set()
        self.jars = {}
        self.builds = set()
        self.java = 17
        self.dependencies = []
        self.classpath = []
        self.types = {}
        self.fingerprints = {}

    def artifact(self, gav, suffix):
        if not valid(gav):
            return None
        group, artifact, version = gav
        path = self.repo.joinpath(*group.split("."), artifact, version, f"{artifact}-{version}.{suffix}")
        if inside(path, self.repo) and path.is_file():
            return path

    def model(self, path, depth=0):
        empty = {"props": {}, "versions": {}, "deps": [], "id": ("", "", "")}
        if not path or not path.is_file() or depth > 18:
            return empty
        if path in self.models:
            return self.models[path]
        self.models[path] = empty
        if not (inside(path, self.root) or inside(path, self.repo)):
            self.warnings.add("略过越界或链接 POM")
            return empty
        try:
            pom = xml(path)
        except (ET.ParseError, ValueError):
            self.warnings.add("未解析 POM " + path.name)
            return empty
        self.builds.add(path)
        local = {n.tag: (n.text or "").strip() for n in pom.findall("properties/*")}
        parent = empty
        p = pom.find("parent")
        if p is not None:
            key = coordinates(p, local)
            rel = (p.findtext("relativePath", "../pom.xml") or "").strip()
            if rel and not Path(rel).is_absolute() and not Path(rel).drive:
                candidate = Path(os.path.abspath(path.parent / rel))
                if inside(candidate, self.root) and candidate.is_dir():
                    candidate = candidate / "pom.xml"
                if inside(candidate, self.root) and candidate.is_file():
                    test = self.model(candidate, depth+1)
                    if test["id"] == key or (test["id"][:2] == key[:2] and "$" in key[2]):
                        parent = test
            if parent is empty:
                loc = self.artifact(key, "pom")
                if not loc:
                    self.warnings.add("缺父 POM " + ":".join(key))
                parent = self.model(loc, depth+1)
            local.update({"project.parent.version": key[2], "parent.version": key[2]})
        props = {**parent["props"], **local}
        group, name, version = coordinates(pom, props)
        group = group or parent["id"][0]
        version = version or parent["id"][2]
        props.update({"project.version": version, "pom.version": version,
                      "project.groupId": group, "project.artifactId": name, "project.basedir": str(path.parent),
                      "basedir": str(path.parent)})
        modules = [subst(m.text.strip(), props) for m in pom.findall("modules/module") if m.text]
        versions = dict(parent["versions"])
        managed = pom.findall("dependencyManagement/dependencies/dependency")
        for node in managed:
            key = coordinates(node, props)
            if field(node, "scope", props) == "import":
                bom = self.artifact(key, "pom")
                if not bom:
                    self.warnings.add("缺 BOM " + ":".join(key))
                for ga, ver in self.model(bom, depth+1)["versions"].items():
                    versions.setdefault(ga, ver)
        for node in managed:
            if field(node, "scope", props) != "import":
                g, a, v = coordinates(node, props)
                versions[g,a] = v
        deps = list(parent["deps"])
        for dep in pom.findall("dependencies/dependency"):
            scope = field(dep, "scope", props)
            if scope not in ("", "compile", "provided", "system"):
                continue
            g, a, v = coordinates(dep, props)
            v = v or versions.get((g,a), "")
            if field(dep,"classifier",props) or field(dep,"type",props) not in ("","jar","bundle"):
                self.warnings.add("需核实分类依赖 " + g + ":" + a)
                continue
            excluded = {coordinates(x, props)[:2] for x in dep.findall("exclusions/exclusion")}
            system = field(dep,"systemPath",props) if scope=="system" else ""
            deps.append(((g,a,v), scope, field(dep,"optional",props)=="true", excluded, system))
        data = dict(props=props, id=(group,name,version), versions=versions, deps=deps, modules=modules)
        self.models[path] = data
        if inside(path, self.root) and pom.find("profiles/profile") is not None:
            self.warnings.add("存在 Maven profile，按实际构建复核")
        return data

    def reactor(self, module):
        if module in self.workspace.values() or not inside(module,self.root):
            return
        m = self.model(module / "pom.xml")
        if not m["id"][1]:
            return
        if m["id"] in self.workspace:
            self.warnings.add("重复模块坐标 " + ":".join(m["id"]))
            return
        self.workspace[m["id"]] = module
        for name in m["modules"]:
            if not Path(name).is_absolute() and not Path(name).drive:
                self.reactor(Path(os.path.abspath(module / name)))

    def maven(self, module):
        self.reactor(self.root)
        self.reactor(module)
        m = self.model(module / "pom.xml")
        release = next((m["props"][k] for k in ("maven.compiler.release","maven.compiler.source","java.version")
                        if k in m["props"]), "")
        number = subst(release, m["props"])
        if number.isdecimal() and int(number) <= 99:
            self.java = max(17, int(number))
        queue = deque([(m, set(), 0)])
        seen = {m["id"][:2]}
        while queue:
            model, excluded, depth = queue.popleft()
            for gav, scope, optional, skip, system in model["deps"]:
                ga = gav[:2]
                if ga in seen or any(key in excluded for key in (ga,(ga[0],"*"),("*",ga[1]),("*","*"))) or (depth and (optional or scope in ("provided","system"))):
                    continue
                seen.add(ga)
                if depth and ga in m["versions"]:
                    gav = (*ga, m["versions"][ga])
                label = ":".join(gav)
                if not valid(gav):
                    self.warnings.add("版本未确认 " + label)
                    continue
                if gav in self.workspace:
                    path = self.workspace[gav]
                    self.modules.add(path)
                    self.dependencies.append(dict(id=label, kind="project", depth=depth+1))
                    child = self.model(path / "pom.xml")
                else:
                    jar = self.artifact(gav,"jar")
                    if system:
                        local = Path(os.path.abspath(module / system))
                        jar = local if inside(local,self.root) and local.suffix==".jar" and local.is_file() else None
                    if jar:
                        self.jars[label] = jar
                        self.dependencies.append(dict(id=label, kind="jar", depth=depth+1))
                    else:
                        self.warnings.add("本地缺少 " + label)
                    child = self.model(self.artifact(gav,"pom")) if not system else None
                if child and depth < 16 and len(seen) < 500:
                    queue.append((child, excluded | skip, depth+1))
                elif child and child["deps"]:
                    self.warnings.add("依赖树超过深度或数量限制，需按实际构建补查")

    def gradle(self,module):
        todo=[module]
        while todo:
            folder=todo.pop()
            for f in (folder/"build.gradle",folder/"build.gradle.kts"):
                if not f.is_file() or not inside(f,self.root):
                    continue
                self.builds.add(f)
                text=re.sub(r"/\*.*?\*/|//[^\n]*","",f.read_text("utf-8-sig"),flags=re.S)
                for kind,item in re.findall(r"""(?m)^\s*(?:api|implementation|compileOnly)\s*\(?\s*(?:(project|files)\s*\(\s*)?["']([^"']+)["']""",text):
                    if kind == "project":
                        dep=self.root.joinpath(*item.strip(":").split(":"))
                        if inside(dep,self.root) and dep.is_dir() and dep not in self.modules:
                            self.modules.add(dep)
                            self.dependencies.append(dict(id=item,kind="project",depth=1))
                            todo.append(dep)
                    elif kind == "files":
                        jar=folder/item
                        if inside(jar,self.root) and jar.is_file() and jar.suffix==".jar":
                            self.jars[jar.relative_to(self.root).as_posix()]=jar
                    else:
                        gav=item.split(":")
                        if len(gav)!=3 or not valid(gav):
                            self.warnings.add("动态 Gradle 声明待核实")
                            continue
                        cache=Path(os.environ.get("GRADLE_USER_HOME") or Path.home()/".gradle")/"caches/modules-2/files-2.1"
                        candidates=[p for p in cache.joinpath(*gav).glob("*/"+gav[1]+"-"+gav[2]+".jar") if inside(p,cache)]
                        if len(candidates)==1:
                            self.jars[item]=candidates[0]
                        else:
                            self.warnings.add("未定位唯一 Gradle 依赖 "+item)
        self.dependencies.extend(dict(id=k,kind="jar",depth=1) for k in self.jars)
        self.warnings.add("Gradle 仅索引显式声明，请核实实际编译类路径")

    def prepare(self, module):
        self.modules.add(module)
        if (module/"pom.xml").is_file():
            self.maven(module)
        elif (module/"build.gradle").exists() or (module/"build.gradle.kts").exists():
            self.gradle(module)
        owners = {}
        direct = {d["id"] for d in self.dependencies if d["depth"] == 1}
        for label,path in self.jars.items():
            try:
                with zipfile.ZipFile(path) as z:
                    if "META-INF/MANIFEST.MF" in z.namelist():
                        manifest = z.read("META-INF/MANIFEST.MF").lower()
                        if b"class-path:" in manifest:
                            self.warnings.add("JAR 附带额外类路径，未加载 " + label)
                            continue
                    self.classpath.append(path)
                    self.fingerprints["jar:"+label] = digest(path)
                    for name in z.namelist():
                        if not name.endswith(".class") or name.startswith(("META-INF/","BOOT-INF/")):
                            continue
                        if not (name.startswith("net/fxft/") or label in direct):
                            continue
                        key = name[:-6].replace("/",".").replace("$",".")
                        if not all(part.isidentifier() for part in key.split(".")):
                            continue
                        if key in owners:
                            self.warnings.add("重复类型，不作为声明 " + key)
                            self.types.pop(key,None)
                            continue
                        owners[key] = label
                        self.types[key] = "jar:" + label
            except (zipfile.BadZipFile, OSError):
                self.warnings.add("不可读 JAR " + label)
        for f in self.builds:
            key = f.relative_to(self.root).as_posix() if inside(f,self.root) else str(f)
            self.fingerprints[key] = digest(f)
        self.fingerprint = hashlib.sha256(json.dumps(self.fingerprints,sort_keys=True).encode()).hexdigest()

    def sources(self, inputs):
        sources = set(inputs)
        for m in sorted(self.modules):
            base = m/"src/main/java"
            if not base.is_dir() or not inside(base,self.root):
                continue
            for path in sorted(base.rglob("*.java")):
                if len(sources)>=1200:
                    self.warnings.add("模块源码超过 1200 个文件，请缩小范围并补查")
                    break
                if path.name!="module-info.java" and inside(path,self.root):
                    sources.add(path)
        return sorted(sources)


def jdk(required):
    current = shutil.which("java")
    if not current:
        raise ValueError("缺少可用 JDK")
    home = Path(current).resolve().parents[1]
    homes = [home]
    for variable in ("JAVA_HOME", "JAVA"+str(required)+"_HOME", "JDK"+str(required)+"_HOME"):
        if os.environ.get(variable):
            homes.append(Path(os.environ[variable]).resolve())
    for parent in sorted({h.parent for h in homes}):
        homes.extend(parent / ("jdk"+sep+str(required)) for sep in ("","-"))
    for p in homes:
        exe = p/"bin"/("java.exe" if os.name=="nt" else "java")
        if (p/"release").is_file() and exe.is_file() and exe.with_name("javac"+exe.suffix).is_file():
            match=re.search(r'JAVA_VERSION="(\d+)',(p/"release").read_text("utf8"))
            if match and int(match[1])>=required:
                return str(exe),int(match[1])
    return current,0


def encode(t):
    return base64.b64encode(str(t).encode()).decode()


def index(graph, inputs, binary):
    sources = graph.sources(inputs)
    java,major = jdk(graph.java)
    if not major:
        graph.warnings.add("未确认与项目匹配的 JDK "+str(graph.java))
    # Only the bundled compiler helper runs. Source files and archives are compiler data.
    paths=list(graph.classpath)
    rows = [encode(f) for f in sources]+[encode(p)+"\tcp" for p in paths]
    if binary:
        ranked=sorted(graph.types,key=lambda s:(not s.startswith(("net.fxft.aura.common.download.","net.fxft.aura.common.excel.")),not s.startswith("net.fxft."),s))
        if len(ranked)>4000:
            graph.warnings.add("仅列出前 4000 个候选类型，优先 AURA")
        rows.extend(encode(k)+"\t"+encode(graph.types[k]) for k in ranked[:4000])
    else:
        export_core="net.fxft.aura.common.download.core."
        rows.extend(encode(k)+"\t"+encode(label) for k,label in graph.types.items()
                    if k.startswith(export_core) and k.endswith("StreamingExcelExport"))
    for attempt in range(3):
        p=subprocess.run([java,"-Dfile.encoding=UTF-8",str(Path(__file__).with_name("ReuseIndex.java"))],
                         input=("\n".join(rows)+"\n").encode(),capture_output=True,timeout=100)
        bad=re.search(rb"java.io.IOException: UnreadableArchive=(\d+)",p.stderr)
        if not p.returncode or not bad or int(bad[1])>=len(paths):break
        path=paths.pop(int(bad[1]))
        graph.warnings.add("当前 JDK 无法读取，已排除且相关调用待核验 "+path.name)
        labels={"jar:"+label for label,f in graph.jars.items() if path==f}
        rows=[row for row in rows if row!=encode(path)+"\tcp" and
              not any(row.endswith("\t"+encode(label)) for label in labels)]
    if p.returncode:
        marker=re.search(rb'Parse failed: [\w.]+ line -?\d+',p.stderr) or re.search(
            rb'(?:UnsupportedClassVersionError|OutOfMemoryError|[a-zA-Z]+Exception)[^\r\n:]*',p.stderr)
        raise ValueError("JDK 索引失败，核对语言版本、源文件和依赖 "+(marker[0].decode(errors="replace") if marker else ""))
    records=[]
    for line in p.stdout.splitlines():
        row=[base64.b64decode(part).decode() for part in line.split(b"\t")]
        path, number, kind, caller, symbol, receiver, target, deprecated=row[:8]
        if kind!="binary":
            path=Path(path).relative_to(graph.root).as_posix()
        records.append(dict(path=path,line=int(number),kind=kind,caller=caller,symbol=symbol,
                            receiverType=receiver,target=target,deprecated=deprecated=="true",expected=False))
        if kind == "method":
            records[-1]["memberInfo"]=row[12]
            records[-1]["definitionId"]=target or receiver
            records[-1]["receiverType"]=""
            records[-1]["methodHash"] = row[8]
            records[-1]["annotations"] = [a.split(".")[-1] for a in row[9].split(",") if a]
            records[-1]["policyHash"] = row[10]
            records[-1]["facts"] = row[11].split(",") if row[11] else []
        elif kind=="localVar":
            records[-1].update(declarationHash=row[8],nameHash=row[9],offset=int(row[10]))
        elif kind=="definition" and len(row)>8:
            records[-1].update(recordInfo=row[8],offset=int(row[9]),limit=int(row[10]))
        elif kind == "call":
            records[-1]["facts"] = row[11].split(",") if row[11] else []
            records[-1]["tenantSlots"] = [int(x) for x in row[8].split(",") if x]
            records[-1]["enclosingCalls"] = row[9].split(",") if row[9] else []
            if row[10]:
                records[-1]["literalTenantSlots"] = [int(x) for x in row[10].split(",")]
    return records,major,len(sources)


TERMS = {
    "缓存":"cache redis invalidate evict", "权限":"access permission auth scope security",
    "租户":"tenant scope", "分页":"page offset limit paging bounds", "字典":"dict label",
    "手机号":"phone mobile mask", "脱敏":"mask redact desensiti", "文件":"file upload download",
    "分片":"partitionedstreamingexcelexport dynamicjob zip", "分批":"page batch cursor", "白名单":"include column excel",
    "流式":"streamingexcelexport dynamicstreamingexcelexport job", "导出":"export excel download", "导入":"import excel", "调度":"job schedule task",
    "幂等":"dedup idempotent", "空值":"empty blank null clean", "格式化":"format normalize",
    "编号":"code number serial", "时间":"time date clock", "金额":"amount money decimal",
    "加解密":"encrypt decrypt cipher", "校验":"valid check require", "转换":"convert parse mapper",
    "页大小":"page limit clamp bounds", "掩码":"mask redact", "日志":"log audit", "重投":"consumeonce dedup retry",
    "超时":"timeout deadline client", "重试":"retry backoff", "远程":"remote gateway client",
    "下载":"download stream storage", "文件流":"stream storage", "时区":"zone clock",
    "跨日":"clock date zone", "时钟":"clock instant", "缺失":"empty optional absent",
    "业务日期":"calendar today currentday clock", "到期":"calendar currentday expire",
    "空集合":"empty collection list", "读取文件":"read stream storage", "超限":"limit bound"
}


def recommend(rows, query, files, limit):
    tokens=set(re.findall(r"[a-z0-9_]+",query.lower()))
    for label,keywords in TERMS.items():
        if label in query:
            tokens.update(keywords.split())
    if limit == 0:
        return []
    calls=defaultdict(list)
    invoked=defaultdict(set)
    for r in rows:
        if r["kind"]=="call" and r["target"] and not r["deprecated"]:
            calls[r["target"]].append(dict(path=r["path"],line=r["line"],caller=r["caller"]))
            invoked[r["path"], r["caller"]].add(r["target"])
    # Score name matches first. A project facade may share no words with the API it wraps.
    declarations=[r for r in rows if r["kind"] in ("method","abstract","binary")
                  and r["target"] and not r["deprecated"]]
    weights={}
    for r in declarations:
        target=r["target"]
        name=target.split("(",1)[0].lower()
        hits=sum(1 for k in tokens if k in name)
        if not tokens or hits:
            weights[target]=min(hits,4)*4 + 5*int(r["symbol"].lower() in tokens)
    # Only follow resolved, non-deprecated calls. Keep a bounded proof for each wrapper.
    edges={r["target"]:invoked.get((r["path"],r["caller"]),set()) for r in declarations if r["kind"]=="method"}
    direct={t:sorted((ds & weights.keys())-{t},key=lambda d:(-weights[d],d)) for t,ds in edges.items()} if tokens else {}
    matches=[]
    for r in declarations:
        target=r["target"]
        uses=calls[target]
        delegates=direct.get(target,[])
        chains=[]
        if tokens and uses and r["path"] not in files:
            for mid in sorted(edges.get(target,())):
                if mid==target:
                    continue
                for leaf in direct.get(mid,[])[:5]:
                    if leaf!=target:
                        chains.append([target,mid,leaf])
            chains.sort(key=lambda c:(-weights[c[-1]],c))
        if target not in weights and not delegates and not chains:
            continue
        relevance=max([weights.get(target,0)]+[weights[d] for d in delegates]+[weights[c[-1]] for c in chains])
        score=(relevance + 4*int(bool(uses)) + 3*int(r["kind"]!="binary")
               - 4*int(r["path"] in files) - 4*int(bool(delegates) and not uses)
               + 2*int(bool(delegates) and bool(uses)) + 3*int(bool(chains)))
        matches.append(dict(score=score,kind=r["kind"],target=target,referencePath=r["path"],
                            line=r["line"],uses=len(uses),examples=uses[:3],delegates=delegates[:5],chains=chains[:3]))
    return sorted(matches,key=lambda x:(-x["score"],x["target"],x["referencePath"]))[:limit]


def main(request):
    root=Path(request["root"]).resolve()
    groups=defaultdict(list)
    for name in request["files"]:
        p=Path(name)
        if not inside(p,root) or not p.is_file() or p.suffix!=".java":
            raise ValueError("非法源码路径")
        groups[build_root(p,root)].append(p)
    reports=[]
    all_rows=[]
    graph_rows=[]
    snapshots=[]
    export_groups=[]
    exports=runpy.run_path(str(Path(__file__).with_name("export-review.py")))
    scope=runpy.run_path(str(Path(__file__).with_name("change-scope.py")))
    for module,inputs in sorted(groups.items()):
        graph=Graph(root)
        graph.prepare(module)
        rows,major,count=index(graph,inputs,request["binary"])
        label=module.relative_to(root).as_posix()
        for rec in rows:
            rec["module"]=label
            if rec["kind"] in ("method","call"):
                graph_rows.append(rec)
        files={p.relative_to(root).as_posix() for p in inputs}
        if request.get("bindingPaths") or request.get("verify"):
            snapshots.extend(scope["snapshots"](rows,files,root))
        rows=[r for r in rows if r["kind"]!="localVar"]
        reports.append(dict(module=label, jdk=major, sources=count, dependencyHash=graph.fingerprint,
                            dependencies=graph.dependencies,warnings=sorted(graph.warnings),
                            candidates=recommend(rows,request.get("query",""),files,request["limit"])))
        export_info=exports["catalog"](rows,graph.types,request.get("query",""),files)
        if export_info:
            reports[-1]["exports"]=export_info
            export_groups.append(([r for r in rows if r["kind"] in ("call","method","definition")],graph.types))
        if request.get("verify") or request.get("bindingPaths"):
            # The graph above must include callers outside a narrow file selection.
            # Only serialize concrete evidence needed to bind or verify this plan.
            requested=files|set(request.get("bindingPaths",[]))
            rows=[r for r in rows if r["path"] in requested]
        elif request.get("query"):
            selected={item["target"] for item in reports[-1]["candidates"]}
            selected.update(d for c in reports[-1]["candidates"] for d in c["delegates"])
            selected.update(d for c in reports[-1]["candidates"] for chain in c["chains"] for d in chain)
            rows=[r for r in rows if r["path"] in files or r["target"] in selected]
        all_rows.extend(rows)
    review=runpy.run_path(str(Path(__file__).with_name("standard-check.py")))["review"]
    standards=review(graph_rows,request)
    if request.get("verify"):
        standards["changeScope"]=scope["compare"](snapshots,request,standards)
    standards["exports"]=[e for group,types in export_groups for e in exports["analyze"](group,types,request,standards)]
    entries=[item.get("entryCase") for item in standards["exports"]]
    if len(entries)>1:
        for item in standards["exports"]:
            if item.get("entryCase") and entries.count(item["entryCase"])>1:
                item["gaps"].append("ambiguous-entry")
    return dict(modules=reports,rows=all_rows,standards=standards,
                snapshots=snapshots if request.get("bindingPaths") else [])


if __name__=="__main__":
    try:
        print(json.dumps(main(json.load(sys.stdin.buffer)),ensure_ascii=False))
    except (OSError, ValueError, subprocess.TimeoutExpired, ET.ParseError, zipfile.BadZipFile) as exc:
        print(json.dumps(dict(error=str(exc)),ensure_ascii=False))
        sys.exit(1)
