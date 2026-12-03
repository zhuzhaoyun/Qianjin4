# Qianjin4 Enterprise Overlay (`bundles/corp-app`)

English | [中文](README.zh.md)

This directory holds the enterprise Cordis patch layered over `dsh-base` and `dsh-web-app` while keeping upstream `packages/*` untouched.

## Usage

Start the enterprise server and employee desktop from the Qianjin4 repository root.

```powershell
npm run dev
```

The launcher links this bundle and the market plugin into the employee desktop profile. When running `npm run dev:desktop` separately, set `QIANJIN4_CONTROL_PLANE_URL` to use an existing enterprise server.
