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
for (const name of ['home.js', 'home-composer.js', 'site-lines.js', 'qr.js']) {
  copyFileSync(fileURLToPath(new URL(`../../site/assets/${name}`, import.meta.url)), join(dir, name))
}
const home = await import(pathToFileURL(join(dir, 'home.js')).href)
const { PLACEHOLDERS } = await import(pathToFileURL(join(dir, 'home-composer.js')).href)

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

test('a chave do site decide: com ela o widget carrega inline na área da home; sem ela (placeholder, malformada, ausente) nada carrega e aparece o caminho alternativo', () => {
  const doc = fakeDoc({ key: `  ${KEY} ` })
  assert.equal(home.mountChat(doc), true)
  assert.equal(doc.appended.length, 1)
  assert.deepEqual(doc.attrs, {
    src: 'https://app.lab019.ai/widget/v1/embed.js',
    async: true,
    'data-widget-key': KEY,
    'data-layout': 'inline',
    'data-target': '#conversa-lab019',
    // the home's composer rules (LIC-3995), as the widget's optional attributes
    'data-placeholders': JSON.stringify(PLACEHOLDERS),
    'data-placeholder-ms': '3200',
    'data-placeholder-idle': 'true',
    'data-composer-grow': '160',
    'data-composer-voice': 'true',
    'data-composer-look': 'hero',
    'data-composer-tag': 'Agente Lab019 · texto ou voz',
  })
  assert.equal(doc.fallback.hidden, true)

  for (const key of ['__PUBLIC_WIDGET_KEY__', 'wgt_a b', '"><script>', undefined]) {
    const bare = fakeDoc({ key })
    assert.equal(home.mountChat(bare), false, String(key))
    assert.equal(bare.appended.length, 0, String(key))
    assert.equal(bare.fallback.hidden, false, String(key))
  }
})

test('os botões "Pergunte ao agente" e o campo do fim da página falam com a mesma conversa do widget; sem widget nada é enviado e aparece o caminho alternativo', async () => {
  const sent = []
  const widget = { send: async (text) => sent.push(text) }
  const doc = fakeDoc({ key: KEY })
  const asked = []
  home.wireAsks(doc, (text) => home.askAgent(text, { doc, wait: async () => widget }).then(() => asked.push(text)))

  const button = { dataset: { ask: ' Funciona no WhatsApp? ' } }
  let prevented = 0
  doc.listeners.click({ target: { closest: (s) => (s === '[data-ask]' ? button : null) }, preventDefault: () => prevented++ })
  doc.listeners.click({ target: { closest: () => null }, preventDefault: () => prevented++ })
  doc.field.value = '  cobrar boletos vencidos '
  doc.miniListeners.submit({ preventDefault: () => prevented++ })
  await new Promise((resolve) => setImmediate(resolve))
  assert.deepEqual(sent, ['Funciona no WhatsApp?', 'cobrar boletos vencidos'])
  assert.equal(prevented, 2) // the click on another element is left alone
  assert.equal(doc.field.value, '')
  assert.equal(doc.area.scrolled, 2)

  // The bundle's global is its exports until the widget mounts: only the control surface (with `send`) counts.
  const win = { Lab019Widget: { boot() {} } }
  setTimeout(() => (win.Lab019Widget = widget), 30)
  assert.equal(await home.whenWidget(win, 1000, 5), widget)
  assert.equal(await home.whenWidget({ Lab019Widget: { boot() {} } }, 40, 5), null)

  const offline = fakeDoc({ key: KEY })
  assert.equal(await home.askAgent('Oi', { doc: offline, wait: async () => null }), false)
  assert.equal(offline.fallback.hidden, false)
})
