/*
 * Site lines of lab019.ai — the block under the composer: "Mensagem no WhatsApp" (wa.me), "Ligar no WhatsApp" (wa.me/call)
 * and "Ligar pelo telefone" (tel:), so a visitor without an account can try the site's specialist by WhatsApp message,
 * voice message, WhatsApp call and phone call.
 *
 * The numbers are NOT in this repo: the deploy writes them into three meta tags of index.html from repo Variables
 * (lab019-whatsapp-number, lab019-phone-number, lab019-whatsapp-calls). Nothing is fetched. An empty meta, one still
 * holding its __PUBLIC_…__ placeholder (local dev) or a number that is not a valid E.164 means "not configured", and
 * that button stays hidden. The WhatsApp call button needs a WhatsApp number AND calls set to exactly "true".
 * wa.me/call only opens in WhatsApp on a phone, so on a computer it opens a QR code of the same link to scan with the
 * phone (qr.js, loaded on the first click).
 * Markup carries only data-site-line="whatsapp|whatsapp-call|call|number"; mountSiteLines() fills href and text.
 */

// Any E.164 number (same rule as the deploy: "+", a non-zero digit, 9 to 14 more digits) -> { e164, display }; anything
// else -> null. Display is "+55 AA NNNN(N)-NNNN" for +55 with 10 or 11 national digits, otherwise "+<digits>" as is.
export function lineFromE164(e164) {
  const value = String(e164 || '').trim()
  if (!/^\+[1-9][0-9]{9,14}$/.test(value)) return null
  const br = /^\+55(\d{2})(\d{4,5})(\d{4})$/.exec(value)
  return { e164: value, display: br ? `+55 ${br[1]} ${br[2]}-${br[3]}` : value }
}

// wa.me takes the digits only; tel: takes the E.164 number. Whether the WhatsApp call link shows is up to mountSiteLines.
export function lineLinks(line) {
  if (!line) return null
  const digits = line.e164.replace(/\D/g, '')
  return {
    whatsapp: 'https://wa.me/' + digits,
    'whatsapp-call': 'https://wa.me/call/' + digits,
    call: 'tel:' + line.e164,
    display: line.display,
  }
}

// A phone opens wa.me/call in the WhatsApp app; WhatsApp on a computer does not take it. iPadOS reports a Mac.
export function isPhone(nav = globalThis.navigator) {
  if (!nav) return false
  const ua = String(nav.userAgent || '')
  return (
    (nav.userAgentData && nav.userAgentData.mobile === true) ||
    /Android|iPhone|iPad|iPod|Mobile/i.test(ua) ||
    (/Macintosh/.test(ua) && nav.maxTouchPoints > 1)
  )
}

// Draws the QR code of the call link once, then opens the popover.
export async function showCallQr(pop, url, loadQr = () => import('./qr.js')) {
  const slot = pop.querySelector('[data-qr]')
  if (slot && !slot.firstChild) {
    const { qrSvg } = await loadQr()
    slot.innerHTML = qrSvg(url, { label: 'Código QR da ligação para o agente pelo WhatsApp' })
  }
  pop.showPopover()
}

function metaContent(doc, name) {
  const meta = doc.querySelector(`meta[name="${name}"]`)
  return meta ? String(meta.getAttribute('content') || '').trim() : ''
}

// The three meta tags -> { whatsapp, phone, whatsappCalls }; a number is a line or null, calls is true only for "true".
export function readSiteLines(doc = document) {
  return {
    whatsapp: lineFromE164(metaContent(doc, 'lab019-whatsapp-number')),
    phone: lineFromE164(metaContent(doc, 'lab019-phone-number')),
    whatsappCalls: metaContent(doc, 'lab019-whatsapp-calls') === 'true',
  }
}

// Shows each button only when its number is configured; the strip (and its row) stays hidden when no button shows.
// On a computer, a click on the WhatsApp call link opens the QR code instead of the link; where the browser has no
// popover, or the QR code fails to load, the link opens as is.
export function mountSiteLines(root = document, { phone = isPhone(), loadQr } = {}) {
  const { whatsapp, phone: phoneLine, whatsappCalls } = readSiteLines(root)
  const wa = lineLinks(whatsapp)
  const tel = lineLinks(phoneLine)
  const shown = { whatsapp: !!wa, 'whatsapp-call': !!wa && whatsappCalls, call: !!tel }
  const hrefs = { whatsapp: wa && wa.whatsapp, 'whatsapp-call': wa && wa['whatsapp-call'], call: tel && tel.call }
  root.querySelectorAll('[data-site-line]').forEach((el) => {
    const kind = el.dataset.siteLine
    if (kind === 'number') el.textContent = tel ? tel.display : ''
    else if (kind in shown) {
      if (shown[kind]) el.setAttribute('href', hrefs[kind])
      el.hidden = !shown[kind]
    }
  })
  const any = shown.whatsapp || shown['whatsapp-call'] || shown.call
  const callLink = shown['whatsapp-call'] && root.querySelector('[data-site-line="whatsapp-call"]')
  const pop = root.querySelector('#wa-call-qr')
  if (callLink && pop && !phone && typeof pop.showPopover === 'function') {
    callLink.addEventListener('click', (event) => {
      event.preventDefault()
      showCallQr(pop, hrefs['whatsapp-call'], loadQr).catch(() => globalThis.open(hrefs['whatsapp-call'], '_blank', 'noopener'))
    })
  }
  const block = root.querySelector('.try-ways')
  if (block) {
    block.hidden = !any
    const row = block.closest('.try-row') // the strip around the links, with its label
    if (row) row.hidden = !any
  }
  return any
}
