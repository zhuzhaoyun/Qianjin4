# Qianjin4 Enterprise Overlay (`bundles/corp-app`)

English | [中文](README.zh.md)

This directory holds the enterprise Cordis patch layered over `dsh-base` and `dsh-web-app` while keeping upstream `packages/*` untouched.

## Usage

Start the adjacent `Qianjin4-control-plane` service (default `http://127.0.0.1:4310`), then run one of the following commands from the `Qianjin4-desktop` root:

```powershell
# Development mode with hot reload
pnpm run dev:web -- --patch ./bundles/corp-app/cordis.patch.yml

# Or launch directly from built artifacts
pnpm dsh web --patch ./bundles/corp-app/cordis.patch.yml
```

Set `QIANJIN4_CONTROL_PLANE_URL` to point to a custom enterprise control-plane URL.
