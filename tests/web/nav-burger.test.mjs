// Mobile menu (.nav-burger): clicking the button opens the menu (class "open" + aria-expanded) and the Preço link is
// there to follow; a link click or Esc closes it. Runs the real site/assets/nav-burger.js against a minimal DOM built
// from the real header of site/index.html (no jsdom in this repo). LIC-3899 had removed the handler from home.js.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import vm from 'node:vm'

const read = (path) => readFileSync(fileURLToPath(new URL(`../../site/${path}`, import.meta.url)), 'utf8')
const home = read('index.html')
const script = read('assets/nav-burger.js')

function page() {
  const header = home.match(/<header class="nav">[\s\S]*?<\/header>/)[0]
  const links = [...header.matchAll(/<a href="([^"]+)">([^<]+)<\/a>/g)]
    .filter((m) => /Plataforma|Automações|Segurança|Preço|Docs/.test(m[2]))
    .map((m) => ({ href: m[1], text: m[2] }))
  const classes = new Set(['nav'])
  const doc = { listeners: {}, focused: null }
  const burgerAttrs = { 'aria-expanded': /aria-expanded="([^"]*)"/.exec(header)[1] }
  const burger = {
    listeners: {},
    getAttribute: (k) => burgerAttrs[k],
    setAttribute: (k, v) => { burgerAttrs[k] = v },
    addEventListener(type, fn) { this.listeners[type] = fn },
    focus: () => { doc.focused = 'burger' },
  }
  const nav = {
    listeners: {},
    classList: {
      contains: (c) => classes.has(c),
      toggle: (c, force) => { (force ? classes.add(c) : classes.delete(c)); return classes.has(c) },
      remove: (c) => classes.delete(c),
    },
    addEventListener(type, fn) { this.listeners[type] = fn },
  }
  const document = {
    querySelector: (sel) => (sel === 'header.nav' ? nav : sel === '.nav-burger' ? burger : null),
    addEventListener: (type, fn) => { doc.listeners[type] = fn },
  }
  vm.runInNewContext(script, { document })
  const hits = (link) => ({ target: { closest: (sel) => (sel === '.nav-links a' ? link : null) } })
  return { burger, nav, links, classes, doc, burgerAttrs, hits }
}

test('the home header has the burger and the Preço link in the menu', () => {
  const { links } = page()
  assert.ok(/class="nav-burger"[^>]*aria-expanded="false"/.test(home), 'the home must ship the closed burger')
  assert.ok(links.some((l) => l.text === 'Preço' && l.href.length > 1), 'the menu must have the Preço link')
})

test('clicking the burger opens the menu and flips aria-expanded; clicking again closes it', () => {
  const { burger, classes, burgerAttrs } = page()
  assert.equal(classes.has('open'), false)
  burger.listeners.click()
  assert.equal(classes.has('open'), true)
  assert.equal(burgerAttrs['aria-expanded'], 'true')
  burger.listeners.click()
  assert.equal(classes.has('open'), false)
  assert.equal(burgerAttrs['aria-expanded'], 'false')
})

test('a click on a menu link closes the menu; Esc closes it and gives the focus back to the burger', () => {
  const { burger, nav, links, classes, doc, burgerAttrs, hits } = page()
  burger.listeners.click()
  nav.listeners.click(hits(null))
  assert.equal(classes.has('open'), true, 'a click outside the links must not close the menu')
  nav.listeners.click(hits(links[0]))
  assert.equal(classes.has('open'), false)
  assert.equal(burgerAttrs['aria-expanded'], 'false')

  burger.listeners.click()
  doc.listeners.keydown({ key: 'Enter' })
  assert.equal(classes.has('open'), true)
  doc.listeners.keydown({ key: 'Escape' })
  assert.equal(classes.has('open'), false)
  assert.equal(burgerAttrs['aria-expanded'], 'false')
  assert.equal(doc.focused, 'burger')
})
