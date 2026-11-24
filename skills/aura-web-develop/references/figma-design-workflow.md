# Figma 设计稿开发流程

## 适用场景

用户提供 Figma 链接、Figma 节点、设计稿说明，或明确要求“按 Figma 开发”时使用本流程。

设计基线、框架 token 映射、参数级/图像门禁和逐态证据统一按[根据 UI 设计稿完成代码实现](ui-design-implementation.md)执行；本文件负责 Figma 读取与 AURA 区域提取。

## 读取规则

- 使用当前可用的 Figma 连接器及其适用技能读取真实设计上下文与截图；`get_design_context`、`get_screenshot` 是常见入口示例，不将某个历史工具名作为唯一可用条件。调用 `use_figma` 时须先按当次可用 `figma-use` 技能读取规则。
- 不同宿主沿其已配置的 Figma 插件或 MCP 读取同等节点事实，不猜测接口或静默安装插件。
- Figma URL 带 `node-id` 时，解析 `fileKey` 和 `nodeId`；`node-id=1-2` 需转换为 `1:2`。
- Figma URL 不带 `node-id` 时，先读取 metadata 定位页面，或要求用户提供具体节点链接；禁止猜测节点。
- Figma Make 文件按插件规则默认读取 `0:1`。
- FigJam / Slides 只作为流程、说明或演示参考，不直接当成业务页面节点编码。
- 插件不可用或权限不足时，明确缺少的节点事实，可使用用户已提供的截图推进独立工作；必要时集中补充导出资源或可访问节点，不凭印象宣称已完成 Figma 参数级还原。

## AURA 业务区域提取

读取 Figma 后，先划分“AURA 框架区域”和“业务内容区域”。

AURA 框架区域不实现、不改动：

- 左侧菜单
- 顶部 Header
- 全局导航
- 头像通知区
- 面包屑
- 页签栏
- AURA 框架布局、Module Federation 加载链路、全局主题

业务内容区域必须实现：

- `layout-padding` + `layout-padding-view` 内的页面主体
- 搜索条件、筛选项、按钮、操作入口
- 表格列、卡片、指标、弹窗、抽屉、详情区
- 空态、加载态、错误态和设计稿中明确存在的交互态
- 业务内左侧树、分类栏、筛选栏或分组导航

注意：业务内“左树右表”中的左树属于业务内容，不属于 AURA 左侧菜单。

## 代码转换规则

- Figma 插件返回的代码只作为参考，不得直接照搬 React 或绝对定位代码。
- 最终实现必须转换为 Vue 3 + TypeScript + Element Plus + Tailwind + AURA hooks。
- 页面根结构必须保持：

```vue
<template>
  <div class="layout-padding">
    <div class="layout-padding-view">
      <!-- Figma 业务内容区域 -->
    </div>
  </div>
</template>
```

- 命中模板时按 `templates/` 落地；未命中时按 `recipes/page-patterns.md` 和页面模式拆分。
- Figma 中的字段、按钮、筛选条件、表格列、统计指标、弹窗文案必须逐项保留，不得擅自改名、合并或删除。

## 样式映射规则

- Figma 的布局、间距、尺寸、排版、圆角、定位、响应式、显示隐藏、基础边框和阴影，优先映射为 Tailwind v3 class。
- 颜色、边框、阴影必须映射到 Element Plus 主题变量，禁止直接照搬 Figma 的 hex 色值。
- 只有以下场景才允许 SCSS：
  - `:deep()` 穿透 Element Plus 内部结构
  - 复杂兄弟/父子选择器
  - `::before` / `::after` 伪元素
  - `@keyframes` 动画
  - Element Plus 内部状态覆盖
  - Tailwind 无法表达的主题变量组合
- 新增 SCSS 前必须先确认无法用 Tailwind 表达。

## 静态资源

- Figma 中的图片、SVG、图标、插画如需用于页面展示，按项目静态资源规范引用。
- 项目接入联邦资源回调后，原生图片静态 `src` 和编译样式 `url()` 可使用源码路径。组件配置、图表资源和运行时动态背景使用 JS 静态导入值。见[静态资源规范](../knowledge/AURA前端开发规范/样式布局与静态资源规范.md#六vite-打包资源)。
- 禁止把 Figma 资源 URL 直接写进页面展示位置。

## 验证要求

- 使用 Codex 内置浏览器验证页面业务区域与 Figma 主状态一致；按 [浏览器走查流程](codex-browser-review-workflow.md) 选择当前可用控制入口并确认连接，不绑定旧技能名称。
- 对照 Figma 逐项核对字段、筛选条件、按钮、表格列、弹窗、空态、加载态和主要交互态。
- 若 Figma 包含 AURA 框架区域，验证时只核对业务内容区域，不要求实现框架区域。
