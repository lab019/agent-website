// The home's conversation is the platform's embedded widget (LIC-3899): site/assets/home.js reads the site key from the
// meta tag the deploy fills, loads the widget into #conversa-lab019 in the inline format, and points the page's
// "Pergunte ao agente" buttons and the closing field at the same conversation. home.js and site-lines.js are browser
// modules; they are copied to a folder marked as ESM so node loads them (home.js imports site-lines.js by name).
import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, copyFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const dir = mkdtempSync(join(tmpdir(), 'lab019-home-'))
writeFileSync(join(dir, 'package.json'), '{"type":"module"}')
for (const name of ['home.js', 'site-lines.js', 'qr.js']) {
  copyFileSync(fileURLToPath(new URL(`../../site/assets/${name}`, import.meta.url)), join(dir, name))
}
const home = await import(pathToFileURL(join(dir, 'home.js')).href)

const KEY = 'wgt_abc.DEF-123_x'

// A document with only what home.js touches.
function fakeDoc({ key, withFallback = true, withArea = true } = {}) {
  const attrs = {}
  const appended = []
  const fallback = { hidden: true }
  const area = { scrolled: 0, scrollIntoView() { this.scrolled += 1 } }
  const listeners = {}
  const miniListeners = {}
  const field = { value: '' }
  const mini = { addEventListener: (type, fn) => (miniListeners[type] = fn) }
  return {
    attrs, appended, fallback, area, listeners, miniListeners, field,
    body: { appendChild: (el) => appended.push(el) },
    createElement: () => ({
      setAttribute(name, value) { attrs[name] = value },
      set src(v) { attrs.src = v },
      set async(v) { attrs.async = v },
    }),
    querySelector: (selector) =>
      selector === 'meta[name="lab019-widget-key"]' && key !== undefined ? { getAttribute: () => key } : null,
    getElementById: (id) =>
      ({ 'chat-fallback': withFallback ? fallback : null, 'conversa-lab019': withArea ? area : null, mini, 'mini-q': field })[id] ?? null,
    addEventListener: (type, fn) => (listeners[type] = fn),
  }
}

test('readWidgetKey: a valid key passes; the deploy placeholder, a malformed key and a missing meta mean "no key"', () => {
  assert.equal(home.readWidgetKey(fakeDoc({ key: `  ${KEY} ` })), KEY)
  assert.equal(home.readWidgetKey(fakeDoc({ key: '__PUBLIC_WIDGET_KEY__' })), '')
  assert.equal(home.readWidgetKey(fakeDoc({ key: 'wgt_a b' })), '')
  assert.equal(home.readWidgetKey(fakeDoc({ key: '"><script>' })), '')
  assert.equal(home.readWidgetKey(fakeDoc({})), '')
})

test('mountChat: with a key the widget loads inline into the home area; without one the alternative path shows and nothing loads', () => {
  const doc = fakeDoc({ key: KEY })
  assert.equal(home.mountChat(doc), true)
  assert.equal(doc.appended.length, 1)
  assert.deepEqual(doc.attrs, {
    src: 'https://app.lab019.ai/widget/v1/embed.js',
    async: true,
    'data-widget-key': KEY,
    'data-layout': 'inline',
    'data-target': '#conversa-lab019',
  })
  assert.equal(doc.fallback.hidden, true)

  const bare = fakeDoc({ key: '__PUBLIC_WIDGET_KEY__' })
  assert.equal(home.mountChat(bare), false)
  assert.equal(bare.appended.length, 0)
  assert.equal(bare.fallback.hidden, false)
})

test('askAgent: sends the trimmed text through the widget and brings the area into view; an empty text sends nothing', async () => {
  const sent = []
  const widget = { send: async (text) => sent.push(text) }
  const doc = fakeDoc({ key: KEY })
  const wait = async () => widget
  assert.equal(await home.askAgent('  Quanto custa?  ', { doc, wait }), true)
  assert.deepEqual(sent, ['Quanto custa?'])
  assert.equal(doc.area.scrolled, 1)
  assert.equal(await home.askAgent('   ', { doc, wait }), false)
  assert.deepEqual(sent, ['Quanto custa?'])
})

test('askAgent: when the widget never mounts (blocked or offline) nothing is sent and the alternative path shows', async () => {
  const doc = fakeDoc({ key: KEY })
  assert.equal(await home.askAgent('Oi', { doc, wait: async () => null }), false)
  assert.equal(doc.fallback.hidden, false)
})

test('whenWidget: resolves as soon as window.Lab019Widget exists, and with null after the timeout', async () => {
  const api = { send() {} }
  const win = {}
  setTimeout(() => (win.Lab019Widget = api), 30)
  assert.equal(await home.whenWidget(win, 1000, 5), api)
  assert.equal(await home.whenWidget({}, 40, 5), null)
})

test('wireAsks: a [data-ask] click and the closing field send into the same conversation; other clicks and empty text do nothing', () => {
  const doc = fakeDoc({ key: KEY })
  const asked = []
  home.wireAsks(doc, (text) => asked.push(text))

  let prevented = 0
  const button = { dataset: { ask: 'Funciona no WhatsApp?' } }
  doc.listeners.click({ target: { closest: (s) => (s === '[data-ask]' ? button : null) }, preventDefault: () => prevented++ })
  doc.listeners.click({ target: { closest: () => null }, preventDefault: () => prevented++ })
  assert.deepEqual(asked, ['Funciona no WhatsApp?'])
  assert.equal(prevented, 1)

  doc.field.value = '  cobrar boletos vencidos '
  doc.miniListeners.submit({ preventDefault: () => prevented++ })
  assert.deepEqual(asked, ['Funciona no WhatsApp?', 'cobrar boletos vencidos'])
  assert.equal(doc.field.value, '')
  doc.miniListeners.submit({ preventDefault: () => prevented++ })
  assert.equal(asked.length, 2)
})
