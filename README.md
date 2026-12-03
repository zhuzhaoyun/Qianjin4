# Qianjin4

Qianjin4 是一个开源的企业级 Agent 平台。员工在桌面客户端中向 Agent 交办任务，Agent 可以读取工作区文件、调用工具并返回结果。团队可以把业务指令、技能和 MCP 连接器组合成专家助手。管理员在企业服务端审核并发布，员工在自己的桌面应用里安装和使用。

例如，在仓库的差旅报销用例中，员工请助手核对一笔酒店费用。助手通过只读连接器查询出差城市的住宿标准，与实付金额比对，生成列明超标金额和制度依据的核验清单。[查看端到端用例](Qianjin4-desktop/corp-packages/market-client/tests/market-integration.spec.ts)

## 从源码运行

在 Windows 或 macOS 开发机上准备 Node.js（含 npm）和 uv。克隆仓库或解压 GitHub 源码 ZIP 后，在此 README 所在的根目录运行以下命令。

```sh
npm run dev
```

首次运行会安装依赖。Electron 桌面运行时优先从国内 npmmirror 下载，并使用锁定版本自带的 SHA-256 校验值验证安装包。镜像安装失败时会自动重试 GitHub 官方源。已有 `ELECTRON_MIRROR` 配置的开发机使用指定镜像。

构建完成后，命令会启动企业服务端，并打开员工的 **Electron 桌面窗口**。要先体验界面，在欢迎窗口选择「添加 API Key → 稍后配置」。在桌面左侧打开「插件 → 企业能力市场」即可查看已上架的能力。实际对话前在桌面配置模型并选择工作区。[工作台使用指南](Qianjin4-desktop/docs/user/guide/index.zh.md)

**管理员**按需在浏览器打开[本地企业管理控制台](http://127.0.0.1:4310/market/console)，使用启动终端显示的本次审核令牌审核和上架。员工在桌面完成投稿、安装和使用。

终端显示两端日志，桌面开发模式自带 DevTools。修改服务端 Python 会自动重载，修改工作台渲染界面或企业插件会自动重新构建。按 `Ctrl+C` 结束开发会话。

要分开调试，可在两个终端分别执行 `npm run dev:server` 和 `npm run dev:desktop`。桌面默认连接本机的 `4310` 端口。连接已部署的企业服务时，可为单独运行的桌面端指定 `QIANJIN4_CONTROL_PLANE_URL`。

## 平台组成

Agent 工作台与企业控制面通过 HTTP 通信，可分别构建和部署。

| 目录 | 职责 |
| --- | --- |
| [Qianjin4-desktop](Qianjin4-desktop/Qianjin4.md) | 基于 DeepSeek Harness 的工作台，运行 Agent 会话，加载助手、技能和工具。企业配置在 `bundles/corp-app/` |
| [Qianjin4-control-plane](Qianjin4-control-plane/README.md) | 使用 Python 和 FastAPI 构建的企业控制面，当前提供插件投稿、版本审核、市场索引和包下载接口 |

**企业能力市场**是平台中用于共享和分发扩展的模块。员工可以上传插件包，也可以通过表单制作专家助手、技能和 MCP 连接器。审核人按版本上架后，同事就能在工作台的「插件 → 发现」中安装并启用。

## 自动化测试

CI 在 Git 工作区使用 Python 3.12、uv、Node.js 24.22.3 和 pnpm 11.28.5，执行 `python scripts/check-market.py` 验证构建、服务端和跨端市场流程。测试使用临时目录、本地模型和 MCP 服务。[服务端测试说明](Qianjin4-control-plane/README.md#测试)

## 参与开发

新贡献者与编程 Agent 可从 [AGENTS.md](AGENTS.md) 查找代码入口和验收命令。涉及同一项能力的服务端、客户端与测试改动可以放在同一个 PR 中。

Qianjin4 新增代码使用 [Apache License 2.0](LICENSE)。桌面客户端继承的 DeepSeek Harness 代码保留[上游 MIT 许可证](Qianjin4-desktop/LICENSE)，第三方组件保留各自许可证。
