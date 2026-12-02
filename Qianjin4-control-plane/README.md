# Qianjin4 企业服务端

企业能力市场接收 DSH 插件包，也可以按表单生成专家助手、技能包和 MCP 连接器。员工提交版本，审核人上架，其他员工在 DSH 的「插件 → 发现」中安装并启用。服务端提供 DSH 索引、npm 兼容下载和网页控制台。

## 本地运行

使用 Python 3.12+ 和 uv，在本目录执行。若要在本机体验审核，先在**服务端进程**的环境中配置 `QIANJIN4_MARKET_ADMIN_TOKEN`。

```sh
uv sync --locked
uv run --locked python server.py
```

服务默认监听 `127.0.0.1:4310`。`PORT` 可覆盖端口，`GET /healthz` 可检查服务是否就绪。打开 [本地市场控制台](http://127.0.0.1:4310/market/console) 提交或审核。员工端在相邻的 `Qianjin4-desktop` 目录执行以下命令。

```sh
pnpm dsh web --patch ./bundles/corp-app/cordis.patch.yml
```

跨机器使用时，让员工端的 `QIANJIN4_CONTROL_PLANE_URL` 指向可访问的企业服务地址。在反向代理后部署可用 `QIANJIN4_PUBLIC_BASE_URL` 指定索引及下载链接对外使用的地址。

## 投稿和审核

| 使用者 | 凭据和可用操作 |
| --- | --- |
| 使用插件的员工 | 浏览和下载已上架版本，选择安装、启用插件 |
| 投稿者 | 上传 `.tgz`、提交零代码表单或通过 npm 发布。三种入口默认都生成待审版本 |
| 审核人 | 使用 `QIANJIN4_MARKET_ADMIN_TOKEN` 对应凭据查看待审材料、按版本上架或下架、固定版本、管理私库镜像 |

默认允许能访问服务的用户投稿。要限制投稿，为服务端配置独立的 `QIANJIN4_MARKET_SUBMIT_TOKEN`，并向投稿者提供相应凭据。两个令牌须使用不同的值。服务端未配置审核令牌时，投稿仍可进行，审核入口会提示缺少配置。网页控制台接受当前使用者的令牌。员工桌面 profile 只需按需要配置投稿令牌。

控制台与桌面入口共用以下 HTTP 接口。调用受限接口时使用 `Authorization: Bearer <token>`。

| 操作 | 接口 |
| --- | --- |
| 查看当前凭据可用的操作 | `GET /api/v1/market/access` |
| 上传插件或提交表单 | `POST /api/v1/market/packages/upload` 或 `POST /api/v1/market/packages/declarative` |
| 审核人查看待审包、阅读指定版本的说明 | `GET /api/v1/market/packages?status=pending` 和 `GET /api/v1/market/package/@team/demo?version=1.1.0` |
| 上架或下架单个版本 | `PATCH /api/v1/market/package/@team/demo?version=1.1.0`，提交 `{"status":"published"}` 或 `{"status":"disabled"}` |
| 让员工统一安装指定版本 | 向同一包地址提交 `PATCH` 和 `{"pinned_version":"1.0.0"}`，用 `null` 取消固定 |

例如，1.0.0 上架后，作者再提交 1.1.0，员工仍能搜索、查看说明并下载 1.0.0。通过审核后，未固定版本的包会指向最新已上架版本。下架新版后，市场会回到其余已上架版本。包级状态显示当前可用性，每个版本的审核状态在 `versions[].status` 中，投稿回执在 `version.status` 中。

## 使用专家助手和关联能力

制作助手时可直接填写随包生效的技能说明，或用 `bundle_dependencies` 声明已发布的技能包及版本范围，用 `required_connectors` 指定所需连接器的 npm 包名。员工在企业市场查看对应版本的依赖，将所需包安装并启用到同一 DSH profile，然后在新会话的模式菜单中选中助手的业务名称。

零代码连接器支持 stdio 或 Streamable HTTP。创建 HTTP 连接器时，`Authorization` 和 `Proxy-Authorization` 可填写 `Bearer ${credential:TRAVEL_TOKEN}`，`X-API-Key` 填写 `${credential:TRAVEL_KEY}`。凭据由员工所在的 DSH 主机提供，企业服务负责判断该账号能访问的数据。

## 数据与升级

私库保存在 `data/market`，可通过 `QIANJIN4_MARKET_DATA_DIR` 更改。文件存储支持单个 Uvicorn 工作进程。私有 DSH 索引位于 `/market/private/index.json`，合并索引位于 `/market/index.json`，npm 端点位于 `/registry/`。

旧数据第一次读取时各版本沿用原来的包级审核状态。已分发的包由版本号和完整性摘要标识。之前生成的助手如果在新会话中不可选，作者应使用修正后的生成器提交更高版本，审核通过后由员工更新。按仓库中的目录结构部署时，启动会把桌面子项目中已构建的企业市场客户端新版本加入私库。已有的固定版本继续生效。

## 测试

```sh
uv run --locked pytest -q
```

服务端测试使用临时市场目录，公共目录测试使用模拟上游。在同一仓库的 `Qianjin4-desktop/` 目录执行 `pnpm run test:market-client`，可验证客户端与本服务的互操作。首次克隆可直接使用[根目录验收命令](../README.md#从源码运行)。

新增代码采用 Apache-2.0。
