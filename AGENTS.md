# Qianjin4 贡献指南

仓库根目录包含桌面端和服务端。在根目录执行 `npm run dev` 可启动本地开发环境并查看前后端日志。修改跨端功能时，在同一分支更新接口、调用方和对应的测试。

| 任务 | 代码入口 | 快速验证 |
| --- | --- | --- |
| 投稿、审核、包索引、私有 registry | `Qianjin4-control-plane/market/` | 在 `Qianjin4-control-plane/` 执行 `uv run --locked pytest -q` |
| 企业市场界面、Host 代理、助手安装 | `Qianjin4-desktop/corp-packages/market-client/` | 在已构建的 `Qianjin4-desktop/` 执行 `pnpm run test:market-client` |
| DSH 企业配置 | `Qianjin4-desktop/bundles/corp-app/` | 在桌面端目录执行 `pnpm dsh web --patch ./bundles/corp-app/cordis.patch.yml` |

首次克隆或改动跨端协议时，在根目录执行 `python scripts/check-market.py`。GitHub Actions 在推送和 PR 中使用同一入口。测试夹具会启动临时市场、员工 profile 和本地 MCP 服务。示例与测试数据使用合成内容。

桌面子项目沿用 [DSH 的开发约定](Qianjin4-desktop/AGENTS.md)。企业改动优先放在 `corp-packages/` 和 `bundles/corp-app/`。从上游同步时使用 `Qianjin4-desktop/` 作为 Git subtree 前缀，并在同步后的分支上运行根目录验收命令。

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it before grep, find, or reading files to locate or understand code. Use `codegraph_explore` or `codegraph explore "<symbol names or question>"`. If the repository has no `.codegraph/` directory, skip CodeGraph. Indexing is the user's decision.
<!-- CODEGRAPH_END -->
