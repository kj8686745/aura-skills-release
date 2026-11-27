# FxftMap 地图组件指南

`FxftMap` 是 `@fxft/ui-plus` 提供的 2D 地图组件，封装了底图切换、点位与聚合、轨迹回放、热力图、交互绘制、API 直接绘制和 GeoJSON 渲染能力。

## 基础用法

```vue
<template>
  <FxftMap
    ref="mapRef"
    v-bind="mapInitOptions"
    @load="onMapLoad"
  />
</template>

<script setup lang="ts">
import { ref } from "vue";

const mapRef = ref<any>(null);

const mapInitOptions = {
  center: { lon: 119.3052, lat: 26.07 },
  zoom: 12,
  minZoom: 3,
  maxZoom: 18,
  baseLayers: ["gaodeVec", "gaodeImg"],
  defaultLayer: "gaodeVec",
  showLayerSwitcher: true,
  showMapTool: true,
};

const onMapLoad = (mapInstance: unknown) => {
  console.log("地图加载完成", mapInstance);
};
</script>
```

## 高频 Props

| 属性名 | 类型 | 说明 |
|---|---|---|
| `center` | `{ lon: number; lat: number }` | 地图初始中心点 |
| `zoom` | `number` | 地图初始缩放级别 |
| `minZoom` | `number` | 最小缩放级别 |
| `maxZoom` | `number` | 最大缩放级别 |
| `baseLayers` | `string[]` | 可切换底图列表 |
| `defaultLayer` | `string` | 默认底图 |
| `showLayerSwitcher` | `boolean` | 是否显示底图切换器 |
| `showMapTool` | `boolean` | 是否显示地图工具栏 |
| `devicePixelRatio` | `number` | 渲染像素比；默认使用浏览器值 |
| `gaodeCorrection` | `boolean` | 高德坐标纠偏；仅在坐标系已确认时开启 |
| `drawOnce` | `boolean` | 是否限制一次绘制交互 |
| `drawGeojsonActions` | `boolean` | 是否显示 GeoJSON 绘制动作 |

## 高频 Events

| 事件名 | 说明 |
|---|---|
| `load` | 地图初始化完成 |
| `map-click` | 地图点击 |
| `view-change` | 视图变化，例如缩放、移动、旋转 |
| `marker-click` | 点位点击 |
| `draw-end` | 交互绘制结束 |
| `draw-edit` | 绘制编辑结束 |
| `geojson-upload` | GeoJSON 上传并解析完成 |
| `track-progress` | 轨迹播放进度变化 |
| `track-marker-click` | 轨迹点点击 |
| `track-stopped` | 轨迹停止 |
| `track-batch-progress` | 批量轨迹整体与单轨进度变化 |
| `track-batch-stopped` | 批量轨迹停止 |
| `tool-action` | 地图工具栏动作透出 |
| `rotation-change` | 地图旋转角变化 |

## 高频 Exposes

通过 `mapRef.value?.方法名?.()` 调用。

| 方法 | 说明 |
|---|---|
| `flyTo(options?)` | 地图飞行定位；`>= 1.1.5` 返回 `Promise<boolean>`，需要定位后开窗时等待成功结果 |
| `addPoint(pointsOrPoint, options?, layerName?)` | 添加单点或多点，支持聚合与弹窗 |
| `clearPointById(id, layerName?)` | 按 id 删除点位 |
| `setPointLayerVisible(layerName?, visible?)` | 隐藏/显示整个普通或聚合点位图层；不清空点位和聚合索引 |
| `setPointVisible(id, visible?, layerName?)` | 按稳定点位 id 隐藏/显示 marker；隐藏点不参与当前聚合数量 |
| `updatePointSymbol(id, symbol, layerName?)` | 按稳定点位 id 更新 marker 图标；不移除点位、不改变聚合总数据 |
| `updatePointMarker(id, presentation, layerName?)` | 更新稳定点位的图片/HTML 表现与坐标；支持 PNG ↔ HTML 切换并保留原聚合，要求 `@fxft/ui-plus >= 1.0.37` |
| `openPointInfoWindow(id, options?, layerName?)` | 按原稳定点位 ID 提交开窗并返回 `boolean`；要求 `>= 1.1.5`，不代替业务定位或改变图层显隐 |
| `closePointInfoWindow(id?, layerName?)` | 返回 `boolean`；省略 ID 时关闭该图层全部已登记点位信息窗，要求 `>= 1.1.5` |
| `bringPointToFront(id, layerName?)` | 返回 `boolean`；将原点位的图片或 HTML 表现及聚合代理一并置顶，保留点位与聚合数据；要求 `>= 1.1.5` |
| `playTrack(markerList, options?, layerName?)` | 创建轨迹实例 |
| `playTrackStart()` | 开始轨迹播放 |
| `pauseTrack()` | 暂停轨迹播放 |
| `showTrackLayer()` | 显示轨迹图层及轨迹内部标注，包括轨迹线、起点、终点、当前位置点、轨迹点 marker 和底线；不重绘、不重置进度 |
| `hideTrackLayer(options?)` | 隐藏轨迹图层及轨迹内部标注，默认先暂停播放；不清空轨迹、不重绘、不重置进度。传 `{ pause: false }` 可只隐藏不暂停 |
| `stopTrack()` | 停止轨迹播放 |
| `restartTrack()` | 重播轨迹 |
| `setTrackSpeed(speed)` | 设置轨迹倍速 |
| `setTrackProgress(progress)` | 按距离进度设置播放位置，范围建议 `0~100` |
| `setTrackTime(timeValue)` | 按时间定位轨迹位置 |
| `clearTrack()` | 清空轨迹实例 |
| `setTrackPointsVisible(visible)` | 隐藏/显示轨迹点 marker，不重建轨迹 |
| `playBatchTracks(trackGroups, options?, layerName?)` | 创建相互隔离的批量轨迹；要求 `@fxft/ui-plus >= 1.0.36` |
| `playBatchTracksStart(options?)` / `pauseBatchTracks()` / `stopBatchTracks()` | 控制批量轨迹播放 |
| `setBatchTracksSpeed(speed)` / `setBatchTracksProgress(progress)` | 设置批量轨迹速度或进度 |
| `setBatchTrackPointsVisible(visible)` / `clearBatchTracks()` | 控制批量轨迹点显示或清空实例 |
| `setHeat(points, options?, layerName?)` | 设置并显示热力图 |
| `startDraw(type, layerName?)` | 开始交互绘制 |
| `stopDraw()` | 停止当前绘制 |
| `resetDraw()` | 重置当前绘制状态 |
| `setDrawSymbol(symbol, layerName?)` | 更新指定绘制图层后续交互绘制与 GeoJSON 回显的点、线、面样式 |
| `initDraw(geojson, options?, layerName?)` | 初始化或重新回显可编辑 GeoJSON，`options.symbol` 可同步指定样式 |
| `callDrawTool(action, data)` | 控制绘制工具条 |
| `drawByType(type, data, options?, layerName?)` | 统一 API 绘制入口 |
| `renderGeoJSON(geojson, options?, layerName?)` | 渲染 GeoJSON |
| `clearLayer(layerName)` | 清空指定图层 |
| `removeLayer(layerName)` | 移除指定图层 |
| `fitLayer(layerName, options?)` / `flyToLayer(layerName, options?)` | 定位至图层范围；要求 `>= 1.0.36` |
| `exportImage(options?)` | 导出当前地图图片；要求 `>= 1.0.36` |

## 图层显示隐藏

图层显示/隐藏只控制可见性，不应和点位增删混用。必须使用公开 API：

```typescript
mapRef.value?.setPointLayerVisible?.("deviceMarkerLayer", false);
mapRef.value?.setPointLayerVisible?.("deviceMarkerLayer", true);
```

只隐藏某一类点位时，按稳定点位 id 调用单点显隐；隐藏的 marker 保留在图层与索引中，但不参与当前聚合数量：

```typescript
const setAlarmPointsVisible = (points: Array<{ id: string; alarm: boolean }>, visible: boolean) => {
  points
    .filter((point) => point.alarm)
    .forEach((point) => mapRef.value?.setPointVisible?.(point.id, visible, "deviceMarkerLayer"));
};
```

> 注意：`clearLayer(layerName)` 是清空图层数据，不是隐藏图层。业务页面不得访问 `_layer`、`_clusterLayerMap` 等私有字段。

## 点位与聚合

点位常用字段：

| 字段 | 说明 |
|---|---|
| `id` | 点位唯一标识，必须稳定 |
| `lon` / `lng` / `longitude` | 经度 |
| `lat` / `latitude` | 纬度 |
| `icon` | 图标 URL |
| `markerWidth` / `markerHeight` | 图标尺寸 |
| `customData` | 业务透传数据 |
| `infoWindow` | 信息窗配置 |
| `events` | marker 事件 |

`addPoint` 常用 options：

| 字段 | 说明 |
|---|---|
| `cluster` | 是否启用聚合 |
| `clear` | 添加前是否清空当前图层 |
| `enableClick` | 是否透出 `marker-click` |
| `clusterMarkerRanges` | 聚合图标分级配置 |
| `maxClusterZoom` | 聚合显示的最大缩放层级；地图缩放层级大于该值时不再聚合，自动显示散点。该配置只控制聚合行为，不控制整个图层显隐 |
| `maxClusterRadius` | 当前缩放级别下的屏幕像素半径，不是固定公里数；底层按 `resolution × maxClusterRadius` 换算地图距离 |
| `forceRenderOnMoving` | 地图移动过程中实时重绘聚合画布，避免点位贴在屏幕上漂移 |
| `forceRenderOnZooming` | 地图缩放过程中实时重绘聚合画布，避免聚合点与底图错位 |
| `forceRenderOnRotating` | 地图旋转过程中实时重绘聚合画布，避免聚合点与底图错位 |
| `animation` | 聚合中心过渡动画；全部 marker 可能被隐藏时建议设为 `false`，规避空范围动画跳动和 `getMin` 错误 |
| `clusterTextAlign` | 聚合数字水平对齐；圆形背景默认使用 `'center'`，要求 `>= 1.0.37` |
| `clusterTextVerticalAlign` | 聚合数字垂直对齐；圆形背景默认使用 `'middle'`，要求 `>= 1.0.37` |
| `clusterTextDx` / `clusterTextDy` | 聚合数字相对背景的像素偏移；仅用于不规则 PNG 的视觉中心微调，要求 `>= 1.0.37` |
| `infoWindow` | 默认信息窗配置 |
| `clusterInfoWindow` | 聚合点信息窗配置 |
| `events` | 给 marker 统一绑定事件 |

点位增删建议：

- 单个或少量点位移除时，优先使用 `clearPointById(id, layerName)`，不要为了移除一个点反复 `clearLayer + addPoint` 整层重绘。
- 新增点位时可使用 `addPoint(points, { clear: false, ...options }, layerName)` 追加到已有图层。
- 数据源整体刷新、筛选条件整体变化或聚合配置重建时，才使用 `clear: true` 或 `clearLayer(layerName)`。
- `clearPointById` 的 `id` 必须和添加点位时的点位 `id` 完全一致，聚合图层同样按该 id 删除子点。

### HTML Marker 与原聚合

`@fxft/ui-plus >= 1.0.37` 通过 `updatePointMarker` 让同一稳定点位在图片 Marker 与 HTML Marker 之间切换。HTML Marker 在底层使用透明普通 Marker 代理参与现有聚合：聚合时隐藏 HTML 表现，散开时恢复 HTML 表现，不需要第二套 HTML 图层。

```typescript
const deviceMarkerLayer = "deviceMarkerLayer";

const showEmergencyMarker = (
  pointId: string,
  longitude: number,
  latitude: number,
  content: HTMLElement
) => {
  mapRef.value?.updatePointMarker?.(
    pointId,
    {
      type: "html",
      coordinate: { lon: longitude, lat: latitude },
      content,
      horizontalAlignment: "middle",
      verticalAlignment: "middle",
      dx: 0,
      dy: 0,
    },
    deviceMarkerLayer
  );
};

const restoreImageMarker = (
  pointId: string,
  longitude: number,
  latitude: number,
  markerFile: string
) => {
  mapRef.value?.updatePointMarker?.(
    pointId,
    {
      type: "image",
      coordinate: { lon: longitude, lat: latitude },
      symbol: {
        markerFile,
        markerWidth: 42,
        markerHeight: 49,
      },
    },
    deviceMarkerLayer
  );
};
```

使用约束：

- `pointId` 必须是 `addPoint` 时使用的稳定 id，`layerName` 必须是原聚合图层名。
- 动态事件携带有效坐标时，以事件坐标更新同一稳定点位；业务只传 `{ lon, lat }`，不要构造底层 `Coordinate`、`Point` 或 `Position`。
- HTML 与图片双向切换不能改变点位 id，也不能通过 `clearPointById + addPoint` 模拟更新。
- `content` 优先传可信 DOM 或静态模板；字符串内容不得拼接未经处理的用户输入。
- HTML 内容中的动画由浏览器 DOM/CSS 渲染，透明代理仅负责坐标、点击和聚合计算。

### 按 ID 开窗与点位置顶

以下能力要求 `@fxft/ui-plus >= 1.1.5`，版本核对见[安装规则](ui-plus-installation.md)。`id` 是 `addPoint` 使用的稳定点位 ID，类型为 `string | number`，不一定等于设备 ID；`layerName` 默认 `'markerLayer'`，必须与原点位图层名一致。公开入口处理图片、HTML 和透明聚合代理，业务不读取私有图层或底层实例。

`openPointInfoWindow` 接收信息窗配置，例如 `content`、`custom`、`dy`、`autoPan`；省略配置时沿用该点位原有信息窗配置。它不会展开聚合、显示隐藏图层或替业务选择坐标。目标不存在、不可见或仍在聚合中时不能视为开窗成功，应保留返回结果并按实际状态处理，不用反复重试掩盖调用时序。

公开类型 `FxftPointInfoWindowOptions` 的 `content` 支持字符串、`HTMLElement` 或 `(point) => string | HTMLElement`，其余地图信息窗选项按对象透传。`onClose?: ({ id: string, layerName: string }) => void` 监听真实信息窗的 `hide`，包括地图自动关闭；业务应在这里同步当前弹窗可见状态、停止仅在打开时运行的详情更新。`closePointInfoWindow` 的成功结果只表示找到登记目标并已提交关闭，不等于此前必有可见窗口；关闭整层可传 `undefined` 作为第一个参数。

需求要求自定义外观时传 `custom: true`，由业务组件提供完整表面、圆角、阴影和关闭按钮；侧详情不显示箭头，列表或普通信息窗按既有业务样式显示箭头。关闭按钮调用 `closePointInfoWindow`。内容优先使用可信 `HTMLElement`，业务名称用 `textContent` 写入。调用方自己的弹窗容器负责外壳 CSS 及层级，须验证信息窗高于 HTML 点位，不靠持续增大点位层级解决遮挡。

需要先定位再打开时，先确认地图 `load`、目标已绘制及其有效坐标，再等待 `flyTo`。`FxftMapFlyToOptions` 的 `center` 支持 `{ lon, lat }` 或 `[lon, lat]`，可省略并沿用当前中心；`zoom`、`pitch`、`bearing`、`duration` 仍为可选定位参数。成功表示已到达目标中心及传入的缩放，且连续两次检查不处于动画或交互中，不表示所有瓦片或业务详情接口已加载。新定位会令旧等待返回 `false`，动画中断、卸载或超时同样返回 `false`；等待上限可传正数 `timeoutMs`，缺省为 `max(5000, duration + 2000)` 毫秒，未传有效时长时 `duration` 按 0 计算。业务不打开旧目标，也不用固定 `setTimeout` 代替完成结果。

```typescript
const deviceMarkerLayer = "deviceMarkerLayer";
let locateRequest = 0; // 新目标使旧定位后的开窗意图失效；卸载时也递增。
let activePopupId: string | undefined; // 只标记当前正在展示的业务弹窗，不复制地图注册表。
onBeforeUnmount(() => {
  locateRequest += 1;
  mapRef.value?.closePointInfoWindow?.(undefined, deviceMarkerLayer);
  activePopupId = undefined;
}); // 与页面既有 Vue 生命周期导入合并。

const locateAndOpenPoint = async (
  pointId: string,
  coordinate: { lon: number; lat: number },
  zoom: number,
  content: HTMLElement
) => {
  const request = ++locateRequest;
  const completed = await mapRef.value?.flyTo?.({ center: coordinate, zoom });
  if (!completed || request !== locateRequest) return false;
  // 若业务只保留一个同坐标标签，先将标签归属更新为该目标，再置顶整个点位。
  mapRef.value?.bringPointToFront?.(pointId, deviceMarkerLayer);
  const opened = mapRef.value?.openPointInfoWindow?.(
    pointId,
    {
      content,
      custom: true,
      autoOpenOn: "manual",
      autoPan: true,
      onClose: ({ id }: { id: string }) => {
        if (activePopupId !== id) return;
        activePopupId = undefined;
        // 同步本窗口的可见状态，并停止仅在打开期间运行的详情更新。
      },
    },
    deviceMarkerLayer
  ) ?? false;
  if (opened) activePopupId = pointId;
  return opened;
};

const closePointPopup = (pointId: string) =>
  mapRef.value?.closePointInfoWindow?.(pointId, deviceMarkerLayer);
```

`zoom` 由业务的聚合配置和地图上下限决定；需要散点时应超过该图层的 `maxClusterZoom`，不要把示例值当全项目常量。`bringPointToFront` 不创建新点、不修改业务坐标，也不会决定标签归属；若同坐标只展示一个标签，业务须同步其选中/置顶目标，避免图标已置顶而标签仍属于另一资产。

### 主窗与侧详情组合

重叠点列表需要与侧详情一起锚定、拖动跟随并按两者 union 边界避让时，使用组件库新增的 `FxftMapInfoWindowGroup`。公开配置包含 `default` 主窗、`companion` 侧详情、`companionVisible`、`placement: 'left' | 'right'` 和 `gap`；组合内容在同一原生 DOM 树中。业务负责内容、列表选择与显隐状态，组合定位和避让由组件负责，不使用 `ElPopover` 或 `view-change` 逐帧计算位置。

要求 `@fxft/ui-plus >= 1.1.6`（已正式发布），不包含在 `1.1.5`。在业务已有的信息窗 Vue 内容树内使用下列组件；按项目 Resolver 或全量注册加载组件和样式。`companionVisible` 默认 `false`、`placement` 默认 `left`、`gap` 默认 `12`（内容 CSS 像素）。

```vue
<template>
  <FxftMapInfoWindowGroup :companion-visible="detailVisible" placement="left" :gap="12">
    <section class="overlap-list">
      <button @click="detailVisible = true">查看选中资产</button>
      <button @click="emit('close')">关闭列表</button>
      <slot />
    </section>
    <template #companion>
      <section class="asset-detail">
        <button @click="detailVisible = false">关闭详情</button>
        <slot name="detail" />
      </section>
    </template>
  </FxftMapInfoWindowGroup>
</template>
<script setup lang="ts">
import { ref } from "vue";
const detailVisible = ref(true); // 此示例业务要求首次同时打开两侧。
const emit = defineEmits<{ close: [] }>(); // 父级沿原公开入口关闭整个信息窗并释放内容。
</script>
```

将此业务组件渲染到既有的 `popupElement`，用 `openPointInfoWindow(pointId, { custom: true, content: popupElement }, layerName)` 打开；复用已有 Vue 上下文和卸载方式，不为切选重新创建窗口。Group 不接收坐标、不自行创建原生信息窗；地图拖动跟随、组合 union 测量和避让由 FxftMap 管理。主窗保留箭头，侧详情不另建箭头。两侧各自的长正文按下节组织滚动与固定头尾，不在业务中复制 union 算法。

### 动态避让与超高窗口

以下能力要求 `@fxft/ui-plus >= 1.1.5`，版本状态及核对方式见[安装规则](ui-plus-installation.md)。`openPointInfoWindow` 和 `addPoint` 的普通点位 `infoWindow` 入口默认按地图容器边界避让；打开窗口、HTML 内容尺寸变化或地图容器尺寸变化时重新测量，越界时只平移必要距离，不改变业务坐标、地图缩放或窗口层级。默认避让动画为 240ms；`autoPanDuration` 是现有透传选项，可按需覆盖。尺寸检查遇到地图动画时延后到视图稳定；用户单独拖图、定位另一个点，不会把旧窗口拉回。

- `autoPanPadding` 支持数字或 `{ top?, right?, bottom?, left? }`，单位为地图容器的 CSS 像素；默认每边 12，对象中未指定的边独立回退 12。按实际遮挡区域为工具栏等预留边距，不把示例值作为全项目固定偏移。需要跟随遮挡控件尺寸变化时，业务可传入稳定的 Vue `reactive` 边距对象，更新四边值后重新检查。
- 控件尺寸须从实际 `HTMLElement`、原生元素 ref 或组件明确公开的 `rootElement` 测量；Vue Fragment 组件的 `$el` 可能是 `#text` 占位，不能把它当作可测量的根元素。
- `autoPan: false` 同时退出自动平移和可用高度注入。不要为避免无条件居中而关闭它；默认避让只在窗口越界时移动。
- `custom: true` 时，窗口外层 DOM 会得到 `--fxft-map-info-window-max-height`，表示按地图可用高度及安全距离计算、换算到窗口自身 CSS 像素的最大高度。业务消费该变量限制窗口高度，并按项目规则安排正文滚动；不写固定业务高度，组件不会擅自包裹业务内容。窗口隐藏、移除或替换时，观察资源释放并恢复原内联变量，重新显示后恢复检测。

自定义内容应让标题、关闭和底部操作保持可见，超高部分使用正文滚动。正文上限须传给 `ElScrollbar` 的公开 `max-height` 属性；只限制外壳高度、让正文 Flex 收缩，可能裁掉内容而未形成内部滚动。按实际头尾尺寸扣除可用高度，例如在已有弹窗组件中采用以下布局，正常内容仍保持自然高度：

```vue
<template>
  <div class="business-popup">
    <header ref="headerRef" class="business-popup-header"><slot name="header" /></header>
    <ElScrollbar class="business-popup-body" :max-height="bodyMaxHeight">
      <slot />
    </ElScrollbar>
    <footer ref="actionsRef" class="business-popup-actions"><slot name="actions" /></footer>
  </div>
</template>

<script setup lang="ts">
import { computed, shallowRef } from "vue";
import { useElementSize } from "@vueuse/core";

const headerRef = shallowRef<HTMLElement | null>(null); // 标题及关闭区的实际尺寸。
const actionsRef = shallowRef<HTMLElement | null>(null); // 底部操作区的实际尺寸。
const { height: headerHeight } = useElementSize(
  headerRef,
  { width: 0, height: 0 },
  { box: "border-box" }
);
const { height: actionsHeight } = useElementSize(
  actionsRef,
  { width: 0, height: 0 },
  { box: "border-box" }
);
const bodyMaxHeight = computed(() =>
  `max(0px, calc(var(--fxft-map-info-window-max-height) - ${
    headerHeight.value + actionsHeight.value + 2
  }px))`
); // 扣除实测头尾和本例根容器上下各1px边框，不写死标题或操作区高度。
</script>

<style scoped>
.business-popup {
  display: flex;
  flex-direction: column;
  max-height: var(--fxft-map-info-window-max-height);
  box-sizing: border-box;
  border: 1px solid var(--el-border-color-lighter);
}
.business-popup-header,
.business-popup-actions {
  flex-shrink: 0;
}
.business-popup-body {
  flex: 1 1 auto;
  min-height: 0;
  height: auto;
}
</style>
```

打开时可按当前地图内工具栏范围设置安全距离，其他参数沿用原点位信息窗配置：

```typescript
mapRef.value?.openPointInfoWindow?.(pointId, {
  custom: true,
  content: popupElement,
  autoPanPadding: { top: 16, bottom: 48 },
}, deviceMarkerLayer);
```

动态避让由 `FxftMap` 负责，业务不要用固定 `dy` 伪造视口避让、复制底层边界算法或修改 CDN 地图库。标签显隐导致图标与标签整体高度变化时，应从业务自己的 DOM 实测并更新公开信息窗配置的 `dy`；这是标签与窗口锚点的间距。标签切换保持图标尺寸和锚点不变，兼容缩放及初始 0 尺寸测量；绝对标签不能撑大 marker 外壳。更新已开窗的 `dy` 时复用现有 Vue 内容，不重新查询设备。重叠资产选择窗也应走上述公开入口；`clusterInfoWindow`、轨迹自建窗口及直接调用底层 `marker.setInfoWindow()` 的窗口不在本能力覆盖范围，不能据普通点位验证宣称它们已支持。

### 聚合数字对齐

圆形聚合背景使用以下默认配置，组件与底层会用 Canvas 原生 `textAlign` 和 `textBaseline` 保证一位数、多位数真实居中：

```typescript
{
  clusterTextAlign: "center",
  clusterTextVerticalAlign: "middle",
  clusterTextDx: 0,
  clusterTextDy: 0,
}
```

只有聚合背景 PNG 的视觉中心不在几何中心时，才通过 `clusterTextDx`、`clusterTextDy` 做像素级微调。圆形背景不得用字符宽度或固定左偏移手工计算居中。

## 地图选点

设备安装位置、地址选择等普通单点选址不是几何绘制场景。`FxftMap` 会通过 `map-click` 原样透传底层地图左键点击事件，应从 `payload.coordinate.x` 读取经度、从 `payload.coordinate.y` 读取纬度，再使用普通点位 API 回显唯一 marker。

```vue
<template>
  <FxftMap ref="mapRef" @map-click="handleMapClick" />
</template>

<script setup lang="ts">
import { ref } from "vue";

type SelectedLocation = {
  longitude: number;
  latitude: number;
};

const mapRef = ref<any>(null);
const selectedLocation = ref<SelectedLocation | null>(null);
const locationPickerLayer = "locationPickerMarkerLayer";

const updateSelectedLocation = (longitude: number, latitude: number) => {
  if (!Number.isFinite(longitude) || !Number.isFinite(latitude)) return;
  if (longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) return;

  selectedLocation.value = { longitude, latitude };
  mapRef.value?.addPoint?.(
    {
      id: "selected-location",
      lon: longitude,
      lat: latitude,
    },
    {
      clear: true,
      cluster: false,
      enableClick: false,
    },
    locationPickerLayer
  );
};

const handleMapClick = (payload: any) => {
  updateSelectedLocation(
    Number(payload?.coordinate?.x),
    Number(payload?.coordinate?.y)
  );
};

// 中文地址查询得到坐标后，也调用此方法，保证搜索选址与点击选址行为一致。
const handleAddressResolved = (longitude: number, latitude: number) => {
  updateSelectedLocation(longitude, latitude);
};
</script>
```

使用约束：

- 单点选址不得使用 `startDraw("point")`、`draw-end` 或 `initDraw`；这些 API 只用于需要编辑、保存为 GeoJSON 的几何绘制。
- 选中点使用固定 id、独立语义图层和 `clear: true`，确保地图上始终只有一个选址 marker。
- 未要求自定义 marker 时，不传 `icon`、`markerWidth`、`markerHeight`，直接使用组件默认 marker。
- 中文地址搜索与鼠标点击必须汇入同一个坐标和 marker 更新方法，避免表单值与地图回显不一致。
- 地址查询、正向解析或逆解析优先复用项目已有 API；不得为了选点额外引入高德、百度等地图 SDK。
- 表单接口仅接收地址时只提交地址；后端已提供经纬度字段时按真实字段提交，禁止猜测字段名。

### 统一聚合与增量同步

- 同一业务实体只进入一个聚合图层。报警、在线、离线等状态使用 `updatePointSymbol` 切换图标，或使用 `setPointVisible` 控制分类显隐，不要再叠加第二个报警聚合层。
- 点位 id 必须使用真正唯一的业务主键。资产场景优先使用 `assetId`；当设备 ID 或设备编码可能被多个资产复用时，不得优先使用设备字段。
- 首次地图加载与接口数据到达必须汇入同一个幂等同步入口，避免同一批点位以 `clear: false` 追加两次。
- 维护 `id → 数据快照`：新增 id 才追加，缺失 id 才调用 `clearPointById`，坐标或状态变化才更新同 id 点位。按钮显隐不请求、不清空、不重建图层。
- 分类按钮关闭后，对应 marker 应退出当前聚合数量；所有分类都关闭时地图无点且聚合数量为 0，恢复后数量不翻倍。

### 聚合半径为什么不是固定公里

`maxClusterRadius` 的单位是屏幕像素。底层在每个 zoom 下按地图分辨率换算，因此同一个 `220` 在不同缩放级别对应不同的实际距离。这样放大地图时聚合会自然散开，缩小时会自然合并。

如果业务明确要求固定公里范围，不应直接把公里数填入 `maxClusterRadius`；需要根据当前纬度与 zoom 动态换算像素，并在 `view-change` 后更新聚合配置。普通监控地图优先保留像素语义，以获得稳定的视觉密度和更低的重建成本。

### 缩放时聚合点移动或漂移

现象：缩放、拖动或旋转时底图先变化，聚合点短暂贴在屏幕原位置，结束后再跳到新位置。

解决：创建聚合层时启用交互过程实时重绘；这会重绘当前聚合结果，不会清空 marker 或重建业务数据。

```typescript
mapRef.value?.addPoint?.(
  points,
  {
    cluster: true,
    clear: false,
    maxClusterRadius: 220,
    maxClusterZoom: 17,
    forceRenderOnMoving: true,
    forceRenderOnZooming: true,
    forceRenderOnRotating: true,
    animation: false,
    clusterTextAlign: "center",
    clusterTextVerticalAlign: "middle",
    clusterTextDx: 0,
    clusterTextDy: 0,
  },
  "deviceMarkerLayer"
);
```

其中 `forceRenderOnZooming` 解决缩放错位，`forceRenderOnMoving` 解决拖动错位，`forceRenderOnRotating` 解决旋转错位。若业务允许所有 marker 隐藏，设置 `animation: false` 可避免从 0 个可见点恢复时聚合中心动画读取空范围。稳定重绘不得在视图未改变时销毁并重建普通 Marker、HTML Marker 或聚合图标。

## 轨迹回放

轨迹点常用字段：

| 字段 | 说明 |
|---|---|
| `lon` / `lng` / `longitude` | 经度 |
| `lat` / `latitude` | 纬度 |
| `time` | Unix 毫秒数或可解析日期字符串，明确时区；数值秒戳须先转换 |

`playTrack` 常用 options：

| 字段 | 说明 |
|---|---|
| `playbackMode` | `auto`（默认兼容旧路径）、`time` 或 `distance`；精确机制及版本见下节 |
| `speed` | 显式 distance 的基准米/秒；auto 无有效首末时间时也使用，FxftMap 默认 100 |
| `playNow` | 是否创建后立即播放 |
| `fit` | 是否自动缩放到轨迹范围 |
| `mapUnFollow` | 地图是否不跟随轨迹点 |
| `lineWidth` / `lineColor` / `lineOpacity` | 轨迹线样式 |
| `baseLine` / `baseLineWidth` / `baseLineColor` | 底线样式 |
| `icon` | 运动点图标 |
| `startIcon` / `endIcon` | 起点和终点图标 |
| `showMarker` | 是否显示每一个轨迹点 marker |
| `colorStrategy` | 按轨迹点属性给线段着色 |

注意：有效轨迹点少于 2 个时不应创建轨迹。

### 两种播放模式

SDK 3.3.0 支持 `playbackMode`，不存在 `mode` 参数。组件/SDK 双契约见[安装与版本要求](ui-plus-installation.md#轨迹显式模式的组件与外部资源契约)。

| 配置 | 时间与位置语义 | 速度控制 |
| --- | --- | --- |
| `time` | 首末 time 有效且末点晚于首点；保留前、中、后静止与非均匀采样节奏 | 基准秒数为首末时间差；`options.speed` 不决定时长，`setTrackSpeed(rate)` 设置相对倍率 |
| `distance` | 按几何折线匀速；停留的零距离段不等待，仍保留原点与 time | 基准秒数为几何米数 / `options.speed`，再除以相对倍率 |
| `auto` 或未传 | 沿用旧路径，按可解析的有效递增首末时间推断，否则按距离 | 保留旧时间推断和着色边界，不能将显式模式的精确机制推广到 auto |

两种显式模式使用同一帧时钟，颜色策略不再产生逐段 16ms 累积；不能通过删除 time、裁剪折点或伪造颜色策略控制时长。倍率仍为 `0.1~1000`，设备点属性 `speed` 与播放速度分开。显式 time 首末时间无效或非法模式会抛错，不回落；不据此要求所有中间点严格递增，按接口真实时间质量处理。

### 精确时间与进度定位

显式 time 的 `currentTime` 为真实播放采样时间；暂停后 `setTrackTime(point.time)` 可精确跳到采样时刻，再继续不会回跳。数值优先解释为首末范围内的绝对时间，否则为相对起点毫秒，并限制在轨迹时段内。同时间多坐标取该时刻末采样；需要区分先前几何位置时用几何进度。

`setTrackProgress(percent)` 通常是几何百分比；time 模式在停留平台取首次到达时刻，0/100 定位首末，**整条静止的 time 轨迹**才按时间百分比。不要用距离百分比定位某次停留中的精确时刻。跨页采样行先映射业务已有的全轨迹索引，页内 index 不等于全轨迹 index。

显式 distance 的时间字段沿用 0；真实时钟展示由业务保留原始时间与累计距离索引，按两侧采样插值，不将全程距离百分比线性套到首末时间。距离暂停跳点使用累计几何距离百分比的 `setTrackProgress`，不依赖 `setTrackTime` 映射真实采样时间。全部静止时不能以零速度启动 distance，有有效跨度的 time 仍可播放。时间先按接口时区归一 Unix 毫秒，不默认套用某业务时区。两种手动模式与可选预算见[轨迹模板](../templates/fxft-map-track.md)。

轨迹显示/隐藏优先使用 `showTrackLayer()` / `hideTrackLayer()`，不要用 `clearTrack()` 或重新 `playTrack()` 代替显隐。`hideTrackLayer()` 会同时隐藏轨迹线、起点、终点、当前位置点、轨迹点 marker 和底线，默认暂停播放但不清空轨迹、不重绘、不重置进度；传 `{ pause: false }` 可只隐藏不暂停。

`track-progress` 的 `payload` 常用字段：

| 字段 | 说明 |
|---|---|
| `distanceProgress` | 距离进度百分比，范围通常为 `0~100` |
| `timeProgress` | 时间进度百分比，范围通常为 `0~100` |
| `currentTime` | 当前播放时间戳，没有有效时间时通常为 `0` |
| `startTime` | 轨迹起始时间戳，没有有效时间时通常为 `0` |
| `endTime` | 轨迹结束时间戳，没有有效时间时通常为 `0` |
| `totalDistance` | 轨迹总距离 |
| `nowDistance` | 当前已播放距离 |
| `playState` | 播放状态，例如 `running`、`paused`、`finished` |

时间模式展示时间轴使用 `timeProgress`、`currentTime`、`startTime`、`endTime`；距离模式的真实时钟按上节另行映射，位置控制使用 `distanceProgress`。

## 热力图

热力点支持：

```typescript
type HeatPoint = [number, number, number] | { lon: number; lat: number; value: number };
```

`setHeat` 常用 options：

| 字段 | 说明 |
|---|---|
| `radius` | 热力半径 |
| `blur` | 模糊程度 |
| `max` | 热力值上限 |
| `minOpacity` | 最小透明度 |
| `gradient` | 颜色梯度映射 |

## 绘制与 GeoJSON

本节只适用于需要编辑或保存为 GeoJSON 的点、线、圆、矩形、多边形。普通位置选择遵循“地图选点”章节，不进入绘制模式。

常用方法：

| 方法 | 说明 |
|---|---|
| `startDraw(type, layerName?)` | 交互绘制点、线、圆、矩形、多边形 |
| `setDrawSymbol(symbol, layerName?)` | 设置指定绘制图层后续交互绘制与 GeoJSON 回显的样式 |
| `initDraw(geojson, options?, layerName?)` | 初始化或重新回显可编辑 GeoJSON；`options` 支持 `clear`、`fitView`、`flyTo` 和 `symbol` |
| `callDrawTool("setToolVisible", boolean)` | 显示或隐藏绘制工具条 |
| `callDrawTool("setToolBarlist", string[])` | 设置工具条可见绘制类型 |
| `drawByType(type, data, options?, layerName?)` | 通过结构化数据或 GeoJSON 字符串绘制 |
| `renderGeoJSON(geojson, options?, layerName?)` | 渲染 GeoJSON |

`renderGeoJSON` 常用 options：

| 字段 | 说明 |
|---|---|
| `clear` | 渲染前是否清空 |
| `fitView` | 是否自动定位到图形范围 |
| `flyTo` | 是否以飞行动画定位 |
| `layerOptions` | `>= 1.1.5` 的图层配置，支持 `zIndex?: number`、`geometryEvents?: boolean`、`hitDetect?: boolean`；对新建和复用的 GeoJSON 层均应用 |

### 只读背景图层与点位点击

当围栏、行政区等 GeoJSON 只作背景而不需要几何点击/选择时，可通过 `FxftGeoJSONRenderOptions.layerOptions` 降低层级并关闭命中，让上方点位保持可点击：

```typescript
mapRef.value?.renderGeoJSON?.(
  enabledFenceGeoJSON,
  {
    clear: true,
    fitView: false,
    layerOptions: { zIndex: 10, geometryEvents: false, hitDetect: false },
  },
  "backgroundFenceLayer"
);
// 点位层创建时使用更高层级；仍复用原稳定点位和聚合配置。
mapRef.value?.addPoint?.(
  points,
  { cluster: true, clear: false, zIndex: 100 },
  "deviceMarkerLayer"
);
```

`FxftGeoJSONLayerOptions` 的 `zIndex` 是图层级别，与 `bringPointToFront` 调整同层点位的职责不同。示例数值只是背景低于点位的相对层级，须与项目其它图层协调；`geometryEvents: false` 与 `hitDetect: false` 只适合无交互的背景。需要选中、编辑或监听围栏事件时保留交互，不套用此关闭配置。`layerOptions` 每次渲染都会作用于新建或复用的图层，不改变几何自身样式、坐标和业务数据。

### 动态绘制样式

当业务外部状态改变而图形样式需要同步变化时，统一通过公开 API 更新。未产生图形时，先设置下一次交互绘制的样式；已有图形时，使用新样式重新回显已有 GeoJSON。

```typescript
const getDrawSymbol = () => ({
  lineColor: "#2563eb",
  lineWidth: 2,
  polygonFill: "#2563eb",
  polygonOpacity: 0.28,
});

// 未绘制：影响后续交互绘制。
mapRef.value?.setDrawSymbol?.(getDrawSymbol(), "editableDrawLayer");

// 已有图形：同步刷新当前可编辑图形的样式和视图。
mapRef.value?.initDraw?.(
  geojson,
  { clear: true, fitView: true, symbol: getDrawSymbol() },
  "editableDrawLayer"
);
```

> 业务页面不得访问或修改 `_options`、`_drawTool`、`_geometry` 等私有字段。`setDrawSymbol` 与 `initDraw` 的 `symbol` 参数是动态样式的唯一业务调用入口。

## 注意事项

1. 通过 `ref` 调用方法前，要确认 `mapRef.value` 已存在。
2. `playTrack` 至少传入 2 个有效轨迹点。
3. `setTrackProgress(progress)` 建议传入 `0~100`。
4. `callDrawTool` 是工具条控制能力，调用前确认 action 和 data。
5. 传入非法 GeoJSON 或非法坐标数据时，图形可能无法渲染。

## 本次用法核对来源

2026-11-25 核对 ui-plus 1.1.7/1.1.8 的 `components/map/map.vue`、根 `index.d.ts`、默认 Loader 及实际安装包；SDK 3.3.0 的 `src/modules/track/track.js`、`samplePlayback.js` 与 `docs/knowledge-base/Track.md`，源码提交 `16accc6`（本地已提交、未 push）。外部脚本摘要见[安装规则](ui-plus-installation.md#轨迹显式模式的组件与外部资源契约)。这是版本证据，不要求使用技能时存在固定机器目录。SDK 与最终 IIFE 各通过 210/210 隔离 Mock 检查（含颜色与生命周期），不等同真实业务全场景验收。

IoT 实际 API `https://iotbus.ztzuc.com`、业务 Mock 关闭，页面 Fmap.VERSION=3.3.0：93 个同坐标采样跨度 920 秒，业务 auto 16 倍自然结束实测 57515.9ms、100%、终时 11:35:50；手动 time 1 倍预计 15分20秒、2 倍 7分40秒，distance 禁用。第 2 页采样 11:23:50 暂停跳时后继续至 11:23:51 无回跳。此为真实静止轨迹验收，不能宣称真实混合移动/停留场景已验收；混合场景的主要证据是上述 SDK 隔离 Mock。调度、暂停和后台节流仍不构成硬实时时限保证。
