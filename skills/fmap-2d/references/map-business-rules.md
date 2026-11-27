# 地图业务规则

## 依赖规则

- 任何 2D 地图业务开始前，必须检查 `@fxft/ui-plus`。
- 缺少依赖时，必须先获得用户授权再安装。
- 优先使用 `FxftUiPlusResolver` 按需引入组件和样式。

## 组件规则

- 地图页面必须使用 `FxftMap`。
- 不重复实现 `FxftMap` 已提供的点位、聚合、轨迹、热力、绘制、GeoJSON 能力。
- 不绕过组件库自行引入地图 SDK，除非用户明确要求并说明原因。
- 优先使用 `FxftMap` 公开 Exposes，不直接访问底层地图实例。

## 坐标规则

- `gaodeCorrection` 仅在坐标系已确认且确有纠偏需求时开启；不得凭经验设置。
- `devicePixelRatio`、`drawOnce`、`drawGeojsonActions` 按实际交互与设备性能选择。
- 私有 registry 仅用于依赖安装，不写入业务代码。

统一在适配层转换为：

```typescript
{
  lon: number;
  lat: number;
}
```

后端返回以下字段时需要兼容：

- 经度：`lon`、`lng`、`longitude`
- 纬度：`lat`、`latitude`

无效坐标必须过滤：

- 经度不是有限数字。
- 纬度不是有限数字。
- 经度超出 `-180~180`。
- 纬度超出 `-90~90`。

## 图层命名规则

图层名必须有业务语义，避免使用 `layer1`、`testLayer`、`markerLayer` 等泛名称。

推荐示例：

- `deviceMarkerLayer`
- `vehicleTrackLayer`
- `alarmHeatLayer`
- `fenceDrawLayer`
- `districtGeoJSONLayer`

## 点位规则

- 点位必须有稳定 `id`。
- 点位 `id` 必须优先使用真正唯一的业务主键；资产地图优先使用 `assetId`，设备 ID/编码可能复用时不得作为主键。
- 不要在每次刷新时用当前时间随机生成 id。
- 点位业务数据放入 `customData`，不要散落在事件闭包中。
- 大量点位优先开启聚合。
- 同一实体只进入一个聚合图层；报警、在线、离线等 PNG 状态通过 `updatePointSymbol` 或 `setPointVisible` 表达，PNG/HTML 表现或坐标变化通过 `updatePointMarker` 更新，禁止重复叠加多个聚合层。
- HTML Marker 使用同一稳定点位在原聚合图层中的透明普通 Marker 代理参与聚合；禁止另建孤立 HTML 图层或重复添加同一业务实体。
- 动态事件（例如 SOS）提供有效坐标时，以事件坐标更新匹配到的稳定点位；业务只传 `{ lon, lat }`，由组件转换底层坐标格式。
- HTML Marker 切回图片后必须继续保留原稳定 id、显隐状态和聚合关系。
- 单个或少量点位移除时优先使用 `clearPointById(id, layerName)`，避免 `clearLayer + addPoint` 造成整层重绘和卡顿。
- 新增点位时优先使用 `addPoint(points, { clear: false, ...options }, layerName)` 追加点位。
- 坐标、状态或图标变化时只更新同 id 点位；删除时只调用 `clearPointById`，不得每次数据范围变化都整层重建。
- 只有数据源彻底替换或需要重建聚合配置时，才使用 `clear: true` 或 `clearLayer(layerName)` 做整层同步。
- 地图加载和初始接口数据必须汇入同一个幂等同步入口，避免同一批点位以 `clear: false` 重复追加。
- 整层显隐使用 `setPointLayerVisible`；分类显隐使用 `setPointVisible`。隐藏 marker 不删除数据，但不参与当前聚合数量。

## 点位信息窗与重叠优先级

- 双击资产或通知“查看位置”的目标已明确时，先把业务标识映射到原稳定点位 ID，使用 `openPointInfoWindow`；不要查询私有图层、模拟 DOM 点击或误开页面详情覆盖层。
- 定位后再开窗时，使用 `1.1.5` 的 `await flyTo(...)`，确认结果成功且目标仍是本次选择，再置顶/开窗。新定位取代旧目标或组件已卸载时不回开旧窗口；不使用固定延时猜测动画完成。
- 自定义点位信息窗按需求传 `custom: true`，业务内容提供完整外壳、关闭按钮与必要的箭头、主题样式，关闭通过 `closePointInfoWindow`。地图只负责锚定、跟随和边界避让，不用全局样式覆盖 SDK 默认外壳。
- 需要图标与标签整体置顶时调用 `bringPointToFront`，保留原 ID、图层、坐标和聚合；不以删除重加点位或增加另一套 HTML 图层模拟层级。
- 当业务要求突显最新实时告警（例如收到 SOS 即突出对应资产）时，消息校验通过并关联真实资产后，先完成原稳定 ID 点位的增量同步，再立即调用 `bringPointToFront`；标签归属同步切换到同一目标，不以通知“查看位置”按钮作为唯一置顶入口。连续有效告警按业务接收顺序切换目标，不使用样例 `occurTime` 排序；资产关联、点位同步或详情请求异步返回后须核对接收版本，旧处理不得夺回较新目标、窗口或覆盖其坐标。普通高频遥测没有此业务要求时，不强制逐条置顶。
- 用户业务明确需要时，可同时显示一个重叠点主列表和一个共用 `PointPopup` 侧详情。首次点击重叠 marker 时同时打开列表和左侧首项详情，首项严格按列表显示顺序；通知“查看位置”、树双击等带明确目标的动作同时打开两侧并展示目标详情。两窗组合定位、拖动跟随和 union 边界避让由 `@fxft/ui-plus` 的 `FxftMapInfoWindowGroup` 负责：`default` 主窗、`companion` 侧详情，通过 `companionVisible`、`placement`（`left`/`right`）和 `gap` 配置；共用同一原生 DOM 内容树。业务只提供内容、列表选择和显隐状态，不用 `ElPopover` 或 `view-change` 逐帧计算/跟随位置。此组件要求 `@fxft/ui-plus >= 1.1.6`，已正式发布；使用前核对实际安装版本与导出。已发布 `1.1.5` 的开窗、置顶和动态平滑避让能力不包含该 Group 组件。
- 侧详情切选只更新同一详情，不关闭列表；关闭侧详情只关闭侧窗，关闭列表则两侧都关闭。使用 Group 时，跨资产更新侧详情只更新业务数据，不通过 `openPointInfoWindow` 重开侧窗或自行计算组合布局。无明确业务需求时不强制新增弹窗。
- 当业务要求重叠点窗口跟随最新实时告警时，按消息接收版本更新地图最新目标；通知卡片仍按发生时间倒序，同时间按接收序排列。只更新当前已打开的侧详情，不因推送重新打开用户关闭的详情。比较当前实际显示坐标，不使用旧分组坐标或资产名称代替重叠判断；设备、告警、坐标及处置信息整体绑定同一目标。同资产详情原位更新，不重新查询设备或重开窗口；Group 定位和组合避让由组件负责。未开窗不因告警强制新弹；这些条件和接收序由业务管理，不假定库自动选择告警资产。
- 若要求同坐标只显示一个标签，其归属由业务根据当前可见资产和有效显示坐标计算；主动定位或按业务要求突显的最新实时告警目标优先于默认重叠顺序。标签归属与点位层级一并更新，其他资产及点击重叠列表仍保留。不是按名称去重，也不是删除其余点位。
- 大量点位的标签只为实际需要的点创建 HTML 表现；切换标签时保持图标尺寸和锚点不变，避免 HTML 与图片渲染差异导致尺寸跳动。标签和图标高度通过业务自有 DOM 实测，兼容地图缩放和初始 0 尺寸；绝对定位标签不能撑大 marker 外壳。已开窗口的标签显隐变化须更新公开信息窗配置的 `dy`，复用 Vue 内容，不重新查询设备。此 `dy` 表示锚点间距，不承担视口边界避让。刷新未改变表现时复用原节点，避免反复测量大量 DOM。

## 聚合规则

- `maxClusterRadius` 的单位是屏幕像素，不是固定公里数；实际地图距离随 zoom 和纬度分辨率变化。
- `maxClusterZoom` 控制超过哪个缩放层级后散点显示，不控制图层显隐。
- 缩放、移动、旋转时聚合点贴屏幕或漂移，设置 `forceRenderOnZooming: true`、`forceRenderOnMoving: true`、`forceRenderOnRotating: true`。
- 所有 marker 可能被隐藏时建议设置 `animation: false`，避免恢复聚合时中心跳动或底层读取空范围出现 `getMin` 错误。
- 圆形聚合背景默认使用 `clusterTextAlign: 'center'` 与 `clusterTextVerticalAlign: 'middle'`；`clusterTextDx`、`clusterTextDy` 只用于不规则背景图的视觉中心微调。
- 分类按钮切换不请求、不清空、不重建图层；所有分类关闭时聚合数量应为 0，恢复后数量不得翻倍。

## 轨迹规则

- 轨迹回放至少需要 2 个有效点。
- 无效坐标先过滤，过滤后不足 2 个点时展示空状态或提示。
- 明确传 `playbackMode: 'time' | 'distance'`，不虚构 `mode`，不删除 time 或改写坐标控制模式。`options.speed` 是 distance 米/秒，`setTrackSpeed` 是相对倍率。
- time 使用真实采样跨度与逐点节奏，暂停采样跳点用 `setTrackTime`；distance 按几何距离匀速，跳点用 `setTrackProgress`，真实时钟按业务原始采样索引映射。全部静止禁 distance，有效时间的 time 可播；缺时长不猜固定速度。
- 自动预算是业务策略，与 SDK legacy `playbackMode: 'auto'` 分开；已有公开 API 足够时在业务层选择参数，不复制底层时间驱动，也不强制组件库承载每个业务预算。

### IoT 的可选预算示例

以下仅记录已确认的 IoT 业务，不作为所有地图全局要求：仅业务 auto 按 58 秒预算计算整数 `ceil(spanSeconds / 58)`；540 秒为 10 倍、预计 54 秒，920 秒为 16 倍、预计 57.5 秒。手动 time 1 倍为真实跨度（540 秒=9分钟），2 倍为 270 秒。手动 distance 1 倍取几何总米数 / 有效总跨度（包含停留），2 倍翻倍；不用设备 speed 平均或后端 km 字段，停留段不等待。

业务 auto 倍率超过 1000 且有移动距离时，可改显式 distance 的初始米/秒压缩，并令 SDK 倍率为 1；超长全静止不能靠此解决，auto 可以不可播但手动 time 1 倍仍可用。若要求所有场景都满足时限，须明确非硬实时边界，不能通过篡改 time、坐标或颜色策略规避。手改模式重置 1 倍，手改倍率退出业务 auto 到实际模式，新查询重新算 auto；预计分秒只在显示边界向上取整，内部保留精度。

- 轨迹图层显示/隐藏优先使用 `showTrackLayer()` / `hideTrackLayer()`，不要通过 `clearTrack()` 或重新 `playTrack()` 实现显隐。
- 隐藏轨迹图层时默认应暂停播放，但不能清空轨迹、重绘轨迹或重置进度。

## 热力图规则

- 热力点必须包含经度、纬度和权重值。
- 权重值必须是有效数字。
- 空数据或全量无效数据应先给出空状态，不调用 `setHeat`。
- 热力图图层使用独立业务图层名，便于清理。

## 绘制与 GeoJSON 规则

- 普通位置选择通过 `map-click` 获取坐标，用 `addPoint` 回显唯一 marker，不使用 `startDraw('point')`、`draw-end` 或 `initDraw`；未要求自定义视觉时使用默认 marker，不传图标或尺寸。
- 外部状态驱动绘制或 GeoJSON 样式时使用 `setDrawSymbol` 和 `initDraw` 的 `symbol` 参数，不修改私有字段。

- 交互绘制使用 `startDraw`。
- API 直接绘制使用 `drawByType`。
- GeoJSON 渲染使用 `renderGeoJSON`。
- GeoJSON 渲染前必须校验结构至少具备 `type` 字段。
- 只读围栏或行政区仅作背景、无需点击/选择时，可用 `renderGeoJSON` 的 `layerOptions` 设较低 `zIndex` 并关闭 `geometryEvents`、`hitDetect`，点位聚合层通过 `addPoint` 的 `zIndex` 置于其上，避免背景几何遮挡点位点击。需要选中、编辑或响应事件的围栏保留相应交互；不把所有围栏一律设为不可命中。此透传要求 `>= 1.1.5`，重复渲染已有层时仍须验证层级和命中状态。
- 绘制结束事件 `draw-end` 中只做数据接收和派发，复杂保存逻辑拆到业务方法中。

## 事件规则

- 地图事件回调中不堆叠复杂业务逻辑。
- 事件回调只做轻量转换、状态更新或调用业务方法。
- 需要请求后端时，单独封装 API 方法，避免事件处理器直接写大段请求逻辑。

## 验证规则

交付前至少说明以下验证结果：

- `@fxft/ui-plus` 是否存在。
- `FxftUiPlusResolver` 是否配置。
- 页面是否使用 `FxftMap`。
- 是否没有引入其它地图 SDK。
- 坐标、轨迹、热力、GeoJSON 是否做了有效性过滤。
