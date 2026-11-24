# aura-web-develop

AURA 模块联邦（综合端）业务开发规范技能。

当前版本：`1.6.19`

版本更新记录见[CHANGELOG.md](CHANGELOG.md)。

## 权威入口

- 技能执行入口：`SKILL.md`
- UI 设计稿实施与量化检查：[专章](references/ui-design-implementation.md)，适用截图、已认可 HTML 原型和 Figma，结合框架规则逐态验收
- FxftMap 组件接入与初始化配置：`references/fxft-map-integration.md`；地图专项能力仍按需调用 `fmap-2d`
- 版本标识：`VERSION`
- 最新版正式规范：`knowledge/AURA前端开发规范/README.md`
- 消息反馈硬约束：`references/message-feedback-guidelines.md`
- 代码注释规范：`references/code-comment-guidelines.md`
- 开发闭环与文档交付：`references/development-review-workflow.md`
- 本次本地变更来源：`references/readability-source.json`（保留原规范绑定状态）
- 按需核对清单：`checklists/`（执行节奏以开发闭环检查选择表为准）

AURA 前端规范正文由 `aura-code-nexus` 的 AURA 天玑前端基础编码规范维护，技能使用随包视图。选择页面代码骨架时以正式页面模式为准。

## 使用说明

可以直接描述业务需求触发技能，也可以显式使用：

```text
$aura-web-develop <你的业务需求>
```

建议在提示词中说明页面类型、业务字段、接口范围、权限要求、菜单策略和验收方式。正式业务开发会核对后台目录、菜单和按钮权限，并按实际部署判断远程菜单。授权或部署范围仍有实质疑问时会集中确认。

### 提示词示例

- `新增设备 CRUD 页面，包含设备名称、类型、状态查询，创建正式菜单和新增、编辑、删除按钮权限。`
- `新增订单详情页，只改前端，不同步创建后台菜单和按钮权限。`
- `新增告警列表页，菜单和按钮权限请先生成清单，等我确认后再写入管理端。`
- `新增库存页面，不配置远程菜单；如果已有业务 expose，请同步撤销本次新增的对应配置。`
- `新增 aura-order-web 远程页面，配置远程菜单，先完成模块联邦基线检查，修改后复检。`
- `新增设备地图页，使用 2D 地图能力，完成后用 Codex 内置浏览器自查。`
- `新增四路监控视频页面，支持全屏、PTZ 和拖拽换位；先检查当前组件库版本。`

已授权且目标明确时，优先调用管理端 API 补齐并回读。接口字段、已有登录态的复用方式和验收见[目录、菜单与按钮权限流程](references/admin-menu-permission-workflow.md)。

结构任务按[职责规范](knowledge/AURA前端开发规范/文件组织与职责拆分.md)覆盖完整授权职责，选择保留、内部整理或提取；合理保留也是完成，Dialog/Drawer 同一般区域，不按数量、类型或行数要求拆分。

## 补充硬约束

以下功能接入与验收要求用于新开发/功能修改。纯注释/说明整理先走[快速路径](references/development-review-workflow.md)，不自动调用审查或执行自动检查，不借整理修功能；注释覆盖和业务说明标准不减。

1. 业务消息只能使用 `import { useMessage, useMessageBox } from '/@/config/aura/index';`，不得直接引入 Element Plus Message/MessageBox 或自行实现消息组件。
2. 新增和修改代码必须同步遵循中文注释规范，重点说明 Why、契约、边界、副作用和生命周期。
3. 页面涉及模块联邦时，其配置由本技能主导实现，并在修改前后调用 `aura-module-federation-check` 做基线和复检。取消远程菜单时撤销仅为该菜单新增的业务 expose，保留框架标准 expose 和其他实际依赖。
4. 新增或补缺的后台目录、菜单和按钮权限按[菜单权限流程](references/admin-menu-permission-workflow.md)查重并在已授权范围内完成后台配置和回读。同一业务多处 `v-auth` 可共享同一条后台权限。
5. 使用方式与提示词示例见 [`USAGE.md`](USAGE.md)。
6. 所有业务表单必须使用 `@fxft/aura-web-kit/hooks/form` 的 `validateForm/resetForm/clearFormValidate`，不得在页面中重复实现校验、重置和历史校验清理。
7. 新视觉方案、显著布局重做或用户要求设计时才协作调用可用的 `$frontend-design`；沿既有模式增字段、校验或局部 CRUD 不触发。
8. 调用其它技能前检查实际可用性；缺可选技能按现有规范完成并披露影响，必需能力缺失只阻断对应分支；未经明确授权不得安装。
9. 涉及接口的变更按真实契约直接发请求验证；控件接线、实际页面呈现或原型对照选择对应的前端测试与浏览器走查。按[常见 Bug 自测清单](references/common-bug-self-test.md)验证本次涉及的行为。
10. 弹窗专属远程数据仅在实际打开时加载且状态来源单一；提取组件持有状态并通过公开打开流程加载，父页只传操作上下文；合理内联由页面持有状态并在具名打开处理加载，不为公开打开方法强制提取。空态不重复顶部已有主操作。
11. 普通业务 UI 按“综合端全局组件/Hooks → Element Plus → 页面私有组件”选型，不把 `@fxft/ui-plus` 作为通用优先复用层级；进入 Element Plus 选型阶段时先通过 Codex 内置浏览器查阅官方组件总览和候选组件文档，确无合适组件或组合方案时才自行实现，并记录不适用原因。
