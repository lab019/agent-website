// The home's composer rules (LIC-3995), restored after 7b98e47 swapped the home's own chat for the platform widget:
// the five rotating phrases (only with the field empty and unfocused), the field that grows up to 160 px, Enter sends and
// Shift+Enter breaks the line. site/assets/home-composer.js is a browser module: it is copied to a folder marked as ESM.
import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, copyFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const dir = mkdtempSync(join(tmpdir(), 'lab019-home-composer-'))
writeFileSync(join(dir, 'package.json'), '{"type":"module"}')
copyFileSync(fileURLToPath(new URL('../../site/assets/home-composer.js', import.meta.url)), join(dir, 'home-composer.js'))
const c = await import(pathToFileURL(join(dir, 'home-composer.js')).href)

// A manual clock: setInterval keeps the callback, tick() runs it.
function clock() {
  const jobs = new Map()
  let next = 1
  return {
    setInterval: (fn, ms) => (jobs.set(next, { fn, ms }), next++),
    clearInterval: (id) => jobs.delete(id),
    tick: () => jobs.forEach(({ fn }) => fn()),
    jobs,
  }
}
function field(value = '') {
  const listeners = {}
  return { value, placeholder: '', style: {}, scrollHeight: 0, addEventListener: (t, fn) => (listeners[t] = fn), listeners }
}

test('as 5 frases de antes, no ritmo de 3,2 s, e a home as entrega ao widget pelos atributos opcionais', () => {
  assert.deepEqual(c.PLACEHOLDERS, [
    'Pergunte qualquer coisa…',
    'Ex.: o agente consegue cobrar boletos vencidos pelo WhatsApp?',
    'Ex.: dá para atender por telefone em português?',
    'Ex.: como ele passa a conversa para alguém da equipe?',
    'Ex.: quanto eu gastaria atendendo pelo WhatsApp?',
  ])
  assert.equal(c.ROTATE_MS, 3200)
  const attrs = c.composerAttributes()
  assert.deepEqual(JSON.parse(attrs['data-placeholders']), c.PLACEHOLDERS)
  assert.deepEqual(
    { ms: attrs['data-placeholder-ms'], idle: attrs['data-placeholder-idle'], grow: attrs['data-composer-grow'], voice: attrs['data-composer-voice'], look: attrs['data-composer-look'], tag: attrs['data-composer-tag'] },
    { ms: '3200', idle: 'true', grow: '160', voice: 'true', look: 'hero', tag: 'Agente Lab019 · texto ou voz' },
  )
})

test('as frases só passam com o campo vazio e sem foco', () => {
  const timers = clock()
  const input = field()
  const doc = { activeElement: null }
  rotate(input, doc, timers)
  assert.equal(input.placeholder, c.PLACEHOLDERS[0])
  assert.equal([...timers.jobs.values()][0].ms, 3200)

  timers.tick()
  assert.equal(input.placeholder, c.PLACEHOLDERS[1])

  doc.activeElement = input // focused: stays
  timers.tick()
  assert.equal(input.placeholder, c.PLACEHOLDERS[1])

  doc.activeElement = null
  input.value = 'oi' // with text: stays
  timers.tick()
  assert.equal(input.placeholder, c.PLACEHOLDERS[1])

  input.value = ''
  for (let i = 0; i < c.PLACEHOLDERS.length - 1; i++) timers.tick()
  assert.equal(input.placeholder, c.PLACEHOLDERS[0]) // wraps around
})

function rotate(input, doc, timers) {
  return c.rotatePlaceholders(input, { doc, timers })
}

test('o campo cresce com o texto até 160 px, rola depois disso e volta ao tamanho de repouso vazio', () => {
  const input = field('uma linha')
  input.scrollHeight = 60
  c.growField(input)
  assert.equal(input.style.height, '60px')
  assert.equal(input.style.overflowY, 'hidden')

  input.scrollHeight = 400
  c.growField(input)
  assert.equal(input.style.height, '160px')
  assert.equal(input.style.overflowY, 'auto')

  input.value = ''
  c.growField(input)
  assert.equal(input.style.height, '')
})

test('Enter envia o campo do fim da página, Shift+Enter quebra a linha; ao enviar o campo volta ao repouso', () => {
  const timers = clock()
  const input = field('cobrar boletos')
  input.scrollHeight = 90
  const formListeners = {}
  let submitted = 0
  const form = { addEventListener: (t, fn) => (formListeners[t] = fn), requestSubmit: () => submitted++ }
  const stop = c.wireMiniField(form, input, { doc: { activeElement: null }, timers })
  assert.equal(input.placeholder, c.PLACEHOLDERS[0])

  let prevented = 0
  const key = (extra) => ({ key: 'Enter', shiftKey: false, isComposing: false, preventDefault: () => prevented++, ...extra })
  input.listeners.keydown(key({ shiftKey: true }))
  input.listeners.keydown(key({ isComposing: true }))
  input.listeners.keydown({ ...key(), key: 'a' })
  assert.equal(submitted, 0)
  assert.equal(prevented, 0)

  input.listeners.keydown(key())
  assert.equal(submitted, 1)
  assert.equal(prevented, 1)

  input.listeners.input()
  assert.equal(input.style.height, '90px')
  input.value = ''
  formListeners.submit()
  assert.equal(input.style.height, '')

  stop()
  assert.equal(timers.jobs.size, 0)
  assert.doesNotThrow(() => c.wireMiniField(null, null))
})

test('o microfone do campo do fim da página só aparece com o widget no ar e a voz ligada na chave; o clique inicia a chamada', async () => {
  const button = () => ({ hidden: true, listeners: {}, addEventListener(t, fn) { this.listeners[t] = fn } })

  const withVoice = button()
  let started = 0
  assert.equal(await c.wireMiniMic(withVoice, async () => ({ voiceAvailable: true, startVoice: () => started++ })), true)
  assert.equal(withVoice.hidden, false)
  withVoice.listeners.click()
  assert.equal(started, 1)

  for (const widget of [null, { voiceAvailable: false, startVoice() {} }, { voiceAvailable: true }]) {
    const hidden = button()
    assert.equal(await c.wireMiniMic(hidden, async () => widget), false)
    assert.equal(hidden.hidden, true)
  }
  assert.equal(await c.wireMiniMic(null, async () => ({})), false)
})
