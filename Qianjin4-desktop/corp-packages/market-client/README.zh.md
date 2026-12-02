# @qianjin4/market-client

[English](README.md) | 中文

Qianjin4 的 **插件 → 企业能力市场** 提供私有能力包管理与公共包检索。员工可安装已上架的版本，或提交专家助手、技能包、MCP 连接器和预构建的 `.tgz` 归档。每次提交默认进入审核队列，升级待审期间，同事仍可安装原先已上架的版本。

## 安装方式

```powershell
pnpm dsh plugin --profile web add ./corp-packages/market-client
```

也可从 **发现 → Qianjin4 企业能力市场** 安装。Host 使用 `QIANJIN4_CONTROL_PLANE_URL` 连接控制平面，默认地址为 `http://127.0.0.1:4310`。

## 员工投稿

打开 **提交能力**，选择能力类型，填写 npm 包名和本次版本号。助手表单可填写系统提示词和随包的技能说明。**依赖能力包** 每行填写一个 npm 包名和版本范围，例如 `@qianjin4/travel-policy@^1.0.0`。**所需 MCP 连接器** 每行填写一个连接器的 npm 包名，例如 `@qianjin4/travel-mcp`。需要限定连接器版本时，在依赖能力包中也填写其版本范围。连接器表单接受 Streamable HTTP 服务地址，stdio 连接器可通过声明式 API 提交。

点击 **提交版本** 或 **提交压缩包** 后，回执显示提交的包名、版本和审核状态。同一包的下一次投稿应使用新的版本号。控制平面启用 `QIANJIN4_MARKET_SUBMIT_TOKEN` 时，在员工 Host 的同名环境变量中设置投稿令牌后启动 profile。未启用投稿令牌的组织允许直接投稿。

助手列出的依赖可按包名查找。安装助手后，在当前 profile 的插件页安装并启用它所需的技能包和连接器，再打开助手会话。

## 审核者配置

审核者使用专用 Host profile。在该 profile 的 `cordis.patch.yml` 中添加以下覆盖，并向其进程提供与控制平面一致的审核令牌。审核权限适用于所有能访问该 Host 的用户。

```yaml
- id: qianjin4-market-client
  config:
    adminToken: !!js "process.env.QIANJIN4_MARKET_ADMIN_TOKEN"
```

审核员在 **企业私有包** 中筛选 **待审核**，按版本查看说明、扫描结果和能力依赖，然后选择 **审核上架** 或 **拒绝版本**。已有的正式版本可以单独下架。审核员也能同步公共目录、将公共 npm 包镜像到私有库，以及在提交时显式勾选 **审核并直接上架**。

## 构建与测试

克隆 Qianjin4 后，在 `Qianjin4-desktop/` 目录安装依赖并构建 DSH 产物。

```powershell
uv sync --locked --project ../Qianjin4-control-plane
pnpm install --frozen-lockfile
pnpm run build:artifacts
```

`pnpm run build:market-client` 生成 Host 入口与浏览器插件。`pnpm run test:market-client` 重建市场包并运行类型检查、页面交互测试和跨仓安装测试。
