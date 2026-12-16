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

// ---- LIC-4059: the block of plans on sale is redrawn only when the billing answers something else than the build ----

const PLANS_ENDPOINT = ENDPOINT + 's'
const CTA = 'https://app.example.test'
const gridHtml = (payload) => live.plansHtml(payload, CTA)
const PLAN_ITEM = (over = {}) => ({
  plan_id: 'basic',
  name: 'Básico',
  tagline: 'Para começar',
  recommended: false,
  position: 1,
  price_brl_cents: 9900,
  currency: 'BRL',
  franchise_credits: 25_000_000,
  profile: { channels: ['chat'], phone_number: false, broadcasts: false, models_count: 2, cycle_spend_cap_credits: null },
  ...over,
})
const PLANS_ANSWER = (items) => ({ plans: items, trial_credits: 5_000_000, fx_brl_per_usd: '4.000000' })

function fakePlansPage({ sig = 'builtsig0', endpoint = ENDPOINT, grid = true, variant = null } = {}) {
  const gridNode = {
    attrs: { 'data-sig': sig, 'data-cta': CTA, ...(variant ? { 'data-variant': variant } : {}) },
    getAttribute(name) { return this.attrs[name] ?? null },
    outerHTML: '<div class="plans-grid">BUILD</div>',
  }
  const cards = [{ classList: { added: [], add(c) { this.added.push(c) } } }]
  const events = []
  const script = { getAttribute: (name) => (name === 'data-plan-endpoint' ? endpoint : null) }
  return {
    gridNode,
    cards,
    events,
    document: {
      querySelector: (selector) => (selector.includes('.plans-grid') && grid ? gridNode : null),
      querySelectorAll: (selector) => {
        if (selector === 'script[data-plan-endpoint]') return [script]
        if (selector === '.pricing-wrap--plans .plan.reveal') return cards
        return []
      },
      dispatchEvent: (event) => events.push(event.type),
    },
    Event: class { constructor(type) { this.type = type } },
  }
}

test('plans: a different answer than the build replaces the grid, shows the new cards and re-applies the sign-up links', async () => {
  const page = fakePlansPage()
  const calls = []
  const fetch = async (url, init) => {
    calls.push([url, init])
    return { ok: true, json: async () => PLANS_ANSWER([PLAN_ITEM(), PLAN_ITEM({ plan_id: 'plus', name: 'Plus', recommended: true, position: 2, price_brl_cents: 19900 })]) }
  }
  assert.equal(await live.refreshPlans({ document: page.document, fetch, Event: page.Event }), true)
  assert.equal(calls[0][0], PLANS_ENDPOINT)
  assert.equal(calls[0][1].credentials, 'omit')
  assert.match(page.gridNode.outerHTML, /^<div class="plans-grid" style="--n:2" data-sig="[0-9a-f]{8}" data-cta="https:\/\/app\.example\.test">/)
  assert.ok(page.gridNode.outerHTML.indexOf('Básico') < page.gridNode.outerHTML.indexOf('Plus'))
  assert.equal((page.gridNode.outerHTML.match(/plan--recommended/g) || []).length, 1)
  assert.deepEqual(page.cards[0].classList.added, ['in'])
  assert.deepEqual(page.events, ['lab019:plans-redrawn'])

  // the home draws its own card markup, chosen by the grid's data-variant
  const home = fakePlansPage({ variant: 'home' })
  await live.refreshPlans({ document: home.document, fetch, Event: home.Event })
  assert.match(home.gridNode.outerHTML, /^<div class="plans-grid prices-grid" style="--n:2" data-sig="[0-9a-f]{8}" data-cta="[^"]+" data-variant="home"><div class="price-card"><span class="mode">Para começar<\/span>/)
  assert.equal((home.gridNode.outerHTML.match(/<span class="tag">Recomendado<\/span>/g) || []).length, 1)
})

test('plans: the same answer as the build leaves the page untouched (no flash)', async () => {
  const items = [PLAN_ITEM()]
  const sig = /data-sig="([0-9a-f]{8})"/.exec(gridHtml(PLANS_ANSWER(items)))[1]
  const page = fakePlansPage({ sig })
  const fetch = async () => ({ ok: true, json: async () => PLANS_ANSWER(items) })
  assert.equal(await live.refreshPlans({ document: page.document, fetch, Event: page.Event }), false)
  assert.equal(page.gridNode.outerHTML, '<div class="plans-grid">BUILD</div>')
  assert.deepEqual(page.events, [])
})

test('plans: with the route out, unusable or without a grid or endpoint, the build HTML stays and nothing is requested without them', async () => {
  const failures = [
    async () => { throw new TypeError('network down') },
    async () => ({ ok: false, json: async () => ({ detail: 'no_plan_on_sale' }) }),
    async () => ({ ok: true, json: async () => PLANS_ANSWER([]) }),
    async () => ({ ok: true, json: async () => PLANS_ANSWER([PLAN_ITEM({ price_brl_cents: 0 })]) }),
    async () => ({ ok: true, json: async () => PLANS_ANSWER([PLAN_ITEM({ recommended: true }), PLAN_ITEM({ recommended: true, position: 2 })]) }),
    async () => ({ ok: true, json: async () => PLANS_ANSWER([PLAN_ITEM({ tagline: 'x'.repeat(81) })]) }),
    async () => ({ ok: true, json: async () => ({ ...PLANS_ANSWER([PLAN_ITEM()]), fx_brl_per_usd: null }) }),
    async () => ({ ok: true, json: async () => { throw new SyntaxError('not json') } }),
  ]
  for (const fetch of failures) {
    const page = fakePlansPage()
    assert.equal(await live.refreshPlans({ document: page.document, fetch, Event: page.Event }), false)
    assert.equal(page.gridNode.outerHTML, '<div class="plans-grid">BUILD</div>')
  }
  for (const page of [fakePlansPage({ grid: false }), fakePlansPage({ endpoint: '' })]) {
    let called = false
    const fetch = async () => { called = true; return { ok: true, json: async () => PLANS_ANSWER([PLAN_ITEM()]) } }
    assert.equal(await live.refreshPlans({ document: page.document, fetch, Event: page.Event }), false)
    assert.equal(called, false)
  }
})
