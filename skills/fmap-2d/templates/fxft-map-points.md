# FxftMap 点位与聚合模板

适用于设备点位、告警点位、人员点位等地图展示场景。

```vue
<template>
  <div class="map-page">
    <FxftMap
      ref="mapRef"
      v-bind="mapInitOptions"
      @load="onMapLoad"
      @marker-click="onMarkerClick"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue";

type RawDevice = {
  id: string | number;
  assetId?: string | number;
  name: string;
  lng?: number;
  lon?: number;
  longitude?: number;
  lat?: number;
  latitude?: number;
  status?: string;
};

type MapPoint = {
  id: string | number;
  lon: number;
  lat: number;
  customData: RawDevice;
};

const mapRef = ref<any>(null);
const deviceMarkerLayer = "deviceMarkerLayer";

const mapInitOptions = {
  center: { lon: 119.3052, lat: 26.07 },
  zoom: 12,
  baseLayers: ["gaodeVec", "gaodeImg"],
  defaultLayer: "gaodeVec",
  showLayerSwitcher: true,
  showMapTool: true,
};

const getNumberValue = (...values: Array<unknown>) => {
  const value = values.find((item) => Number.isFinite(Number(item)));
  return value === undefined ? undefined : Number(value);
};

const normalizeDevicePoint = (item: RawDevice): MapPoint | null => {
  const lon = getNumberValue(item.lon, item.lng, item.longitude);
  const lat = getNumberValue(item.lat, item.latitude);

  if (lon === undefined || lat === undefined) return null;
  if (lon < -180 || lon > 180 || lat < -90 || lat > 90) return null;

  return {
    id: item.assetId || item.id,
    lon,
    lat,
    customData: item,
  };
};

const renderDevicePoints = (rawList: RawDevice[]) => {
  const points = rawList
    .map(normalizeDevicePoint)
    .filter((item): item is MapPoint => Boolean(item));

  mapRef.value?.addPoint?.(
    points,
    {
      cluster: true,
      clear: false,
      enableClick: true,
      markerWidth: 36,
      markerHeight: 36,
      // 聚合显示的最大缩放层级；超过该层级后自动散点
      maxClusterZoom: 17,
      // 单位为屏幕像素，不是固定公里数
      maxClusterRadius: 220,
      // 交互过程实时重绘，避免聚合点贴屏幕或与底图错位
      forceRenderOnMoving: true,
      forceRenderOnZooming: true,
      forceRenderOnRotating: true,
      // 支持全部 marker 隐藏时关闭中心过渡，规避空范围动画跳动
      animation: false,
      // 圆形聚合背景使用真实水平、垂直居中；不规则背景再用 dx/dy 微调
      clusterTextAlign: "center",
      clusterTextVerticalAlign: "middle",
      clusterTextDx: 0,
      clusterTextDy: 0,
      clusterMarkerRanges: [
        { min: 0, width: 40, height: 40, textSize: 12 },
        { min: 10, width: 46, height: 46, textSize: 12 },
      ],
    },
    deviceMarkerLayer
  );
};

const onMapLoad = async () => {
  // 替换为真实接口数据
  const deviceList: RawDevice[] = [];
  renderDevicePoints(deviceList);
};

const onMarkerClick = (event: any) => {
  const device = event?.customData;
  if (!device) return;
  console.log("点位点击", device);
};

const clearDevicePoints = () => {
  mapRef.value?.clearLayer?.(deviceMarkerLayer);
};

const removeDevicePoint = (id: string | number) => {
  mapRef.value?.clearPointById?.(id, deviceMarkerLayer);
};

const appendDevicePoints = (rawList: RawDevice[]) => {
  renderDevicePoints(rawList);
};

const setDeviceLayerVisible = (visible: boolean) => {
  mapRef.value?.setPointLayerVisible?.(deviceMarkerLayer, visible);
};

const setDeviceVisible = (id: string | number, visible: boolean) => {
  mapRef.value?.setPointVisible?.(id, visible, deviceMarkerLayer);
};

const updateDeviceIcon = (id: string | number, markerFile: string) => {
  mapRef.value?.updatePointSymbol?.(id, { markerFile }, deviceMarkerLayer);
};

const showHtmlDeviceMarker = (
  id: string | number,
  longitude: number,
  latitude: number,
  content: HTMLElement
) => {
  mapRef.value?.updatePointMarker?.(
    id,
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

const restoreImageDeviceMarker = (
  id: string | number,
  longitude: number,
  latitude: number,
  markerFile: string
) => {
  mapRef.value?.updatePointMarker?.(
    id,
    {
      type: "image",
      coordinate: { lon: longitude, lat: latitude },
      symbol: {
        markerFile,
        markerWidth: 36,
        markerHeight: 36,
      },
    },
    deviceMarkerLayer
  );
};
</script>

<style scoped>
.map-page {
  width: 100%;
  height: 100%;
  min-height: 480px;
}
</style>
```

## 使用要点

- 点位 `id` 必须稳定并真正唯一；资产场景优先使用 `assetId`，不要默认设备 ID/编码不会重复。
- 大量点位建议开启 `cluster: true`。
- 同一实体只进入一个聚合图层；普通 PNG 状态使用 `updatePointSymbol` 切换图标，PNG/HTML 表现或坐标更新使用 `updatePointMarker`，分类开关使用 `setPointVisible`。
- HTML Marker 复用原稳定 id 和原聚合图层，通过透明普通 Marker 代理参与聚合；不得另建 HTML 图层或重复点位。
- 动态事件坐标有效时，以事件 `{ lon, lat }` 更新同一点位；不要向业务代码暴露底层坐标类型。
- HTML `content` 优先使用可信 DOM 或静态模板，不拼接未经处理的用户输入。

## 定位后打开自定义信息窗

双击资产或通知定位的目标已明确时，使用 `@fxft/ui-plus >= 1.1.5` 的 `flyTo` 完成结果及 `openPointInfoWindow`，不要把业务资产 ID 直接当成其它图层的点位 ID。点位与图层必须已存在；如需从聚合展开，业务选择合法的散点缩放级别后定位，再置顶/开窗。

完整最小调用及自定义关闭约定见[按 ID 开窗与点位置顶](../references/map-component-guide.md#按-id-开窗与点位置顶)。保留原点位 ID 和图层，使用 `bringPointToFront` 调整图片/HTML 的共同层级，不通过删除重加或另建 HTML 点位模拟置顶。是否只显示同坐标最上层标签由业务制定，不应删除其余资产或破坏原重叠选择。

窗口内容会因 SOS、反馈等动态增高时，另按[动态避让与超高窗口](../references/map-component-guide.md#动态避让与超高窗口)核对 `>= 1.1.5` 的实际包能力，使用组件边界避让并让业务正文消费可用高度滚动，不通过固定 `dy` 下移窗口。

- 维护 `id → 数据快照` 做增量同步：新增点只追加、删除点只调用 `clearPointById`、变化点只更新同 id；不要每次刷新全量 `clear: true`。
- 地图加载完成和初始接口返回必须调用同一个幂等同步入口，避免同一批点以 `clear: false` 追加两次。
- `maxClusterRadius` 是像素语义，实际公里数会随 zoom 变化。
- 缩放时聚合位置漂移时启用 `forceRenderOnZooming`；拖动、旋转分别启用 `forceRenderOnMoving`、`forceRenderOnRotating`。全部点可隐藏时同时设置 `animation: false`。
- 圆形聚合数字使用 `center` / `middle`；只有不规则背景才用 `clusterTextDx`、`clusterTextDy` 微调，并验证多位数仍居中。
- 点击事件可通过 `@marker-click` 处理，业务数据放在 `customData`。

### 实时告警到达即置顶

当业务要求收到 SOS 等实时告警就突出对应资产时，在接收流程中完成消息校验、真实资产关联、原稳定 ID 点位的增量同步，并把同坐标唯一标签归属切到该目标，再执行公开置顶调用：

```typescript
// 放在业务现有增量同步成功的分支内；point 是已关联真实资产的归一化点位。
// 接收序、当前窗口身份及重叠判断均为业务状态，不是 SDK 属性。
if (arrivalVersion === latestMapTargetVersion) {
  // 同坐标唯一标签归属由业务同步到 point.id，不把接收消息另造为孤立地图点。
  const raised = mapRef.value?.bringPointToFront?.(point.id, deviceMarkerLayer) ?? false;
  if (hasOpenPopupAtSameDisplayedCoordinate && activePopupId !== undefined && activePopupId !== point.id) {
    // 更新当前已打开侧详情所绑定的业务数据；不重开窗口或自行计算组合位置。
    activePopupId = point.id;
  }
}
```

此调用属于实时接收流程，不等待用户点击通知“查看位置”。连续有效告警按接收顺序更新前景目标，不按样例 `occurTime` 排序；在资产关联或点位同步的异步返回后，先确认仍为最新可关联目标，旧处理不得夺回窗口、前景或较新坐标。未要求突出显示的普通高频遥测继续沿用原同步规则，不逐条置顶。消息无法关联资产、点位同步未成功时，不凭推送创建孤立点或宣称已置顶。

上例只展示业务接收状态，不实现窗口组合定位。若业务需要同时显示重叠列表和侧详情，`@fxft/ui-plus >= 1.1.6` 的 `FxftMapInfoWindowGroup` 的组合锚定、整体拖动跟随与 union 边界避让由组件库负责；使用前须核对目标安装包的实际版本与导出，不能把已发布 `1.1.5` 视为已包含 Group。业务根据当前实际显示坐标及侧详情是否已打开决定 `hasOpenPopupAtSameDisplayedCoordinate`，不能只比较原分组坐标。地图目标按接收版本更新，通知卡片按发生时间倒序，同时间按接收序；只有侧详情当前已打开时才切换绑定的业务数据，已关闭侧详情不因推送重新打开，重叠列表保持打开且不重新查询设备。首次开窗由明确的用户操作完成；详情请求回写须核对目标与版本，避免旧响应混入新资产详情。不要使用 `ElPopover` 或 `view-change` 逐帧自行实现位置跟随。
