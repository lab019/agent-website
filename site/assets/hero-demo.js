/*
 * Hero demo of the campaign landing pages: plays each .hd-stage as a 10-second loop. An element with data-t="2.4" shows
 * from 2.4 s; data-out="5" hides it again from 5 s. The loop starts when the stage scrolls into view, pauses when it
 * leaves, and stops on its final card after MAX_LOOPS. A pause button (WCAG 2.2.2) stops and resumes it. With
 * prefers-reduced-motion the stage shows one still frame (data-still, in seconds) and never moves. Until this script
 * takes the stage (.hd-on), CSS shows only the final card, so no JS or a failed load still reads well.
 */
;(function () {
  'use strict'
  var LOOP = 10
  var MAX_LOOPS = 3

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
    stage.classList.add('hd-on')
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce) { frame(stage, parseFloat(stage.getAttribute('data-still') || '9.9')); return }

    var visible = true, paused = false, running = false, t0 = null, elapsed = 0
    var btn = document.createElement('button')
    btn.type = 'button'
    btn.className = 'hd-pause'
    stage.appendChild(btn)
    function label() {
      btn.textContent = paused ? '▶' : 'II'
      btn.setAttribute('aria-label', paused ? 'Continuar a animação' : 'Pausar a animação')
    }
    function tick(now) {
      running = false
      if (!visible || paused) return
      if (t0 === null) t0 = now - elapsed * 1000
      elapsed = (now - t0) / 1000
      if (elapsed >= LOOP * MAX_LOOPS) { frame(stage, LOOP - 0.01); paused = true; label(); return }
      frame(stage, elapsed % LOOP)
      running = true
      window.requestAnimationFrame(tick)
    }
    function resume() {
      if (running || paused || !visible) return
      t0 = null
      running = true
      window.requestAnimationFrame(tick)
    }
    btn.addEventListener('click', function () {
      if (paused && elapsed >= LOOP * MAX_LOOPS) elapsed = 0
      paused = !paused
      label()
      resume()
    })
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        visible = entries[entries.length - 1].isIntersecting
        resume()
      })
      io.observe(stage)
    }
    label()
    frame(stage, 0)
    resume()
  }

  function init() {
    var stages = document.querySelectorAll('.hd-stage')
    for (var i = 0; i < stages.length; i++) start(stages[i])
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init)
  else init()
})()
