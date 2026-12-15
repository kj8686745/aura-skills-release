# 开发场景导航

仅查阅执行入口未展开而本次实际命中的专项，不顺序加载全表；纯间距直接读[样式规范](../knowledge/AURA前端开发规范/样式布局与静态资源规范.md)，无需本导航。任务分档、授权及收尾以 [执行入口](../SKILL.md)与[开发闭环](development-review-workflow.md)为准。只改间距不因位于表单而改造 useForm；业务表单功能开发、修改和重构仍必须接入。

## 按场景读取

| 命中场景 | 必须读取的资料 |
| --- | --- |
| 公共工具/Hook 选型、1.2.0 迁移、自动导入或公共 TS 修改 | [aura-web-kit 清单与接入](../knowledge/AURA前端开发规范/aura-web-kit能力清单与接入规范.md)，先核对已安装版本 exports；按当前框架公开入口实施，不新增旧实现与旧路径兼容 |
| aura-ui 公共组件选型、Resolver、样式或服务绑定 | 现有 **39 个公开组件**，先按[组件索引](../knowledge/AURA前端开发规范/aura-ui组件库/README.md)选型，只读实际使用组件的示例和 API；接入见[公共接入](../knowledge/AURA前端开发规范/aura-ui能力清单与接入规范.md)。升级、契约差异或接入异常时再核对安装包，不把维护校验转成日常开发步骤 |
| 首次接触项目、架构或框架边界 | [总览](../knowledge/AURA前端开发规范/AURA前端开发总览.md)、[开发边界](../knowledge/AURA前端开发规范/开发边界说明.md) |
| 新建模块或重构 | [工程与代码生成规范](../knowledge/AURA前端开发规范/工程与代码生成规范.md)，按真实职责选用页面模式 |
| 需要防抖或节流 | 先查 [VueUse API](vueuse-first-guidelines.md)，核对项目实际安装能力 |
| 新增或功能修改 Vue/TS/样式、拆分职责、提升复用层级，或只读评估这些职责 | [文件组织与职责拆分](../knowledge/AURA前端开发规范/文件组织与职责拆分.md)，按职责、所有权和实际消费者选择最小结构；纯注释不触发重构 |
| 新增/调整常量、常量归属或默认值共享 | [常量归属与定义](../knowledge/AURA前端开发规范/工程与代码生成规范.md#前端常量归属与定义)，按实际消费者选择最小层级及模板；同版来源见[维护记录](constants-source.json) |
| 查看结构、判断拆分是否合理、先给建议不改代码，或优化/梳理/重构指定页面/模块的结构 | [结构任务覆盖与收尾](development-review-workflow.md#结构任务覆盖与收尾)，同时评估授权范围内入口尚未拆出的职责与已有子组件，按职责规范给出保留、内部整理或提取的依据；只读咨询直接交付建议，实施任务再进入开发闭环 |
| 组件选型或远程组件解析与样式 | [组件选型](component-selection.md)、[组件复用规范](../knowledge/AURA前端开发规范/组件复用与公司基础组件库规范.md) |
| 页面布局、主题或静态资源 | [样式与资源](../knowledge/AURA前端开发规范/样式布局与静态资源规范.md)；需编写 public 资源引用时可用[模板](../templates/public-static-assets.md) |
| 新视觉方案、显著布局重做，或用户要求视觉设计 | [视觉协作](frontend-design-workflow.md)，检查可用的 `frontend-design`；沿既有模式增字段、校验或局部 CRUD 不触发 |
| 按截图、已认可原型或 Figma 设计稿实现/修正 UI | [根据 UI 设计稿完成代码实现](ui-design-implementation.md)：先冻结设计与框架映射，按必要状态、关键区域及实际样式取证；量化分数与业务验收分开，不凭目测宣称 96% |
| 路由、菜单、隐藏页 | [路由规范](../knowledge/AURA前端开发规范/路由与菜单规范.md) |
| remote、expose、manifest、shared、模块联邦运行时或 Vite 公共依赖预构建 | 按[模块联邦规范](../knowledge/AURA前端开发规范/模块联邦开发技术规范.md)与[组件选型](component-selection.md)实施。用 `aura-module-federation-check` 做改前基线和改后复检，复用已有专项检查证据 |
| 2D 地图 / 视频 | 地图先读 [FxftMap 组件接入](fxft-map-integration.md)，将系统配置结果用于初始化 Props，再按[地图规范](../knowledge/AURA前端开发规范/2D地图开发规范.md)及可用的 `fmap-2d` 实现对应业务；视频读[视频规范](../knowledge/AURA前端开发规范/视频开发规范.md)，检查并调用 `fxft-video` |
| 选用公司组件后发现依赖缺失、不满足需求或需要安装 | [下载与权限](../knowledge/AURA前端开发规范/公司组件库下载说明/README.md)，先复用满足需求的依赖；按授权补齐后继续组件导入、样式和服务绑定 |
| API/Apifox / Figma | 分别读取 [Apifox 流程](../recipes/apifox-workflow.md) 与 [MCP 指南](apifox-mcp-guide.md) / [Figma 流程](figma-design-workflow.md) |

新增或调整 Dialog/Drawer 及详情承载时，先按[容器选型规则](../knowledge/AURA前端开发规范/组件复用与公司基础组件库规范.md#dialog-与-drawer-选型)判断，再选页面模式；少量内容不能仅因是详情就用 Drawer。

## 根据 UI 设计稿完成代码实现

已有设计稿时按[专章流程](ui-design-implementation.md)实施，不擅自重新设计。保留 AURA 组件、主题、业务图标及交互契约，Figma 读取真实节点实例、变量和样式。冻结独立基线后，用[配套检查器](../scripts/check-ui-design.py)核对逐态/逐区视觉一致分数至少 96、关键身份与样式全部通过；缺证、已知差异或框架冲突未处理时不宣称达标。96 是限定指标门槛，不等于自动证明“完美还原”。

## 页面模式

新建或调整页面结构时选择实际命中的模式，只读取对应文档：

[查询表格](../knowledge/AURA前端开发规范/页面模式/查询表格页.md) · [查询卡片](../knowledge/AURA前端开发规范/页面模式/查询卡片页.md) · [左树右表](../knowledge/AURA前端开发规范/页面模式/左树右表页.md) · [弹窗表单](../knowledge/AURA前端开发规范/页面模式/弹窗表单.md) · [详情与抽屉](../knowledge/AURA前端开发规范/页面模式/详情页与抽屉.md) · [看板](../knowledge/AURA前端开发规范/页面模式/看板页.md) · [Teleport 嵌套页](../knowledge/AURA前端开发规范/页面模式/Teleport嵌套页面模式.md)。

完整页面开发先明确页面、私有组件、Composable、API、类型和 i18n 职责，再按模式实现；默认完整 SFC，少量私有 TS/SCSS 可同级，不要求逐项建文件。局部修复只评估相关职责，无需重做整页设计。历史 `templates/` 不能覆盖正式模式。


## 功能交付核对

按[检查选择表](development-review-workflow.md#检查选择表)复用已有检查结果。功能开发或明确要求验证的整理任务从[实现清单](../checklists/implementation.md)、[验证清单](../checklists/validation.md)和[正式检查清单](../knowledge/AURA前端开发规范/开发检查清单.md)只选命中项，完整页面覆盖全部适用项。普通样式小改不加载整套清单。

## 来源与维护

更新 web-kit 历史快照时运行 `scripts/check-web-kit-catalog.ps1 -PackagePath <对应版本安装包目录>` 精确核对。维护 aura-ui 资料时按[维护说明](aura-ui-docs-maintenance.md)检查公开契约、Resolver、JS/CSS 和副本一致性。

保留[框架配套来源](framework-upgrade-source.json)、[可读性来源](readability-source.json)、[职责来源](file-organization-source.json)、[表单来源](form-hook-source.json)的既有绑定与未发布状态；旧目录版本与入口数只供追溯。API/类型字段按[声明字段门槛](code-comment-guidelines.md#声明字段完整性门槛)及[动态字典边界](dictionary-field-contract.md)逐项核对。维护技能时仅验证技能和必要示例，不修改业务源码。
