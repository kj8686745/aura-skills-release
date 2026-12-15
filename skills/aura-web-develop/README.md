# aura-web-develop

AURA 模块联邦（综合端）业务开发规范技能。

当前版本：`1.7.1`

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

## 实施与验收入口

从[任务分档](SKILL.md#按影响选择流程)选择本次路径，按[实现底线](SKILL.md#实现底线)与[场景导航](references/development-scenes.md)加载实际命中项。开发自检、验证及报告按[检查选择表](references/development-review-workflow.md#检查选择表)执行。仅整理注释或说明时使用[快速路径](references/development-review-workflow.md#1-先按任务分流)。

- 表单生命周期与列表按 [Hooks 契约](recipes/hooks-standards.md)，消息及刷新按[消息反馈](references/message-feedback-guidelines.md)。
- 组件复用与选型按[组件选型](references/component-selection.md)，既有对象及弹窗数据按[详情加载](references/business-object-loading.md)。
- 正式菜单、按钮权限与相关远程入口按[菜单权限流程](references/admin-menu-permission-workflow.md)和[调用示例](USAGE.md)。调用外部技能前按[依赖流程](references/skill-dependency-workflow.md)处理。
