/*
 * The home's composer rules (LIC-3995): the five rotating phrases, the field that grows, Enter to send.
 * They were in the home's own chat until 7b98e47 swapped it for the platform widget; the widget now takes them as
 * optional data-* attributes (agent-web), and the #mini-q field at the end of the page follows the same rules here.
 * Kept apart from home.js so they can be tested on their own (tests/sdk/home-composer.test.mjs).
 */

export const PLACEHOLDERS = [
  'Pergunte qualquer coisa…',
  'Ex.: o agente consegue cobrar boletos vencidos pelo WhatsApp?',
  'Ex.: dá para atender por telefone em português?',
  'Ex.: como ele passa a conversa para alguém da equipe?',
  'Ex.: quanto eu gastaria atendendo pelo WhatsApp?',
]
export const ROTATE_MS = 3200
export const GROW_MAX_PX = 160

/** The loader attributes that give the widget's composer the home's rules. Older widgets ignore what they don't know. */
export function composerAttributes() {
  return {
    'data-placeholders': JSON.stringify(PLACEHOLDERS),
    'data-placeholder-ms': String(ROTATE_MS),
    'data-placeholder-idle': 'true',
    'data-composer-grow': String(GROW_MAX_PX),
    // the mic ("Falar") in the widget's starting composer; it only shows when the site's key has the voice channel on
    'data-composer-voice': 'true',
    // the landing page's large composer look and its status line (the look of the home's own chat before 7b98e47)
    'data-composer-look': 'hero',
    'data-composer-tag': 'Agente Lab019 · texto ou voz',
  }
}

/** Grows a textarea with its text up to `max` px (then it scrolls); an empty field goes back to its own height. */
export function growField(field, max = GROW_MAX_PX) {
  field.style.height = 'auto'
  if (!field.value) {
    field.style.height = ''
    field.style.overflowY = ''
    return
  }
  const height = Math.min(field.scrollHeight, max)
  field.style.height = `${height}px`
  field.style.overflowY = field.scrollHeight > max ? 'auto' : 'hidden'
}

/** Next phrase, only while the field is empty and unfocused (the visitor is not looking at it or writing). */
export function rotatePlaceholders(field, { doc = globalThis.document, phrases = PLACEHOLDERS, every = ROTATE_MS, timers = globalThis } = {}) {
  let index = 0
  field.placeholder = phrases[0]
  const id = timers.setInterval(() => {
    if (doc.activeElement === field || field.value) return
    index = (index + 1) % phrases.length
    field.placeholder = phrases[index]
  }, every)
  return () => timers.clearInterval(id)
}

/** The field at the end of the page: rotating phrases, grows with the text, Enter sends and Shift+Enter breaks the line. */
export function wireMiniField(form, field, deps = {}) {
  if (!form || !field) return () => {}
  const stop = rotatePlaceholders(field, deps)
  field.addEventListener('input', () => growField(field))
  field.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return
    event.preventDefault()
    if (typeof form.requestSubmit === 'function') form.requestSubmit()
    else form.dispatchEvent(new Event('submit', { cancelable: true }))
  })
  form.addEventListener('submit', () => growField(field))
  return stop
}

/**
 * The mic of the closing field: it starts the widget's voice call (consent first). It stays hidden until the widget is
 * there AND its key has the voice channel on, so a visitor never sees a mic that would fail.
 */
export async function wireMiniMic(button, wait) {
  if (!button) return false
  const widget = await wait()
  if (!widget || !widget.voiceAvailable || typeof widget.startVoice !== 'function') return false
  button.hidden = false
  button.addEventListener('click', () => {
    widget.startVoice()
  })
  return true
}
