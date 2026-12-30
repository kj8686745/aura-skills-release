# 后端开发技能使用说明

## 日常直接说需求

直接提出“给订单详情加缓存，兼容原来的权限与异常行为”。助手先确认目标模块归属，再读取技能并核实[实现选择与复用](references/实现决策.md)。不用在需求里点名技能，也不用在各个项目添加配置。

### Codex 存量项目接入（每个用户环境一次）

安装技能后，在技能目录用 PowerShell 7 运行第一行。只有需要启用入口且获授权时才运行第二行。每台机器的每个 Codex 用户环境只需设置一次。

```powershell
./scripts/manage-codex-entry.ps1 -Mode Check
./scripts/manage-codex-entry.ps1 -Mode Install
```

检查结果中的 `status` 表示用户入口状态。`versionTools` 独立检查配套文件。返回 `present` 仅说明文件存在。返回 `incomplete` 时查看 `missingVersionFiles`。仍可做需求开发、工具复用检查和测试。需要提交、提测或构建时，先从团队获准渠道补齐同级目录中的 `aura-version-development`，重新核实交付条件。无需给业务仓添加配置。

- 脚本在 `$CODEX_HOME/AGENTS.md`（默认 `~/.codex/AGENTS.md`）维护一段可移除的说明。重复安装不写入，替换已有文件时返回备份路径。运行 `./scripts/manage-codex-entry.ps1 -Mode Remove` 只撤销这段说明。已有非空 `AGENTS.override.md` 会返回 `shadowed`，不覆盖用户指令。
- 新开会话，直接描述业务需求。即使仓库没有自己的 AGENTS.md，也可通过已有项目说明、Java 包名或构建依赖确认 AURA 归属。仅凭 Spring、Java 或目录名无法确认时，沿用项目约定。纯前端、只读咨询和技能维护不进入后端流程。返回 `outdated` 时可用 Install 就地更新旧版受管段，人工修改过的内容不会覆盖。
- 验收时看首次改动前是否读取本技能、是否核实同模块已有方法，以及改动后是否完成适用检查。脚本返回 `installed` 仅说明入口已写入。项目更具体的指令仍然优先，日常研发不改项目入口。

### 怎样看一次研发结果

| 使用者关心的问题 | 核实依据 |
| --- | --- |
| 哪些功能改了，复用了什么 | 说明实际业务方法和调用路径，例如订单详情通过现有缓存封装读取，未改租户校验 |
| 代码检查是否通过 | 查看 `development.decision`，核对 `reuseCoverage.uncovered` 中的文件和 `uncoveredMethods` 中的方法 |
| 功能是否符合预期 | 单列实际执行的测试、失败路径和未测环境。静态检查无法确认运行结果 |
| 是否可提交或打包 | 查看 `versionReview` 和总结果 `decision`，再执行相应阶段的版本技能检查 |

例如，研发静态检查为 `checked`，但 `versionReview.reasonCode` 为 `missing-version-tool`，总结果仍为 `unverified`，退出码仍为 2。此时报告已经验证的开发结果和缺少的版本工具即可。若为 `version-tool-error`，先查执行异常。

### 规范自动匹配与验证

使用者直接描述业务目标即可。比如“给订单详情加 60 秒缓存，缓存断线时改名成功，恢复后第一次读取也要看到新值”。助手在日常索引、改前绑定和交付检查中依次完成以下动作，无需额外项目配置。

1. **定位条款。** 用需求关键词和目标文件查索引，查看 `standards.routes` 中的条款编号、来源文件和行为验证要求。按实际调用和需求核对适用性。无命中时仍按任务路由查证。
2. **保留改前证据。** 绑定时自动记录选定文件的鉴权、事务、租户参数位置及失效调用等信号，和方法摘要一起保存在计划中。即使显式规则只绑定了 DAO，交付时也会对照已识别的保护措施。旧记录缺少这些信号时从编辑前版本补查。
3. **处理差异。** 查看交付结果的 `standardReview.findings`。按文件、行号、方法和规则编号确认原因。确实遗漏时修复并重跑。合法替换需核对新入口的行为，保留原有发现和补充证据。存在待核实差异时不保存为已匹配计划。
4. **执行测试。** 根据 `standardReview.routes` 的验证目标和 `requiredCases` 的编号，选择现有测试并检查其断言。由助手从项目确定命令和映射，不要求使用者登记。缺少测试环境时说明具体影响。

| 场景 | 静态检查能提示的情况 | 仍需验证 |
| --- | --- | --- |
| 权限 | 新增接口或公开服务读写未见鉴权、权限注解变化、忽略 canRead 等判断、先读后鉴权 | 无权读取命中缓存的资源、无权写入 |
| 租户 | 租户实参位置变化、租户值固定或来自疑似请求参数 | 相同资源 ID 在两个租户间互不影响 |
| 事务 | 事务注解或调用消失、写操作移出事务回调、多写未见事务、事务自调用、写路径空 catch | 写失败、回滚和提交后副作用 |
| 缓存 | 失效入口丢失、事务内直接删除、数据访问旁路直连 Redis | 命中、过期、缓存故障、恢复首读 |
| 数据库 | 循环查库、无条件全量查询、未消费写入结果、状态更新可能缺少旧值、SQL 替换和分页风险 | 实际方言、并发冲突、影响行、查询次数与执行计划 |
| 金额、文件和批量 | 浮点金额形参、整流读取、批量结果线索 | 舍入累积、超限与失败清理、部分成功 |

`static-only` 仅说明静态匹配完成。`review` 有具体发现，`no-match` 未匹配上述规则，`not-indexed` 缺少方法索引。方法名、形参名和源码顺序是线索，代理拦截器、条件分支、异步回调及运行时配置仍可能改变实际行为。缺少可解析的依赖时，结合索引警告补查。不要把静态结论作为已执行测试的证明。

从技能目录执行 `python -I -B -X utf8 ./scripts/standard-catalog.py --list` 可查看来源、行号、场景和检查脚本。清单校验每份快照的摘要。没有编号标题的范例和指南按参考资料列出。Java 显式类型、普通类两条补充规范单列在 `supplemental`。

| 清单分类 | 执行范围 |
| --- | --- |
| candidate | 日常检查可定位特定风险，仍需核实上下文 |
| conditional | 指定接口、初始化、数据库模块或版本交付等专项入口才检查部分要求 |
| scenario | 生成需要验证的场景，尚无直接识别违规的静态检查 |
| manual | 由助手阅读条款、检查实现和补充测试，尚无专用自动检查 |

### 重点场景

| 日常需求 | 自动检查线索 | 由助手查证和实测 |
| --- | --- | --- |
| 改接口入参、返回或 HTTP 路径 | 对比同一方法的控制器前缀、请求映射、形参声明与返回类型摘要，提示 GET 请求体、直接写库和缺失参数校验 | 核对接口盘点与现行文档、旧客户端、错误码和校验分组。DTO 内部字段及间接调用另查 |
| 限制可见范围 | 受信范围入口消失、忽略租户拦截、请求身份或组织字段直接传入 DAO | 确认业务筛选与授权的区别，用同 ID 不同租户或组织验证拒绝路径 |
| 修复错误处理 | 空 catch、直接打印、包装异常未带原始原因、失败后返回成功 | 验证调用方收到的错误、重试行为和内部原因链。合法降级另附证据 |
| 改表和升级脚本 | DDL、常用迁移目录、非空列与同分支全量增量覆盖 | 同时选择本次关联文件。团队目录按 deploy/分支/db/full 与 incremental 配对，历史快照不参与配对。其他工具遵守项目真实入口。用隔离数据库比较空库安装、前版升级及恢复 |
| 消息重投或异步执行 | 消费入口消失、未见幂等调用、吞掉消费失败、默认执行池、无期限等待 | 从同模块真实消费者找去重、授权、事务和错误处理入口，覆盖跨租户同键、并发重复、失败重投、终态、超时与拒绝 |

仅在代码可解析时对照已识别的调用和注解。自定义注解、委托实现、数据库唯一约束、框架全局校验和上游授权应沿调用链核实。路由命中多个来源时逐个查看 sources。已存在的测试脚本若输出逐项证据，直接复用。行为测试不得用空操作或固定成功输出冒充。

### 静态判定

| 结果 | 处理 |
| --- | --- |
| failed | 检查执行失败、行为失败或有确定的新违规。查 error、behavior 和 changeReview 中的 failed，修正后用原计划重验 |
| review | 存在需复核的候选。逐条说明依据，不能通过修改无关旧接口、删测试或重新绑定成品消除提示 |
| unverified | 缺少适用的绑定、契约、行为或版本证据，补齐后重验 |
| checked | 本次要求的检查已通过。原始扫描仍可包含 historical，未要求实测时必须单独报告行为状态 |

自动区分需要完整改前计划。按同一路径、声明所属签名与内容指纹匹配。新增或修改的 var、record 需要改用显式类型和普通类。未受影响的原有声明、无关接口的响应签名、参数绑定疑点和表格导出提示可保留为 historical。改动接口、下游逻辑或权限后重新核实。原始扫描保留候选及待核实项；按 changeReview 的分类计数，不重复相加。行号、Git 差异或单次测试通过均不能单独免除复核。SQL、敏感信息、权限和其他未分类风险继续独立检查。旧计划缺指纹时从改前源码重新取得证据。

### 接口兼容与导出

改前绑定接口，开发后读取 `httpReview` 和 `changeReview.items`。核对映射、响应协议、参数位置、必填和默认值、模型及下游变化。签名或导出协议变化要核对旧客户端并同步文档。映射消失、方法签名迁移或模型文件变化先复核。接口方法重命名也可能需要人工关联旧入口。

| 信号 | 操作与证据 |
| --- | --- |
| raw-r | 旧 AURA R.ok 入口保持响应和载荷调用形态时，用 contract 检查实际 JSON 包装、字段、成功与失败语义。不可凭返回类型推断全局包装生效 |
| inferred | 用真实 MVC 请求验证分页、筛选、数组、缺省值和无效输入。无明确参数名时核对目标编译产物的参数名和框架解析器。需要 http-binding 时用 MockMvc 或等价 HTTP 测试，直接调方法不计 |
| excel | 核对 ResponseExcel 和表头、行模型、编码及响应。contract 验证协议，file-limit 验证文件边界。实体列的公开范围另行复核。不能为消除提示强行改成 JSON |
| queryLimit | unknown 继续核对全量查询、游标或分批实现。数字只表示检测到查询末尾字面 LIMIT。export-boundary 要实测业务上限、超限拒绝或续传及查询端边界，export-file 验证单文件规模、分片和资源上限。仅过滤 ID、内存截取、少量样本回读都不算限流证据。禁止擅自添加上限截断数据 |

按 requiredCases 补齐当次真实测试，选入并审阅对应 Java 测试，再传入行为命令。只在断言成功后由测试输出场景标记，或映射到独立 JUnit 用例。不可手写模拟通过。多个入口不得共享一份泛化证据，按入口独立验证。verified 表示该项已有本次证据，仍需看综合判定。自定义解析器、动态 SQL、全局响应增强和跨模块模型有静态盲区，证据不足保留复核。

### 导出能力与交付检查

1. 查实际依赖。对目标生产文件执行 `inspect-reuse.ps1 -Index -Query '导出 流式 分批 分片 白名单'`。按模块读 `capabilities[].exports`。responseExcel 与 monitor 是依赖来源，facades 是沿已解析调用找到的项目入口，factories 给出实际组件签名和 referencePath，pageCandidates 提供查询线索。检查调用点、签名和可访问性。missing 表示该模块尚未解析到能力，conflicts 表示存在同名源码，勿借用其他模块或缓存版本。不能把本机有 JAR 作为项目已接入的证明。
2. 选择路径。沿用项目已有的权限、任务、分页和存储入口。小结果用已存在的 ResponseExcel 及有界查询。单文件选择 StreamingExcelExport 或动态列表头工厂，超出单文件则优先 PartitionedStreamingExcelExport。保持一个任务和一份结果，明确查询批次、总量、单文件行数、分片数和文件大小。先核对当前版本的 Config 构造参数。不要将示例值作为业务上限。
3. 改前绑定。已有调用用 call。新使用的公开方法从 factories 或项目候选取精确 declaration、referencePath，保留泛型和重载。每个新增或变更的业务方法都要核实，分页回调要绑定实际查询使用的 API。按稳定唯一键排序，透传 offset 和 limit，验证尾页、跨页连续、权限、租户与取消。严禁先读全量再截取或用假分页。
4. 限定字段。优先独立导出模型和显式列。存量接口确认注解版本实际支持时可使用 include 正向选择。排除少数敏感列不能替代允许清单。字段名要和行模型一致；动态列同时核对表头、授权、顺序与映射。列发生变化需评估旧客户端，不放宽接口契约检查。
5. 用原计划验证。先看 `standards.exports` 和 `exportReview` 的 kind、limits、columns、gaps、bound 和 cases。factory-source 核实际构件，page-forwarding 核分页参数，full-read 查全量读取，capacity 或 part-capacity 核容量，column-policy 查列。静态信号只作线索。多个流式导出除通用用例外，还须按每个 entryCase 分别验证实际文件和数据，名称冲突或未区分入口时保留复核。缺失测试、未审阅断言、依赖冲突、动态配置未证实都不能自动认定通过。

| 用例 | 本次实际断言 |
| --- | --- |
| export-columns | 回读工作簿，对照允许清单逐列核表头、值和顺序，用哨兵验证敏感值未写出 |
| export-batch | 记录每批真实查询的位置与数量，核对尾批及连续性 |
| export-boundary | 0、边界、超限，核对拒绝或受控续传，不能丢行 |
| export-file | 单文件规模、流关闭及失败清理 |
| export-parts | 打开每个 ZIP 条目，验证命名、数量、单文件行数及跨片无重漏 |

继续执行交付检查列出的其他用例。逐项审阅测试源码并按行为验证章节接入，实际断言成功后才能报告。脚本不能确认用户是否授权这些列、生产任务是否生效或真实容量是否足够。

## 权限路径

1. 沿用日常索引与交付命令。按当前方法签名查改前 `standards.chains`、改后 `standardReview.chains` 的 `entry`。每条路径给出入口、文件行号、实际检查位置和调用顺序。先核对全部可见调用方，再看下游读写。注解只记录类型和策略指纹。保留原本能工作的鉴权实现，迁移权限框架需要明确的需求和兼容证明。
2. 例如列表先通过私有方法校验查看权限，再读可见记录，最后用布尔判断筛选操作。入口的拒绝检查保护读取，动作过滤只决定允许显示的操作。测试分别覆盖无查看权、有查看权但无操作权和有操作权。校验拒绝时受保护的服务调用为零。必须先读才能判断资源归属时，核对租户范围、可见性和拒绝时的返回契约。
3. `guarded` 表示已解析路径上观察到前置检查。仍须验证代理实际生效、权限值对应动作，以及被拒绝时不进入受保护业务。`missing` 无前置证据，`partial` 仅部分入口有证据，`late` 先访问再鉴权，`incomplete` 有未能展开的路径。后四种状态应保留复核，不能用一个受保护入口替其他入口背书。
4. 分支内检查、被捕获的异常、忽略布尔返回值和异步任务不能单独证明入口安全。普通返回空值、404 或租户参数绑定也不能替代权限检查。发现提示时比较正式路由、业务服务与权限助手的改前依据。出现旧 JAR 读取警告时，以项目可用 JDK 编译并复核受影响调用。
5. 仅追溯同一解析模块中已绑定的直接调用。上游搜索每个业务方法最多 7 层、160 个状态，展示前 24 条路径，超过可分析范围保留提示。接口多实现、反射、跨服务、动态表达式及网关策略还需核对实际配置和集成测试。无权请求、数据边界和契约各自需要对应断言，测试缺少可识别证据时补针对性测试，不补打印标记冒充验证。

## 跨方法调用链

沿用索引、改前绑定和交付命令。助手先按本次业务方法筛选 `standards.chains`。查询关键词只筛选候选，不截掉解析下游需要的源码。每条 effects 记录由入口到实际调用的签名路径 via、位置和观察到的保护措施。私有方法可以沿链分析，不能作为跨类复用接口。readSites 是重复出现的静态访问位置数，条件分支、短路与循环会改变实际次数。应使用项目测试、SQL 计数或可计数的依赖替身复现。

1. 比较同一模块内的完整方法签名和参数位置，沿用现有可见性校验、事务和缓存入口。复用计划仍要明确绑定调用方的方法，禁止用其他方法中的同名调用代替。无法从源码直接绑定的私有实现保留在路径中。
2. 用原计划执行交付检查。核对下游鉴权丢失、先读后鉴权、租户实参变化、写操作失去事务和缓存提前失效。新建或拆分方法都要核实改前参考来源。无关未改方法不应扩大实测用例。baseline-match 表示已按改前证据归入历史提示，仍保留在扫描记录里。下游 require 等携带 401、403 或 404 的拒绝路径触发 denied 验证，不能据此认定查询前已鉴权。
3. MyBatis 注解常量 SQL 中的租户参数绑定会触发 isolation，绑定消失需复核，仍需实测实际过滤范围。动态 SQL 和 XML 需单独核对。
4. 核实 limits。每个入口最多展开 7 层源码调用、640 个调用点，展示最多 48 条效果路径。递归停止展开。接口动态实现、异步回调、代理、缺失依赖和条件路径不能证明运行时顺序。补查具体实现与真实行为。旧计划缺少链路证据时回到改前版本重新绑定，不用成品替代基线。

### 日常工具与反例

直接描述问题即可，例如“列表页大小传负数会报错，和其他列表保持一致”。助手用目标文件查索引，先读同业务方法和相邻调用示例，再核对候选的签名和实际依赖。索引中的 `delegates` 是直接调用，`chains` 按“已有入口 → 项目适配器 → 命中方法”列出已解析的两层路径。只把实际要调用的方法绑定到当前业务方法，按需检查禁止的旁路调用。推荐分数和名称不能证明语义等价。反射、动态分派及跨进程调用需实测。

| 需求 | 首先核实的项目能力 | 行为反例 |
| --- | --- | --- |
| 分页 | 分页参数归一化、上限、排序和原查询封装 | `page-boundary` 负数、零、超限、尾页和稳定顺序 |
| 缺失值 | Optional 和空集合返回约定、既有转换方法 | `missing-value` 缺失、无结果、合法零值 |
| 日志与返回脱敏 | 同用途日志入口和项目脱敏策略 | `redaction` 短值、异常路径以及原值不出现在日志与响应 |
| 业务日期 | 已有业务时钟、配置时区、日期边界 | `time-zone` 固定瞬时，跨日并改变 JVM 默认时区 |
| 文件 | 授权、受控存储与流生命周期 | `file-limit` 超限、失败关流与权限 |
| 远程调用 | 既有客户端、超时配置和失败转换 | `remote-failure` 超时、拒绝、重试上限及写入副作用 |

检查只识别部分静态形态。例如页大小可能在上游已校验，流可能由下游负责关闭，日志可能先经过项目脱敏组件。查证实际调用并保留测试证据。不要为消除提示改名、删日志或把服务器默认时区写成固定值。

### 行为验证

先做一次静态检查。即使新方法没有旧实现，交付时也按可识别的业务入口和调用检查。`standardReview.requiredCases` 是本次要验证的场景编号。对每项核对测试是否真的覆盖目标。若多个目标共用一个编号，要覆盖全部适用的断言。按项目已有测试命令在仓库根目录运行，使用能够重新编译本次改动的测试流程。

例如订单详情从 DAO 读取前检查权限，本次要求 `denied` 和 `data-boundary`。用实际测试进程生成的 JUnit XML 中的 `classname#name` 映射。下面的路径、命令和测试名由助手从项目读取并替换。

```powershell
$verify = @{
    ProjectPath = $repo
    ModulePath = 'service'
    FilePath = @('service/src/main/java/demo/OrderService.java')
    ApiChange = 'Unchanged'
    ReusePlan = $before.plan
    RequireMethodMatch = $true
    RequireBehavior = $true
    BehaviorCommand = @('mvn','-pl','service','-Dtest=OrderServiceTest','test')
    JUnitPath = @('service/target/surefire-reports/TEST-demo.OrderServiceTest.xml')
    CaseMap = @{
        'denied' = 'demo.OrderServiceTest#rejectBeforeRead'
        'data-boundary' = 'demo.OrderServiceTest#lookupAndMissing'
    }
}
./scripts/check-backend-delivery.ps1 @verify -Json
```

- 命令按参数数组显式传入，超时 600 秒。只运行授权范围内已核实的本地测试。JUnit 报告路径须为仓库内相对路径，所有指定报告都应由本次测试更新。测试标识必须唯一，参数化或重名测试先核对真实报告。
- 已有断言脚本可省略 JUnitPath 和 CaseMap，在真实断言结束后输出单独一行 `AURA-CASE denied PASS`，失败或跳过用 `FAIL` 或 `SKIP`。每个要求的场景恰好一次。不要用单独打印标记的命令充当验证。工具核对执行结果，断言的有效性和测试对当前构建的覆盖仍由助手审查。
- 查看 `standardReview.behavior.status`。未运行是 `not-run`，检查范围为空、证据缺失、跳过、重复或旧报告不能通过。命令失败、断言失败或源文件在执行期间改变为 `failed`。仅当所有要求均有本轮证据才为 `passed`。检查 `pending`、`failed`、`skipped` 和静态发现，逐项补齐。命令原始输出不进入 JSON。
- 静态调用保持兼容。传入 `-RequireBehavior` 或测试命令后，缺证据会使原本通过的检查返回 2，失败返回 1，测试通过也保留已有复核项。未匹配场景的任务按实际风险另跑测试并说明。后续提交与打包重新检查对应代码范围，不能沿用上次行为结论。

### 同时交付生产与测试代码

在上一例中，若本次还修改了单元测试，助手应先逐个读取改动的断言，确认命令确实执行了这些测试，再将下列两行加入调用前。不要把所有发现的测试文件自动填入。

```powershell
$verify.FilePath += 'service/src/test/java/demo/OrderServiceTest.java'
$verify.ReviewedTestPath = @('service/src/test/java/demo/OrderServiceTest.java')
```

`reviewedTests` 记录助手已核对的文件，人工核对不证明执行。只有逐项行为证据同时通过，才解除对应文件的测试复核提示。漏列的测试、冲突、未支持文件、缺失用例、失败行及其他静态问题继续保留。此记录不作为跨会话已通过凭据。

### 首次接入已有能力

新服务没有调用样例时，先用 `-Index` 查看现有方法的 `kind`、`path`、`caller` 和 `target`。从现有源码声明提取完整限定签名，保留适用版本、权限与事务依据。下例作为下一节 `$rules` 的另一种写法，由助手按项目替换。

```powershell
$rules = @(
    @{path="$src/DeviceService.java"; caller='demo.DeviceService#get(long)'
      referencePath="$src/Contracts.java"; declaration='demo.Access#requireReader()'}
    @{path="$src/DeviceService.java"; caller='demo.DeviceService#get(long)'
      referencePath="$src/Contracts.java"; declaration='demo.DeviceMapper#find(long,long)'}
)
```

用 `-Bind $rules` 生成改前计划。若存在写操作，另列每个写入口的鉴权和调用。declaration 只用于经核实可用的现有方法或接口声明，不能与 call 混用。排除废弃、私有或目标不唯一的声明。改后必须从目标业务方法找到匹配调用，编译和正反用例另验。

新建项目时 `prepare-backend-project.ps1 -IncludeProjectEntry` 在新建的项目 README 写入通用研发入口说明。已有文件保持原样。仅在获准维护既有项目入口时，按项目实际范围加入同类说明。宿主只展示名称与路径时，不应假设所有会话都看到了技能描述。

### 核对选中的实现

统一研发能力索引由技能调用，无需在业务仓安装脚本、登记依赖或维护清单。PowerShell 7、Python 3.11+ 和完整 JDK 17+。用目标项目的仓库根和相对路径。一次查一个业务动作，也可合并多个关键词。

```powershell
$i = ./scripts/inspect-reuse.ps1 -ProjectPath $repo -FilePath $order -Index -Query '缓存 失效' -Json | ConvertFrom-Json
$i.unresolved
$i.capabilities | ForEach-Object { $_.dependencies; $_.warnings; $_.candidates }
$i.evidence | Where-Object kind -eq method | Format-Table path,caller
# $chosen 是核实后的候选，$caller 是待修改方法的 caller。禁止按排名盲选第一项。
$rule = @{path=$order; caller=$caller; referencePath=$chosen.referencePath; declaration=$chosen.target}
$before = ./scripts/inspect-reuse.ps1 -ProjectPath $repo -FilePath $order -Bind $rule -Json | ConvertFrom-Json
```

- 项目声明给出源码行号，二进制公开声明用 `jar:组:构件:版本` 标识，行号 0。examples 只列部分真实调用，uses 为已解析调用数。delegates 展示候选方法直接调用的匹配入口。即使名称完全不同，也要先核对在用封装，避免绕过项目逻辑。查询按词匹配，默认每模块 15 项，可用 `-Limit 50`，省略 Query 查看完整 evidence。
- 从最近模块的 src/main/java 起查，沿 Maven 父 POM、属性、BOM、模块和本地缓存中的编译依赖解析。枚举直接依赖和传递依赖中的 net.fxft 类型。Gradle 只读部分显式声明。不下载、不执行构建或注解处理器。动态版本、定制源集、激活 profile、缺包、超出扫描上限等按实际构建补验，警告不能当成没有现成能力的证据。
- 绑定后检查 `$before.plan`，沿用下例的交付命令。对多个方法将规则合在一次 Bind 内。不要在用户项目写索引或计划。


以下示例演示保留订单详情查询，并接入相邻商品服务已验证的缓存方法。路径、签名来自项目实际索引。先检查两者的租户隔离、失效和故障语义是否一致，若普通缓存无法满足恢复要求，应另找具备补偿能力的适配器。详情和写入分别绑定，不能用一处命中替代另一处。

```powershell
# 在技能目录运行。$repo 是目标仓库根目录，按实际代码选择模块与文件。
$src = 'service/src/main/java/demo'
$order = "$src/OrderService.java"
$product = "$src/ProductService.java"
$scope = @{ProjectPath=$repo; ModulePath='service'; Json=$true}
# 只纳入相关业务文件、声明源码与版本依据。大型工程避免全仓分析。
$inputs = @($order,$product,"$src/Contracts.java")
$index = ./scripts/inspect-reuse.ps1 @scope -FilePath $inputs -Index | ConvertFrom-Json
$index.evidence | Where-Object kind -eq call | Format-Table path,line,caller,symbol,receiverType,target,deprecated
# 改前。默认以目标方法的原调用为参照，新增路径显式指定参考来源。
$rules = @(
    @{path=$order; caller='demo.OrderService#detail(long)'; call='dao.read'}
    @{path=$order; caller='demo.OrderService#detail(long)'; call='QueryCache.load'
      referencePath=$product; reference='demo.ProductService#label(long,Supplier<String>)'; avoid=@('RedisUtils.get')}
    @{path=$order; caller='demo.OrderService#rename(long,String)'; call='dao.rename'}
)
$before = ./scripts/inspect-reuse.ps1 @scope -FilePath $inputs -Bind $rules | ConvertFrom-Json
if ($before.status -ne 'inspected' -or !$before.plan) { throw ($before.unresolved.reason -join ' / ') }
# 完成业务修改后复用原计划。API 变化时另传文档与路由参数。
$after = ./scripts/check-backend-delivery.ps1 @scope -FilePath $order -ApiChange Unchanged -ReusePlan $before.plan -RequireMethodMatch -RememberPlan | ConvertFrom-Json
$after.decision
$after.reuse.unresolved
$after.reuse.evidence | Where-Object expected | Format-Table path,line,caller,target
```

跨命令进程时把 `$before.plan` 以 `ConvertTo-Json -Depth 10` 保存到会话专用临时目录，随后用 `Get-Content -Raw` 和 `ConvertFrom-Json` 读取。勿写入业务仓或把计划当作可信审批。改前索引可在同一任务内复用。计划绑定项目根和原始来源，所选非目标源码及构建声明变更后须复核。自动核对已解析构建声明、所用 JAR 与选定参考源码的指纹，未解析依赖、分支切换及运行配置由助手另核。

| 输出 | 能判断什么 | 后续处理 |
| --- | --- | --- |
| `index-only` / `prepared` | 索引或改前依据已生成 | 排除废弃、语义不符的候选。遇到重载在 call 传完整 target |
| `method-matched` | 绑定的业务调用命中预期声明，未发现同文件新增或修改的未绑定方法 | 另测权限、事务顺序、异常与真实执行 |
| `incomplete` | 同文件仍有方法缺少复用证据，未保存本轮计划 | 按 `uncoveredMethods` 给出的文件、行号和签名回查改前版本，合并完整规则后重新验证 |
| `file-syntax-only` | 单生产文件的 `-ExpectedCall 'dao.read'` 仅按接收者拼写匹配 | 旧命令兼容。多个生产文件不接受无调用方预期 |
| `discovery-only` / `pending` | 只有线索或复用待核 | 高风险路径用计划或人工证据。发现常见公共调用却没有依据时保留未验证 |

JDK 17+ 分析目标模块及可定位依赖，按声明解析接收者、重载、静态导入与 Lambda 内调用，不运行项目、编译插件或注解处理器。缺少依赖声明时 target 可能为空，不能据此判定能力不存在。轻量检索用 `-Symbol OrderCache,OrderKeys`，没有 JDK 时对照源码、有效依赖与测试。方法引用、动态代理、间接调用和可达性均需独立验证。无可复用能力时说明检索范围、缺口和最小新增依据。

绑定时保存目标文件中有方法体的方法签名及语法树摘要。验证时逐个比对，忽略普通注释和排版。旧记录缺少摘要时，未绑定的方法需补核。删除、仅修改导入、类字段、抽象声明等仍须结合 Git 差异复查。`-RememberPlan` 自动要求方法级验证，未覆盖的方法不会写入跨会话记录。

交付候选的 `lineOrigin` 按工作区相对 HEAD 标记。changed 表示命中变更行，outside-hunk 表示未命中变更行，unknown 表示缺少可比基线。标记不改变检查结论，不能用来认定问题归属。跨行规则结合完整调用链复核。

实体生成前核对主键、审计字段、父类和映射。仅在确定独立声明合理时显式选择 Standalone，不能照搬命令示例作为技术决定。

### 业务示例

| 你可以这样说 | 技能默认处理 |
| --- | --- |
| “这个分页总数为什么对不上？先别改。” | 追主表和关联查询，解释计数口径和证据，不执行改码流程 |
| “修正这个类的注释。” | 比对实现和注释，复核无行为变化，不跑整模块检查 |
| “给用户查询增加手机号筛选。” | 查相邻筛选项、参数绑定、权限和查询；验证不传、有效及无匹配。接口有变化同步现行文档 |
| “修复 1.0.1 重试生成两条待办。” | 核对 deploy-1.0.1，复现重试，检查既有唯一约束和幂等处理，区分顺序重试与并发证明，复测后再由 main 合入 |
| “已有表新增字段，兼容旧实例。” | 查迁移工具和历史起点，维护全量与增量，验证旧实例读写、默认值及分批回填。未授权不对真实环境执行 |

输出先说明用户能观察到的变化，再说实际验证与剩余风险。不要把选路、文件盘点和整套规则清单交给用户填写。

## 其他场景

直接描述业务目标即可。例如“修复 1.0.1 提测的重复待办，检查历史数据兼容”。改前自动核对目标版本分支，改后在交付检查的 `versionReview` 中查看分支、变化范围和待核实项。后端静态检查成功不代表版本问题已解决。

> 优化设备按标签筛选的分页查询：明确主记录分页、可信数据范围和总数口径，使用现有 Mapper/XML 实现；只检查本次 SQL，不逐设备查标签，不把静态检查写成性能通过。

> 为已有表增加字段并迁移历史数据：沿用现有迁移工具，核对旧实例兼容、分批回填、校验、约束收紧及恢复；不重新生成整个模块，不擅自连接真实数据库。

安装本技能完整目录后，可直接描述 AURA 后端业务需求，或显式调用 `$aura-base-backend-development`。数据库、事务、Entity、Mapper、SQL 和迁移属于本技能的后端数据库模块；基础编码与七类框架能力的使用资料已在同一包内，不必分别指定数据库或能力技能。

> 使用 $aura-base-backend-development 初始化一个 Java 21 + Spring Boot 后端项目，先确认真实 BOM 和构建版本，再建立最小工程结构、启动入口、README/docs 和基础能力接入，不创建前端或空业务目录。

> 使用 $aura-base-backend-development 研读指定后端模块，说明它做了什么、主要类各自职责和关键流程，在模块 docs 中提供带源码导航的接手说明。扫描摘要只作定位依据；不改业务代码，不扩大为全项目规范审查。

> 使用 $aura-base-backend-development 为指定模块补充类级和关键逻辑注释：读取真实方法和必要调用链后直接在授权范围内写回，说明业务边界和关键分支原因，不改业务逻辑；批量插入可使用注释计划脚本。

> 使用 $aura-base-backend-development 实现设备管理模块的查询和状态变更，复用当前数据访问、用户及租户能力，核对权限、事务和失败结果。

> 使用 $aura-base-backend-development 为设备模块新增数据库表、Entity、Mapper、分页查询和事务写入；先按数据库操作与事务路由盘点真实依赖、迁移入口和数据范围，再实现并验证正常读写与失败回滚。

> 使用 $aura-base-backend-development 为设备详情增加缓存，先明确键前缀、租户范围、TTL、数据库事实来源、缓存 miss 回源、缓存不可用降级和提交后失效，再生成缓存契约常量并实现适配器。

> 使用 $aura-base-backend-development 为导入任务接入文件存储与 Socket.IO 进度通知，先核对项目框架版本、认证方式、namespace 和部署实例数，再实现实际支持的能力。

> 使用 $aura-base-backend-development 实现设备查询对外 API，先按 API 边界与网关路由区分内部/对外，核对 `/openapi`、`@PlatfomApi`、HMAC 和自动收录；响应和分页仍与内部保持统一，同步设备模块接口文档。

内部接口不添加 `@PlatfomApi`，不因未使用 `/openapi` 被判错；对外 OpenAPI 必须核对公开路径、平台登记、网关最终路径、公开 DTO、签名认证和 SDK/文档交付。边界无法确认时只保留未证实，不猜测。

说明项目位置、需求和已有契约即可；依赖与配置能够从项目查到时不必重复填写。技能先选规范和能力模块，再读取所需示例，不加载所有资料。

上下文预算：默认只加载本技能、一个任务路由和一个命中条款；不把来源 JSON、完整规范矩阵或全部能力资料带入会话。详细脚本结果写入临时目录后，用 `select-json-summary.ps1` 提取计数和命中项；普通 CRUD 不同时加载接口或审查技能。

只需规范审查时使用 `aura-backend-compliance-review`；独立技术详细设计仍使用 `aura-detailed-design`。后端项目初始化可以由本技能完成；完整前后端工程初始化再组合 `aura-base-project-engineering`。

通用后端开发以本技能为入口，不同时装载旧 `aura-backend-development` 的规则。若安装列表仍有旧入口，先核对安装来源和独有内容，再由维护者清理；本技能不会自行卸载其他技能。普通任务只需在既有说明中简述适用规则、实际改动和验证缺口，不另交一套审查报告。

## 脚本调用

在技能目录用 PowerShell 7 执行。项目根和模块从实际仓库识别，模块与文件都用项目相对路径。先看已有 Git 状态和差异，按以下顺序选一个范围，不需要依次跑三次。

1. **指定文件**。多人共用工作区、既有无关变更或改动已经提交时，优先 `-FilePath`。显式列出关联文件，必须位于指定模块内。已提交内容还要核对实际提交与当前文件一致。
2. **当前差异**。模块内改动都属于本次需求时用 `-ChangedOnly`，含已暂存、未暂存及未跟踪，排除 Git 忽略文件。删除、冲突、暂存与工作区分歧需人工复核，空差异不扩扫。多个模块用数组，仓根的 deploy 目录需要检查具体文件时也列入模块。
3. **整个模块**。保留原有调用方式，不带上述开关。适用于首次盘点或明确要求模块检查。模块检查按原范围做 Java 及敏感配置扫描，SQL 迁移用显式文件或差异模式。

```powershell
$repo = '替换为服务仓根目录'
$run = @{ProjectPath=$repo; ModulePath='order-service'; ApiChange='Unchanged'}
./scripts/check-backend-delivery.ps1 @run -FilePath 'order-service/src/main/java/example/OrderService.java'
./scripts/check-backend-delivery.ps1 @run -ChangedOnly -ExpectedBranch deploy-1.0.1
./scripts/check-backend-delivery.ps1 -ProjectPath $repo -ModulePath @('order-service','deploy') -ApiChange Unchanged -FilePath @('order-service/src/main/resources/mapper/OrderMapper.xml','deploy/deploy-1.0.1/db/incremental/002_add_index.sql') -Dialect MySQL
```

文件和差异模式检查 SQL、常用 Mapper XML（文件名以 Mapper.xml 结尾或位于 mapper、mappers 目录）、Java 与配置，SQL 不会执行。其他 XML 映射请显式使用 `inspect-database-changes.ps1`。配置检查仅识别常见敏感字面值，另核对默认值与运行环境。HTTP 线索可能触发模块接口盘点，真实文档检查按指定接口执行。版本工具还会核对配套 deploy 目录，结合改前基线排除他人修改。

| decision | status / 退出码 | 开发时如何处理 |
| --- | --- | --- |
| checked | checked / 0 | 已完成请求范围的静态核对，仍需适用的行为验证 |
| review | partial / 2 | 核对候选及版本发现；区分误报、存量和本次问题，修正后定向复查 |
| unverified | partial / 2 | 补齐 Git、接口或范围证据；工具缺失时记录人工核对结果 |
| failed | failed / 1 | 处理错误、文档不一致或无效输入；修复后重跑 |

优先级按 failed、review、unverified、checked 递减。多种问题同时存在时逐项核对。默认显示前五项，`-Json` 返回完整明细。旧 JSON 的候选被截断时摘要会显示 `inputTruncated`，需重跑获得完整明细。历史结果不能自动恢复已丢失内容。

### 按需调用其他工具

```powershell
./scripts/inspect-backend-project.ps1 -ProjectPath <项目根> -ModulePath order-service
./scripts/inspect-backend-onboarding.ps1 -ProjectPath <项目根> -ModulePath order-service -OutputPath <临时目录>/onboarding.json -Json
./scripts/check-backend-rules.ps1 -ProjectPath <项目根> -ModulePath order-service -OutputPath <临时目录>/backend.json
./scripts/check-backend-project-init.ps1 -ProjectPath <项目根> -ModulePath order-service -IncludeProjectEntry -Json
./scripts/prepare-backend-project.ps1 -ProjectPath <项目根> -ModulePath order-service -BuildSystem Maven -PackageName com.example.order -Mode Plan
# 确认真实 Java/Spring 版本后再生成；Apply 不覆盖已有文件。
./scripts/prepare-backend-project.ps1 -ProjectPath <项目根> -ModulePath order-service -BuildSystem Maven -PackageName com.example.order -JavaVersion 21 -FrameworkVersion <真实版本> -IncludeProjectEntry -Mode Apply
# 数据库层重复结构先使用 Plan 预览，再按确认后的字段清单 Apply；不覆盖已有文件。
./scripts/prepare-database-module.ps1 -ProjectPath <项目根> -ModulePath order-service -PackageName com.example.order -EntityName Order -TableName orders -FieldJson <临时目录>/order-fields.json -EntityMode Standalone -Mode Plan
# 只有核实项目确实继承 AURA BaseEntity 时才使用 AuraBaseEntity。
./scripts/check-database-module.ps1 -ProjectPath <项目根> -ModulePath order-service -OutputPath <临时目录>/database.json -Json
# 初始化项目具备真实依赖和构建环境后，另行执行构建与启动验证；启动探针不默认触发。
./scripts/test-backend-web-startup.ps1 -ProjectPath <项目根> -ModulePath order-service # 仅在明确接入 Web 能力时验证容器和临时端口
./scripts/check-backend-delivery.ps1 -ProjectPath <项目根> -ModulePath order-service -ApiChange Changed -DocumentPath 'order-service/docs/接口文档.md' -Endpoint 'PUT /orders/{id}' -IncludeRequestFields -IncludeResponseFields -Json
./scripts/check-backend-delivery.ps1 -ProjectPath <项目根> -ModulePath order-service -ApiChange Unchanged -Json
```

盘点与规则检查工具按各自参数支持 `-OutputPath` 写详细 JSON；不传则不写文件。小范围需要细节时使用 `-Json`，较大模块从结果文件仅筛选 `candidates`、`unresolved` 或本次类型，避免全文加载。接口盘点与文档检查和接口技能携带同源实现，安装本技能即可运行。临时 JSON 不属于模块交付物，用完删除。

交付检查一次处理一份现行模块文档，`-Endpoint` 接收一个或多个 `METHOD /Controller路径`。删除接口用 `-RemovedEndpoint` 核对代码映射和现行总览。需要跨模块读取 DTO 时用 `-ModelModulePath` 指定源码目录。文档使用一致的网关附加前缀时用 `-GatewayPrefix`，复杂重写人工核对。只在修改模型时打开字段候选。结果分列 `scope`、`backend`、`apiDocument`、`database` 和 `versionReview`，`checked` 表示请求的静态检查已完成。接口影响尚不明确用 `Unverified`，结果保留 `partial`。

摘要支持原始盘点和嵌套交付 JSON。将 `-Json` 输出保存到临时文件后筛选，总数按筛选前统计，路径过滤可能隐藏没有路径的分支问题，需同时查看 versionStatus。

```powershell
./scripts/select-json-summary.ps1 -InputPath <临时目录>/backend.json -PathFilter order-service -MaxItems 20
```

项目盘点和后端规则扫描的 `-ApiMode Auto` 默认根据当前范围的 HTTP 线索选择是否调用接口盘点；无相关线索返回 `api.status=not-triggered`，不因纯 Provider/工具目录没有接口就制造缺证据项，也不据此断定没有动态或继承接口。任务已明确涉及 HTTP、但映射依赖自定义注解或继承时，传 `-ApiMode Required` 强制盘点，保留识别不到的契约待人工核对。`reviewFocus` 给出依赖、共享资源、外部调用、错误等选读提示及代表性路径，不自动判断规则适用或规范通过。

盘点的依赖版本是源码声明，可能包含属性表达式，不等于最终依赖树。规则脚本列出分层、响应分页、OpenAPI、线程和重复基础设施候选，附规则编号、路径、行号及复核提示；没有命中不代表合规。基础能力复用仍须检查真实公开 API 和调用链，不因一个依赖或 import 存在而通过。接口文档脚本只核对可解析结构，须沿 DTO、异常与网关配置补齐字段和行为。

退出 `0/1/2` 分别表示所请求静态处理完成、错误、需要继续补证。构建、自测、服务运行和联调分别报告实际结果，不用脚本状态替代。
