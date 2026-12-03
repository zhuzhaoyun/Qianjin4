# @qianjin4/market-client

English | [中文](README.zh.md)

The **Plugins → Enterprise market** tab in Qianjin4 provides private capability management and public package search. Employees can install approved releases or submit expert assistants, skill bundles, MCP connectors, and prebuilt `.tgz` archives. Every submission enters the review queue by default, while teammates continue installing previously approved releases.

## Installation

Run `npm run dev` from the repository root to link the plugin into the employee desktop. A desktop connected to the enterprise index can also install it from **Discover → Qianjin4 Capability Market**. The Host connects to the enterprise server through `QIANJIN4_CONTROL_PLANE_URL`.

## Employee Submissions

Open **Submit a capability**, choose the capability type, and enter an npm package name and version. The assistant form accepts a system prompt and optional bundled skill instructions. Enter one npm package name and version range per line in **Required bundles**, such as `@qianjin4/travel-policy@^1.0.0`. Enter one connector npm package name per line in **Required MCP connectors**, such as `@qianjin4/travel-mcp`. To constrain a connector version, include its range in **Required bundles** as well. The connector form accepts a Streamable HTTP server URL; stdio connectors can be submitted through the declarative API.

After clicking **Submit version** or **Submit archive**, the receipt shows the submitted package name, version, and review status. Subsequent submissions for the same package should use a new version number. When `QIANJIN4_MARKET_SUBMIT_TOKEN` is configured on the control plane, set the matching token in the employee Host environment before starting the profile. Organizations without a submission token allow direct submissions.

Dependencies declared by an assistant can be looked up by package name. After installing an assistant, install and enable its required skill bundles and connectors on the Plugins page of the active profile before starting an assistant session.

## Reviewer Configuration

Administrators review submissions in the enterprise server's management console. The employee desktop receives employee permissions. For a dedicated reviewer Host, add the override below to that profile's `cordis.patch.yml` and supply the reviewer token matching the control plane to its Host process. Review privileges apply to every user with access to that Host.

```yaml
- id: qianjin4-market-client
  config:
    adminToken: !!js "process.env.QIANJIN4_MARKET_ADMIN_TOKEN"
```

Reviewers filter **Pending review** under **Private packages**, inspect release notes, static scan findings, and capability dependencies per version, and choose **Approve version** or **Decline version**. Existing published releases can be unpublished individually. Reviewers can also sync the public catalog, mirror public npm packages into the private registry, and explicitly select **Approve and publish now** when submitting.

## Build and Test

From the `Qianjin4-desktop/` directory in a Qianjin4 checkout, install dependencies and build the DSH artifacts:

```powershell
uv sync --locked --project ../Qianjin4-control-plane
pnpm install --frozen-lockfile
pnpm run build:artifacts
```

`pnpm run build:market-client` builds the Host entry and browser plugin. `pnpm run test:market-client` rebuilds the market bundle and runs typechecks, UI tests, and cross-stack installation tests.
