/*
 * Hero demo of the campaign landing pages: plays each .hd-stage as a 10-second loop. An element with data-t="2.4" shows
 * from 2.4 s; data-out="5" hides it again from 5 s. The loop starts when the stage scrolls into view and pauses when
 * it leaves. With prefers-reduced-motion the stage shows one still frame (data-still, in seconds) and never moves.
 * Without JS only the final card shows (see hero-demo.css).
 */
;(function () {
  'use strict'
  var LOOP = 10

  // t: seconds into the loop; stage: the .hd-stage element.
  function frame(stage, t) {
    var els = stage.querySelectorAll('[data-t]')
    for (var i = 0; i < els.length; i++) {
      var e = els[i]
      var out = e.hasAttribute('data-out') ? parseFloat(e.getAttribute('data-out')) : Infinity
      e.classList.toggle('in', t >= parseFloat(e.getAttribute('data-t')))
      e.classList.toggle('out', t >= out)
    }
    var bar = stage.querySelector('.hd-bar')
    if (bar) bar.style.width = Math.min(100, (t / LOOP) * 100) + '%'
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { frame: frame, LOOP: LOOP }
  if (typeof document === 'undefined') return

  function start(stage) {
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce) { frame(stage, parseFloat(stage.getAttribute('data-still') || '9.9')); return }
    var visible = true, t0 = null, offset = 0, last = 0
    function tick(now) {
      if (!visible) return
      if (t0 === null) t0 = now - offset * 1000
      last = ((now - t0) / 1000) % LOOP
      frame(stage, last)
      window.requestAnimationFrame(tick)
    }
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        var on = entries[0].isIntersecting
        if (on && !visible) { visible = true; t0 = null; offset = last; window.requestAnimationFrame(tick) }
        else if (!on) visible = false
      })
      io.observe(stage)
    }
    frame(stage, 0)
    window.requestAnimationFrame(tick)
  }

  function init() {
    var stages = document.querySelectorAll('.hd-stage')
    for (var i = 0; i < stages.length; i++) start(stages[i])
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init)
  else init()
})()
