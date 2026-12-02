# Qianjin4 企业层配置 (`bundles/corp-app`)

[English](README.md) | 中文

本目录承载叠加在 `dsh-base` 与 `dsh-web-app` 之上的企业补丁层，保持上游 `packages/*` 零修改。

## 启动方式

先启动相邻的 `Qianjin4-control-plane`（默认 `http://127.0.0.1:4310`），然后在 `Qianjin4-desktop` 根目录执行以下命令之一：

```powershell
# Development mode with hot reload
pnpm run dev:web -- --patch ./bundles/corp-app/cordis.patch.yml

# Or launch directly from built artifacts
pnpm dsh web --patch ./bundles/corp-app/cordis.patch.yml
```

可通过环境变量 `QIANJIN4_CONTROL_PLANE_URL` 指定自定义企业服务端地址。
