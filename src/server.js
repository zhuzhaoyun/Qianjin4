import { createServer } from 'node:http'

const port = Number(process.env.PORT ?? 4310)
if (!Number.isInteger(port) || port < 0 || port > 65535) {
  throw new Error('PORT must be an integer between 0 and 65535')
}

const server = createServer((request, response) => {
  const healthy = request.method === 'GET' && request.url === '/healthz'
  response.writeHead(healthy ? 200 : 404, { 'Content-Type': 'application/json' })
  response.end(JSON.stringify(healthy ? { status: 'ok' } : { error: 'not_found' }))
})

server.listen(port, '127.0.0.1', () => {
  console.log(`Qianjin4 control plane listening on http://127.0.0.1:${server.address().port}`)
})
