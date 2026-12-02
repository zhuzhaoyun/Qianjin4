# Qianjin4 开发入口

桌面客户端从 DeepSeek Harness 发布标签 `dsh-v0.2.3-alpha.2` 起步。上游来源为 Git 远端 `upstream`。企业新增代码采用 LICENSE-Qianjin4，继承代码保留原许可证。

使用 Node 24.22.3 和 pnpm 11.28.5。在仓库根目录安装依赖并启动上游 Web 开发环境：

```powershell
# 此 Windows 开发机使用独立工具链，新终端先执行下面两行
$toolsPath = "$env:LOCALAPPDATA/Qianjin4/toolchain/node_modules"
$env:Path = "$toolsPath/node/bin;$toolsPath/.bin;$env:Path"
pnpm install --frozen-lockfile
pnpm run dev:web
```

打开 Qianjin4.code-workspace 可同时编辑客户端与相邻的企业服务端。内部方案见 [v0.6](enterprise/proposal-v0.6.html)，仅供内部开发。

## 技术栈

桌面端沿用 DSH 的 TypeScript 和 Node.js。企业服务端独立使用 Python 和 FastAPI，通过 HTTP 提供模型网关、能力市场和版本递送接口。

## 首个开发里程碑

P0 打通桌面品牌、企业模型网关及客户端更新。上游默认配置仍需逐项替换，企业连接凭据由部署环境提供。

P1 交付一个能力市场。员工按任务选择专家助手，也可浏览技能、插件与连接器。专家以预设引用技能和所需连接器。用跨部门流程验收：发布助手、搜索、添加依赖、在已有授权下执行并取得交付物。
