---
name: aura-web-develop
description: AURA 前端项目开发与编辑的规范入口，处理功能、修复、重构、样式配置及纯注释整理；按真实影响选择流程并执行命中规范和验收。支持结构咨询，框架内部修改由对应框架角色执行适用条款。
---

# AURA 综合端业务开发

当前版本：`1.7.1`（2026-12-15）。

## 入口与授权

综合端项目先经 `aura-web-project-router`；已分流且项目身份仍有效时直接复用。每项编辑任务首次动手前读取或复用仍有效的[注释规范](references/code-comment-guidelines.md)，按本次授权范围执行。首次命中简要说明技能，用法问答才读 [USAGE.md](USAGE.md)。框架本身由对应框架角色沿用适用规范。

按用户授权的对象、动作顺序和限制实施，混合请求保留各阶段；“先分析不改”只读，已有修复授权不反复确认。只处理授权范围并保留其他工作区改动。规范依据为用户明确要求 → 真实接口、类型与依赖 → [正式规范](knowledge/AURA前端开发规范/README.md) → 技能补充 → 历史写法。项目事实与规范冲突须说明，不用旧实现推翻规范。首次接触项目/架构读总览，局部任务仅读命中正文；资料与证据未变时复用。

## 按影响选择流程

分档用于控制读取、检查和交付量，不降低命中的实现要求；按真实影响升级，不按文件数或行数分档。用户明确要求验证、审查或项目真实门禁时遵从对应范围。

| 任务 | 执行与交付 |
| --- | --- |
| 只读咨询/诊断 | 阅读范围内源码与契约，返回判断、建议、依据和缺口；不实施修复，不自动跑测试/构建，不宣称行为通过 |
| 纯注释/说明 | 保持可执行代码、签名、DOM 属性、import、状态、接口和配置；按[注释规范](references/code-comment-guidelines.md)覆盖完整授权块，人工核对语义及差异、按项目格式化；默认无审查、扫描、测试或独立报告，既有功能偏差只记录 |
| 轻量修改 | 仅明确不影响行为、操作含义、可触达性、入口或权限的外观/既有文案调整；读命中样式/i18n 规范，定向自检及必要呈现验证，聊天交付；影响上述内容即升级 |
| 常规开发 | 局部逻辑、API、表单或业务功能变更：覆盖授权业务块及必要调用链，执行内置语义自检与必要验证，合并开发记录 |
| 完整开发 | 新页面/模块、公共入口或实质跨模块修改：完整职责与全部适用项，按触发执行构建、真实验收及报告 |

混合任务分别处理；纯间距不触发整模块后台权限盘点，不因在表单中就改造表单。业务块功能变更仍检查已授权块全部操作，包括原有按钮与配置项。轻量文案仍检索公共文案、判断复用并验收双语，不把轻量当作 i18n 例外。轻量按本页命中项核对 diff、格式化与必要呈现/文案验证即可，不额外加载整份闭环；逻辑/链路或必需验证复杂时升级，再查[检查选择表](references/development-review-workflow.md#检查选择表)。

## 实现底线

- 消费项目 `@fxft/aura-web-kit` 实际版本 `>=1.13.1`；依赖声明、锁定解析与安装版本须一致且满足声明，所用能力核对真实 exports/types/实现。复用有效证据；低版本、不一致或缺证只阻断受影响结论，继续独立工作，依赖调整沿原授权。
- 公共工具、Hook、运行时及构建能力先查公共包，项目只绑定实例/环境/资源，不复制框架底层。公共 UI 用 `@fxft/aura-ui` 的 Aura 前缀组件、JS/CSS 按需；Core 消费项目保持 `AuraUIResolver({ injectGlobal: false })` 及组件 CSS。
- 请求使用 `/@/config/aura/request`，消息使用 `/@/config/aura/index`。业务表单功能开发、修改、重构主动接入 `@fxft/aura-web-kit/hooks/form` 的 `useForm`，按真实生命周期验收，不能只导入或绕过 Hook 调实例。
- 需要既有对象完整信息/当前状态按 ID 取详情，入口快照不作详情。时间处理用 `dayjs`，用户文案走 i18n；枚举/字典标签展示用 `AuraDictTag` / `AuraDictText`，选项、编码判断与动态字典不混用。
- 注释覆盖完整授权业务块，API/类型文件每个声明字段有自己的相邻中文，方法契约、模板语义与真实阶段不漏；仅注释不借整改授权改功能。错误反馈沿项目机制，真实空态不掩盖请求失败。
- 外部技能只在实际需要时检查当前可用性，按[依赖流程](references/skill-dependency-workflow.md)处理；普通自检不依赖 Review 或安装。菜单后台写入沿明确授权、环境与租户，不能扩大为角色授权、发布或部署。

## 按场景读取

只读本次命中项，全部细分触发、页面模式、模板及来源入口见[场景导航](references/development-scenes.md)。局部变化不加载整套规范，命中细则仍须执行。

| 场景 | 资料 |
| --- | --- |
| 业务实现、命名、职责、常量 | [实现约束](references/implementation-rules.md)；结构任务另按[完整职责覆盖](references/development-review-workflow.md#结构任务覆盖与收尾)，新模块/重构读导航内工程与职责规范 |
| 既有对象加载；时间处理 | [详情加载](references/business-object-loading.md)；[dayjs](references/date-time-guidelines.md) |
| 字段、筛选、表格、文案、字典 | [UI 数据契约](references/ui-data-contracts.md)，新增/改值文案与新增/替换引用先检索全局/业务域公共文案；[查询与选择器](references/query-select-contract.md)，追最终提交及候选规模 |
| 表单/列表；消息或覆盖层可见时刷新 | [Hooks](recipes/hooks-standards.md)；[消息与静默刷新](references/message-feedback-guidelines.md)，按实装契约及目标资源验收，不全局关闭 Loading |
| 组件、样式、布局、资源 | 纯间距/布局直接读[样式规范](knowledge/AURA前端开发规范/样式布局与静态资源规范.md)；组件变更读[组件选型](references/component-selection.md)及导航内复用规范；Dialog/Drawer 按内容与交互选型；设计稿实现按导航内 UI 专章逐态验收 |
| 业务功能、受限入口/配置、权限/挂载或菜单变化 | [菜单权限](references/admin-menu-permission-workflow.md)，覆盖授权业务块全部操作，API 优先核对、查重、已授权补齐并回读；纯外观不触发整块权限核对 |
| 联邦 remote/expose/manifest/shared、运行时或公共依赖预构建 | 按导航内模块联邦规范实施，用 `aura-module-federation-check` 做改前基线/改后复检，冷启动证据不以 build 替代 |
| 地图；视频 | [FxftMap 接入](references/fxft-map-integration.md) + 可用 `fmap-2d`；视频用可用 `fxft-video` 及随包规范 |
| 真实接口、前端行为、原型验收 | [常见 Bug 自测](references/common-bug-self-test.md)、[浏览器走查](references/codex-browser-review-workflow.md)，按真实目标选择接口/组件测试/页面验证 |

## 自检、验证与交付

轻量在本页直接核对需求、diff、命中规范/注释及必要验证并交付；其余实现稳定后执行本技能内置的一次定向语义自检：需求、真实契约、命中规范、注释、受影响调用方、冗余防御/抽象及必要验证。专项命中不能漏掉表单生命周期、权限全入口、字典、文案复用、查询最终参数、静默刷新或地图配置/挂载/交互。缺必需证据、失败或未执行不记通过。自检与整改/复查见[闭环第 3～4 节](references/development-review-workflow.md#3-内置定向语义自检)，无需读取 Review 的规则集。

常规/完整开发按[检查选择表](references/development-review-workflow.md#检查选择表)集中执行格式化、扫描、lint、类型及必要构建/接口/前端验收；采用[项目本地 Prettier](references/prettier-formatting-workflow.md)及 `git diff --check`，修后只复查受影响项。按[功能交付核对](references/development-scenes.md#功能交付核对)选用清单，不重复全套验收。纯整理保留快速路径。静态候选清零不代表语义、真实交互或后端通过。

明确要求审查、真实项目审查门禁或有证据的重大风险时再走对应审查；显式 `mode=development-self-check` 保留 Review 兼容，普通“自检”用本技能完成，不自动转正式六文件。记录及报告按[交付要求](references/development-review-workflow.md#5-通过后供开发人员审阅)：轻量聊天交付，常规合并记录，完整开发保留报告；用户禁止生成文件时不落盘，聊天保留必要结论、证据和缺口。状态问答后继续剩余授权工作，未通过不虚报完成。

[维护技能](references/development-scenes.md#来源与维护)只验证技能及必要示例，执行 `scripts/validate-skill.ps1`；版本更新同步 [CHANGELOG.md](CHANGELOG.md)，来源及安装/发布事实保持真实，不由版本推断已发布。
