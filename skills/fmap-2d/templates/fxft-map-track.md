# FxftMap 轨迹回放模板

先满足[组件与 SDK 双契约](../references/ui-plus-installation.md#轨迹显式模式的组件与外部资源契约)。本例复用项目的地图配置和现有控制栏，只演示两个手动模式与暂停定位。接口时间已按真实时区归一为 Unix 毫秒，采样有效、有序且首末跨度为正；真实缺时长的数据不猜速度。业务自动预算与 SDK legacy auto 分开。

```vue
<template>
  <FxftMap ref="mapRef" class="track-map" @load="playByTime()" />
</template>

<script setup lang="ts">
import { ref } from "vue";
import type { FxftMapPlaybackMode, FxftMapTrackExpose, FxftMapTrackOptions } from "@fxft/ui-plus";

type TrackSample = {
  lon: number; // 采样经度，十进制度。
  lat: number; // 采样纬度，十进制度。
  time: number; // 已归一化的真实采样时间，Unix 毫秒。
};
const mapRef = ref<FxftMapTrackExpose | null>(null);
const samples: TrackSample[] = [
  { lon: 119.30, lat: 26.07, time: 1795572000000 },
  { lon: 119.30, lat: 26.07, time: 1795572060000 }, // 起点停留 60 秒。
  { lon: 119.33, lat: 26.08, time: 1795572540000 }, // 总跨度 540 秒。
];
const commonOptions: FxftMapTrackOptions = { playNow: false, fit: true, mapUnFollow: true };
let playbackMode: FxftMapPlaybackMode = "time"; // 实际显式播放模式，不是业务 auto 状态。

/** 与 Turf 同口径的大圆米数；真实项目优先复用已有几何距离工具。 */
function segmentMeters(from: TrackSample, to: TrackSample) {
  const radians = Math.PI / 180;
  const halfLat = ((to.lat - from.lat) * radians) / 2;
  const halfLon = ((to.lon - from.lon) * radians) / 2;
  const haversine = Math.sin(halfLat) ** 2
    + Math.cos(from.lat * radians) * Math.cos(to.lat * radians) * Math.sin(halfLon) ** 2;
  return 2 * 6371008.8 * Math.asin(Math.sqrt(Math.min(1, haversine)));
}
let totalMeters = 0;
const cumulativeMeters = samples.map((point, index) => {
  if (index > 0) totalMeters += segmentMeters(samples[index - 1], point);
  return totalMeters;
});
const spanSeconds = (samples[samples.length - 1].time - samples[0].time) / 1000;

/** 手动 time：1 倍为 9 分钟，2 倍为 4分30秒，保留所有停留和非均匀节奏。 */
function playByTime(rate = 1) {
  const map = mapRef.value;
  if (!map) return;
  playbackMode = "time";
  map.playTrack(samples, { ...commonOptions, playbackMode }, "vehicleTrack");
  map.setTrackSpeed(rate);
  map.playTrackStart();
}

/** 手动 distance：1 倍基准速度=几何总米/有效总秒，2 倍翻倍；零距离停留不等待。 */
function playByDistance(rate = 1) {
  const map = mapRef.value;
  if (!map || totalMeters <= 0) return; // 全静止应禁用此入口；time 仍可播放。
  playbackMode = "distance";
  map.playTrack(samples, { ...commonOptions, playbackMode, speed: totalMeters / spanSeconds }, "vehicleTrack");
  map.setTrackSpeed(rate);
  map.playTrackStart();
}

/** 既有采样表行点击：传全轨迹索引；分页需先映射，不直接传页内 index。 */
function pauseAtSample(trackIndex: number) {
  const map = mapRef.value;
  if (!map) return;
  map.pauseTrack();
  if (playbackMode === "time") map.setTrackTime(samples[trackIndex].time);
  else map.setTrackProgress(cumulativeMeters[trackIndex] / totalMeters * 100);
  // 用户继续时调用 playTrackStart()，不重建轨迹。
}
</script>

<style scoped>
.track-map { width: 100%; height: 100%; min-height: 480px; }
</style>
```

- 使用发布包根类型，不另造 SDK `mode` 或复制时间驱动；两个模式均保留 time、完整坐标和业务字段。手改模式默认调用无参数入口重置 1 倍；倍率范围 `0.1~1000`。
- time 时间轴使用 `track-progress.currentTime` / `timeProgress`；distance 的 SDK 时间字段为 0，显示真实时钟时复用业务的采样累计距离索引按区间插值。具体边界见[精确定位](../references/map-component-guide.md#精确时间与进度定位)。
- 可选业务 auto 预算：例如 58 秒目标，`rate = Math.ceil(spanSeconds / 58)`，当 `rate <= 1000` 调用 `playByTime(rate)`；本例 10 倍预计 54 秒。超过上限且可移动时，以显式 distance 的 `speed: totalMeters / 58`、倍率 1 创建；全静止不能套此移动策略。预算不是 SDK `playbackMode: 'auto'`，只在用户选择该业务策略时应用；手改倍率退出业务 auto，新查询重新计算。
- 显式模式着色与计时共用帧时钟，不再要求单色或删除 colorStrategy 来凑时限。预计分秒在显示时向上取整，内部保留精度；自然完成仍受帧调度、暂停、后台节流影响。
- 显隐用 `showTrackLayer` / `hideTrackLayer`，默认隐藏会暂停，不清空或重建；这些方法沿已有完整地图 ref 类型使用（上例仅演示轨迹子集）。
