/*
 * Google Tag Manager + consentimento (LGPD) para lab019.ai
 * -----------------------------------------------------------------------------
 * Carrega o GTM (que por sua vez dispara o GA4) SOMENTE depois de consentimento
 * explícito do visitante. Enquanto não há escolha, nada da Google é carregado —
 * cookies de análise/marketing são não essenciais e dependem de opt-in.
 *
 * Um único arquivo compartilhado por todas as páginas do site, para o ID do
 * contêiner e a lógica de consentimento viverem em um só lugar.
 *
 * A escolha vive no cookie `lab019_consent` do domínio lab019.ai inteiro (LIC-3839),
 * o mesmo contrato do aviso das páginas de entrada do app (agent-web, LIC-3838): quem
 * respondeu em um não é perguntado no outro. Valor:
 *   encodeURIComponent('<granted|denied>|<versão do texto>')  →  granted%7C2026-11-29
 * Só vale a escolha da versão ATUAL do texto; qualquer outra (ou nenhuma) conta como
 * sem resposta e o aviso aparece. Ao mudar o texto do aviso, suba CONSENT_TEXT_VERSION
 * aqui e COOKIE_CONSENT_TEXT_VERSION no app, no mesmo dia, junto com a Política.
 *
 * Configuração: o ID do contêiner NÃO é hardcodado. O token __GTM_CONTAINER_ID__
 * abaixo é substituído no deploy (o workflow do GitHub Pages troca-o pelo valor
 * da Variable GTM_CONTAINER_ID; ver .github/workflows/deploy.yml). Se a landing
 * um dia for servida por container, o mesmo token pode ser preenchido via
 * envsubst no entrypoint a partir do .env — o token é o ponto único de injeção.
 * O GA4 entra como tag DENTRO do GTM (interface web), não aqui no código.
 * Enquanto o token não for substituído (preview local, ou Variable ausente), o
 * script fica inerte: não carrega nada e não mostra o banner — deploy seguro.
 */
;(function () {
  'use strict'

  // === Configuração ===
  // Substituído no deploy. Fica com o token literal em preview local.
  var GTM_ID = '__GTM_CONTAINER_ID__'
  var CONSENT_COOKIE = 'lab019_consent'
  var CONSENT_TEXT_VERSION = '2026-11-29' // igual a COOKIE_CONSENT_TEXT_VERSION do app
  var CONSENT_MAX_AGE = 15552000 // 180 dias

  // Fase de testes da campanha (dez/2026, decisão do Marcelino): o aviso de cookies sai e o GTM
  // (GA4, Meta Pixel, Microsoft Clarity) carrega para todo visitante, para medirmos toda visita
  // que chega dos anúncios. Para voltar a pedir consentimento, troque para true: o aviso, o cookie
  // `lab019_consent` e o respeito ao Do Not Track voltam exatamente como eram.
  var REQUIRE_CONSENT = false

  // Sem ID válido (token não substituído ou formato inesperado) → recurso inerte:
  // nada carrega e o banner não aparece. O token começa com "__", então não casa
  // com o formato de contêiner e é barrado naturalmente.
  if (!/^GTM-[A-Z0-9]+$/.test(GTM_ID)) return

  var isEn = (document.documentElement.lang || '').toLowerCase().indexOf('en') === 0
  var dnt =
    navigator.doNotTrack === '1' ||
    window.doNotTrack === '1' ||
    navigator.msDoNotTrack === '1'

  window.dataLayer = window.dataLayer || []
  function gtag() {
    window.dataLayer.push(arguments)
  }

  if (!REQUIRE_CONSENT) {
    // Sem aviso: Consent Mode liberado desde o início e GTM carregado já. Não grava o cookie
    // `lab019_consent`, para não responder pelo visitante no aviso das páginas do app.
    gtag('consent', 'default', {
      ad_storage: 'granted',
      ad_user_data: 'granted',
      ad_personalization: 'granted',
      analytics_storage: 'granted',
    })
  } else {
  // Consent Mode v2 — tudo negado por padrão até o visitante decidir.
  gtag('consent', 'default', {
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    analytics_storage: 'denied',
    wait_for_update: 500,
  })
  }

  // Rastreamento de conversão: quando o lead clica num CTA, empurra um evento
  // semântico no dataLayer para o GTM repassar ao GA4 e ao Meta (Lead). Fica
  // ativo independentemente da escolha de consentimento — o push é só um array
  // em memória; nada sai do navegador enquanto o GTM não carregar, e o GTM só
  // carrega após o "Aceitar". Delegação num único listener (captura) para pegar
  // cliques em qualquer CTA, inclusive os injetados depois.
  document.addEventListener(
    'click',
    function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href]') : null
      if (!a) return
      var href = a.getAttribute('href') || ''
      var evt = null
      // Casa o host exato (não substring do href) para não confundir um futuro
      // notapp.lab019.ai, app.lab019.ai.algo, nem ?ref=app.lab019.ai com o CTA.
      if (a.hostname === 'app.lab019.ai') {
        // CTA principal: começar no app (teste grátis) — a conversão da landing.
        evt = {
          event: 'cta_click',
          cta_destination: 'app',
          link_url: href,
          link_text: (a.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80),
        }
      } else if (a.hostname === 'agente-rapido.lab019.chat') {
        // Demonstração com o site da empresa (app à parte). Evento próprio, fora do
        // cta_click, para não contar como Lead no Meta nem como clique de cadastro.
        evt = { event: 'demo_click', link_url: href }
      } else if (/^mailto:contato@/i.test(href)) {
        // Contato por e-mail → lead leve (o e-mail jurídico privacidade@ não conta).
        evt = { event: 'email_click', link_url: href }
      }
      if (evt) window.dataLayer.push(evt)
    },
    true
  )

  function loadGtm() {
    if (window.__lab019GtmLoaded) return
    window.__lab019GtmLoaded = true
    window.dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' })
    var s = document.createElement('script')
    s.async = true
    s.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(GTM_ID)
    document.head.appendChild(s)
  }

  // Escolha guardada no cookie, ou null quando não há, está malformada, ilegível (cookies bloqueados) ou quando
  // há cópias divergentes (só do host × Domain=.lab019.ai): na dúvida vale "sem resposta" e o aviso aparece.
  function readConsent() {
    var all
    try {
      all = document.cookie
    } catch (e) {
      return null
    }
    var prefix = CONSENT_COOKIE + '='
    var copies = all
      .split('; ')
      .filter(function (c) {
        return c.indexOf(prefix) === 0
      })
      .map(function (c) {
        return c.slice(prefix.length)
      })
    if (!copies.length) return null
    for (var i = 1; i < copies.length; i++) if (copies[i] !== copies[0]) return null
    var value
    try {
      value = decodeURIComponent(copies[0])
    } catch (e) {
      return null
    }
    var parts = value.split('|')
    if (parts[0] !== 'granted' && parts[0] !== 'denied') return null
    return { choice: parts[0], version: parts[1] || '' }
  }

  function writeConsent(choice) {
    var host = window.location.hostname
    var domain = host === 'lab019.ai' || /\.lab019\.ai$/.test(host) ? '; Domain=.lab019.ai' : ''
    var value = encodeURIComponent(choice + '|' + CONSENT_TEXT_VERSION)
    try {
      document.cookie =
        CONSENT_COOKIE + '=' + value + '; Path=/; Max-Age=' + CONSENT_MAX_AGE + '; SameSite=Lax; Secure' + domain
    } catch (e) {}
  }

  // Aplica o "Aceitar": libera o Consent Mode e carrega o GTM. Não grava nada (a escolha já está no cookie).
  function applyGranted() {
    gtag('consent', 'update', {
      ad_storage: 'granted',
      ad_user_data: 'granted',
      ad_personalization: 'granted',
      analytics_storage: 'granted',
    })
    loadGtm()
  }

  function grant() {
    writeConsent('granted')
    applyGranted()
  }

  function deny() {
    writeConsent('denied')
    // Permanece tudo negado; nada da Google é carregado.
  }

  if (!REQUIRE_CONSENT) {
    loadGtm()
    return
  }

  var stored = readConsent()

  // Escolha explícita anterior, do texto atual, vence qualquer heurística (inclusive DNT).
  if (stored && stored.version === CONSENT_TEXT_VERSION) {
    if (stored.choice === 'granted') applyGranted()
    return
  }
  // Sem escolha ainda: respeita Do Not Track como recusa silenciosa, mas NÃO
  // persiste como decisão do usuário — nada carrega (default já é denied) e, se
  // ele desligar o DNT depois, o banner volta a aparecer para ele poder optar.
  if (dnt) return

  // Sem escolha e sem DNT → mostra o banner quando o corpo existir.
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', showBanner)
  } else {
    showBanner()
  }

  function showBanner() {
    if (document.getElementById('lab019-consent')) return

    var txt = isEn
      ? 'We use analytics and marketing cookies (Google, Meta and Microsoft) to measure the site and our ads, including telling Meta when an ad leads to a sign-up.'
      : 'Usamos cookies de análise e marketing (Google, Meta e Microsoft) para medir o site e nossos anúncios, inclusive avisar a Meta quando um anúncio leva a um cadastro.'
    var privHref = isEn ? '/en/privacy/' : '/privacidade/'
    var privLabel = isEn ? 'Privacy Policy' : 'Política de Privacidade'
    var accept = isEn ? 'Accept' : 'Aceitar'
    var reject = isEn ? 'Decline' : 'Recusar'
    var dialogLabel = isEn ? 'Cookie notice' : 'Aviso de cookies'

    var b = document.createElement('div')
    b.id = 'lab019-consent'
    b.className = 'consent-banner'
    b.setAttribute('role', 'region')
    b.setAttribute('aria-live', 'polite')
    b.setAttribute('aria-label', dialogLabel)
    b.innerHTML =
      '<div class="consent-inner">' +
      '<p class="consent-text">' +
      txt +
      ' <a href="' +
      privHref +
      '">' +
      privLabel +
      '</a>.</p>' +
      '<div class="consent-actions">' +
      '<button type="button" class="btn btn-ghost consent-deny">' +
      reject +
      '</button>' +
      '<button type="button" class="btn btn-primary consent-accept">' +
      accept +
      '</button>' +
      '</div>' +
      '</div>'

    document.body.appendChild(b)

    // Enquanto o aviso está aberto, a página sabe quanto espaço ele ocupa no rodapé (classe has-consent e
    // --consent-h no <html>), para o que fica preso embaixo (o chat da home) subir e não ficar escondido.
    var root = document.documentElement
    function reserve() {
      root.style.setProperty('--consent-h', b.offsetHeight + 24 + 'px')
    }
    root.classList.add('has-consent')
    reserve()
    window.addEventListener('resize', reserve)

    function dismiss() {
      if (b.parentNode) b.parentNode.removeChild(b)
      window.removeEventListener('resize', reserve)
      root.classList.remove('has-consent')
      root.style.removeProperty('--consent-h')
    }
    b.querySelector('.consent-accept').addEventListener('click', function () {
      grant()
      dismiss()
    })
    b.querySelector('.consent-deny').addEventListener('click', function () {
      deny()
      dismiss()
    })
  }
})()
