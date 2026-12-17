// Host plugin for the Pi presets: retry MALFORMED_RESPONSE with a short
// corrective context. Keeping the correction out of the system prompt means a
// minimal preset pays nothing on a healthy request; it only appears when a
// model actually emits invalid tool arguments.

export const name = 'pi-retry-hint'
export const inject = ['systemPrompt']

const HINT = '上一次请求的 tool arguments 不是合法 JSON，已自动重试。这次只输出一个符合工具 schema 的 JSON 对象作为参数：正确转义引号、闭合所有括号；不要在参数里输出 </think>、<｜DSML｜> 或其它标记。'
const MAX_RETRIES = 5
const BASE_DELAY_MS = 500

export function apply(ctx) {
  const pending = new Set()
  const attempts = new Map()

  ctx.systemPrompt.context({
    name: 'pi-retry-hint',
    order: 150,
    required: true,
    interpolate: false,
    text: ({ scope }) => {
      if (scope === undefined || !pending.has(scope)) return ''
      pending.delete(scope)
      return HINT
    },
  })

  ctx.on('agent/request-error', async (payload, next) => {
    const action = await next()
    if (payload.failure?.code !== 'MALFORMED_RESPONSE') return action
    if (action?.kind === 'retry') {
      pending.add(payload.agent)
      return action
    }
    // A provider-owned policy handles this failure; do not double-retry it.
    if (ownsMalformed(payload.retryPolicy)) return action
    if (payload.signal?.aborted) return action

    const previous = attempts.get(payload.agent)
    const count = previous !== undefined
      && previous.turn === payload.turn && previous.step === payload.step
      ? previous.count + 1
      : 1
    if (count > MAX_RETRIES) {
      attempts.delete(payload.agent)
      return action
    }
    attempts.set(payload.agent, { turn: payload.turn, step: payload.step, count })
    pending.add(payload.agent)
    await wait(Math.min(BASE_DELAY_MS * 2 ** (count - 1), 8_000), payload.signal)
    if (payload.signal?.aborted) {
      pending.delete(payload.agent)
      return action
    }
    return { kind: 'retry' }
  }, { prepend: true })

  ctx.on('agent/pre-step', ({ agent }, next) => {
    pending.delete(agent)
    attempts.delete(agent)
    return next()
  })
}

function ownsMalformed(policy) {
  if (policy === undefined) return false
  if (policy.mode === 'always') return true
  return policy.mode === 'normal' && policy.retryableCodes.includes('MALFORMED_RESPONSE')
}

function wait(ms, signal) {
  return new Promise((resolve) => {
    if (signal?.aborted) return resolve()
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(timer)
      resolve()
    }, { once: true })
  })
}
