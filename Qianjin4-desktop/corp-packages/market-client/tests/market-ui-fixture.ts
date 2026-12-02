// SPDX-License-Identifier: Apache-2.0
/** Wire responses for exercising both market UIs over the same published package and pending update. */
export const packageName = '@corp/travel'
export const registry = 'http://market.test/registry/'
const releases = [
  { version: '1.1.0', status: 'pending', title: '报销助手新版', description: '核对新版差旅制度',
    required_connectors: ['@corp/receipts'], bundle_dependencies: { '@corp/policy': '^1.0.0' },
    scan: { capabilities: ['assistant-preset', 'mcp'] } },
  { version: '1.0.0', status: 'published', title: '报销助手', description: '核对差旅制度',
    required_connectors: [], bundle_dependencies: {}, scan: { capabilities: ['assistant-preset'] } },
]

export function privatePackage(reviewer: boolean) {
  return {
    name: packageName, title: '报销助手', description: '核对差旅制度', status: 'published',
    origin: 'declarative', declarative_kind: 'assistant', category: 'assistant', license: 'Apache-2.0',
    capabilities: ['assistant-preset'], latest_version: '1.0.0', pinned_version: null,
    versions: reviewer ? releases : releases.slice(1),
    install: { spec: packageName + '@1.0.0', registry },
  }
}

export function marketResponse(path: string, reviewer: boolean, submit = true): Response {
  if (path.endsWith('/access')) return Response.json({ can_submit: submit, can_review: reviewer })
  if (path.endsWith('/summary')) return Response.json({ private: { total: 1, published: 1, pending: 1 }, public: { plugin_count: 1 } })
  if (path.endsWith('/packages')) return Response.json({ entries: [privatePackage(reviewer)] })
  if (path.endsWith('/package') || path.includes('/package/')) {
    return Response.json({ detail_version: '1.1.0', readme_markdown: '# 新版说明\n\n根据本季度差旅标准核对。' })
  }
  if (path.endsWith('/public/search')) return Response.json({
    total: 1, entries: [{ name: 'public-mcp', title: '公共连接器', description: '社区示例', source: 'npm', latest_version: '2.0.0' }],
  })
  if (path.endsWith('/declarative') || path.endsWith('/upload')) {
    return Response.json({ package: { name: packageName, status: 'published' }, version: { version: '1.1.0', status: 'pending' } }, { status: 201 })
  }
  if (path.endsWith('/public/sync')) return Response.json({ detail: 'Catalog source unavailable' }, { status: 502 })
  return Response.json({})
}
