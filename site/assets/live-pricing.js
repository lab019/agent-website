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
 *
 * LIC-4059: the same goes for the block of plans on sale. The build writes one card per plan (scripts/render_pricing.py)
 * and a signature of them in the grid (data-sig). When the page opens this script asks GET <endpoint>s (every plan
 * on sale, in the storefront order, with the Recommended one), builds the same cards and, only if their signature is
 * not the one the build wrote, replaces the grid. Same answer, nothing is touched (no flash); any failure keeps the
 * build's HTML. JSON-LD and meta are refreshed by the next deploy. `plansHtml` must stay byte-equal to the build's
 * cards: tests/test_render_pricing_plans.py runs both on the same payloads.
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

  // ---- plans on sale (LIC-4059): a port of render_pricing.py `build_plans` ----

  var MAX_PLANS = 4
  var TAGLINE_MAX = 80
  var CHANNEL_LABEL = {
    chat: 'chat',
    whatsapp: 'WhatsApp (API oficial da Meta)',
    voice: 'voz',
    telegram: 'Telegram',
    widget: 'widget no site',
  }

  // Same as Python's html.escape(quote=True).
  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#x27;')
  }

  // FNV-1a 32 bits over the UTF-8 bytes, 8 hex digits: the same function as plans_signature in render_pricing.py.
  function signature(text) {
    var bytes = new TextEncoder().encode(text)
    var value = 0x811c9dc5
    for (var i = 0; i < bytes.length; i++) {
      value = Math.imul(value ^ bytes[i], 0x01000193) >>> 0
    }
    return ('00000000' + value.toString(16)).slice(-8)
  }

  // Credits (micro-USD) x rate in whole reais, half up, with whole-number math (like the build's Decimal).
  function reaisFromCredits(credits, rate) {
    var fraction = rate[2] || ''
    var scaled = BigInt(rate[1] + fraction)
    var denominator = BigInt(MICRO) * BigInt('1' + '0'.repeat(fraction.length))
    var two = BigInt(2)
    return Number((two * BigInt(credits) * scaled + denominator) / (two * denominator))
  }

  function planCard(plan, rate, currency, cta, variant) {
    var name = plan.name
    var cents = plan.price_brl_cents
    if (typeof name !== 'string' || !name.trim()) return null
    if (!isPositiveInt(cents)) return null
    var tagline = plan.tagline
    if (tagline !== null && tagline !== undefined && (typeof tagline !== 'string' || tagline.length > TAGLINE_MAX)) return null
    var price = formatMoney(cents / 100, currency)
    var franchise = isPositiveInt(plan.franchise_credits)
      ? formatMoney(reaisFromCredits(plan.franchise_credits, rate), currency)
      : price
    var profile = plan.profile && typeof plan.profile === 'object' ? plan.profile : null
    var p = profile || {}
    var on = []
    var off = []
    var channels = Array.isArray(p.channels)
      ? p.channels.filter(function (c) { return typeof c === 'string' && Object.prototype.hasOwnProperty.call(CHANNEL_LABEL, c) })
          .map(function (c) { return CHANNEL_LABEL[c] })
      : []
    if (channels.length) on.push('Atende por ' + channels.join(', '))
    if (p.phone_number === true) on.push('Seu número para telefone e WhatsApp, escolhido no catálogo, com preço em reais antes da compra')
    else if (p.phone_number === false) off.push('Sem número de telefone incluído')
    if (p.broadcasts === true) on.push('Jornadas de WhatsApp e disparos')
    else if (p.broadcasts === false) off.push('Sem disparos')
    if (isPositiveInt(p.models_count)) on.push(p.models_count + ' modelo' + (p.models_count === 1 ? '' : 's') + ' de IA')
    if (isPositiveInt(p.cycle_spend_cap_credits)) {
      on.push('Teto de gasto por ciclo de ' + formatMoney(reaisFromCredits(p.cycle_spend_cap_credits, rate), currency) + '*')
    }
    var recommended = plan.recommended === true
    var ctaHref = escapeHtml(cta)
    var title = escapeHtml(name.trim())
    var mode = tagline ? escapeHtml(tagline) : 'Pré-pago · assinatura mensal'
    if (variant === 'home') {
      var check = '<svg width="16" height="16"><use href="#i-check"/></svg>'
      var lis = '<li class="credit-line">' + check + '<span>' + franchise + '* em créditos todo mês, para seus números e seu consumo</span></li>'
      if (profile) {
        lis += on.map(function (t) { return '<li>' + check + '<span>' + escapeHtml(t) + '</span></li>' }).join('')
        lis += off.map(function (t) { return '<li class="off"><span class="ck">–</span><span>' + escapeHtml(t) + '</span></li>' }).join('')
        lis += '<li>' + check + '<span>Sem fidelidade: cancele quando quiser</span></li>'
      }
      return (
        '<div class="price-card' + (recommended ? ' main' : '') + '">' +
        (recommended ? '<span class="tag">Recomendado</span>' : '') +
        '<span class="mode">' + mode + '</span><h3>' + title + '</h3>' +
        '<div class="amount">' + price + '<span class="per"> / mês</span></div><ul>' + lis + '</ul>' +
        '<div class="actions"><a class="btn btn-primary" href="' + ctaHref + '" data-signup>Testar grátis</a></div></div>'
      )
    }
    var items = ''
    if (profile) {
      items = on.map(function (t) { return '<li><span class="ck">✓</span> ' + escapeHtml(t) + '</li>' }).join('')
      items += off.map(function (t) { return '<li class="off"><span class="ck">–</span> ' + escapeHtml(t) + '</li>' }).join('')
      items += '<li><span class="ck">✓</span> Sem fidelidade — cancele quando quiser</li>'
    }
    return (
      '<article class="plan plan--standard' + (recommended ? ' plan--recommended' : '') + ' reveal">' +
      (recommended ? '<span class="tag">Recomendado</span>' : '') +
      '<h3>' + title + '</h3><p class="billing-mode">' + mode + '</p>' +
      '<div class="price"><span class="amount">' + price + '</span><span class="per">/ mês</span></div>' +
      '<div class="credit-line">✓ ' + franchise + '* em créditos todo mês, para seus números e seu consumo</div>' +
      (items ? '<ul>' + items + '</ul>' : '') +
      '<a class="btn btn-primary btn-lg" href="' + ctaHref + '" data-signup>Testar grátis</a></article>'
    )
  }

  // The grid of cards for GET /plans, as the build writes it (`cta` is the grid's data-cta: no host lives in this script); null when the answer is not usable (the page keeps the build).
  function plansHtml(payload, cta, variant) {
    variant = variant || 'preco'
    if (variant !== 'preco' && variant !== 'home') return null
    if (typeof cta !== 'string' || !/^https:\/\/[A-Za-z0-9.-]+$/.test(cta)) return null
    if (!payload || typeof payload !== 'object' || !Array.isArray(payload.plans) || !payload.plans.length) return null
    if (typeof payload.fx_brl_per_usd !== 'string' || typeof BigInt !== 'function' || typeof TextEncoder !== 'function') return null
    var rate = /^(\d+)(?:\.(\d+))?$/.exec(payload.fx_brl_per_usd.trim())
    if (!rate || BigInt(rate[1] + (rate[2] || '')) <= BigInt(0)) return null
    var plans = payload.plans
    var allObjects = plans.every(function (p) { return p && typeof p === 'object' })
    if (!allObjects) return null
    if (plans.every(function (p) { return typeof p.position === 'number' && Number.isInteger(p.position) })) {
      plans = plans.slice().sort(function (a, b) { return a.position - b.position })
    }
    if (plans.length > MAX_PLANS) return null
    if (plans.filter(function (p) { return p.recommended === true }).length > 1) return null
    var currency = 'BRL'
    var cards = []
    for (var i = 0; i < plans.length; i++) {
      var card = planCard(plans[i], rate, currency, cta, variant)
      if (card === null) return null
      cards.push(card)
    }
    var inner = cards.join('')
    return (
      '<div class="plans-grid' + (variant === 'home' ? ' prices-grid' : '') + '" style="--n:' + cards.length + '" data-sig="' + signature(inner) +
      '" data-cta="' + escapeHtml(cta) + '"' + (variant === 'home' ? ' data-variant="home"' : '') + '>' + inner + '</div>'
    )
  }

  function plansEndpointOf(doc) {
    var endpoint = endpointOf(doc)
    return endpoint ? endpoint + 's' : ''
  }

  // Replaces the grid when the billing's plans are not the ones the build wrote. Returns true when it did.
  function refreshPlans(env) {
    var endpoint = plansEndpointOf(env.document)
    var grid = env.document.querySelector('.pricing-wrap--plans .plans-grid, .prices--plans .plans-grid')
    if (!endpoint || !grid || typeof env.fetch !== 'function') return Promise.resolve(false)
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
        if (!response || !response.ok) throw new Error('plans unavailable')
        return response.json()
      })
      .then(function (payload) {
        var html = plansHtml(payload, grid.getAttribute('data-cta'), grid.getAttribute('data-variant'))
        if (html === null) throw new Error('plans unusable')
        var sig = /data-sig="([0-9a-f]{8})"/.exec(html)[1]
        if (grid.getAttribute('data-sig') === sig) return false
        grid.outerHTML = html
        // The new cards are born visible (the page's reveal observer already ran) and their sign-up links get the page's utm params.
        var cards = env.document.querySelectorAll('.pricing-wrap--plans .plan.reveal')  // the home cards have no reveal
        for (var i = 0; i < cards.length; i++) cards[i].classList.add('in')
        if (typeof env.document.dispatchEvent === 'function' && typeof env.Event === 'function') {
          env.document.dispatchEvent(new env.Event('lab019:plans-redrawn'))
        }
        return true
      })
      .catch(function () { return false })
      .then(function (done) {
        if (timer) clearTimeout(timer)
        return done
      })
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
    var run = function () {
      var env = { document: win.document, fetch: win.fetch && win.fetch.bind(win), Event: win.Event }
      refresh(env)
      refreshPlans(env)
    }
    if (win.document.readyState === 'loading') win.document.addEventListener('DOMContentLoaded', run)
    else run()
  }

  return {
    parsePlan: parsePlan,
    formatMoney: formatMoney,
    apply: apply,
    endpointOf: endpointOf,
    refresh: refresh,
    plansHtml: plansHtml,
    signature: signature,
    refreshPlans: refreshPlans,
    start: start,
  }
})
