"""Match scoped javac evidence to shipped rules. A static signal never certifies behavior."""
from collections import defaultdict
from pathlib import Path
import re
import runpy


CATALOG=runpy.run_path(str(Path(__file__).with_name("standard-catalog.py")))
RULES=CATALOG["AREAS"]
FLOW=runpy.run_path(str(Path(__file__).with_name("semantic-flows.py")))
KEYWORDS = dict(authorization="权限|鉴权|授权|permission|auth", tenant="租户|数据范围|tenant",
                transaction="事务|回滚|transaction", cache="缓存|失效|redis|cache",
                database="查询|分页|写入|数据库|mapper|sql", write="写入|修改|更新|保存|新增|删除|update|insert",
                delete="删除|delete", batch="批量|batch", schedule="定时|调度|scheduled", endpoint="接口|api",
                outbound="远程|远端|feign", message="消息消费|重复投递|消息幂等|listener|consumer",
                async_task="异步|线程池|future", failure="异常|错误处理|失败传播|exception",
                migration="迁移|加字段|新增字段|升级脚本|migration", scope="数据权限|数据范围|越权|组织隔离",
                privacy="脱敏|敏感日志|掩码|redact", time="时区|时钟|跨日|业务日期|timezone",
                absence="空值|缺失值|optional", pagination="分页|页大小|pageSize", file="文件流|下载|上传|导出|流式表格|分片|xlsx|excel")
FILES=re.compile(r"^java\.nio\.file\.Files#(?:newInputStream|newOutputStream|newBufferedReader|newBufferedWriter|list|lines|walk|readAllBytes|readAllLines|copy)$|^java\.net\.URL#openStream$")
PAGE=re.compile(r"#(?:page|selectPage|findPage|queryPage|listPage|fetchPage|searchPage|limit)$",re.I)
LOCAL_TIME=re.compile(r"^java\.time\.(?:LocalDate|LocalDateTime|LocalTime|ZonedDateTime|OffsetDateTime|OffsetTime|YearMonth)#now$|^java\.time\.ZoneId#systemDefault$|^java\.util\.TimeZone#getDefault$|^java\.time\.Clock#systemDefaultZone$")
REMOTE=re.compile(r"(?:Client|Feign|RestTemplate|WebClient|HttpURLConnection|URLConnection|RemoteGateway)#")
RAW_HTTP=re.compile(r"^(?:java\.net\.http\.HttpClient#send(?:Async)?|java\.net\.URL#openConnection|org\.springframework\.web\.client\.RestTemplate#\w+)$")
ONCE=re.compile(r"#(?:\w*Once|dedup\w*|idempoten\w*|tryClaim|putIfAbsent|markProcessed|insertIfAbsent|compareAndSet)$",re.I)
SCOPE=re.compile(r"#(?:requireDataScope|scopeFor\w*|requireScope|allowedOrgIds|requireTenantId|currentTenantId|requireOwner|checkDataPermission)$",re.I)
TX = re.compile(r"(?:UnitOfWork|TransactionTemplate|TransactionOperations|TransactionManager|Transactions?)#(?:run|execute|executeWithoutResult|inTransaction|begin)$", re.I)
GUARD = re.compile(r"(?:(?:Identity|Access|Authorization|Permission)#(?:check|permits)|#(?:can(?:View|Read|Write|Edit|Delete)|require(?:Reader|Writer|Read|Write|Access|Permission|Role|Auth)\w*|check(?:Access|Permission|Role|Auth)\w*|authorize\w*|assert(?:Allowed|Permission)\w*))$", re.I)
DATA = re.compile(r"(?:Dao|(?<!Object)(?<!Json)(?<!Model)Mapper|Repository|JdbcTemplate|EntityManager|Store)#", re.I)
CACHE = re.compile(r"(?:Cache|CacheManager|RedisUtils|RedisTemplate|RedisOperations)#", re.I)
INVALIDATE = re.compile(r"^((?:invalidate|evict|del|remove|clear|expire)\w*)$", re.I)
WRITE = re.compile(r"^(?:save|update|rename|delete|insert|remove|write|patch|upsert|replace|changeState|setStatus)", re.I)
ANNOTATIONS = {"authorization": {"PreAuthorize","HasPermission","Secured","RequiresPermissions","SaCheckPermission"},
               "transaction": {"Transactional","DSTransactional"},
               "cache": {"Cacheable","CacheEvict","Caching","CachePut"}}


def method_controls(method, calls):
    result=defaultdict(set)
    for area, names in ANNOTATIONS.items():
        for annotation in names.intersection(method["annotations"]):
            result[area].add("@"+annotation)
    annotations=set(method["annotations"])
    if method.get("policyHash"):
        result["policy"].add(method["policyHash"])
    flags=set(method.get("facts",[]))
    if "sensitiveReturn" in flags:
        result["privacy"].add("response")
    if flags.intersection({"nullOptional","nullCollection"}):
        result["absence"].add("null")
    if "mappedEndpoint" in flags:
        result["endpoint"].add("mapping")
        result["contract"].update(x for x in flags if x.startswith("contract:"))
    if "scopeBypass" in flags:
        result["scope"].add("bypass")
    if flags.intersection({"lostCause","printStack","emptyCatch","catchSuccess"}):
        result["failure"].add("catch")
    if annotations.intersection({"Scheduled","XxlJob","JobHandler"}):
        result["schedule"].add("handler")
    if annotations.intersection({"KafkaListener","RabbitListener","JmsListener","PulsarListener","SqsListener"}) or (
            "RocketMQMessageListener" in annotations and method["symbol"]=="onMessage"):
        result["message"].add("listener")
    if "Async" in annotations:
        result["async_task"].add("handler")
    for a in annotations.intersection({"DataScope","DataPermission","TenantScope"}):
        result["scopeGuard"].add("@"+a)
        result["scope"].add("guard")
    if any("selfTransaction" in c.get("facts",[]) for c in calls):
        result["transaction"].add("self")
    for call in calls:
        full=call["target"]
        name=full.split("(",1)[0] if full else call["symbol"].replace(".","#")
        operation=re.sub(r"^<[^>]+>","",name.rsplit("#",1)[-1])
        features=set(call.get("facts",[]))
        if "rawLog" in features or re.search(r"#(?:mask\w*|redact\w*|desensiti\w*|forAudit)$",name,re.I):
            result["privacy"].add(name)
        if FILES.search(name) or re.search(r"(?:FileService|FileGateway|FileStorage|StorageClient)#(?:open|download|upload|export|read)\w*$",name):
            result["file"].add(name)
        if LOCAL_TIME.search(name) or name in ("java.time.Clock#instant","java.time.Instant#now") or re.search(r"(?:Clock|Calendar|Dates)#(?:currentDay|today|businessDay|now)$",name):
            result["time"].add(name)
        if PAGE.search("#"+operation) and (DATA.search(name) or "directSize" in features):
            result["pagination"].add(name)
        if name=="java.util.Optional#get":
            result["absence"].add(name)
        if SCOPE.search(name):
            result["scopeGuard"].add(name)
            result["scope"].add("guard")
        if "scopeInput" in call.get("facts",[]) and DATA.search(name):
            result["scope"].add("external")
        if ONCE.search(name) and result.get("message"):
            result["dedup"].add(name)
        if name.startswith("java.util.concurrent.CompletableFuture#") and operation in ("runAsync","supplyAsync"):
            result["async_task"].add(name)
        if GUARD.search(name):
            result["authorization"].add(name)
        for marker in features:
            if marker.startswith("denial:"):
                result["authorization"].add(name+"@"+marker)
        if TX.search(name):
            result["transaction"].add(name)
        if DATA.search(name):
            result["database"].add(name)
            if WRITE.match(operation) or "sqlWrite" in features:
                result["write"].add(name)
            if re.match("delete|remove", operation, re.I):
                result["delete"].add(name)
        if re.search("batch|bulk",operation,re.I) and (not re.fullmatch("batch(?:Ids?)?",operation,re.I) or re.search(r"List<|Set<|Collection<|\[\]",full)):
            result["batch"].add(name)
        if REMOTE.search(name) or RAW_HTTP.match(name) or "zeroTimeout" in features:
            result["outbound"].add(name)
        if CACHE.search(name):
            result["cache"].add(name)
        if "tenantBinding" in features:
            result["tenant"].add(name)
            result["tenantSlots"].add(full+"@sql")
        if call["tenantSlots"] or call.get("literalTenantSlots") or "tenantInput" in call.get("facts",[]) or "tenant" in name.rsplit(".",1)[-1].lower():
            result["tenant"].add(name)
        if not full:
            continue
        if DATA.search(name) or CACHE.search(name) or "CacheKeys#" in name:
            for slot in call["tenantSlots"]:
                result["tenantSlots"].add(f"{full}@{slot}")
        if DATA.search(name) and WRITE.search(operation):
            if any(TX.search(parent) for parent in call["enclosingCalls"]):
                result["transactionWrites"].add(full)
        if CACHE.search(name) and INVALIDATE.search(operation):
            result["eviction"].add(name)
    return {key:sorted(values) for key,values in result.items()}


def review(rows, request):
    selected=set(request.get("selected",[]))
    model=FLOW["graph"](rows)
    entrances=FLOW["EntryIndex"](model,globals())
    targets={(x["path"],x["caller"]) for x in request.get("targets",[])}
    original={(x["path"],x["caller"]):x["methodHash"] for x in request.get("original",[])}
    traces=[]
    unchanged_exports=[]
    methods={}
    calls=defaultdict(list)
    for row in rows:
        if row["path"] not in selected or row["kind"] not in ("method","call"):
            continue
        key=(row["module"],row["path"],row["caller"])
        if row["kind"]=="method":
            methods[key]=row
        else:
            calls[key].append(row)
    baseline={(item["module"],item["path"],item["caller"]):item for item in request.get("controls",[])}
    areas={key for key,expr in KEYWORDS.items() if re.search(expr, request.get("query",""),re.I)}
    cached_types={(k[0],k[1],k[2].split("#")[0]) for k in methods if "Cacheable" in methods[k]["annotations"] or
                  any(CACHE.search(c["target"].split("(",1)[0]) and
                      re.match("get|load|read|find|fetch",c["target"].split("#")[-1],re.I) for c in calls[k])}
    evidence=[]
    findings=[]
    for key,m in methods.items():
        facts=method_controls(m,calls[key])
        previous=baseline.get(key,{})
        old=previous.get("signals",{})
        if "floatingMoney" in m.get("facts",[]):
            facts["money"]=["parameter"]
        if m["symbol"]=="<init>":
            continue
        indirect,alerts,trace=FLOW["trace"](key,model,globals())
        facts.update(indirect)
        service=key[2].split("#")[0].endswith(("Service","ServiceImpl","Controller","Application")) or "Service" in m["annotations"]
        exposed=facts.get("endpoint") or (service and "public" in m["facts"] and (
            facts.get("database") or facts.get("cache") or facts.get("flowEffects")))
        if exposed:
            entry,upstream,stamps=entrances.inspect(key)
            trace["entry"]=entry
            trace["sources"]=sorted(set(trace["sources"])|upstream)
            facts["entryStatus"]=[entry["status"]]
            if stamps:facts["entryPolicy"]=stamps
            facts.setdefault("flowAreas",[])
            facts["flowAreas"]=sorted(set(facts["flowAreas"])|{"authorization"})
        same_body=original.get(key[1:])==m["methodHash"]
        if request.get("verify") and same_body and key[1:] not in targets and old==facts:
            for marker in m["facts"]:
                if marker.startswith("exportLine:"):
                    unchanged_exports.append(dict(path=key[1],line=int(marker.split(":")[1])))
            continue
        if exposed or trace["effects"] or trace["limits"] or trace["readSites"] or len(trace["sources"])>1:
            traces.append(trace)
        areas.update(facts.get("flowAreas",[]))
        areas.update(old.get("flowAreas",[]))
        if not facts and not old and not alerts:
            continue
        areas.update(set(RULES).intersection(set(facts)|set(old)))
        point=dict(module=key[0],path=key[1],caller=key[2],line=m["line"])
        evidence.append(dict(**point,signals=facts,methodHash=m["methodHash"]))
        if request.get("verify") and previous.get("methodHash")==m["methodHash"] and old==facts and (
                not exposed or entry["status"]=="guarded"):
            continue
        findings.extend(alerts)

        def flag(rule,code,reason,site=None):
            findings.append(dict(path=m["path"],caller=m["caller"],line=(site or m)["line"],
                                 ruleId="AURA-BASE-"+rule,code=code,reason=reason,status="review"))

        for field,rule,reason in (
            ("flowEffects","DATA-001","原下游读写或缓存目标消失，核对等价入口、数据权限和副作用"),
            ("flowGuards","SEC-004","下游权限或数据范围入口丢失或变化"),
            ("guardedEffects","SEC-004","原先受保护的数据访问不再经过原鉴权入口，核实先后顺序和条件分支"),
            ("flowTransactions","DATA-005","跨方法的写操作失去原事务覆盖"),
            ("flowInvalidations","DATA-010","跨方法的缓存失效入口消失"),
            ("flowTenant","SEC-006","下游租户参数来源或位置变化"),
            ("scopeGuard","SEC-006","原数据权限或租户上下文入口消失或更换"),
            ("message","ASYNC-001","原消息消费入口消失"),
            ("authorization","SEC-004","原权限入口消失或更换"),
            ("tenantSlots","SEC-006","原租户参数位置发生变化"),
            ("transaction","DATA-005","原事务入口消失或更换"),
            ("transactionWrites","DATA-005","原写调用不再处于已识别的事务回调内"),
            ("eviction","DATA-010","原缓存失效路径消失或更换")):
            missing=set(old.get(field,[]))-set(facts.get(field,[]))
            # Removing a repeated read is not a lost destination if the identical direct
            # read survived. Never grant this equivalence to moved reads or to writes.
            retained={"flowEffects":"directReads","flowTenant":"directReadTenant"}.get(field)
            if retained:
                missing-=set(old.get(retained,[])) & set(facts.get(retained,[]))
            lost=sorted(missing)
            if lost:
                flag(rule,"lost-"+field,reason+"，核实替代路径 "+"、".join(lost[:3]))

        flags=set(m.get("facts",[]))
        if "nullOptional" in flags:
            flag("TYPE-003","null-optional","声明返回 Optional 却直接返回 null，核实缺失与失败契约")
        if "nullCollection" in flags:
            flag("BE-032","null-collection","集合或流返回 null，核对无结果与未提供的区分及调用方兼容性")
        if "sensitiveReturn" in flags:
            flag("SEC-008","sensitive-response","接口直接返回疑似敏感字段，核对最小披露与授权")
        if facts.get("endpoint") and facts.get("file") and not facts.get("authorization"):
            flag("SEC-015","file-permission","文件入口未见权限校验，核对文件归属与下载时的授权")
        if facts.get("outbound") and flags.intersection({"emptyCatch","catchSuccess"}):
            flag("BE-023","remote-swallowed","远端失败可能被吞掉，核对错误转换与降级契约")
        if old.get("contract") and old["contract"]!=facts.get("contract"):
            flag("API-020","contract-drift","请求映射、入参声明或返回类型改变，核对兼容策略、消费者和现行文档")
        if "getBody" in flags:
            flag("API-012","get-body","GET 使用请求体，核对客户端与网关兼容")
        if "httpRead" in flags and facts.get("write"):
            flag("API-012","read-write","GET 入口直接执行写操作，核对 HTTP 语义")
        if "uncheckedBody" in flags:
            flag("API-002","body-validation","请求体未见 Valid 或 Validated，核对实际校验入口与分组")
        if "scopeBypass" in flags:
            flag("SEC-006","scope-bypass","发现忽略租户或数据权限拦截的配置，核对授权依据与等价过滤")
        if "lostCause" in flags:
            flag("OBS-002","lost-cause","catch 新抛异常未直接携带原始原因，核对异常链和定位上下文")
        if "printStack" in flags:
            flag("BE-028","print-stack","直接打印异常堆栈，核对项目统一日志和异常入口")
        if "catchSuccess" in flags and facts.get("endpoint"):
            flag("BE-007","false-success","接口捕获异常后返回成功，核对错误契约")
        elif "catchSuccess" in flags:
            flag("OBS-004","success-on-error","捕获异常后返回成功，核对降级与错误传播")
        if "emptyCatch" in flags and not (facts.get("write") or facts.get("transaction")):
            flag("RUNTIME-011","silent-failure","空 catch 可能掩盖失败，核对恢复与可观测性")
        if facts.get("message") and not facts.get("dedup"):
            flag("ASYNC-004","message-dedup","消费路径未识别到幂等入口，核对下游去重、唯一键和失败重试")
        if facts.get("message") and flags.intersection({"emptyCatch","catchSuccess"}):
            flag("ASYNC-012","consumer-failure","消费失败可能被确认成功，核对确认、重投和终态")
        if exposed and entry["status"] not in ("guarded","late"):
            flag("SEC-004","access-boundary","存在缺失或未确认的权限路径，逐条核对 chains.entry 中的入口和守卫")
        if exposed and entry["status"]=="late":
            flag("SEC-004","late-authorization","鉴权前已访问数据或缓存，核对入口顺序和拒绝路径")
        if old.get("entryPolicy"):
            lost_policies=set(old["entryPolicy"])-set(facts.get("entryPolicy",[]))
            if lost_policies:
                surviving={token.split("|",1)[0] for token in facts.get("entryPolicy",[])}
                if not exposed or entry["status"]!="guarded" or any(t.split("|",1)[0] in surviving for t in lost_policies):
                    flag("SEC-005","entry-policy-changed","原调用路径上的授权消失或策略变化，核实所有调用方")
                else:
                    entry["removedCallers"]=sorted({t.split("|",1)[0] for t in lost_policies})
        if old.get("policy") and facts.get("policy") and old["policy"]!=facts["policy"]:
            flag("SEC-005","policy-changed","权限注解内容发生变化，核对业务动作和授权资源")
        if "floatingMoney" in flags:
            flag("BE-034","floating-money","金额形参使用浮点类型，核对精度及兼容性")
        if "emptyCatch" in flags and (facts.get("transaction") or facts.get("write")):
            areas.add("exception")
            flag("BE-011","swallowed-write","写入或事务路径存在空 catch，核实回滚和失败传播")
        if facts.get("write"):
            areas.add("transaction")
            writes=[c for c in calls[key] if c["target"].split("(",1)[0] in facts["write"]]
            repeated=any("loop" in c.get("facts",[]) for c in writes)
            if (len(writes)>1 or repeated) and not facts.get("transaction"):
                flag("DATA-005","multi-write","多次写入未见事务边界，核对上游事务、部分成功约定与恢复策略")
            if facts.get("cache") or (key[0],key[1],key[2].split("#")[0]) in cached_types:
                areas.add("cache-write")
                if not facts.get("eviction") and not set(m["annotations"]).intersection({"CachePut","CacheEvict","Caching"}):
                    flag("DATA-010","cache-write","同类存在缓存访问和数据写入，核实是否需要提交后失效或补偿")
        first_access=None
        guard_seen=False
        for call in calls[key]:
            name=call["target"].split("(",1)[0]
            if "rawLog" in call.get("facts",[]):
                flag("OBS-007","sensitive-log","日志直接使用疑似敏感值，核对现有脱敏入口、最小输出及异常路径",call)
            if not name:
                continue
            features=set(call.get("facts",[]))
            op=name.rsplit("#",1)[-1]
            if LOCAL_TIME.match(name) and call["target"].endswith("()"):
                flag("BE-033","local-time","直接依赖系统时钟或默认时区，核对项目时钟与业务时区",call)
            if "directSize" in features and PAGE.search(name) and DATA.search(name):
                if facts.get("endpoint"):
                    flag("API-017","page-input","列表接口直接把页大小交给查询层，核对最大值和非法输入",call)
                else:
                    flag("BE-018","page-input","直接向查询层传递页大小，核对是否复用了已有分页边界",call)
            if name=="java.util.Optional#get" and call["symbol"].startswith("<expression>."):
                flag("TYPE-003","optional-get","链式调用直接取 Optional 值，核实无结果的行为",call)
            if FILES.search(name) and "checkClose" in features:
                flag("BE-026","stream-close","打开流未见直接的 try 资源声明，核对关闭、移交与异常路径",call)
            if RAW_HTTP.match(name) and service:
                flag("BE-020","direct-http","业务入口直接调用 HTTP，核实项目客户端与错误转换边界",call)
            if "zeroTimeout" in features and (REMOTE.search(name) or name.startswith("java.net.")):
                flag("BE-038","zero-timeout","显式传入零超时，核对实际客户端是否无限等待",call)
            if REMOTE.search(name) and "loop" in features:
                flag("BE-039","loop-remote","循环内调用远端，核对批量上限、重试次数和幂等条件",call)
            if "scopeInput" in features and DATA.search(name):
                flag("SEC-001","scope-input","请求中的身份或组织字段直接用于数据访问，区分筛选条件与受信权限依据",call)
            if "implicitPool" in features and name.startswith("java.util.concurrent.CompletableFuture#"):
                flag("ASYNC-010","implicit-pool","异步任务未传受控执行器，核对并发容量与拒绝策略",call)
            if facts.get("async_task") and op=="get" and "noFilter" in features and name.startswith("java.util.concurrent."):
                if re.search(r"(Future|FutureTask)#get$",name):
                    flag("ASYNC-007","future-timeout","等待异步结果未传超时，核对外层取消或终止机制",call)
            if "selfTransaction" in features:
                areas.add("proxy")
                flag("BE-010","self-transaction","同类直接调用事务方法，核对代理与事务是否实际生效",call)
            if "tenantInput" in features:
                flag("SEC-006","tenant-input","租户参数来自请求形态的表达式，核对受信上下文与授权",call)
            if DATA.search(name):
                if "loop" in features or any(re.search(r"#(forEach|map|flatMap)$",p) for p in call["enclosingCalls"]):
                    areas.add("volume")
                    flag("RUNTIME-018","loop-db","循环或流操作中调用数据访问方法，核对 N+1 与批量边界",call)
                if "ignoredResult" in features and WRITE.match(op):
                    flag("DATA-004","ignored-write","未使用写入返回值，核对零行、冲突或失败处理",call)
                if re.fullmatch(r"findAll|selectList|list|selectAll|queryAll",op,re.I) and "noFilter" in features:
                    areas.add("volume")
                    flag("BE-018","unbounded-read","全量查询未见条件，核对分页、数据上限和权限范围",call)
                if re.search(r"updateStatus|changeState|setStatus",op,re.I) and call["target"].count(",")<2:
                    flag("DATA-007","state-conflict","状态更新参数未见独立的旧状态或版本，核对条件更新及并发冲突",call)
            if call.get("literalTenantSlots"):
                flag("SEC-006","literal-tenant","租户形参传入固定值，核对受信上下文与跨租户隔离",call)
            if GUARD.search(name):
                if "ignoredResult" in features and "booleanCheck" in features:
                    flag("SEC-005","ignored-access","未使用权限判断返回值，核对无权请求是否被拒绝",call)
                if first_access and not guard_seen and not exposed:
                    flag("SEC-004","late-authorization","数据或缓存访问出现在鉴权前，核实拒绝路径",first_access)
                guard_seen=True
            if DATA.search(name) or CACHE.search(name):
                first_access=first_access or call
            if CACHE.search(name):
                operation=name.rsplit("#",1)[-1]
                parents=call["enclosingCalls"]
                if INVALIDATE.match(operation) and "oncommit" not in operation.lower() and "aftercommit" not in operation.lower():
                    in_tx=any(TX.search(parent) for parent in parents) or "@Transactional" in facts.get("transaction",[])
                    if in_tx and not any("aftercommit" in p.lower() for p in parents):
                        flag("DATA-010","early-eviction","事务内发现直接失效调用，核实提交时机与回滚行为",call)
                if ("RedisUtils#" in name or "RedisTemplate#" in name) and facts.get("database"):
                    flag("DATA-020","raw-cache","业务访问同时直连 Redis，核对是否绕过现有缓存封装",call)

    routes=CATALOG["routes"](areas)
    return dict(routes=routes,methods=evidence,findings=findings,chains=traces,unchangedExports=unchanged_exports,
                status="review" if findings else ("static-only" if routes else "no-match"))
