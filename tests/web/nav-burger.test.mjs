// Mobile menu (.nav-burger): on every page with a header.nav + .nav-links, clicking the button opens the menu (class
// "open" + aria-expanded) and the Preço link is there to follow; a link click or Esc closes it. Runs the real
// site/assets/nav-burger.js against a minimal DOM built from the real header of each page (no jsdom in this repo).
// LIC-3899 had removed the handler from home.js; the pages on styles.css never had a button.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'
import vm from 'node:vm'

const SITE = fileURLToPath(new URL('../../site/', import.meta.url))
const script = readFileSync(join(SITE, 'assets/nav-burger.js'), 'utf8')

function htmlFiles(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) return name === 'assets' || name === 'sdk' ? [] : htmlFiles(path)
    return name.endsWith('.html') ? [path] : []
  })
}
const pages = htmlFiles(SITE)
  .map((path) => ({ path: path.slice(SITE.length), html: readFileSync(path, 'utf8') }))
  .filter((p) => /<nav class="nav-links/.test(p.html))

function page(html) {
  const header = html.match(/<header class="nav">[\s\S]*?<\/header>/)[0]
  const links = [...header.matchAll(/<a href="([^"]+)">([^<]+)<\/a>/g)].map((m) => ({ href: m[1], text: m[2] }))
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

test('every page with a menu bar ships the closed burger, the shared script and the menu CSS', () => {
  assert.ok(pages.length >= 18, `expected the home and the 17 pages on styles.css, found ${pages.length}`)
  for (const { path, html } of pages) {
    const header = html.match(/<header class="nav">[\s\S]*?<\/header>/)?.[0] ?? ''
    assert.match(header, /<button class="nav-burger"[^>]*aria-expanded="false"/, `${path}: no burger in the header`)
    assert.ok(html.includes('/assets/nav-burger.js') , `${path}: nav-burger.js is not loaded`)
    assert.match(html, /assets\/nav-menu\.css/, `${path}: nav-menu.css is not loaded`)
    const preco = [...header.matchAll(/<a href="([^"]+)">Preço<\/a>/g)]
    assert.equal(preco.length, 1, `${path}: the menu must have one Preço link`)
    assert.equal(preco[0][1], '/preco/', `${path}: the Preço link of the menu must point to /preco/`)
  }
})

test('on every page, clicking the burger opens the menu and flips aria-expanded; clicking again closes it', () => {
  for (const { path, html } of pages) {
    const { burger, classes, burgerAttrs } = page(html)
    assert.equal(classes.has('open'), false, path)
    burger.listeners.click()
    assert.equal(classes.has('open'), true, `${path}: the click did not open the menu`)
    assert.equal(burgerAttrs['aria-expanded'], 'true', path)
    burger.listeners.click()
    assert.equal(classes.has('open'), false, path)
    assert.equal(burgerAttrs['aria-expanded'], 'false', path)
  }
})

test('on every page, a click on a menu link closes the menu; Esc closes it and gives the focus back to the burger', () => {
  for (const { path, html } of pages) {
    const { burger, nav, links, classes, doc, burgerAttrs, hits } = page(html)
    burger.listeners.click()
    nav.listeners.click(hits(null))
    assert.equal(classes.has('open'), true, `${path}: a click outside the links must not close the menu`)
    nav.listeners.click(hits(links[0]))
    assert.equal(classes.has('open'), false, path)
    assert.equal(burgerAttrs['aria-expanded'], 'false', path)

    burger.listeners.click()
    doc.listeners.keydown({ key: 'Enter' })
    assert.equal(classes.has('open'), true, path)
    doc.listeners.keydown({ key: 'Escape' })
    assert.equal(classes.has('open'), false, path)
    assert.equal(burgerAttrs['aria-expanded'], 'false', path)
    assert.equal(doc.focused, 'burger', path)
  }
})
