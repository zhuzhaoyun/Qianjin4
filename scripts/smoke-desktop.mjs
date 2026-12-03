// SPDX-License-Identifier: Apache-2.0
/** Exercise the native windows of the running development Electron instance in CI. */
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { setTimeout } from 'node:timers/promises'

const require = createRequire(new URL('../Qianjin4-desktop/apps/web/package.json', import.meta.url))
const { chromium } = require('playwright')
const browser = await chromium.connectOverCDP(process.argv[2])
const [context] = browser.contexts()
context.setDefaultTimeout(60_000)

async function windowMatching(matches) {
  const deadline = Date.now() + 60_000
  while (Date.now() < deadline) {
    const page = context.pages().find(page => matches(page.url()))
    if (page) return page
    await setTimeout(250)
  }
  throw new Error('The expected Electron window did not open')
}

try {
  const welcome = await windowMatching(url => url.endsWith('/renderer/welcome.html'))
  await welcome.locator('#api-key').click()
  await welcome.locator('#skip-key').click()
  const workspace = await windowMatching(url => url.startsWith('dsh-app://app/'))
  assert.equal(await workspace.evaluate(() => typeof window.dshDesktopBoot?.ready), 'function')
  await workspace.getByRole('navigation', { name: /^(Global panels|全局面板)$/ }).getByRole('button', { name: /^(Plugins|插件)$/ }).click()
  await workspace.getByRole('tab', { name: /^(Enterprise market|企业能力市场)$/i }).click()
  const market = workspace.getByTestId('qianjin4-enterprise-market')
  await market.getByText('@qianjin4/market-client', { exact: true }).first().waitFor()
  const access = await workspace.evaluate(async () => {
    const response = await fetch(new URL('api/qianjin4-market/access', document.baseURI))
    if (!response.ok) throw new Error(`Employee access returned ${response.status}`)
    return response.json()
  })
  assert.deepEqual(access, { can_submit: true, can_review: false })
  console.log('Entered the native workspace as an employee and viewed the published enterprise catalog.')
} finally {
  await browser.close()
}
