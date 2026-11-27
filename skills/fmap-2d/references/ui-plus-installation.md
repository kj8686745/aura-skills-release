# @fxft/ui-plus 安装与接入规则

## 依赖检查

在实现任何 2D 地图业务前，必须先读取目标项目 `package.json`，检查：

```json
{
  "dependencies": {
    "@fxft/ui-plus": "..."
  }
}
```

如果未安装，不得静默安装。必须先向用户说明：

- 当前项目缺少 `@fxft/ui-plus`。
- 2D 地图业务需要使用组件库提供的 `FxftMap`。
- 安装依赖会修改项目依赖文件。
- 是否授权使用公司私有 registry 安装。

点位索引、聚合图层显隐、单点显隐和图标更新能力要求 `@fxft/ui-plus >= 1.0.34`。使用 `setPointLayerVisible`、`setPointVisible`、`updatePointSymbol` 前必须检查实际安装版本；低于该版本时先说明升级会修改依赖与 lock 文件，并取得用户授权。

使用 `playBatchTracks` 系列批量轨迹控制、`fitLayer`、`flyToLayer`、`exportImage`、`geojson-upload` 或新版 GeoJSON 交互时，要求 `@fxft/ui-plus >= 1.0.36`。版本不足时不得生成这些调用；先说明将修改 `package.json` 与 lock 文件，只有获得用户明确授权后才用项目现有包管理器升级。

使用 HTML Marker 参与原聚合、PNG/HTML Marker 动态切换、同点位坐标更新或聚合文字水平/垂直对齐时，要求 `@fxft/ui-plus >= 1.0.37`。对应公开 API 为 `updatePointMarker`，聚合文字配置为 `clusterTextAlign`、`clusterTextVerticalAlign`、`clusterTextDx`、`clusterTextDy`。

按稳定点位 ID 打开/关闭信息窗、将原点位置顶、等待 `flyTo` 的完成结果，通过 `renderGeoJSON` 的 `layerOptions` 设置背景图层层级与命中，以及动态内容/容器尺寸变化后的信息窗避让、`autoPanPadding`、`--fxft-map-info-window-max-height`，均要求 `@fxft/ui-plus >= 1.1.5`。上述能力已在 `1.1.5` 发布，不能因 Group 新增而抬高其最低版本。对应公开 API 与时序见[组件指南](map-component-guide.md#按-id-开窗与点位置顶)及[动态避让与超高窗口](map-component-guide.md#动态避让与超高窗口)，只读背景图层见[绘制与 GeoJSON](map-component-guide.md#绘制与-geojson)。

`FxftMapInfoWindowGroup` 及主窗/侧详情 union 避让要求 `>= 1.1.6`。2026-11-25 已回查公司 npm-store 与 npm-public 的 `latest=1.1.6`，发布时间为 `2026-11-25T02:47:22.870Z`，SRI 为 `sha512-kpinSywYgsvRb5PGQvgypCoKupnYd2oI3HHkjDO2SBfNWZB7WVSRJvxG64WFMVtAc4WKf/N7ZQa0YKpejAnVYg==`。已核对该版本根导出、`@fxft/ui-plus/dist/es/components/map-info-window-group/index.js`、对应类型及 `@fxft/ui-plus/dist/theme-chalk/map-info-window-group.css`；后续安装仍检查当时精确版本、发布时间、exports、types 和 runtime，不把本次 latest 当长期常量。Group 的最低版本保持 1.1.6；该记录是当时的发布证据，不代表当前 latest。

## 轨迹显式模式的组件与外部资源契约

显式 `playbackMode: 'time' | 'distance'`、逐采样时间节奏与精确 `setTrackTime` 依赖 **SDK 3.3.0**；组件公开根类型 `FxftMapPlaybackMode`、`FxftMapTrackOptions`、`FxftMapTrackExpose` 从 **ui-plus 1.1.7** 提供。推荐 **ui-plus >= 1.1.8**，其默认 Loader 已指向 `https://digi-pre.ztzuc.com/huishouzhan/dist/fmap.min.js?v=3.3.0-track-timeline`。1.1.7 若使用这些精确机制，仍需明确配置并验证 SDK 3.3.0 资源；仅升级 npm 包或仅修改 URL 均不能证明双契约满足。

2026-11-25 正式 ui-plus 1.1.8 发布时间 `2026-11-25T07:43:07.431Z`，当次回查 latest 与实际 IoT 安装版本均为 1.1.8，SRI `sha512-ldMTwDM7elC0aLFv4BxzWXHCVDXv1avx6b386H1u/NCTCe65ncrgUipyKKYxHSHn5UTdjxKjo6vKrCemgdHhBQ==`。验证实际 Loader 请求 URL、页面 `Fmap.VERSION`、脚本内容与 CSS，避免旧缓存。SDK 3.3.0 本次脚本为 212352 字节，SHA256 `A0F757945F379EB1EEC6FB6D004E09961C17BAE9AB1501E9561528C62B8BD2C5`；后续资源变更须重新核对，不把此摘要作为永久版本判断。

安装按授权和目标精确版本执行；若距发布时间不足 24 小时，先按项目规则在 `pnpm-workspace.yaml` 登记 `minimumReleaseAgeExclude` 的 `@fxft/ui-plus@精确版本`，不降低全局门槛。

## 安装命令

根据目标项目已有包管理器选择一个命令，不要混用。

### npm

```bash
npm install @fxft/ui-plus -S --registry=https://repository.fxft.online/repository/npm-public/
```

### pnpm

```bash
pnpm install @fxft/ui-plus -S --registry=https://repository.fxft.online/repository/npm-public/
```

### yarn

```bash
yarn add @fxft/ui-plus -S --registry=https://repository.fxft.online/repository/npm-public/
```

## 全量注册

如果目标项目已经采用全量注册组件库，可以在 `main.ts` 中沿用：

```typescript
import { createApp } from "vue";
import App from "./App.vue";
import "@fxft/ui-plus/dist/index.css";
import FxftUiPlus from "@fxft/ui-plus";

const app = createApp(App);
app.use(FxftUiPlus);
app.mount("#app");
```

## 按需引入（推荐）

默认推荐按需引入。需要目标项目具备：

```bash
npm install -D unplugin-vue-components unplugin-auto-import
```

如果目标项目使用 pnpm 或 yarn，应使用对应包管理器安装开发依赖。

### vite.config.ts 配置

```typescript
import { defineConfig } from "vite";
import Components from "unplugin-vue-components/vite";
import AutoImport from "unplugin-auto-import/vite";
import FxftUiPlusResolver from "@fxft/ui-plus/resolver";

export default defineConfig({
  plugins: [
    AutoImport({
      resolvers: [FxftUiPlusResolver()],
    }),
    Components({
      resolvers: [FxftUiPlusResolver()],
    }),
  ],
});
```

## 合并已有插件配置

真实项目中通常已经存在 `plugins` 配置。补齐 resolver 时必须遵守：

1. 不覆盖已有 Vite 插件。
2. 不删除已有 resolver。
3. 如果已经存在 `Components(...)`，只追加 `FxftUiPlusResolver()`。
4. 如果已经存在 `AutoImport(...)`，只追加 `FxftUiPlusResolver()`。
5. 如果已有全量注册约定，不强行改为按需引入。

## 私有 registry 使用边界

私有 registry 地址：

```text
https://repository.fxft.online/repository/npm-public/
```

该地址只用于安装命令，不写入业务代码、组件代码或运行时配置。
