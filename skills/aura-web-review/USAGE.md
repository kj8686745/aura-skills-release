# 前端代码审查技能用法

版本更新记录见[CHANGELOG.md](CHANGELOG.md)。

结构或测试合理性咨询可直接描述：`看下设备管理的结构、子组件拆分和测试是否合理，先给建议，不改代码。` 技能会同时评估入口内部职责与已有组件，说明拆分收益及测试证据缺口；默认只读回复，不自动生成报告或启动功能验收。明确指定正式审查或开发自检时仍按指定流程执行。

## 按范围调用

按[范围优先级](SKILL.md#确定范围)及[交付方式](SKILL.md#选择模式)执行。先确认本次对象，审查模式不改变授权范围。

- `$aura-web-review 快速看看刚才的修改有没有问题。` 直接在聊天中给出问题与建议。
- `$aura-web-review 审查设备列表当前未提交的 diff，给一份报告，不写文件。` 只在会话给出结构化结果。
- `$aura-web-review 审查这次提交并把报告保存到 docs/reviews/。` 按指定基线和位置交一份报告。
- `$aura-web-review 只对 src/views/device 做正式审查，生成六文件。` 仅盘点该模块。

需要区分当前工作区变更与指定基线到 HEAD 的提交差异时，按 [Git 范围取证](references/change-review.md#git-范围取证)读取候选。不自动推断上一提交、不把无关变更并入任务。

## 正式审查

在 IDE Agent 中调用 `$aura-web-review`：

> 按最新前端规范审查当前 Aura 项目，aura-ui 仅检查 AuraDictTag / AuraDictText / AuraDictSelect 的公开接入及筛选/表单/字典展示消费、ui-plus 正常检查；连续完成静态取证，按原六文件格式输出，中文解释规范要求、实际检查和真实缺证，不修改业务源码。

只审查前端源码、配置、依赖与已有产物。规范来自随包 `knowledge/AURA前端开发规范`；sourceRepository/sourceCommit 仅供维护追溯，无需联网拉取仓库。最新基线统一使用，不做旧版适配。

Aura 身份以基础配置、expose 聚合、当前 web-kit 运行时绑定和 Vite federation 四项证据识别。缺项且有 Aura 专有线索时，明确审查任务可用 `-ReviewCandidate` 继续盘点并报告偏差；普通 Vue/Vite 或单一联邦插件不据此套用 Aura 规范。

## 正式审查辅助命令

从技能根目录运行，需要已有 PowerShell 5.1 或 7；`pwsh` 表示 PowerShell 7，5.1 用 `powershell.exe` 替换。Agent 或 IDE 不自动提供运行时，不安装任何额外工具链。

```powershell
pwsh -NoProfile -File scripts/Review-Frontend.ps1 -Action Collect -ProjectRoot '<项目根>' -Scope 'src/views/device'
pwsh -NoProfile -File scripts/Review-Frontend.ps1 -Action Check -ReportDirectory '<Collect返回的reportDirectory>'
```

默认结果包为 `<ProjectRoot>/审查结果包-项目名-提交短号-日期/`，已有目录追加序号不覆盖；无 Git 用时间标记替代提交短号。Collect 在包内 `证据/inventory.json` 保存盘点，并返回 `reportDirectory`。Agent 在该目录按模板直接编写六份报告。所有结果包及证据均从被审资产排除；不修改源码、lock、env 或 gitignore。

用户显式指定位置时可传 `-OutputDirectory` 覆盖默认盘点目录；项目内必须位于根下“审查结果包-*”专用目录或其子目录，项目外目录也支持。显式盘点文件已存在则拒绝覆盖；项目外显式目录同时作为返回的 reportDirectory。限定模块时在 PowerShell 会话传 `-Scope @('src/views/模块', 'src/api/模块')`。

Collect 只有摘要和候选，Check 只有结构/ID/普通本地链接检查。Agent 仍需完成规范理解、调用链、统计和复核；不能拿脚本零命中、Check 通过或大量未检查项充当审查完成。没有 PowerShell 时使用已有只读工具完成同样工作并记录脚本未执行，不阻断其余审查。以上脚本接口和六文件输出仅适用于正式模式。

`aura-ui` 仅纳入 `AuraDictTag` / `AuraDictText` / `AuraDictSelect`，其余范围排除且不计未证实；`ui-plus` 独立核对实际依赖、导出、resolver、地图视频调用。正式报告能力摘要必须两行分开，FE-025保留编号并注明纳入子项。01第5节和02矩阵以中文规范名配ID解释结果，详见 [取证与报告](references/取证与报告.md)。版本、候选资格、提交和发布状态分别管理。

## 开发自检

仅在显式指定 `mode=development-self-check` 或已约定使用本模式的调用中执行。普通开发自检、纯注释整理和一般验证由 Develop 自行完成。用户要求审查或项目规定审查时按指定范围选择模式；直接使用时提供项目、业务块、需求/原型、代码基线、业务说明、必需检查和记录位置。它是技能语义模式，不是脚本参数。

按[开发自检](references/development-self-check.md)聚焦本批 diff 与必要上下文，复用有效资料和证据，不机械盘点 27 条 FE，不调用 Collect/Check 或生成六文件。READ-04 依真实场景与实现核验，源码字段注释单独核对；无独立新流程的局部修改复用现有说明。问题交开发技能整改；同一 Agent 执行如实标开发自检。全部适用必需项通过才返回通过，局部功能可把检查与交付合为简短开发记录，完整新功能或要求独立报告时另交报告，均标“自检通过，待人工审查”。

正式审查与功能开发自检按适用范围检查业务枚举/字典展示使用 `AuraDictTag` / `AuraDictText`，不接受手写展示转换。只核公开契约；其余 aura-ui 专项仍排除，缺组件如实记录偏差或缺证。

## API/类型注释范围

已请求 API/类型注释检查时请提供完整文件清单。按[声明字段门槛](references/development-self-check.md#read-0102-声明字段门槛)核对每个声明字段自己的相邻中文与真实含义。只读检查器为可选诊断，仅用户要求结构检查或真实项目门禁时运行；普通补注释不因此自动触发审查或检查。仅维护技能时业务源码只读。当前版本以 `VERSION` 为准。

涉及业务表单的开发/功能修改/重构会主动接入 web-kit `useForm`；审查及开发自检逐表单核对真实调用，未接入或直接绕过不能通过，无需在提示词中另写“使用表单 Hook”。只读排版、纯注释与动态表单协议按技能执行边界处理。
