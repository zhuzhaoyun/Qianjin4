# Qianjin4

Qianjin4 是一个开源的企业级 Agent 平台。员工在工作台中向 Agent 交办任务，Agent 可以读取工作区文件、调用工具并返回结果。团队可以把业务指令、技能和 MCP 连接器组合成专家助手，供同事在会话中使用。

例如，在仓库的差旅报销用例中，员工请助手核对一笔酒店费用。助手通过只读连接器查询出差城市的住宿标准，与实付金额比对，生成列明超标金额和制度依据的核验清单。[查看端到端用例](Qianjin4-desktop/corp-packages/market-client/tests/market-integration.spec.ts)

## 平台组成

Agent 工作台与企业控制面通过 HTTP 通信，可分别构建和部署。

| 目录 | 职责 |
| --- | --- |
| [Qianjin4-desktop](Qianjin4-desktop/Qianjin4.md) | 基于 DeepSeek Harness 的工作台，运行 Agent 会话，加载助手、技能和工具。企业配置在 `bundles/corp-app/` |
| [Qianjin4-control-plane](Qianjin4-control-plane/README.md) | 使用 Python 和 FastAPI 构建的企业控制面，当前提供插件投稿、版本审核、市场索引和包下载接口 |

**企业能力市场**是平台中用于共享和分发扩展的模块。员工可以上传插件包，也可以通过表单制作专家助手、技能和 MCP 连接器。审核人按版本上架后，同事就能在工作台的「插件 → 发现」中安装并启用。

## 从源码运行

准备 Git、Python 3.12 或更高版本、uv、Node.js 24.22.3 和 pnpm 11.28.5。克隆后在根目录运行验收脚本，它会安装锁定依赖、构建客户端，并运行服务端和端到端市场测试。测试使用临时目录、本地模型和 MCP 服务，无需生产密钥。

```sh
git clone https://github.com/zhuzhaoyun/Qianjin4.git
cd Qianjin4
python scripts/check-market.py
```

在第一个终端启动控制面。体验完整审核流程时，先为该进程设置环境变量 `QIANJIN4_MARKET_ADMIN_TOKEN`，其值由你自己生成。

```sh
cd Qianjin4-control-plane
uv run --locked python server.py
```

在第二个终端从仓库根目录进入客户端，启动 Web 工作台。

```sh
cd Qianjin4-desktop
pnpm dsh web --patch ./bundles/corp-app/cordis.patch.yml
```

工作台默认在本机的 3080 端口启动。首次使用时，在「设置 → 模型」中配置模型，再通过「选择工作区」添加并选中项目目录。随后创建会话，向 Agent 交办任务。[打开本地工作台](http://127.0.0.1:3080) · [工作台使用指南](Qianjin4-desktop/docs/user/guide/index.zh.md)

### 体验企业能力市场

打开[本地市场控制台](http://127.0.0.1:4310/market/console)，提交一个技能包，使用审核令牌将该版本上架，然后在工作台的「插件 → 发现」中安装。企业内部插件、审核数据和运行凭据存放在各自部署环境。投稿角色、固定版本和连接器授权的配置见[服务端说明](Qianjin4-control-plane/README.md)和[客户端说明](Qianjin4-desktop/corp-packages/market-client/README.zh.md)。

## 参与开发

新贡献者与编程 Agent 可从 [AGENTS.md](AGENTS.md) 查找代码入口和验收命令。涉及同一项能力的服务端、客户端与测试改动可以放在同一个 PR 中。

Qianjin4 新增代码使用 [Apache License 2.0](LICENSE)。桌面客户端继承的 DeepSeek Harness 代码保留[上游 MIT 许可证](Qianjin4-desktop/LICENSE)，第三方组件保留各自许可证。
