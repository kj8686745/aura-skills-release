# 业务实现约束

修改 Vue/TypeScript 业务代码、命名、组件结构或布局时读取；专项数据与时间规则分别见技能入口对应索引。

## 命名强制约束

- 项目、目录、Vue/CSS/SCSS/HTML 和静态资源文件使用小写 `kebab-case`；JavaScript/TypeScript 模块文件使用 `camelCase`，例如 `mapConfig.ts`、`coordinateTransform.ts`。
- 组合式 Hook 文件使用 `useXxx.ts`，导出函数使用 `useXxx`；Vue 组件名使用 PascalCase，组件文件仍使用 `kebab-case`。
- 函数、方法、变量、参数和对象成员使用 lowerCamelCase；固定业务常量使用 UPPER_SNAKE_CASE；类型、接口、枚举和类使用 PascalCase。
- 业务常量与可变默认值按[常量归属与定义](../knowledge/AURA前端开发规范/工程与代码生成规范.md#前端常量归属与定义)核对实际消费者、单位、固定/动态边界和工厂；固定编码映射成员随常量使用 UPPER_SNAKE_CASE，普通对象成员仍为 lowerCamelCase；普通 const/ref/computed/函数不因此大写。
- CSS/SCSS 类名使用小写 `kebab-case`，组件样式优先采用 BEM（`block__element--modifier`）；避免标签、ID 和全局通配符选择器。
- 函数名必须包含动作和业务对象语义，禁止使用 `save`、`query`、`data1`、`useData` 等无法表达职责的过泛名称。
- 新增命名必须使用正确英文单词，禁止拼音、中文、无意义缩写和大小写混用；已有文件不因本规则批量重命名。

## 组件、状态与布局

所有手写 Vue/TS/样式按[职责决策表](../knowledge/AURA前端开发规范/文件组织与职责拆分.md)选择保留、拆分和放置；规模只提示评估，少量私有 TS/SCSS 允许同级，私有 Vue 仍在 components/。局部任务只评估相关职责，纯注释不引发重构；本节保留实现契约，不要求固定生成文件或额外报告。

- 文字操作按钮使用布尔 `text`，例如 `<el-button text type="primary">`、`<el-button text type="danger">`；不使用 `link` 替代文字操作按钮，不使用已弃用的 `type="text"`。这是本技能的业务样式选择，不表示 Element Plus 的布尔 `link` 已弃用。真正跳转的导航链接按链接组件语义选择，不因文字呈现改成操作按钮；配置化操作须核对最终渲染的按钮 Props。验收人工区分动作与导航，不能只按标签或正则判断。

- 使用 Vue 3、TypeScript 和 `<script setup>`，具体版本以当前项目和最新版总览为准。
- 路由页必须保持单一真实元素根节点；根元素统一使用 `class="layout-padding"`，业务区域置于 `class="layout-padding-auto layout-padding-view"`，Dialog、Drawer 等弹窗可与业务区域并列置于根节点下，以兼容框架的 Transition 和运行时指令。
- 业务路由入口保留在业务目录的 `index.vue`。私有 Vue 放同路径 `components/`；共用组件先提升到模块，项目跨模块实际复用才放 `src/components`。
- Dialog/Drawer 与一般业务区域统一按[职责决策表](../knowledge/AURA前端开发规范/文件组织与职责拆分.md)评估保留、内部整理或提取；数量、容器类型、独立请求或行数均不单独决定拆分。提取有实际收益时迁移其私有状态、行为和样式，父页通过公开 Exposes 或 Props/Emits 编排。
- 仅供弹窗使用的详情、候选项、字典项和业务列表仅在实际打开时加载，交互状态来源单一。已提取组件由组件持有状态，在公开 `openDialog/openDrawer/open` 流程中加载，父页面只传记录 ID、已选 ID 等操作上下文；合理内联时由所属页面持有该交互状态，在具名打开处理中加载。不为使用公开打开方法强制提取组件；禁止页面或组件挂载、`immediate` 监听提前请求专属数据。只读加载失败按[消息反馈规则](message-feedback-guidelines.md#异常与取消)处理。
- 顶部或摘要工具栏已有新增等主操作时，空态不得重复放置相同按钮；只保留说明、重试、授权或当前状态独有的恢复操作。
- 父子组件自定义事件及任何需要访问组件 ref 的模板事件必须绑定脚本中已定义的具名方法，例如 `@edit="handleEdit"`；禁止直接绑定或调用组件 ref 成员，也禁止用内联箭头函数访问 ref。普通业务方法可按需接收当前行等上下文；需要调用子组件公开方法时，由具名方法通过 `ref.value?.method(...)` 安全访问，避免挂载前在渲染阶段读取 `undefined`。
- 模板使用全局或局部组件时，`<script setup>` 中的 `ref/reactive/computed/shallowRef/shallowReactive` 数据绑定不得与任何组件标签同名或规范化后同名，否则 Vue 会把响应式数据当作组件解析。数据状态统一使用带业务语义的 `xxxState`、`xxxData` 或放入所属 `state.xxx`；交付前必须运行项目规则扫描检查此类遮蔽。
- 项目内部路径使用 `/@/`，避免跨层级相对路径。
- 列表页按真实 `useTable(state)` 签名传入响应式状态，并使用返回的 `tableStyle`、分页、排序和下载能力；不要从返回值中解构不存在的 `state`。
- 常规 CRUD 明确要求表格占满剩余高度时，页面容器建立纵向 Flex 高度链路，滚动父级和表格区写 `min-height: 0`，表格使用 `class="el-table--fit"` 与 `flex: 1`；不得使用 `100vh` 或固定像素表格高度。
- 普通内容区域需要滚动时必须使用 Element Plus `el-scrollbar`，不得用 `overflow: auto/scroll`、`overflow-y-auto`、`overflow-auto` 等原生 CSS/Tailwind 滚动实现；查询区、工具栏和分页置于滚动区域外。`el-table`、`el-tree`、`el-select` 等已有内置滚动能力的 Element Plus 组件优先使用其公开高度、最大高度或组件自身滚动能力，不额外套 `el-scrollbar`。
- v-loading 覆盖的区域如果自身或实际滚动容器可能滚动，loading 期间必须锁定该滚动容器（overflow: hidden 或等效状态类），loading 结束后恢复；局部表格、树、弹窗和地图只锁定其实际覆盖区域，不得误锁整页。
- 新建或修改普通 `el-select` 默认添加 `filterable`；仅用户明确关闭、组件不兼容或需求明确禁止搜索时例外，并说明原因。
- 功能新增或修改时按[业务操作盘点](admin-menu-permission-workflow.md#从业务操作盘点权限)检查本次授权业务范围内全部入口与配置项，包括原有未变动按钮；核对前端鉴权及对应页面菜单下的按钮权限，不能仅扫描已有 `v-auth`。模板指令、已核实公共配置执行链与脚本保护按[权限实现边界](admin-menu-permission-workflow.md#权限实现边界)处理；只含受限操作的容器不留空壳，保留业务条件和不受限展示。用户明确本次不做权限时按其范围记录例外，不做相关配置或请求。表单提交前校验，提交期间禁用，成功后再关闭和刷新。
- 所有业务表单必须从 `@fxft/aura-web-kit/hooks/form` 使用 `useForm`；通过 `validateForm` 校验，通过 `resetForm` 重置字段，通过 `clearFormValidate` 清理复用弹窗的历史校验状态。业务页面禁止直接调用表单实例的 `validate/resetFields/clearValidate`，也不得重复编写对应逻辑。
- 项目接入联邦资源回调后，按使用位置采用模板静态路径、CSS `url()` 或 JS 静态导入，Vite 识别的 public 静态引用默认随 JS 模块或外链样式表定位，运行时 public 路径用 `getPublicResourceUrl`。见[静态资源规范](../knowledge/AURA前端开发规范/样式布局与静态资源规范.md#六vite-打包资源)。
- 业务开发需要颜色时，按 `--el-*` → `--next-*` → `--fxft-*` 的顺序从现有主题变量中选用；变量含义和场景以 `knowledge/AURA前端开发规范/样式布局与静态资源规范.md` 为准。
- 除非用户明确要求，业务开发不得新增或修改 `.el-*`、`:deep(.el-*)`、`--el-*` 重写及全局 Element Plus 样式覆盖；正常使用 Element Plus 组件公开 props 不受影响。
- 不直接创建 axios 实例，不自行处理认证失效，不硬编码域名、IP、Token、Cookie、密码或部署前缀。
- Element Plus 保持本地依赖，并在 Module Federation shared 中配置 singleton，requiredVersion 为 ^2.14.6；Vue、Vue Router、Vue I18n、Pinia 按最新版模块联邦规范共享。
- 地图使用 `FxftMap`；单路和多路视频使用 `FxftWebVideo`、`FxftWebMultiVideo`，不得重复封装底层 SDK。
- 中文文档、注释、提示和新增文本文件使用 UTF-8 无 BOM。
