// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from 'node:fs'
import { afterEach, expect, it, vi } from 'vitest'
import { apply, type MarketClientConfig } from '../src/index.ts'

const origin = 'http://market.test'
type Handler = (request: Request) => Promise<Response>

function profile(config: MarketClientConfig = {}) {
  const routes = new Map<string, Handler>()
  apply({
    effect(fn) { fn() },
    inject(_deps, setup) {
      setup({
        effect(fn) { fn() },
        connection: { fetch: { register(route) {
          routes.set(route.path, route.fetch)
          return () => { routes.delete(route.path) }
        } } },
      })
    },
  }, { controlPlaneUrl: origin, ...config })
  return async (path: string, init?: RequestInit) => {
    const request = new Request('http://profile.test/api/qianjin4-market/' + path, init)
    const route = routes.get(new URL(request.url).pathname)
    expect(route, path).toBeDefined()
    return await route!(request)
  }
}

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs() })

it('keeps the reviewer credential out of the distributed employee profile', () => {
  const patch = readFileSync(new URL('../cordis.patch.yml', import.meta.url), 'utf8')
  expect(patch).toContain('QIANJIN4_MARKET_SUBMIT_TOKEN')
  expect(patch).not.toContain('QIANJIN4_MARKET_ADMIN_TOKEN')
})

it('never forwards an ambient admin secret or browser-supplied token from an employee profile', async () => {
  vi.stubEnv('QIANJIN4_MARKET_ADMIN_TOKEN', 'control-plane-secret')
  const upstream = vi.fn<typeof fetch>(async () => Response.json({ can_submit: true, can_review: false }))
  vi.stubGlobal('fetch', upstream)
  const request = profile()
  const access = await request('access', { headers: { authorization: 'Bearer browser-secret' } })
  expect(await access.json()).toEqual({ can_submit: true, can_review: false })
  await request('packages/declarative', { method: 'POST', body: '{}' })
  for (const [, init] of upstream.mock.calls) {
    expect(new Headers(init?.headers).get('authorization')).toBeNull()
  }
})

it('posts the original multipart boundary and content with the employee submission credential', async () => {
  const incoming: Request[] = []
  vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
    incoming.push(new Request(input, init))
    return Response.json({ detail: 'Bundle exceeds limit' }, { status: 413 })
  })
  const request = profile({ submitToken: 'submit-only' })
  const form = new FormData()
  form.set('file', new Blob([Uint8Array.from([31, 139, 8, 0])]), 'skill.tgz')
  form.set('auto_publish', 'false')
  const response = await request('packages/upload', { method: 'POST', body: form })
  expect(response.status).toBe(413)
  expect(await response.json()).toEqual({ detail: 'Bundle exceeds limit' })
  expect(incoming).toHaveLength(1)
  expect(incoming[0]!.url).toBe(origin + '/api/v1/market/packages/upload')
  expect(incoming[0]!.headers.get('authorization')).toBe('Bearer submit-only')
  const received = await incoming[0]!.formData()
  expect(received.get('auto_publish')).toBe('false')
  expect(new Uint8Array(await (received.get('file') as File).arrayBuffer())).toEqual(Uint8Array.from([31, 139, 8, 0]))
})

it('requires explicit reviewer configuration for moderation, mirroring and catalog synchronization', async () => {
  const upstream = vi.fn<typeof fetch>(async () => Response.json({ ok: true }))
  vi.stubGlobal('fetch', upstream)
  const employee = profile({ submitToken: 'employee' })
  for (const [path, method] of [
    ['package?name=%40corp%2Fskill&version=1.1.0', 'PATCH'],
    ['package?name=%40corp%2Fskill', 'DELETE'], ['public/mirror', 'POST'], ['public/sync', 'POST'],
  ] as const) {
    expect((await employee(path, { method })).status).toBe(403)
  }
  expect(upstream).not.toHaveBeenCalled()
  const reviewer = profile({ submitToken: 'employee', adminToken: 'review-only' })
  const body = JSON.stringify({ status: 'published' })
  await reviewer('package?name=%40corp%2Fskill&version=1.1.0%2Benterprise', { method: 'PATCH', body })
  const [url, init] = upstream.mock.calls[0]!
  expect(url).toBe(origin + '/api/v1/market/package/%40corp%2Fskill?version=1.1.0%2Benterprise')
  expect(init?.body).toBe(body)
  expect(new Headers(init?.headers).get('authorization')).toBe('Bearer review-only')
})
