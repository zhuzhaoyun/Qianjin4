// SPDX-License-Identifier: Apache-2.0
/** Read-only, loopback MCP service used by the installed travel expert. */
import { once } from 'node:events'
import { createServer } from 'node:http'
import { toNodeHandler, type NodeIncomingMessageLike } from '@modelcontextprotocol/node'
import { createMcpHandler, McpServer } from '@modelcontextprotocol/server'
import { z } from 'zod'

export async function startTravelPolicy(employeeToken: string) {
  const cities: string[] = []
  const handler = createMcpHandler(() => {
    const mcp = new McpServer({ name: 'travel-policy', version: '1.0.0' })
    mcp.registerTool('lookup', {
      description: 'Return the nightly hotel limit for the requested city.',
      annotations: { readOnlyHint: true, destructiveHint: false },
      inputSchema: z.object({ city: z.literal('广州') }),
    }, ({ city }) => {
      cities.push(city)
      return { content: [{ type: 'text', text: '广州住宿上限 450 元/晚，依据 TR-2026-04。' }] }
    })
    return mcp
  })
  const respond = toNodeHandler(handler)
  const server = createServer((request, response) => {
    if (request.headers.authorization !== `Bearer ${employeeToken}`) {
      response.writeHead(401).end()
      return
    }
    void respond(request as NodeIncomingMessageLike, response).catch((error: Error) => {
      response.writeHead(500).end(error.message)
    })
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const address = server.address()
  if (!address || typeof address === 'string') throw new Error('MCP fixture has no TCP port')
  return {
    url: `http://127.0.0.1:${address.port}/mcp`,
    cities,
    async close() {
      await handler.close()
      await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()))
    },
  }
}
