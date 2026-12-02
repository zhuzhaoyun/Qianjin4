# Qianjin4 企业服务端

企业服务端使用 Python 3.12+、FastAPI 和 Uvicorn，通过 HTTP 与 TypeScript 桌面端通信。

在本目录执行以下命令安装锁定依赖并启动服务。

```sh
uv sync --locked
uv run --locked python server.py
```

本地服务默认监听 127.0.0.1:4310，环境变量 PORT 可覆盖端口。访问 GET /healthz 检查进程是否接受请求。

当前为开发骨架。P0 接入企业模型网关，P1 提供能力市场索引及包分发，后续接入版本递送。凭据从部署环境读取。

新增代码采用 Apache-2.0。
