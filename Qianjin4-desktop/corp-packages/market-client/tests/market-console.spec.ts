// SPDX-License-Identifier: Apache-2.0
import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { fireEvent, within } from '@testing-library/dom'
import { JSDOM } from 'jsdom'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { marketResponse, packageName } from './market-ui-fixture.ts'

const controlPlane = fileURLToPath(new URL('../../../../Qianjin4-control-plane/', import.meta.url))

describe.skipIf(!existsSync(controlPlane))('control-plane web console', () => {
  let html = ''
  let page: JSDOM
  beforeAll(() => {
    html = execFileSync('uv', ['run', '--locked', 'python', '-c',
      'from market.ui import MARKET_CONSOLE_HTML; import sys; sys.stdout.buffer.write(MARKET_CONSOLE_HTML.encode())'],
    { cwd: controlPlane, encoding: 'utf8' })
  })
  afterEach(() => { page.window.close() })

  function open() {
    const calls: Array<{ url: URL; init?: RequestInit }> = []
    const copy = vi.fn(async (_command: string) => {})
    page = new JSDOM(html, {
      url: 'http://market.test/market/console', runScripts: 'dangerously',
      beforeParse(win) {
        win.fetch = async (input, init) => {
          const url = new URL(String(input), win.location.href)
          calls.push({ url, ...(init ? { init } : {}) })
          const auth = new Headers(init?.headers).get('authorization')
          return marketResponse(url.pathname, auth === 'Bearer reviewer', auth !== null)
        }
        Object.defineProperty(win.navigator, 'clipboard', { value: { writeText: copy } })
      },
    })
    return { calls, copy, ui: within(page.window.document.body) }
  }

  it('switches roles without retaining review actions or unpublished versions', async () => {
    const { calls, copy, ui } = open()
    await vi.waitFor(() => { expect(ui.getByText('报销助手')).toBeTruthy() })
    expect(ui.queryByRole('button', { name: '提交能力' })).toBeNull()
    expect(ui.queryByRole('button', { name: /下架|删除/u })).toBeNull()
    const token = ui.getByLabelText('市场访问令牌')
    fireEvent.change(token, { target: { value: 'reviewer' } })
    await vi.waitFor(() => { expect(ui.getByRole('group', { name: '版本 1.1.0' })).toBeTruthy() })
    const pending = within(ui.getByRole('group', { name: '版本 1.1.0' }))
    expect(pending.getByText('报销助手新版')).toBeTruthy()
    expect(pending.queryByRole('button', { name: '复制安装命令' })).toBeNull()
    fireEvent.click(pending.getByRole('button', { name: '审核上架' }))
    await vi.waitFor(() => {
      const patch = calls.find(call => call.init?.method === 'PATCH')
      expect(decodeURIComponent(patch!.url.pathname)).toBe('/api/v1/market/package/' + packageName)
      expect(patch!.url.searchParams.get('version')).toBe('1.1.0')
      expect(JSON.parse(String(patch!.init?.body))).toEqual({ status: 'published' })
    })
    fireEvent.click(within(ui.getByRole('group', { name: '版本 1.0.0' })).getByRole('button', { name: '复制安装命令' }))
    expect(copy).toHaveBeenCalledWith('dsh plugin --profile web add @corp/travel@1.0.0 --registry http://market.test/registry/')
    fireEvent.change(token, { target: { value: 'employee' } })
    await vi.waitFor(() => {
      expect(ui.queryByRole('button', { name: /审核上架|删除/u })).toBeNull()
      expect(ui.queryByRole('group', { name: '版本 1.1.0' })).toBeNull()
      expect(ui.getByRole('button', { name: '提交能力' })).toBeTruthy()
    })
    fireEvent.click(ui.getByRole('button', { name: /公共包检索/u }))
    await vi.waitFor(() => { expect(ui.getByText('公共连接器')).toBeTruthy() })
    expect(ui.queryByRole('button', { name: /同步|镜像/u })).toBeNull()
  })

  it('accepts assistant dependencies and reports the submitted version as awaiting review', async () => {
    const { calls, ui } = open()
    fireEvent.change(ui.getByLabelText('市场访问令牌'), { target: { value: 'employee' } })
    await vi.waitFor(() => { fireEvent.click(ui.getByRole('button', { name: '提交能力' })) })
    for (const [label, value] of [
      [/包名 \(npm/u, packageName], [/版本号/u, '1.1.0'], [/中文名称/u, '报销助手'],
      [/系统提示词/u, '核对费用'], [/依赖能力包/u, '@corp/policy@^1.0.0\n@corp/receipts@1.0.0'],
      [/所需 MCP 连接器/u, '@corp/receipts'], [/内嵌技能/u, '核对发票抬头'],
    ] as const) {
      fireEvent.change(ui.getByLabelText(label), { target: { value } })
    }
    expect(ui.queryByRole('checkbox', { name: /直接上架/u })).toBeNull()
    fireEvent.click(ui.getByRole('button', { name: '提交版本' }))
    await vi.waitFor(() => { expect(ui.getByRole('status').textContent).toMatch(/@corp\/travel@1\.1\.0.*等待审核/u) })
    const post = calls.find(call => call.url.pathname.endsWith('/declarative'))!
    expect(JSON.parse(String(post.init?.body))).toMatchObject({
      kind: 'assistant', auto_publish: false, skill_markdown: '核对发票抬头',
      required_connectors: ['@corp/receipts'], bundle_dependencies: { '@corp/policy': '^1.0.0', '@corp/receipts': '1.0.0' },
    })
  })

  it('reads only the selected release notes when a reviewer inspects a pending revision', async () => {
    const { calls, ui } = open()
    fireEvent.change(ui.getByLabelText('市场访问令牌'), { target: { value: 'reviewer' } })
    await vi.waitFor(() => { expect(ui.getByRole('group', { name: '版本 1.1.0' })).toBeTruthy() })
    const pending = within(ui.getByRole('group', { name: '版本 1.1.0' }))
    fireEvent.click(pending.getByRole('button', { name: '查看版本说明' }))
    await vi.waitFor(() => { expect(pending.getByText(/根据本季度差旅标准核对/u)).toBeTruthy() })
    const read = calls.find(call => call.url.pathname.includes('/package/'))!
    expect(decodeURIComponent(read.url.pathname)).toBe('/api/v1/market/package/' + packageName)
    expect(read.url.searchParams.get('version')).toBe('1.1.0')
  })
})
