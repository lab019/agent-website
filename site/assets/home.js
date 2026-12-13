/*
 * Home do lab019.ai — a conversa é o widget embutido da plataforma (LIC-3899), o mesmo que o cliente instala.
 *
 * Este arquivo só faz o que é da página: carrega o widget na área #conversa-lab019 com a chave pública do site
 * (<meta name="lab019-widget-key">, que o deploy preenche), liga os botões "Pergunte ao agente" e o campo do fim da
 * página à conversa (Lab019Widget.send) e mostra a faixa de WhatsApp/telefone com os números fixos do site
 * (site-lines.js, decisão 433: os botões de contato do widget ficam desligados na config da chave).
 * A aparência (Inter, azul #1971c2, cantos médios, tema claro), as sugestões e o link "Testar grátis" ficam na
 * configuração da chave, no painel; nada disso mora aqui.
 *
 * Sem a chave (desenvolvimento local, variável não definida) a página continua de pé: aparece o caminho alternativo.
 */
import { mountSiteLines } from './site-lines.js'
import { composerAttributes, wireMiniField, wireMiniMic } from './home-composer.js'

export const EMBED_URL = 'https://app.lab019.ai/widget/v1/embed.js'
export const AREA_ID = 'conversa-lab019'
const KEY_RE = /^wgt_[A-Za-z0-9._-]+$/
const WIDGET_WAIT_MS = 8000
const WIDGET_POLL_MS = 100

/** The public widget key of the site, or '' when the deploy did not fill the meta (still the placeholder) or it is malformed. */
export function readWidgetKey(doc = document) {
  const meta = doc.querySelector('meta[name="lab019-widget-key"]')
  const key = meta ? String(meta.getAttribute('content') || '').trim() : ''
  return KEY_RE.test(key) ? key : ''
}

/** The loader <script>: inline format, into the home's own area. Appearance comes from the key's configuration. */
export function buildLoader(doc, key, src = EMBED_URL) {
  const script = doc.createElement('script')
  script.src = src
  script.async = true
  script.setAttribute('data-widget-key', key)
  script.setAttribute('data-layout', 'inline')
  script.setAttribute('data-target', `#${AREA_ID}`)
  // the home's composer rules (rotating phrases, growing field, voice); a widget that doesn't know them ignores them
  for (const [name, value] of Object.entries(composerAttributes())) script.setAttribute(name, value)
  return script
}

/** Loads the widget, or shows the alternative path when there is no key. Returns whether the widget was requested. */
export function mountChat(doc = document) {
  const key = readWidgetKey(doc)
  if (!key) {
    const fallback = doc.getElementById('chat-fallback')
    if (fallback) fallback.hidden = false
    return false
  }
  doc.body.appendChild(buildLoader(doc, key))
  return true
}

/**
 * Resolves with window.Lab019Widget once the widget has mounted, or null after `timeout` ms (blocked or offline).
 * The bundle's global is first just its exports (no `send`); the control surface replaces it when the widget mounts.
 */
export function whenWidget(win = globalThis, timeout = WIDGET_WAIT_MS, poll = WIDGET_POLL_MS) {
  return new Promise((resolve) => {
    const started = Date.now()
    const look = () => {
      if (win.Lab019Widget && typeof win.Lab019Widget.send === 'function') return resolve(win.Lab019Widget)
      if (Date.now() - started >= timeout) return resolve(null)
      setTimeout(look, poll)
    }
    look()
  })
}

/** Sends `text` into the conversation as if the visitor had typed it; false when the widget is not there. */
export async function askAgent(text, { doc = globalThis.document, win = globalThis, wait = whenWidget } = {}) {
  const message = String(text || '').trim()
  if (!message) return false
  const widget = await wait(win)
  if (!widget) {
    const fallback = doc.getElementById('chat-fallback')
    if (fallback) fallback.hidden = false
    return false
  }
  const area = doc.getElementById(AREA_ID)
  if (area && typeof area.scrollIntoView === 'function') area.scrollIntoView({ block: 'center' })
  await widget.send(message)
  return true
}

/** Every [data-ask] button and the form at the end of the page talk to the same conversation. */
export function wireAsks(doc = document, ask = (text) => askAgent(text)) {
  doc.addEventListener('click', (event) => {
    const asking = event.target.closest && event.target.closest('[data-ask]')
    if (!asking) return
    event.preventDefault()
    ask(asking.dataset.ask)
  })
  const mini = doc.getElementById('mini')
  const field = doc.getElementById('mini-q')
  if (mini && field) {
    mini.addEventListener('submit', (event) => {
      event.preventDefault()
      const text = field.value.trim()
      if (!text) return
      field.value = ''
      ask(text)
    })
  }
}

if (typeof document !== 'undefined' && document.getElementById(AREA_ID)) {
  mountChat()
  wireAsks()
  wireMiniField(document.getElementById('mini'), document.getElementById('mini-q'))
  wireMiniMic(document.getElementById('mini-mic'), () => whenWidget())
  mountSiteLines(document)
}
