/*
 * Live pricing (LIC-3885). The build (scripts/render_pricing.py) writes the plan on sale into the
 * HTML, wrapped in <span data-plan="price|franchise|trial">: that value is the reserve for visitors
 * without JS, for crawlers and for a network failure. When the page opens this script asks the
 * billing for the plan on sale again and, if the answer is usable, replaces the text of those spans.
 * Any failure leaves the build value untouched.
 *
 * The endpoint comes from the script tag (data-plan-endpoint, filled by the build with the same
 * PUBLIC_API_BASE it used), so no host or amount lives here. Money is formatted by Intl in pt-BR with
 * the currency the billing answers. Same rules as the build: franchise = the monthly fee, trial credit
 * = micro-USD x stored rate in whole reais (half up).
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else api.start(root);
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict'

  var MICRO = 1000000
  var TIMEOUT_MS = 6000

  function isPositiveInt(value) {
    return typeof value === 'number' && Number.isInteger(value) && value > 0
  }

  // Validates the billing payload like the build does; returns {price, franchise, trial} in currency units or null.
  function parsePlan(plan) {
    if (!plan || typeof plan !== 'object') return null
    if (!isPositiveInt(plan.price_brl_cents) || !isPositiveInt(plan.trial_credits)) return null
    if (typeof plan.fx_brl_per_usd !== 'string') return null
    // The rate is a decimal string: whole-number math keeps the half-up rounding exactly like the build (Decimal).
    var rate = /^(\d+)(?:\.(\d+))?$/.exec(plan.fx_brl_per_usd.trim())
    if (!rate || typeof BigInt !== 'function') return null
    var fraction = rate[2] || ''
    var scaled = BigInt(rate[1] + fraction)
    if (scaled <= BigInt(0)) return null
    var denominator = BigInt(MICRO) * BigInt('1' + '0'.repeat(fraction.length))
    var two = BigInt(2)
    var trial = Number((two * BigInt(plan.trial_credits) * scaled + denominator) / (two * denominator))
    var currency = typeof plan.currency === 'string' ? plan.currency : 'BRL'
    if (!/^[A-Z]{3}$/.test(currency)) return null
    if (trial <= 0) return null
    var price = plan.price_brl_cents / 100
    return { currency: currency, price: price, franchise: price, trial: trial }
  }

  // pt-BR currency, dropping ",00" like the build does, and with a plain space like the build.
  function formatMoney(amount, currency) {
    var fraction = Math.round(amount * 100) % 100 === 0 ? 0 : 2
    return new Intl.NumberFormat('pt-BR', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: fraction,
      maximumFractionDigits: fraction,
    })
      .format(amount)
      .replace(/ /g, ' ')
  }

  function apply(doc, parsed) {
    var nodes = doc.querySelectorAll('[data-plan]')
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i]
      var key = node.getAttribute('data-plan')
      if (key === 'price' || key === 'franchise' || key === 'trial') {
        node.textContent = formatMoney(parsed[key], parsed.currency)
      }
    }
  }

  function endpointOf(doc) {
    var scripts = doc.querySelectorAll('script[data-plan-endpoint]')
    var value = scripts.length ? String(scripts[0].getAttribute('data-plan-endpoint') || '').trim() : ''
    return /^https:\/\/[A-Za-z0-9.-]+(:[0-9]{1,5})?\/billing\/v1\/public\/plan$/.test(value) ? value : ''
  }

  // Returns true when the page was refreshed; never throws, never touches the page on failure.
  function refresh(env) {
    var endpoint = endpointOf(env.document)
    if (!endpoint || typeof env.fetch !== 'function') return Promise.resolve(false)
    if (!env.document.querySelectorAll('[data-plan]').length) return Promise.resolve(false)
    var controller = typeof AbortController === 'function' ? new AbortController() : null
    var timer = controller ? setTimeout(function () { controller.abort() }, TIMEOUT_MS) : null
    return Promise.resolve()
      .then(function () {
        return env.fetch(endpoint, {
          method: 'GET',
          mode: 'cors',
          credentials: 'omit',
          headers: { Accept: 'application/json' },
          signal: controller ? controller.signal : undefined,
        })
      })
      .then(function (response) {
        if (!response || !response.ok) throw new Error('plan unavailable')
        return response.json()
      })
      .then(function (plan) {
        var parsed = parsePlan(plan)
        if (!parsed) throw new Error('plan unusable')
        apply(env.document, parsed)
        return true
      })
      .catch(function () { return false })
      .then(function (done) {
        if (timer) clearTimeout(timer)
        return done
      })
  }

  function start(win) {
    if (!win || !win.document) return
    var run = function () { refresh({ document: win.document, fetch: win.fetch && win.fetch.bind(win) }) }
    if (win.document.readyState === 'loading') win.document.addEventListener('DOMContentLoaded', run)
    else run()
  }

  return { parsePlan: parsePlan, formatMoney: formatMoney, apply: apply, endpointOf: endpointOf, refresh: refresh, start: start }
})
