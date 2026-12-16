// Mobile menu: the .nav-burger button opens and closes header.nav (class "open" + aria-expanded). It closes when a menu
// link is clicked and with Esc (focus goes back to the button). Classic script, shared: any page that has a
// header.nav with a .nav-burger just includes it. LIC-3899 took this handler out of home.js together with the old chat.
;(function () {
  var nav = document.querySelector('header.nav')
  var burger = document.querySelector('.nav-burger')
  if (!nav || !burger) return

  function setOpen(open) {
    nav.classList.toggle('open', open)
    burger.setAttribute('aria-expanded', String(open))
  }

  burger.addEventListener('click', function () {
    setOpen(!nav.classList.contains('open'))
  })
  nav.addEventListener('click', function (event) {
    if (event.target.closest('.nav-links a')) setOpen(false)
  })
  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Escape' || !nav.classList.contains('open')) return
    setOpen(false)
    burger.focus()
  })
})()
