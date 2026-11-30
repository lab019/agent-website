// Site contact buttons (LIC-3874, decision 425): the WhatsApp, WhatsApp call and phone buttons of the home's strip take
// their numbers from three meta tags the deploy fills, never from a fetch. site/assets/site-lines.js and qr.js are
// served as browser modules; they are copied to .mjs files so node loads them as ESM. The DOM below is built from the
// real site/index.html. Fake numbers only.
import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, copyFileSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

async function load(name) {
  const target = join(mkdtempSync(join(tmpdir(), 'lab019-site-lines-')), name.replace(/\.js$/, '.mjs'))
  copyFileSync(fileURLToPath(new URL(`../../site/assets/${name}`, import.meta.url)), target)
  return import(pathToFileURL(target).href)
}

// A missing module fails each test with a clear message instead of aborting the file.
const lines = await load('site-lines.js').catch(() => null)
const need = (name) => {
  assert.ok(lines, 'site/assets/site-lines.js does not exist')
  assert.equal(typeof lines[name], 'function', `site-lines.js must export ${name}()`)
  return lines[name]
}
const qr = await load('qr.js')

const WHATSAPP = '+5500000000000'
const PHONE = '+551100000000'
const settle = () => new Promise((resolve) => setImmediate(resolve))
const homeHtml = readFileSync(fileURLToPath(new URL('../../site/index.html', import.meta.url)), 'utf8')
const PLACEHOLDERS = {
  whatsapp: '__PUBLIC_WHATSAPP_NUMBER__',
  phone: '__PUBLIC_PHONE_NUMBER__',
  calls: '__PUBLIC_WHATSAPP_CALLS__',
}

// Minimal DOM from the real home: the three metas, the [data-site-line] elements, .try-row and .try-ways with the
// hidden attribute they ship with. Supports only the selectors the module can reasonably use.
function pageFromHome({ whatsapp, phone, calls, popover = true }) {
  const values = { 'lab019-whatsapp-number': whatsapp, 'lab019-phone-number': phone, 'lab019-whatsapp-calls': calls }
  const make = (tag, attrString, extra = {}) => {
    const attrs = {}
    for (const m of attrString.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) attrs[m[1]] = m[2] === undefined ? '' : m[2]
    const el = {
      tag,
      attrs,
      listeners: [],
      textContent: '',
      dataset: Object.fromEntries(Object.entries(attrs).filter(([k]) => k.startsWith('data-')).map(([k, v]) => [k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase()), v])),
      getAttribute(name) { return name in this.attrs ? this.attrs[name] : null },
      setAttribute(name, value) { this.attrs[name] = String(value) },
      removeAttribute(name) { delete this.attrs[name] },
      toggleAttribute(name, force) { if (force === undefined ? !(name in this.attrs) : force) this.attrs[name] = ''; else delete this.attrs[name] },
      hasAttribute(name) { return name in this.attrs },
      addEventListener(type, fn) { this.listeners.push([type, fn]) },
      closest() { return null },
      ...extra,
    }
    Object.defineProperty(el, 'hidden', {
      get() { return 'hidden' in this.attrs },
      set(value) { if (value) this.attrs.hidden = ''; else delete this.attrs.hidden },
    })
    return el
  }
  const metas = [...homeHtml.matchAll(/<meta\s+name="(lab019-[\w-]+)"\s+content="([^"]*)"/g)].map(([, name]) => {
    const el = make('meta', `name="${name}" content="${name in values ? values[name] : ''}"`)
    Object.defineProperty(el, 'content', { get() { return this.attrs.content } })
    return el
  })
  const row = make('div', (homeHtml.match(/<div class="try-row"([^>]*)>/) || [])[1] ? 'class="try-row" hidden' : 'class="try-row"')
  const ways = make('nav', `class="try-ways"${/<nav class="try-ways" hidden/.test(homeHtml) ? ' hidden' : ''}`, { closest: (sel) => (sel === '.try-row' ? row : null) })
  const items = [...homeHtml.matchAll(/<(a|small)\s+(?:class="[^"]*"\s+)?(data-site-line="[\w-]+"[^>]*)>/g)].map(([, tag, attrs]) => {
    return make(tag, attrs)
  })
  // ship the markup's own initial hidden state
  for (const item of items) {
    const re = new RegExp(`<(?:a|small)\\s+[^>]*data-site-line="${item.dataset.siteLine}"[^>]*>`)
    if (/\shidden[\s>=]/.test((homeHtml.match(re) || [''])[0])) item.hidden = true
  }
  const slot = { html: '', get firstChild() { return this.html ? {} : null }, set innerHTML(v) { this.html = v } }
  const pop = { shown: 0, querySelector: (sel) => (sel === '[data-qr]' ? slot : null) }
  if (popover) pop.showPopover = () => (pop.shown += 1)
  const matches = (el, sel) => {
    let m
    if ((m = /^\[data-site-line="([\w-]+)"\]$/.exec(sel))) return el.dataset.siteLine === m[1]
    if (sel === '[data-site-line]') return 'siteLine' in el.dataset
    return false
  }
  const find = (sel) => {
    let m
    if ((m = /^meta\[name=["']?([\w-]+)["']?\]$/.exec(sel))) return metas.filter((el) => el.attrs.name === m[1])
    if (sel === 'meta') return metas
    if (sel === '.try-ways') return [ways]
    if (sel === '.try-row') return [row]
    if (sel === '#wa-call-qr') return [pop]
    if (/^\[data-site-line/.test(sel)) return items.filter((el) => matches(el, sel))
    throw new Error(`unsupported selector in the test DOM: ${sel}`)
  }
  const root = { querySelectorAll: (sel) => find(sel), querySelector: (sel) => find(sel)[0] || null }
  const by = (kind) => items.find((el) => el.dataset.siteLine === kind)
  return { root, row, ways, text: by('whatsapp'), voice: by('whatsapp-call'), tel: by('call'), number: by('number'), pop, slot }
}

function click(el) {
  const event = { prevented: false, preventDefault() { this.prevented = true } }
  el.listeners.filter(([type]) => type === 'click').forEach(([, fn]) => fn(event))
  return event
}

test('the real home ships the strip with the three buttons and the number slot', () => {
  const page = pageFromHome({ whatsapp: '', phone: '', calls: '' })
  for (const kind of ['text', 'voice', 'tel', 'number']) assert.ok(page[kind], `[data-site-line] element: ${kind}`)
  assert.equal(page.text.dataset.siteLine, 'whatsapp')
  assert.equal(page.tel.dataset.siteLine, 'call')
})

test('lineFromE164: a Brazilian E.164 becomes the display form, anything else is not a line', () => {
  const lineFromE164 = need('lineFromE164')
  assert.deepEqual(lineFromE164(WHATSAPP), { e164: WHATSAPP, display: '+55 00 00000-0000' })
  assert.deepEqual(lineFromE164(PHONE), { e164: PHONE, display: '+55 11 0000-0000' })
  for (const bad of ['', null, undefined, 'junk', '5511 0000', '+55 11 0000-0000', PLACEHOLDERS.whatsapp, PLACEHOLDERS.phone]) {
    assert.equal(lineFromE164(bad), null, String(bad))
  }
})

test('lineLinks: wa.me with the digits, wa.me/call with the digits, tel: with the E.164 number', () => {
  const links = need('lineLinks')(need('lineFromE164')(WHATSAPP))
  assert.equal(links.whatsapp, 'https://wa.me/5500000000000')
  assert.equal(links['whatsapp-call'], 'https://wa.me/call/5500000000000')
  assert.equal(links.call, 'tel:+5500000000000')
  assert.equal(links.display, '+55 00 00000-0000')
  assert.equal(need('lineLinks')(null), null)
})

test('readSiteLines: reads the three meta tags; empty, placeholder or invalid counts as not configured', () => {
  const readSiteLines = need('readSiteLines')
  const cases = [
    { name: 'all set', meta: { whatsapp: WHATSAPP, phone: PHONE, calls: 'true' }, whatsapp: WHATSAPP, phone: PHONE, calls: true },
    { name: 'calls false', meta: { whatsapp: WHATSAPP, phone: PHONE, calls: 'false' }, whatsapp: WHATSAPP, phone: PHONE, calls: false },
    { name: 'empty', meta: { whatsapp: '', phone: '', calls: '' }, whatsapp: null, phone: null, calls: false },
    { name: 'placeholders (local dev)', meta: { ...PLACEHOLDERS }, whatsapp: null, phone: null, calls: false },
    { name: 'invalid numbers', meta: { whatsapp: 'junk', phone: '123', calls: 'true' }, whatsapp: null, phone: null, calls: true },
    { name: 'a word is not a yes', meta: { whatsapp: WHATSAPP, phone: '', calls: 'yes' }, whatsapp: WHATSAPP, phone: null, calls: false },
  ]
  for (const { name, meta, whatsapp, phone, calls } of cases) {
    const read = readSiteLines(pageFromHome(meta).root)
    assert.equal(read.whatsapp && read.whatsapp.e164, whatsapp, `${name}: whatsapp`)
    assert.equal(read.phone && read.phone.e164, phone, `${name}: phone`)
    assert.equal(read.whatsappCalls, calls, `${name}: calls`)
  }
})

test('visibility: each button only with its number; the call needs a WhatsApp number AND calls=true; no button hides the row', async () => {
  const mountSiteLines = need('mountSiteLines')
  const T = 'true'
  const cases = [
    // name, meta, text, voice, tel
    ['all configured', { whatsapp: WHATSAPP, phone: PHONE, calls: T }, true, true, true],
    ['calls false', { whatsapp: WHATSAPP, phone: PHONE, calls: 'false' }, true, false, true],
    ['calls unset', { whatsapp: WHATSAPP, phone: PHONE, calls: '' }, true, false, true],
    ['calls still a placeholder', { whatsapp: WHATSAPP, phone: PHONE, calls: PLACEHOLDERS.calls }, true, false, true],
    ['whatsapp only, calls on', { whatsapp: WHATSAPP, phone: '', calls: T }, true, true, false],
    ['whatsapp only, calls off', { whatsapp: WHATSAPP, phone: '', calls: 'false' }, true, false, false],
    ['phone only, calls on (no WhatsApp number: no call)', { whatsapp: '', phone: PHONE, calls: T }, false, false, true],
    ['whatsapp is a placeholder', { whatsapp: PLACEHOLDERS.whatsapp, phone: PHONE, calls: T }, false, false, true],
    ['phone is a placeholder', { whatsapp: WHATSAPP, phone: PLACEHOLDERS.phone, calls: T }, true, true, false],
    ['whatsapp number invalid', { whatsapp: 'junk', phone: PHONE, calls: T }, false, false, true],
    ['nothing configured', { whatsapp: '', phone: '', calls: '' }, false, false, false],
    ['calls on but no numbers', { whatsapp: '', phone: '', calls: T }, false, false, false],
    ['all placeholders (local dev)', { ...PLACEHOLDERS }, false, false, false],
  ]
  const realFetch = globalThis.fetch
  let fetched = 0
  globalThis.fetch = () => { fetched += 1; throw new Error('the site must not fetch') }
  try {
    for (const [name, meta, text, voice, tel] of cases) {
      const page = pageFromHome(meta)
      const shown = text || voice || tel
      assert.equal(await mountSiteLines(page.root, { phone: true }), shown, `${name}: return value`)
      assert.equal(page.text.hidden, !text, `${name}: WhatsApp text button`)
      assert.equal(page.voice.hidden, !voice, `${name}: WhatsApp call button`)
      assert.equal(page.tel.hidden, !tel, `${name}: phone button`)
      assert.equal(page.row.hidden, !shown, `${name}: row`)
      assert.equal(page.ways.hidden, !shown, `${name}: strip`)
      assert.equal(page.number.textContent, tel ? '+55 11 0000-0000' : '', `${name}: phone display form`)
      assert.equal(text ? page.text.attrs.href : undefined, text ? 'https://wa.me/5500000000000' : undefined, `${name}: text href`)
      assert.equal(voice ? page.voice.attrs.href : undefined, voice ? 'https://wa.me/call/5500000000000' : undefined, `${name}: call href`)
      assert.equal(tel ? page.tel.attrs.href : undefined, tel ? 'tel:+551100000000' : undefined, `${name}: tel href`)
    }
  } finally {
    globalThis.fetch = realFetch
  }
  assert.equal(fetched, 0, 'no fetch at all')
})

test('c3: a phone opens the WhatsApp call link; a computer shows its QR code', async () => {
  const devices = [
    { name: 'iPhone', nav: { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile/15E148', maxTouchPoints: 5 }, phone: true },
    { name: 'Android Chrome', nav: { userAgent: 'Mozilla/5.0 (Linux; Android 15) Chrome/131 Mobile Safari/537.36', userAgentData: { mobile: true } }, phone: true },
    { name: 'Android tablet', nav: { userAgent: 'Mozilla/5.0 (Linux; Android 15; Tab) Chrome/131 Safari/537.36', userAgentData: { mobile: false } }, phone: true },
    { name: 'iPad on iPadOS (reports a Mac)', nav: { userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605.1.15', maxTouchPoints: 5 }, phone: true },
    { name: 'Mac', nav: { userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131 Safari/537.36', maxTouchPoints: 0, userAgentData: { mobile: false } }, phone: false },
    { name: 'Windows', nav: { userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36', userAgentData: { mobile: false } }, phone: false },
    { name: 'no navigator', nav: undefined, phone: false },
  ]
  for (const { name, nav, phone } of devices) assert.equal(need('isPhone')(nav), phone, name)

  const mount = need('mountSiteLines')
  const withCalls = { whatsapp: WHATSAPP, phone: PHONE, calls: 'true' }
  const noCallsMeta = { whatsapp: WHATSAPP, phone: PHONE, calls: 'false' }

  // phone: the link is left alone
  const onPhone = pageFromHome(withCalls)
  await mount(onPhone.root, { phone: true })
  assert.deepEqual(onPhone.voice.listeners, [], 'phone: no click handler')

  // computer: the click opens the QR code of the same link, drawn once
  let loads = 0
  const loadQr = async () => ((loads += 1), qr)
  const onDesktop = pageFromHome(withCalls)
  await mount(onDesktop.root, { phone: false, loadQr })
  assert.equal(click(onDesktop.voice).prevented, true, 'computer: the link does not open')
  await settle()
  assert.equal(onDesktop.pop.shown, 1)
  assert.equal(onDesktop.slot.html, qr.qrSvg('https://wa.me/call/5500000000000', { label: 'Código QR da ligação para o agente pelo WhatsApp' }))
  click(onDesktop.voice)
  await settle()
  assert.equal(onDesktop.pop.shown, 2)
  assert.equal(loads, 1, 'the QR code is drawn once')

  // computer whose browser has no popover, or a line without calls: the link stays as is
  const noPopover = pageFromHome({ ...withCalls, popover: false })
  await mount(noPopover.root, { phone: false, loadQr })
  assert.deepEqual(noPopover.voice.listeners, [])
  const noCalls = pageFromHome(noCallsMeta)
  await mount(noCalls.root, { phone: false, loadQr })
  assert.deepEqual(noCalls.voice.listeners, [])

  // the QR code fails to load: the link opens in a new tab after all
  const opened = []
  const realOpen = globalThis.open
  globalThis.open = (...args) => opened.push(args)
  try {
    const broken = pageFromHome(withCalls)
    await mount(broken.root, { phone: false, loadQr: async () => { throw new Error('offline') } })
    click(broken.voice)
    await settle()
    assert.deepEqual(opened, [['https://wa.me/call/5500000000000', '_blank', 'noopener']])
    assert.equal(broken.pop.shown, 0)
  } finally {
    globalThis.open = realOpen
  }

  // the page: the popover the click opens, the QR code loaded on the first click only, and a browser without popover
  // support never shows the panel
  const site = (path) => readFileSync(fileURLToPath(new URL(`../../site/${path}`, import.meta.url)), 'utf8')
  const home = site('index.html')
  const pop = home.match(/<div class="qr-pop" id="wa-call-qr" popover[^>]*>[\s\S]*?<\/div>\s*<\/div>/)
  assert.ok(pop, 'QR code popover')
  assert.match(pop[0], /data-qr/)
  assert.match(pop[0], /popovertarget="wa-call-qr" popovertargetaction="hide" aria-label="Fechar"/)
  assert.match(site('assets/site-lines.js'), /import\('\.\/qr\.js'\)/)
  assert.doesNotMatch(home, /<script[^>]*qr\.js/)
  assert.match(site('assets/home.css'), /@supports not selector\(:popover-open\) \{ \.qr-pop \{ display:none; \} \}/)
})
