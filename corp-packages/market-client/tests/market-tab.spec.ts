// @vitest-environment jsdom
// SPDX-License-Identifier: Apache-2.0
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, expect, it, vi } from 'vitest'
import { apply, EnterpriseMarketTab } from '../src/client/index.tsx'
import { marketResponse, packageName, registry } from './market-ui-fixture.ts'

function mount(reviewer = false, submit = true) {
  const fetchMock = vi.fn<typeof fetch>(async input => marketResponse(new URL(String(input)).pathname, reviewer, submit))
  vi.stubGlobal('fetch', fetchMock)
  let zh: Record<string, string> = {}
  const t = (key: string, params?: Record<string, string | number>) =>
    (zh[key] ?? key).replace(/\{(\w+)\}/gu, (match, name: string) => String(params?.[name] ?? match))
  apply({
    effect(run) { run() },
    locale: { register(_ns, dictionaries) { zh = dictionaries.zh!; return () => {} }, bind() { return t } },
    slots: { inject(_name, register) { register() }, register() { return () => {} } },
  })
  const install = vi.fn()
  render(createElement(EnterpriseMarketTab, { install, t }))
  return { fetchMock, install }
}

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('keeps public installation available without submission, review or mirror privileges', async () => {
  const { install } = mount(false, false)
  await screen.findByText('报销助手')
  expect(screen.queryByRole('button', { name: '提交能力' })).toBeNull()
  expect(screen.queryByRole('button', { name: /下架|删除|审核上架/u })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /公共包检索/u }))
  await screen.findByText('公共连接器')
  expect(screen.queryByRole('button', { name: /同步|镜像/u })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: '一键安装' }))
  expect(install).toHaveBeenCalledWith({ title: '公共连接器', version: '2.0.0', spec: 'public-mcp@2.0.0' })
})

it('submits an assistant with existing dependencies and displays its version-specific review receipt', async () => {
  const { fetchMock } = mount()
  fireEvent.click(await screen.findByRole('button', { name: '提交能力' }))
  for (const [label, value] of [
    [/包名 \(npm/u, packageName], [/版本号/u, '1.1.0'], [/显示名称/u, '报销助手'],
    [/系统提示词/u, '核对费用'], [/依赖能力包/u, '@corp/policy@^1.0.0\n@corp/receipts@1.0.0'],
    [/所需 MCP 连接器/u, '@corp/receipts'], [/内嵌技能/u, '核对发票抬头'],
  ] as const) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  }
  expect(screen.queryByRole('checkbox', { name: /直接上架/u })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: '提交版本' }))
  expect((await screen.findByRole('status')).textContent).toMatch(/@corp\/travel@1\.1\.0.*等待审核/u)
  const post = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/packages/declarative'))!
  expect(JSON.parse(String(post[1]?.body))).toMatchObject({
    name: packageName, version: '1.1.0', auto_publish: false,
    system_prompt: '核对费用', skill_markdown: '核对发票抬头',
    bundle_dependencies: { '@corp/policy': '^1.0.0', '@corp/receipts': '1.0.0' },
    required_connectors: ['@corp/receipts'],
  })
})

it('submits an uploaded bundle for review from the desktop tab', async () => {
  const { fetchMock } = mount()
  fireEvent.click(await screen.findByRole('button', { name: '提交能力' }))
  const file = new File(['bundle'], 'travel.tgz', { type: 'application/gzip' })
  fireEvent.change(screen.getByLabelText(/Bundle 压缩包/u), { target: { files: [file] } })
  fireEvent.click(screen.getByRole('button', { name: '提交压缩包' }))
  expect((await screen.findByRole('status')).textContent).toMatch(/@corp\/travel@1\.1\.0.*等待审核/u)
  const post = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/packages/upload'))!
  const form = post[1]?.body as FormData
  expect((form.get('file') as File).name).toBe('travel.tgz')
  expect(form.get('auto_publish')).toBe('false')
})

it('lets a reviewer approve the pending update while retaining the approved install target', async () => {
  const { fetchMock, install } = mount(true)
  const pending = within(await screen.findByRole('group', { name: '版本 1.1.0' }))
  expect(pending.getByText('报销助手新版')).toBeTruthy()
  expect(pending.getByText('待审核')).toBeTruthy()
  expect(pending.getByText(/@corp\/policy/u)).toBeTruthy()
  expect(pending.queryByRole('button', { name: '一键安装' })).toBeNull()
  const approved = within(screen.getByRole('group', { name: '版本 1.0.0' }))
  fireEvent.click(approved.getByRole('button', { name: '一键安装' }))
  expect(install).toHaveBeenCalledWith({ title: '报销助手', spec: packageName + '@1.0.0', version: '1.0.0', registry })
  fireEvent.click(pending.getByRole('button', { name: '审核上架' }))
  await vi.waitFor(() => {
    const call = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH')
    expect(call).toBeDefined()
    const target = new URL(String(call![0]))
    expect(target.searchParams.get('name')).toBe(packageName)
    expect(target.searchParams.get('version')).toBe('1.1.0')
    expect(JSON.parse(String(call![1]?.body))).toEqual({ status: 'published' })
  })
  fireEvent.click(screen.getByRole('button', { name: /公共包检索/u }))
  fireEvent.click(await screen.findByRole('button', { name: /同步公共目录/u }))
  expect(await screen.findByText(/Catalog source unavailable/u)).toBeTruthy()
})

it('opens the exact pending README for the reviewer before approval', async () => {
  const { fetchMock } = mount(true)
  const pending = within(await screen.findByRole('group', { name: '版本 1.1.0' }))
  fireEvent.click(pending.getByRole('button', { name: '查看版本说明' }))
  expect(await pending.findByText(/根据本季度差旅标准核对/u)).toBeTruthy()
  const detail = fetchMock.mock.calls.find(([url]) => new URL(String(url)).pathname.endsWith('/package'))!
  expect(new URL(String(detail[0])).searchParams.get('version')).toBe('1.1.0')
  expect(new URL(String(detail[0])).searchParams.get('name')).toBe(packageName)
})
