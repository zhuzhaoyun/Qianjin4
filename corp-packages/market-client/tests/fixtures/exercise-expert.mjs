// SPDX-License-Identifier: Apache-2.0
/** One keyless turn inside the shipped Web profile, after its real Loader finishes startup. */
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { createUserMessage, LlmAdapter } from '@deepseek-ai/dsh-llm'

const policyTool = 'mcp__travel-policy__lookup'

class TravelAuditAdapter extends LlmAdapter {
  async resolveModel(provider, model) {
    return { provider, id: model, name: model, context: { contextWindow: 128_000 } }
  }

  async * stream(options) {
    assert.equal(options.provider, 'market-test')
    const result = options.messages.findLast(message => message.role === 'tool' && message.toolCallId === 'policy-read')
    let block
    if (result === undefined) {
      assert.ok(options.messages.some(message => message.role === 'system'
        && message.content.some(part => part.type === 'text' && part.text.includes('你是企业差旅报销审核专家助手。'))))
      assert.ok(options.tools.some(tool => tool.name === policyTool), 'The selected expert must expose the installed MCP tool')
      block = { type: 'tool-call', id: 'policy-read', name: policyTool, arguments: JSON.stringify({ city: '广州' }) }
    } else {
      assert.ok(!result.isError, JSON.stringify(result.content))
      const policy = result.content.filter(part => part.type === 'text').map(part => part.text).join('\n')
      const limit = /上限 (\d+) 元/u.exec(policy)
      assert.ok(limit, policy)
      block = { type: 'text', text: `差旅核验清单\n- ${policy}\n- 酒店实付 520 元，超标 ${520 - Number(limit[1])} 元。` }
    }
    yield { type: 'block-start', index: 0, blockType: block.type }
    yield { type: 'block-end', index: 0, block }
    yield { type: 'finish', reason: { kind: result === undefined ? 'tool-calls' : 'stop' } }
  }
}

async function run(ctx, config) {
  const roster = await ctx.agentPresets.remoteExportList()
  const expert = roster.presets.find(preset => preset.id === config.preset)
  assert.ok(expert, 'The installed expert must appear in the session picker')
  assert.equal(expert.broken, undefined, expert.broken)
  assert.equal(expert.name, '差旅报销审核专家')
  assert.equal(expert.description, '自动核对机票酒店票据与差旅制度标准')

  const deadline = AbortSignal.timeout(10_000)
  for await (const servers of ctx.mcpManager.watch(deadline)) {
    const policy = servers.find(server => server.name === 'travel-policy')
    if (policy?.status.state === 'connected') break
    assert.ok(policy && policy.status.state === 'connecting', JSON.stringify(servers))
  }
  deadline.throwIfAborted()
  const session = await ctx.sessionController.create({ cwd: config.workspace, agentPreset: expert.id })
  assert.equal(session.agentPreset, expert.id)
  const agent = ctx.agents.get(session.sessionId)
  assert.ok(agent, 'The new session must own a live agent')
  assert.equal(ctx.agentPresets.presetForSession(agent.session), expert.id)
  const skillView = { cwd: config.workspace, scope: agent }
  const embedded = await ctx.skills.get(expert.id, skillView)
  assert.match(embedded?.content ?? '', /请核对发票抬头、金额与出差城市标准。/u)
  const shared = await ctx.skills.get('receipt-check', skillView)
  assert.match(shared?.content ?? '', /购方税号与审批单法人主体/u)
  agent.followup(createUserMessage({
    content: [{ type: 'text', text: '广州出差一晚，酒店实付 520 元。请列出核验清单和超标金额。' }],
    source: { kind: 'user' },
  }))
  await agent.whenIdle()
  const answer = agent.session.deriveMessages().findLast(message => message.role === 'assistant')
  assert.ok(answer, 'The session must record its delivery')
  await writeFile(config.output, answer.content.filter(part => part.type === 'text').map(part => part.text).join('\n'))
}

export const inject = ['appReady', 'appExit', 'agentPresets', 'sessionController', 'agents', 'llm', 'skills', 'mcpManager']

export function apply(ctx, config) {
  ctx.effect(() => ctx.llm.registerAdapter(['market-test'], new TravelAuditAdapter()))
  ctx.effect(() => ctx.appReady.onReady(() => {
    void run(ctx, config).then(() => ctx.appExit(0), error => {
      console.error(error)
      ctx.appExit(1)
    })
  }))
}
