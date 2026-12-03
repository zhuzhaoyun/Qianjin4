# Qianjin4 企业层配置 (`bundles/corp-app`)

[English](README.md) | 中文

本目录承载叠加在 `dsh-base` 与 `dsh-web-app` 之上的企业补丁层，保持上游 `packages/*` 零修改。

## 启动方式

从 Qianjin4 仓库根目录运行以下命令，启动企业服务端和员工桌面应用。

```powershell
npm run dev
```

开发启动器会将此配置和市场插件链接到员工桌面 profile。单独运行 `npm run dev:desktop` 时可通过 `QIANJIN4_CONTROL_PLANE_URL` 指定已有的企业服务端。
