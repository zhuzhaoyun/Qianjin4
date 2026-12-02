// SPDX-License-Identifier: Apache-2.0
/** Enterprise market submission, review and use through the built DSH Web profile. */

import { randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { Context, Service } from '@deepseek-ai/cordis'
import PluginMarket from '@deepseek-ai/dsh-plugin-market'
import { marketInstallTarget, parseMarketIndex } from '@deepseek-ai/dsh-plugin-market-index'
import { execa } from 'execa'
import * as React from 'react'
import * as ReactJsxRuntime from 'react/jsx-runtime'
import { afterAll, beforeAll, describe, expect, it, onTestFinished } from 'vitest'
import { apply as applyHost, forwardControlPlaneRequest, normalizeBaseUrl, type MarketClientConfig } from '../src/index.ts'
import { startTravelPolicy } from './fixtures/travel-policy.ts'

const currentDir = dirname(fileURLToPath(import.meta.url))
const marketClientDir = resolve(currentDir, '..')
const desktopRepoDir = resolve(marketClientDir, '../..')
const controlPlaneDir = resolve(desktopRepoDir, '../Qianjin4-control-plane')

function marketProfile(config: MarketClientConfig, mount = applyHost) {
  const routes = new Map<string, (request: Request) => Promise<Response>>()
  const disposers: Array<() => void> = []
  mount({
    effect(fn) { disposers.push(fn()) },
    inject(_deps, setup) {
      setup({
        effect(fn) { disposers.push(fn()) },
        connection: { fetch: { register(route) {
          routes.set(route.path, route.fetch)
          return () => { routes.delete(route.path) }
        } } },
      })
    },
  }, config)
  onTestFinished(() => { for (const dispose of disposers.reverse()) dispose() })
  return {
    routes,
    async request(path: string, init?: RequestInit) {
      const request = new Request('http://profile.test/api/qianjin4-market/' + path, init)
      const handler = routes.get(new URL(request.url).pathname)
      if (!handler) throw new Error(`Missing host route for ${path}`)
      return await handler(request)
    },
  }
}

describe('@qianjin4/market-client unit checks', () => {
  it('normalizes base URLs and injects Bearer token server-side without leaking on failure', async () => {
    expect(normalizeBaseUrl('http://127.0.0.1:4310///')).toBe('http://127.0.0.1:4310')

    let seenAuth: string | null = null
    let seenUrl = ''
    const fakeFetch: typeof fetch = async (input, init) => {
      seenUrl = String(input)
      seenAuth = new Headers(init?.headers).get('authorization')
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      })
    }

    const res = await forwardControlPlaneRequest(
      'http://127.0.0.1:4310',
      'corp-secret',
      '/api/v1/market/summary',
      { method: 'GET' },
      fakeFetch,
    )
    expect(res.status).toBe(200)
    expect(seenUrl).toBe('http://127.0.0.1:4310/api/v1/market/summary')
    expect(seenAuth).toBe('Bearer corp-secret')

    const unreachable = await forwardControlPlaneRequest(
      'http://127.0.0.1:1',
      'corp-secret',
      '/api/v1/market/summary',
      { method: 'GET' },
      async () => { throw new Error('ECONNREFUSED') },
    )
    expect(unreachable.status).toBe(502)
    const errBody = await unreachable.json() as { detail: string }
    expect(errBody.detail).toContain('ECONNREFUSED')
    expect(errBody.detail).not.toContain('corp-secret')
  })

  it('registers all proxy routes on connection.fetch and loads client/client.js via __ModuleLoader__', () => {
    const { routes } = marketProfile({ controlPlaneUrl: 'http://127.0.0.1:4310' })
    expect(new Set(routes.keys())).toEqual(new Set([
      '/api/qianjin4-market/access',
      '/api/qianjin4-market/summary',
      '/api/qianjin4-market/packages',
      '/api/qianjin4-market/packages/declarative',
      '/api/qianjin4-market/packages/upload',
      '/api/qianjin4-market/package',
      '/api/qianjin4-market/public/search',
      '/api/qianjin4-market/public/sync',
      '/api/qianjin4-market/public/mirror',
    ]))

    // Verify prebuilt `client/client.js` executes cleanly under a mock `__ModuleLoader__`.
    const bundleCode = readFileSync(join(marketClientDir, 'client/client.js'), 'utf8')
    let loadedEntry: { id: string; factory: (req: (id: string) => unknown) => Record<string, unknown> } | undefined
    const prevWin = (globalThis as { window?: unknown }).window
    ;(globalThis as { window?: unknown }).window = {
      __ModuleLoader__: {
        load(entry: { id: string; factory: (req: (id: string) => unknown) => Record<string, unknown> }) {
          loadedEntry = entry
        },
      },
    }
    try {
      new Function(bundleCode)()
      expect(loadedEntry?.id).toBe('@qianjin4/market-client')
      const exportsObj = loadedEntry!.factory((modId: string) => {
        if (modId === 'react') return React
        if (modId === 'react/jsx-runtime') return ReactJsxRuntime
        throw new Error(`Unexpected external require: ${modId}`)
      })
      expect(typeof exportsObj.apply).toBe('function')
      expect(exportsObj.inject).toEqual(['slots', 'locale'])

      let registeredTabId = ''
      let registeredNamespace = ''
      ;(exportsObj.apply as (ctx: unknown) => void)({
        effect(fn: () => () => void) { fn() },
        locale: {
          register(ns: string) {
            registeredNamespace = ns
            return () => {}
          },
          bind: () => (k: string) => k,
        },
        slots: {
          inject(_slot: string, reg: () => () => void) { reg() },
          register(opts: { id: string }) {
            registeredTabId = opts.id
            return () => {}
          },
        },
      })
      expect(registeredNamespace).toBe('qianjin4Market')
      expect(registeredTabId).toBe('qianjin4-enterprise-market')
    } finally {
      ;(globalThis as { window?: unknown }).window = prevWin
    }
  })
})

describe('Enterprise review, discovery, installation and session use', () => {
  const submitToken = randomUUID()
  const adminToken = randomUUID()
  const expertName = '@qianjin4/reimbursement-assistant'
  const connectorName = '@qianjin4/travel-mcp'
  const skillName = '@qianjin4/receipt-check'
  let tempRoot: string
  let server: ReturnType<typeof startControlPlane> | undefined
  let baseUrl: string

  function startControlPlane() {
    const python = join(controlPlaneDir, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
    if (!existsSync(python)) throw new Error('Run uv sync --locked in Qianjin4-control-plane before testing the market.')
    return execa(python, [join(currentDir, 'fixtures/control_plane.py')], {
      cwd: controlPlaneDir,
      env: {
        QIANJIN4_MARKET_DATA_DIR: join(tempRoot, 'market-data'),
        QIANJIN4_MARKET_ADMIN_TOKEN: adminToken,
        QIANJIN4_MARKET_SUBMIT_TOKEN: submitToken,
        QIANJIN4_PUBLIC_BASE_URL: '',
        QIANJIN4_PUBLIC_CATALOG_ENABLED: 'false',
        QIANJIN4_SEED_BUILTIN_PACKAGES: 'true',
      },
      stdin: 'pipe',
      reject: false,
    })
  }

  beforeAll(async () => {
    tempRoot = mkdtempSync(join(tmpdir(), 'qianjin4-market-e2e-'))
    server = startControlPlane()
    const lines = createInterface({ input: server.stdout })
    try {
      const [port] = await Promise.race([
        once(lines, 'line', { signal: AbortSignal.timeout(15_000) }),
        server.then(result => { throw new Error(`Control plane exited during startup: ${result.stderr}`) }),
      ])
      if (!/^\d+$/u.test(port)) throw new Error(`Invalid control-plane port: ${port}`)
      baseUrl = `http://127.0.0.1:${port}`
      const health = await fetch(`${baseUrl}/healthz`, { signal: AbortSignal.timeout(10_000) })
      expect(await health.json()).toEqual({ status: 'ok' })
    } finally {
      lines.close()
    }
  }, 30_000)

  afterAll(async () => {
    try {
      if (server) {
        server.stdin.end()
        const result = await server
        expect(result.exitCode, result.stderr).toBe(0)
      }
    } finally {
      if (tempRoot) rmSync(tempRoot, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 })
    }
  })

  it('exposes the real submission and review permissions of each host profile', async () => {
    const { apply } = await import(import.meta.resolve('@qianjin4/market-client')) as typeof import('../src/index.ts')
    for (const [config, canSubmit, canReview] of [
      [{}, false, false],
      [{ submitToken }, true, false],
      [{ adminToken }, true, true],
    ] as const) {
      const profile = marketProfile({ controlPlaneUrl: baseUrl, ...config }, apply)
      const access = await profile.request('access')
      expect(access.status).toBe(200)
      expect(await access.json()).toEqual({ can_submit: canSubmit, can_review: canReview })
    }
  })

  it('runs an approved, privately installed expert in a new DSH session against its declared read-only connector', async ({ signal }) => {
    const employee = marketProfile({ controlPlaneUrl: baseUrl, submitToken })
    const reviewer = marketProfile({ controlPlaneUrl: baseUrl, adminToken })
    const employeePolicyToken = randomUUID()
    const policy = await startTravelPolicy(employeePolicyToken)
    onTestFinished(() => policy.close())
    expect((await fetch(policy.url)).status).toBe(401)
    const indexUrl = `${baseUrl}/market/index.json`
    const readIndex = async () => parseMarketIndex(await (await fetch(indexUrl)).json(), indexUrl)
    const declarations = [
      {
        kind: 'connector', name: connectorName, title: '差旅制度连接器', description: '只读查询城市住宿限额',
        mcp_server_id: 'travel-policy', transport: 'streamable-http', url: policy.url,
        headers: { Authorization: 'Bearer ${credential:QIANJIN4_TEST_POLICY_TOKEN}' },
      },
      {
        kind: 'skill', name: skillName, title: '票据抬头核对', description: '核对发票抬头及税号',
        skill_markdown: '核对发票的购方税号与审批单法人主体是否一致。',
      },
      {
        kind: 'assistant', name: expertName,
        title: { zh: '差旅报销审核专家', en: 'Travel Reimbursement Expert' },
        description: { zh: '自动核对机票酒店票据与差旅制度标准', en: 'Verify travel receipts against policy' },
        system_prompt: '你是企业差旅报销审核专家助手。',
        skill_markdown: '请核对发票抬头、金额与出差城市标准。',
        required_connectors: [connectorName], bundle_dependencies: { [connectorName]: '1.0.0', [skillName]: '1.0.0' },
        readme: '# 差旅报销审核专家\n\n支持跨部门差旅报销单核验与缺件清单生成。',
      },
    ]
    for (const declaration of declarations) {
      const submitted = await employee.request('packages/declarative', {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ ...declaration, version: '1.0.0' }),
      })
      const receipt = await submitted.json()
      expect(submitted.status, JSON.stringify(receipt)).toBe(201)
      expect(receipt).toMatchObject({ package: { name: declaration.name }, version: { version: '1.0.0', status: 'pending' } })
      expect((await readIndex()).plugins.map(plugin => plugin.name)).not.toContain(declaration.name)
      expect((await fetch(`${baseUrl}/registry/${encodeURIComponent(declaration.name)}`)).status).toBe(404)
      const path = `package?name=${encodeURIComponent(declaration.name)}&version=1.0.0`
      const approval = { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ status: 'published' }) }
      expect((await employee.request(path, approval)).status).toBe(403)
      const reviewed = await reviewer.request(path, approval)
      expect(reviewed.status).toBe(200)
      expect(await reviewed.json()).toMatchObject({ status: 'published' })
    }

    const index = await readIndex()
    expect(index.format).toBe(1)
    expect(index.plugins.map(plugin => plugin.name)).toEqual(expect.arrayContaining([expertName, connectorName, skillName, '@qianjin4/market-client']))
    const targets = [connectorName, skillName, expertName, '@qianjin4/market-client'].map(name => {
      const entry = index.plugins.find(plugin => plugin.name === name)!
      const target = marketInstallTarget(entry.name, entry.versions[0]!)
      expect(target.registry).toBe(`${baseUrl}/registry/`)
      if (name !== '@qianjin4/market-client') expect(target.spec).toBe(`${name}@1.0.0`)
      return target
    })

    const ctx = new Context()
    onTestFinished(() => ctx.fiber.dispose())
    class EmptyProfile extends Service {
      constructor(scope: Context) { super(scope, 'pluginManager') }
      listBundles() { return Promise.resolve([]) }
      listVersionExemptions() { return { exemptions: {}, warnings: [] } }
    }
    await ctx.plugin(EmptyProfile)
    await ctx.plugin(PluginMarket, {
      indexes: [indexUrl], detailCacheDir: join(tempRoot, 'detail-cache'), detailGitlabHosts: ['127.0.0.1'],
    })
    const results = await ctx.pluginMarket.search(indexUrl, { text: '差旅报销', sort: { kind: 'relevance' }, offset: 0, limit: 20 })
    expect(results.total).toBe(1)
    expect(results.entries[0]).toMatchObject({ name: expertName, defaultVersion: '1.0.0', installation: { status: 'not-installed' } })
    const detail = await ctx.pluginMarket.readEntryDetail(indexUrl, expertName, '1.0.0', 'zh-CN')
    expect(detail).toMatchObject({ status: 'found', origin: 'repository', markdown: expect.stringContaining('支持跨部门差旅报销单核验与缺件清单生成') })

    const cli = join(desktopRepoDir, 'apps/cli/lib/bin.js')
    if (!existsSync(cli)) throw new Error('Run pnpm run build:artifacts in Qianjin4-desktop before testing the installed Web profile.')
    const home = join(tempRoot, 'home')
    const env = {
      DSH_HOME: home, DSH_AGENTS_HOME: join(tempRoot, 'agents'), DSH_TELEMETRY_DISABLED: '1',
      DSH_PERMISSION_MODE: 'read-only', DEEPSEEK_API_KEY: '',
      QIANJIN4_MARKET_ADMIN_TOKEN: '', QIANJIN4_MARKET_SUBMIT_TOKEN: '',
    }
    await execa(process.execPath, [cli, 'plugin', '--profile', 'web', 'add', '--save-exact',
      ...targets.map(target => target.spec), `--registry=${targets[0]!.registry}`], { cwd: tempRoot, env, cancelSignal: signal })
    const profileDir = join(home, 'profiles/web')
    const installed = join(profileDir, 'node_modules', expertName)
    const connector = readFileSync(join(profileDir, 'node_modules', connectorName, 'index.js'), 'utf8')
    expect(connector).toContain('${credential:QIANJIN4_TEST_POLICY_TOKEN}')
    expect(connector).not.toContain(employeePolicyToken)
    expect(existsSync(join(installed, 'cordis.patch.yml'))).toBe(true)
    expect(readFileSync(join(installed, 'skills/reimbursement-assistant/SKILL.md'), 'utf8')).toContain('请核对发票抬头')
    expect(JSON.parse(readFileSync(join(installed, 'package.json'), 'utf8'))).toMatchObject({
      version: '1.0.0', dependencies: { [connectorName]: '1.0.0', [skillName]: '1.0.0' },
      qianjin4: { requiredConnectors: [connectorName] },
    })
    expect(JSON.parse(readFileSync(join(profileDir, 'package.json'), 'utf8')).dsh.profile.bundles)
      .toEqual(expect.arrayContaining([expertName, connectorName, skillName]))

    const output = join(tempRoot, 'reimbursement-checklist.md')
    const patch = join(tempRoot, 'session-test.patch.yml')
    writeFileSync(patch, JSON.stringify([
      { id: 'session-title-llm', disabled: true },
      { id: 'session-log-deepseek', disabled: true },
      { id: 'agent-default-model', config: { provider: 'market-test', model: 'local-auditor' } },
      { insert: [{ id: 'market-acceptance', name: pathToFileURL(join(currentDir, 'fixtures/exercise-expert.mjs')).href,
        config: { preset: 'reimbursement-assistant', workspace: join(tempRoot, 'workspace'), output } }] },
    ]))
    await execa(process.execPath, [cli, '--profile', 'web', '--patch', patch, '--host', '127.0.0.1', '--port', '0', '--no-open'],
      { cwd: tempRoot, env: { ...env, QIANJIN4_TEST_POLICY_TOKEN: employeePolicyToken }, cancelSignal: signal, timeout: 60_000 })
    expect(policy.cities).toEqual(['广州'])
    expect(readFileSync(output, 'utf8')).toBe('差旅核验清单\n- 广州住宿上限 450 元/晚，依据 TR-2026-04。\n- 酒店实付 520 元，超标 70 元。')
  }, 100_000)
})
