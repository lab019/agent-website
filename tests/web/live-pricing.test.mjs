// Live pricing: the page shows the plan the billing answers when it opens, and keeps the
// build value when the billing does not answer. Run: node --test tests/web/*.test.mjs
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'

const live = createRequire(import.meta.url)('../../site/assets/live-pricing.js')

const ENDPOINT = 'https://api.example.test/billing/v1/public/plan'

function fakeDocument({ endpoint = ENDPOINT, built = { price: 'R$ 125', franchise: 'R$ 125', trial: 'R$ 25' } } = {}) {
  const nodes = Object.entries(built).map(([key, text]) => ({
    textContent: text,
    getAttribute: (name) => (name === 'data-plan' ? key : null),
  }))
  const script = { getAttribute: (name) => (name === 'data-plan-endpoint' ? endpoint : null) }
  return {
    nodes,
    readyState: 'complete',
    querySelectorAll: (selector) => {
      if (selector === '[data-plan]') return nodes
      if (selector === 'script[data-plan-endpoint]') return [script]
      return []
    },
    texts: () => Object.fromEntries(nodes.map((n) => [n.getAttribute('data-plan'), n.textContent])),
  }
}

const plan = (over = {}) => ({
  plan_id: 'standard',
  price_brl_cents: 15000,
  currency: 'BRL',
  franchise_credits: 1,
  trial_credits: 5000000,
  fx_brl_per_usd: '5.250000',
  ...over,
})

const answer = (body, ok = true) => async () => ({ ok, json: async () => body })

test('with the endpoint answering another price, the page shows the new one (BRL by Intl, no fixed amount)', async () => {
  const doc = fakeDocument()
  const calls = []
  const fetch = async (url, init) => {
    calls.push([url, init])
    return { ok: true, json: async () => plan() }
  }
  assert.equal(await live.refresh({ document: doc, fetch }), true)
  assert.deepEqual(doc.texts(), { price: 'R$ 150', franchise: 'R$ 150', trial: 'R$ 26' }) // 5 USD x 5.25 = 26.25 -> 26
  assert.equal(calls[0][0], ENDPOINT)
  assert.equal(calls[0][1].credentials, 'omit')
  assert.equal(calls[0][1].method, 'GET')
  // cents are kept like the build: R$ 1.240,50 and not R$ 1.240,5
  assert.equal(live.formatMoney(1240.5, 'BRL'), 'R$ 1.240,50')
  assert.equal(live.formatMoney(125, 'BRL'), 'R$ 125')
})

test('with the endpoint out, unusable or not configured, the page keeps the value of the build', async () => {
  const built = { price: 'R$ 125', franchise: 'R$ 125', trial: 'R$ 25' }
  const failures = [
    async () => { throw new TypeError('network down') },
    answer({ detail: 'no_plan_on_sale' }, false),
    answer(null),
    answer(plan({ price_brl_cents: 0 })),
    answer(plan({ price_brl_cents: '15000' })),
    answer(plan({ fx_brl_per_usd: null })),
    answer(plan({ currency: 'brl' })),
    async () => ({ ok: true, json: async () => { throw new SyntaxError('not json') } }),
  ]
  for (const fetch of failures) {
    const doc = fakeDocument()
    assert.equal(await live.refresh({ document: doc, fetch }), false)
    assert.deepEqual(doc.texts(), built)
  }
  // without a valid endpoint on the script tag nothing is even requested
  for (const endpoint of ['', 'http://api.example.test/billing/v1/public/plan', 'https://x.test/other/path', 'javascript:alert(1)']) {
    const doc = fakeDocument({ endpoint })
    let called = false
    const fetch = async () => { called = true; return { ok: true, json: async () => plan() } }
    assert.equal(await live.refresh({ document: doc, fetch }), false)
    assert.equal(called, false)
    assert.deepEqual(doc.texts(), built)
  }
  // half-up like the build: 2.5 USD x 5 = 12.5 -> 13, no float drift
  assert.equal(live.parsePlan(plan({ trial_credits: 2500000, fx_brl_per_usd: '5.000000' })).trial, 13)
  assert.equal(live.parsePlan(plan({ trial_credits: 1000000, fx_brl_per_usd: '0.5' })).trial, 1)
})
