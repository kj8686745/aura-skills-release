---
name: aura-web-project-router
description: 识别 AURA 前端项目并按请求分流开发、诊断、咨询、审查或联邦专项。适用于首次确认 Vue 3 + Vite 项目身份、后续编辑和多阶段任务。
---

# AURA 项目分流

当前版本：`1.2.0`。版本变化见[更新日志](CHANGELOG.md)。

## 首次调用提示

简述将识别项目并分流，已有路径和需求直接推进。仅用法问答读[使用说明](USAGE.md)。

## 识别项目

- 先看目标包声明、公开入口和修改位置。维护 `aura-web-kit` 等框架库本身，按框架职责直接分流。业务项目导入公共包仍走综合端识别。任何编辑，包括框架和后续小改，执行者首次编辑前均使用 `aura-web-develop` 的适用规范。
- 同一项目根复用有效身份。首次确认或相关依赖、配置变化时运行 `scripts/detect-aura-project.ps1 -ProjectPath <项目根> -Json`。可传 `-TaskDescription <原请求>`、`-AvailableSkills <可用技能>` 获取建议。先看 `frontendStackIssue`，清单或技术栈不明先定位实际前端包。
- 从 package.json 的 dependencies/devDependencies 确认 Vue 3 + Vite。仅以下四项齐全为 `Integrated`，排除注释、死代码等假命中，不凭名称推断。
  1. `src/config/moduleFederationBaseConfig.ts` 的 `currentRemoteConfig`。
  2. `src/hooks/moduleFederation.ts` 的 `exposeModules`。
  3. `src/config/aura/federation.ts` 的 `@fxft/aura-web-kit/federation` 绑定。
  4. 同一 `vite.config.*` 的 `@module-federation/vite` 和 `federation()`。
- `NotPIGX` 结束综合端分流。`IncompleteCandidate` 报告命中和缺项，不自动开发。前三项至少命中一项且明确要求前端规范或正式审查，才交 Review 按范围取证，正式盘点加 `-ReviewCandidate`。

## 按原请求分流

每轮重判意图。脚本只给建议，不能授权修改。按原顺序交接对象、动作、限制和已有证据。区分“只改某处”和“只检查”，禁止改源码仍可按要求交报告，禁止写文件则仅聊天反馈。先审再修保留修复授权，先改再审沿用本轮实际范围。只要建议或询问原因时不实施。

- 开发、修复、重构、样式、配置、补注释 → `aura-web-develop` 分级实施并自行核对。自测、普通自检不追加 Review。
- 快速看问题、审查代码或 diff、评估结构或测试 → `aura-web-review`。传递原请求、指定范围、会话对象和已有变更线索，范围和交付由 Review 统一判断。缺范围不默认全库，综合审查提到联邦不转专项。
- 业务故障 → 沿执行链只读诊断，按需参考开发资料。白屏或页面无法访问先核实地址与归属，有联邦证据再转专项。
- 真实地图或视频开发 → Develop 加 `fmap-2d` 或 `fxft-video`。不凭全屏、拖拽、聚合等单词触发。
- 联邦、远程菜单、公共依赖预构建、组件 resolver 或首次菜单重载 → `aura-module-federation-check`。诊断、审计、基线、复检或“先别动代码”显式传递只读限制。普通专项检查沿用专项约定，明确实施由 Develop 主导改前基线、修改和复检，实质方案取舍交用户决定。

## 技能安装检查

按阶段核对实际可用技能。地图/视频缺失可用随包规范及真实契约继续，说明影响。缺少必需能力仅暂停对应阶段，确需安装恢复时再询问，未经明确授权不得安装。管理端写入另核对授权、环境、租户、父菜单及有效认证。
