"""Bounded javac call-path analysis. Traversal is internal, never expands reuse visibility."""
from collections import Counter, defaultdict
import hashlib

MAX_DEPTH=7
MAX_EDGES=640


def enforced(features):
    return (not set(features).intersection({"conditional","shortCircuit","loop","callback","caught"})
            and ("booleanCheck" not in features or "throwsOnFalse" in features))


def graph(rows):
    methods={}
    by_signature=defaultdict(list)
    calls=defaultdict(list)
    for r in rows:
        key=(r["module"],r["path"],r["caller"])
        if r["kind"]=="method":
            methods[key]=r
            sig=r.get("definitionId")
            if sig:
                by_signature[key[0],sig].append(key)
        elif r["kind"]=="call":
            calls[key].append(r)
    return methods,by_signature,calls


def parameters(features,upstream):
    sources={}
    tenant=set()
    for tag in features:
        if ":" not in tag:
            continue
        parts=tag.split(":")
        if parts[0]=="tenantArg":
            tenant.add(parts[1])
        if parts[0] in ("external","fixed"):
            sources[parts[1]]=parts[0]
        if parts[0]=="forward":
            sources[parts[1]]=upstream.get(parts[2],"arg"+parts[2])
    return sources,tenant


def trace(root,model,policies):
    methods,by_sig,calls=model
    signals=defaultdict(set)
    paths=[]
    issues=[]
    stops=set()
    files=set()
    reads=Counter()
    budget=MAX_EDGES
    rules=policies["RULES"]
    def record(action,site,trail,extra=""):
        if len(paths)<48:
            paths.append(dict(effect=action,path=site["path"],line=site["line"],via=trail,detail=extra))

    def warn(rule,code,reason,site,trail):
        if len(issues)<32:
            issues.append(dict(ruleId="AURA-BASE-"+rule if rule else None,code=code,reason=reason,status="review",
                               path=site["path"],line=site["line"],caller=root[2],via=trail))

    def visit(key,stack,trail,incoming,in_tx,loop,conditional,deferred,guard):
        nonlocal budget
        method=methods[key]
        files.add(key[1])
        nested=key!=root
        state=policies["method_controls"](method,calls[key])
        if nested:
            signals["flowAreas"].update(set(state)&set(rules))
        for anno in state.get("authorization",[])+state.get("scopeGuard",[]):
            if anno.startswith("@"):
                guard=anno
                if nested:
                    signals["flowGuards"].add(anno+":"+method.get("policyHash",""))
        own_tx=set(method["annotations"]).intersection({"Transactional","DSTransactional"})
        active=in_tx or (bool(own_tx) and (not nested or stack[-1][2].split("#")[0]!=key[2].split("#")[0]))
        seen_access=False
        for c in calls[key]:
            if budget<=0:
                stops.add("edge-limit")
                break
            budget-=1
            target=c["target"]
            if not target:
                if nested: stops.add("unresolved")
                continue
            name=target.split("(",1)[0]
            op=name.rsplit("#",1)[-1]
            features=set(c.get("facts",[]))
            args,slots=parameters(features,incoming)
            parents=c.get("enclosingCalls",[])
            controlled=any(policies["TX"].search(p) for p in parents)
            indirect=deferred or ("callback" in features and not controlled)
            branch=conditional or "conditional" in features
            repeated=loop or "loop" in features or any(p.endswith(("#map","#flatMap","#forEach")) for p in parents)
            tx=controlled or (active and not indirect)
            chain=trail+[target]
            if nested and "tenantBinding" in features:
                signals["flowTenant"].add(target+"@sql")
                record("tenant",c,chain,"bound parameter")
            # A not-visible result is a postcondition. It cannot guard a later, unrelated query.
            for marker in sorted(features):
                if nested and marker.startswith("denial:"):
                    signals["flowGuards"].add(target+"@"+marker)
                    record("denial",c,chain,marker)
            is_guard=policies["GUARD"].search(name) or policies["SCOPE"].search(name)
            if is_guard:
                if nested:
                    signals["flowGuards"].add(target)
                    record("guard",c,chain,"conditional" if branch or indirect else "direct")
                if not branch and not indirect and enforced(features):
                    guard=target
            data=policies["DATA"].search(name)
            cache=policies["CACHE"].search(name)
            if data or cache:
                seen_access=True
                write=bool(data and (policies["WRITE"].match(op) or "sqlWrite" in features))
                evict=bool(cache and policies["INVALIDATE"].match(op))
                effect="write" if write else "evict" if evict else "read" if data else "cache"
                if data and not write:
                    reads[target]+=1
                    if not nested:
                        signals["directReads"].add("read:"+target)
                        if "tenantBinding" in features:
                            signals["directReadTenant"].add(target+"@sql")
                        for slot in slots:
                            signals["directReadTenant"].add(target+"@"+slot+":"+args.get(slot,"unknown"))
                if guard and not evict and (nested or guard in signals.get("flowGuards",())):
                    signals["guardedEffects"].add(guard+" -> "+target)
                if nested:
                    signals["flowEffects"].add(effect+":"+target)
                    if write and tx:signals["flowTransactions"].add(target)
                    if evict:signals["flowInvalidations"].add(target)
                    record(effect,c,chain,("transaction " if tx else "")+("callback " if indirect else "")+
                           ("conditional " if branch else "")+("guard observed" if guard else ""))
                    if data and loop:
                        signals["flowAreas"].add("volume")
                        warn("RUNTIME-018","chain-loop-db","循环或流经辅助方法访问数据库，核对查询次数",c,chain)
                    if evict and tx and not any("aftercommit" in p.lower() for p in parents) and not any(k in op.lower() for k in ("oncommit","aftercommit")):
                        warn("DATA-010","chain-early-eviction","间接缓存失效处于事务提交前，核对回滚和恢复",c,chain)
                if slots:
                    signals["flowAreas"].add("tenant")
                for slot in slots:
                    src=args.get(slot,"unknown")
                    if nested:
                        signals["flowTenant"].add(target+"@"+slot+":"+src)
                        if src in ("external","fixed"):
                            warn("SEC-006","chain-tenant","多层转发后租户参数来自请求或固定值，核对可信上下文",c,chain)
            if nested and "rawLog" in features:
                warn("OBS-007","chain-log","下游日志使用疑似敏感信息，核对脱敏",c,chain)
            children=by_sig.get((root[0],target),[])
            if not children:
                continue
            if len(children)>1:
                stops.add("ambiguous")
                continue
            child=children[0]
            if child==key or child in stack:
                stops.add("cycle")
                continue
            if len(stack)>=MAX_DEPTH:
                stops.add("depth-limit")
                continue
            if "Async" in methods[child]["annotations"]:
                indirect=True
                tx=False
            after,touched=visit(child,stack+(key,),chain,args,tx,repeated,branch,indirect,guard)
            seen_access |= touched
            if after and not indirect and not branch and not touched:
                guard=after
        return guard,seen_access

    visit(root,(),[root[2]],{},False,False,False,False,None)
    duplicates={k:v for k,v in reads.items() if v>1}
    if duplicates and len(files)>1:
        signals["flowAreas"].add("volume")
    if stops:
        signals["flowLimits"].update(stops)
    if "depth-limit" in stops or "edge-limit" in stops or "ambiguous" in stops:
        warn(None,"chain-incomplete","调用链达到分析边界或签名有歧义，补查未遍历部分",methods[root],[root[2]])
    signals["chainRisks"].update(x["code"]+"@"+" -> ".join(x["via"]) for x in issues)
    return ({k:sorted(v) for k,v in signals.items() if v},issues,dict(caller=root[2],path=root[1],
                effects=paths,readSites=duplicates,limits=sorted(stops),sources=sorted(files),edges=MAX_EDGES-budget))


class EntryIndex:
    """Resolve all visible incoming call sites, preserving evaluation order and module identity."""
    def __init__(self,model,policy):
        self.methods,self.definitions,self.calls=model
        self.policy=policy
        self.incoming=defaultdict(list)
        self.immediate=set()
        for (module,sig),defs in self.definitions.items():
            if len(defs)!=1:continue
            for marker in self.methods[defs[0]]["facts"]:
                if marker.startswith("syncCallback:") and "Async" not in self.methods[defs[0]]["annotations"]:
                    self.immediate.add((module,"callbackArg:"+marker.split(":")[1]+":"+hashlib.sha256(sig.encode()).hexdigest()))
        self.cache={}
        for key,sites in self.calls.items():
            if key not in self.methods:continue
            for pos,c in enumerate(sites):
                for child in self.definitions.get((key[0],c["target"]),()):
                    self.incoming[child].append((key,pos))

    def prefix(self,key,stack=()):
        # States immediately before each call and at method return. A later guard
        # cannot retroactively protect a data access or an earlier delegation.
        if key in self.cache:return self.cache[key]
        if key in stack or len(stack)>=MAX_DEPTH:return None
        method=self.methods[key]
        annotations=set(method["annotations"]) & self.policy["ANNOTATIONS"]["authorization"]
        checked=None
        access=None
        late=False
        sources={key[1]}
        states=[]
        required=set()
        if annotations and "openPolicy" not in method["facts"]:
            checked=("@"+sorted(annotations)[0],method["line"],method["policyHash"],key[1])
        for c in self.calls[key]:
            states.append((checked,access,late,tuple(sorted(required))))
            sig=c["target"]
            if not sig:continue
            name=sig.split("(",1)[0]
            flags=set(c["facts"])
            guard=None
            unsafe=flags.intersection({"conditional","shortCircuit","loop","callback","caught"})
            if self.policy["GUARD"].search(name):
                if enforced(flags):
                    fingerprint=next((x for x in flags if x.startswith("guardHash:")),"")
                    guard=(name,c["line"],fingerprint,key[1])
            elif self.policy["DATA"].search(name) or self.policy["CACHE"].search(name) or flags.intersection({"sqlRead","sqlWrite"}):
                access=access or c
            else:
                refs=self.definitions.get((key[0],sig),())
                if len(refs)==1 and not checked:
                    child=refs[0]
                    nested=self.prefix(child,stack+(key,))
                    if nested:
                        states2,files=nested
                        sources.update(files)
                        final,inner,delayed,_=states2[-1]
                        if final and not final[0].startswith("@") and not unsafe and not set(
                                self.methods[child]["facts"]).intersection({"complexControl","mappedEndpoint"}) and (
                                "Async" not in self.methods[child]["annotations"]):
                            guard=final
                        if inner and (not guard or delayed):access=access or inner
            if guard and not access:
                required.add(guard[0]+"|"+guard[2])
            if guard and not checked:
                late=bool(access)
                checked=guard
        states.append((checked,access,late,tuple(sorted(required))))
        self.cache[key]=(states,sources)
        return states,sources

    def inspect(self,key):
        paths=[]
        files=set()
        limits=set()
        signatures=set()
        queue=[(key,len(self.calls[key]),(),None,False)]
        examined=0
        while queue and examined<160:
            node,pos,via,inherited,late=queue.pop()
            examined+=1
            if node in via or len(via)>MAX_DEPTH:
                limits.add("cycle" if node in via else "depth-limit")
                continue
            row=self.methods[node]
            files.add(node[1])
            if len(self.definitions.get((node[0],row["definitionId"]),()))!=1:
                limits.add("ambiguous")
                continue
            states,dependencies=self.prefix(node)
            files.update(dependencies)
            guard,access,delayed,required=states[pos]
            # Do not let a common outer permission mask the loss of a second, more
            # specific check before a service invocation or its first data access.
            for stamp in required:
                signatures.add(row["definitionId"]+"|"+stamp)
            if "Async" in row["annotations"]:limits.add("async")
            endpoint="mappedEndpoint" in row["facts"]
            if not endpoint and guard and guard[0].startswith("@") and self.incoming[node]:
                # No guarantee of proxy interception on internal delegation.
                guard=None
            if not guard and access and inherited:late=True
            if via and not guard and not inherited and states[-1][0]:
                # The caller does perform a check, but only after invoking this method.
                inherited=states[-1][0]
                late=True
            if guard:
                inherited=guard
                late=delayed
            chain=(node,)+via
            parents=self.incoming[node]
            if not endpoint and parents:
                for parent,i in parents:
                    edge=self.calls[parent][i]
                    immediate=any((parent[0],tag) in self.immediate for tag in edge["facts"])
                    if "nestedCallback" in edge["facts"] or ("callback" in edge["facts"] and not immediate and not any(
                            p.endswith(("#map","#forEach","#filter","#flatMap")) for p in edge["enclosingCalls"])):
                        limits.add("callback")
                    queue.append((parent,i,chain,inherited,late))
                continue
            state="late" if late else "guarded" if inherited else "missing"
            entry=row["definitionId"]
            if state=="guarded":
                signatures.add(entry+"|"+inherited[0]+"|"+inherited[2])
            paths.append(dict(entry=entry,path=node[1],line=row["line"],state=state,
                guard=inherited[0] if inherited else None,guardPath=inherited[3] if inherited else None,
                guardLine=inherited[1] if inherited else None,via=[k[2] for k in chain]))
        if queue:limits.add("path-limit")
        states={p["state"] for p in paths}
        outcome="late" if "late" in states else "incomplete" if limits or not paths else (
            "guarded" if states=={"guarded"} else "partial" if "guarded" in states else "missing")
        return dict(status=outcome,paths=paths[:24],total=len(paths),limits=sorted(limits)),files,sorted(signatures)
