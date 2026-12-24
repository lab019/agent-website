#!/usr/bin/env python3
"""Build-time pricing render for the static site (stdlib only, LIC-3178).

Reads the plan on sale from the billing's public endpoint and replaces tokens in
the HTML files, so no price is ever written in the repo or in a repo Variable:

    GET <PUBLIC_API_BASE>/billing/v1/public/plan
        price_brl_cents  integer, BRL cents of the monthly fee
        trial_credits    integer, micro-USD granted as trial franchise
        fx_brl_per_usd   decimal string, the stored USD/BRL rate

    {{plan_price|fallback}}      -> the monthly fee in reais
    {{plan_price_number|fallback}} -> the monthly fee as a plain decimal (dot, 2 places,
                                    no symbol), for structured data; with several plans on sale
                                    (LIC-4059) the lowest one, the same as plan_price_from
    {{plan_franchise|fallback}}  -> the same amount: the whole monthly fee becomes credits
    {{trial_credit|fallback}}    -> trial credit in whole reais (micro-USD x rate, half-up)
    {{plan_endpoint|fallback}}   -> the plan URL the build read, for the browser (LIC-3885)
    {{plan_price_from|fallback}} -> the lowest monthly fee among the plans on sale (LIC-4059), plain text
    {{number_price_note|fallback}} -> one sentence with the monthly price of a local number in Brazil, read from
                                    GET <PUBLIC_API_BASE>/billing/v1/pricing/number (LIC-4132, public, no org). This one is
                                    optional: if the billing has no usable quote the fallback (empty) stays and the
                                    page keeps the text it has, so the number price never breaks the build.
    {{voice_price_note|fallback}} -> one sentence with the telephony price per started minute (received, landline and
                                    mobile call), read from GET <PUBLIC_API_BASE>/billing/v1/pricing/voice-minute
                                    (LIC-4123, public, no org). Optional like the number note: no usable quote keeps the
                                    fallback (empty).
    {{voice_price|fallback}}     -> the price of the voice minute in reais with the PTAX asterisk (R$ 0,38*), from the
                                    same quote; the fallback is the reference price of the decision (R$ 0,40).

LIC-4059: the page also reads GET <PUBLIC_API_BASE>/billing/v1/public/plans (every plan on sale, in the
storefront order, with a short tagline, the recommended flag and a profile summary) and replaces what sits between
<!--plans:begin--> and <!--plans:end--> with one card per plan (<!--plans:begin:home--> is the home's markup). If that route is missing or unusable the build
keeps the single-plan card that is in the source (and says so), so the site never loses a price it could read.

Outside JSON-LD, price/franchise/trial values come wrapped in <span data-plan="price|franchise|trial">
so assets/live-pricing.js can refresh them when the page opens; the build value stays in the HTML
as the reserve (no JS, SEO, network failure). Inside JSON-LD the value is plain text.

PUBLIC_API_BASE defaults to https://api.lab019.ai. If the billing is unreachable or
answers something unusable, the build FAILS with a message naming the billing and no
file is touched: the site never publishes a price it could not read.

Usage: python3 scripts/render_pricing.py site
"""
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TOKEN_PATTERN = re.compile(
    r"\{\{(plan_price_number|plan_price_from|plan_price|plan_franchise|trial_credit|plan_endpoint|number_price_note|voice_price_note|voice_price)"
    r"\|([^}]*)\}\}"
)
LD_JSON_PATTERN = re.compile(r'(<script\b[^>]*type="application/ld\+json"[^>]*>.*?</script>)', re.DOTALL | re.IGNORECASE)
LIVE_KEYS = {"plan_price": "price", "plan_franchise": "franchise", "trial_credit": "trial"}
API_BASE_PATTERN = re.compile(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", re.ASCII)
DEFAULT_API_BASE = "https://api.lab019.ai"
PLAN_PATH = "/billing/v1/public/plan"
PLANS_PATH = "/billing/v1/public/plans"
NUMBER_PRICE_PATH = "/billing/v1/pricing/number?country=BR&number_type=local"
VOICE_PRICE_PATH = "/billing/v1/pricing/voice-minute"
PLANS_BLOCK = re.compile(r"<!--plans:begin(?::([a-z]+))?-->.*?<!--plans:end-->", re.DOTALL)
MAX_PLANS = 4
CTA_HREF = "https://app.lab019.ai"  # the sign-up link of every card; the grid carries it (data-cta) for the browser
TAGLINE_MAX = 80
TIMEOUT_SECONDS = 20
MAX_BODY_BYTES = 65536
MICRO = Decimal("1000000")


class PlanUnavailable(Exception):
    """The billing did not give a usable plan; the message always names the billing."""


def format_brl(value):
    """Format a Decimal as pt-BR currency, dropping ",00" (e.g. R$ 40, R$ 1.240,50)."""
    cents = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, frac = "{:.2f}".format(cents).split(".")
    whole = "{:,}".format(int(whole)).replace(",", ".")
    return "R$ %s" % whole if frac == "00" else "R$ %s,%s" % (whole, frac)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _field(plan, name):
    if name not in plan:
        raise PlanUnavailable("billing plan has no %s" % name)
    return plan[name]


def build_config(plan):
    """Turn the billing's plan payload into {token: text}; raise PlanUnavailable if unusable."""
    if not isinstance(plan, dict):
        raise PlanUnavailable("billing plan is not an object")
    cents = _field(plan, "price_brl_cents")
    if not _is_int(cents) or cents <= 0:
        raise PlanUnavailable("billing plan price_brl_cents is not a positive integer")
    trial = _field(plan, "trial_credits")
    if not _is_int(trial) or trial <= 0:
        raise PlanUnavailable("billing plan trial_credits is not a positive integer")
    raw_fx = _field(plan, "fx_brl_per_usd")
    if not isinstance(raw_fx, str):
        raise PlanUnavailable("billing plan fx_brl_per_usd is absent or not a decimal string")
    try:
        fx = Decimal(raw_fx.strip())
    except ArithmeticError:
        raise PlanUnavailable("billing plan fx_brl_per_usd is not a number") from None
    if not fx.is_finite() or fx <= 0:
        raise PlanUnavailable("billing plan fx_brl_per_usd is not a positive number")
    try:
        price = format_brl(Decimal(cents) / 100)
        price_number = "{:.2f}".format((Decimal(cents) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        trial_brl = (Decimal(trial) / MICRO * fx).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if trial_brl <= 0:
            raise PlanUnavailable("billing trial credit rounds to zero reais")
        return {"plan_price": price, "plan_price_number": price_number, "plan_franchise": price, "trial_credit": format_brl(trial_brl)}
    except ArithmeticError:
        raise PlanUnavailable("billing plan values are out of range") from None


def fetch_plan(base_url, opener=urllib.request.urlopen, timeout=TIMEOUT_SECONDS):
    """GET the plan on sale from the billing; raise PlanUnavailable on any failure."""
    url = base_url + PLAN_PATH
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with opener(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            if status != 200:
                raise PlanUnavailable("billing answered HTTP %s at %s" % (status, url))
            payload = json.loads(response.read(MAX_BODY_BYTES).decode("utf-8"))
    except PlanUnavailable:
        raise
    except (OSError, ValueError) as exc:
        raise PlanUnavailable("billing unreachable or unreadable at %s (%s)" % (url, exc)) from exc
    if not isinstance(payload, dict):
        raise PlanUnavailable("billing answered something that is not a plan at %s" % url)
    return payload


CHANNEL_LABEL = {"chat": "chat", "whatsapp": "WhatsApp (API oficial da Meta)", "voice": "voz", "telegram": "Telegram", "widget": "widget no site"}


def _money_from_credits(credits, fx):
    return format_brl((Decimal(credits) / MICRO * fx).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _plan_card(plan, fx, variant="preco"):
    """(html, price_cents) of one plan card, same markup as the single-plan card of the page (`variant`: preco | home), every text escaped."""
    name = plan.get("name")
    cents = plan.get("price_brl_cents")
    if not isinstance(name, str) or not name.strip():
        raise PlanUnavailable("billing plan on sale has no name")
    if not _is_int(cents) or cents <= 0:
        raise PlanUnavailable("billing plan on sale has no positive price_brl_cents")
    tagline = plan.get("tagline")
    if tagline is not None and (not isinstance(tagline, str) or len(tagline) > TAGLINE_MAX):
        raise PlanUnavailable("billing plan tagline is not a short text")
    price = format_brl(Decimal(cents) / 100)
    franchise = plan.get("franchise_credits")
    franchise_brl = _money_from_credits(franchise, fx) if _is_int(franchise) and franchise > 0 else price
    profile = plan.get("profile") if isinstance(plan.get("profile"), dict) else None  # null = no summary (no list)
    on, off = [], []
    profile = profile or {}
    channels = [CHANNEL_LABEL[c] for c in (profile.get("channels") if isinstance(profile.get("channels"), list) else []) if isinstance(c, str) and c in CHANNEL_LABEL]
    if channels:
        on.append("Atende por " + ", ".join(channels))
    if profile.get("phone_number") is True:
        on.append("Seu número para telefone e WhatsApp, escolhido no catálogo, com preço em reais antes da compra")
    elif profile.get("phone_number") is False:
        off.append("Sem número de telefone incluído")
    if profile.get("broadcasts") is True:
        on.append("Jornadas de WhatsApp e disparos")
    elif profile.get("broadcasts") is False:
        off.append("Sem disparos")
    models = profile.get("models_count")
    if _is_int(models) and models > 0:
        on.append("%d modelo%s de IA" % (models, "" if models == 1 else "s"))
    cap = profile.get("cycle_spend_cap_credits")
    if _is_int(cap) and cap > 0:
        on.append("Teto de gasto por ciclo de %s*" % _money_from_credits(cap, fx))
    recommended = plan.get("recommended") is True
    items = ""
    if plan.get("profile") is not None:
        items = "".join('<li><span class="ck">✓</span> %s</li>' % html.escape(t) for t in on)
        items += "".join('<li class="off"><span class="ck">–</span> %s</li>' % html.escape(t) for t in off)
        items += '<li><span class="ck">✓</span> Sem fidelidade — cancele quando quiser</li>'
    if variant == "home":
        check = '<svg width="16" height="16"><use href="#i-check"/></svg>'
        lis = '<li class="credit-line">%s<span>%s* em créditos todo mês, para seus números e seu consumo</span></li>' % (check, franchise_brl)
        if plan.get("profile") is not None:
            lis += "".join("<li>%s<span>%s</span></li>" % (check, html.escape(t)) for t in on)
            lis += "".join('<li class="off"><span class="ck">–</span><span>%s</span></li>' % html.escape(t) for t in off)
            lis += "<li>%s<span>Sem fidelidade: cancele quando quiser</span></li>" % check
        return (
            '<div class="price-card%s">%s<span class="mode">%s</span><h3>%s</h3>'
            '<div class="amount">%s<span class="per"> / mês</span></div><ul>%s</ul>'
            '<div class="actions"><a class="btn btn-primary" href="%s" data-signup>Testar grátis</a></div></div>'
        ) % (
            " main" if recommended else "",
            '<span class="tag">Recomendado</span>' if recommended else "",
            html.escape(tagline) if tagline else "Pré-pago · assinatura mensal",
            html.escape(name.strip()),
            price,
            lis,
            CTA_HREF,
        ), cents
    return (
        '<article class="plan plan--standard%s reveal">'
        '%s<h3>%s</h3><p class="billing-mode">%s</p>'
        '<div class="price"><span class="amount">%s</span><span class="per">/ mês</span></div>'
        '<div class="credit-line">✓ %s* em créditos todo mês, para seus números e seu consumo</div>'
        '%s'
        '<a class="btn btn-primary btn-lg" href="%s" data-signup>Testar grátis</a></article>'
    ) % (
        " plan--recommended" if recommended else "",
        '<span class="tag">Recomendado</span>' if recommended else "",
        html.escape(name.strip()),
        html.escape(tagline) if tagline else "Pré-pago · assinatura mensal",
        price,
        franchise_brl,
        '<ul>%s</ul>' % items if items else "",
        CTA_HREF,
    ), cents


def plans_signature(text):
    """FNV-1a 32 bits (8 hex digits) of the UTF-8 bytes: cheap, stable, the same in Python and in the browser."""
    value = 0x811C9DC5
    for byte in text.encode("utf-8"):
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return "%08x" % value


def _plain_decimal(cents):
    return "{:.2f}".format((Decimal(cents) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_plans(payload):
    """From the billing's /plans payload: ({'cards': html, 'plan_price_from': text, 'plan_price_number': text}); raise PlanUnavailable if unusable."""
    if not isinstance(payload, dict) or not isinstance(payload.get("plans"), list) or not payload["plans"]:
        raise PlanUnavailable("billing plans is not a non-empty list")
    plans = payload["plans"]
    if all(isinstance(p, dict) and _is_int(p.get("position")) for p in plans):
        plans = sorted(plans, key=lambda p: p["position"])
    if len(plans) > MAX_PLANS:
        raise PlanUnavailable("billing lists %d plans on sale, the page fits %d" % (len(plans), MAX_PLANS))
    raw_fx = payload.get("fx_brl_per_usd")
    try:
        fx = Decimal(raw_fx.strip()) if isinstance(raw_fx, str) else None
    except ArithmeticError:
        fx = None
    if fx is None or not fx.is_finite() or fx <= 0:
        raise PlanUnavailable("billing plans has no usable fx_brl_per_usd")
    if sum(1 for p in plans if isinstance(p, dict) and p.get("recommended") is True) > 1:
        raise PlanUnavailable("billing plans marks more than one plan as recommended")
    cards, prices = [], []
    for plan in plans:
        if not isinstance(plan, dict):
            raise PlanUnavailable("billing plan on sale is not an object")
        card, cents = _plan_card(plan, fx)
        cards.append(card)
        prices.append(cents)
    inner = "".join(cards)
    # data-sig: FNV-1a of the cards, so assets/live-pricing.js redraws the block only when the billing now answers
    # something else than what this build wrote (the same function lives in the script; tests keep them equal).
    grids = {"cards": '<div class="plans-grid" style="--n:%d" data-sig="%s" data-cta="%s">%s</div>' % (len(cards), plans_signature(inner), CTA_HREF, inner)}
    home = "".join(_plan_card(plan, fx, "home")[0] for plan in plans)
    grids["cards_home"] = '<div class="plans-grid prices-grid" style="--n:%d" data-sig="%s" data-cta="%s" data-variant="home">%s</div>' % (len(cards), plans_signature(home), CTA_HREF, home)
    grids["plan_price_from"] = format_brl(Decimal(min(prices)) / 100)
    grids["plan_price_number"] = _plain_decimal(min(prices))
    return grids


def fetch_plans(base_url, opener=urllib.request.urlopen, timeout=TIMEOUT_SECONDS):
    """GET the plans on sale; same failure contract as :func:`fetch_plan`."""
    url = base_url + PLANS_PATH
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with opener(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            if status != 200:
                raise PlanUnavailable("billing answered HTTP %s at %s" % (status, url))
            return json.loads(response.read(MAX_BODY_BYTES).decode("utf-8"))
    except PlanUnavailable:
        raise
    except urllib.error.HTTPError as exc:
        raise PlanUnavailable("billing answered HTTP %s at %s" % (exc.code, url)) from exc
    except (OSError, ValueError) as exc:
        raise PlanUnavailable("billing unreachable or unreadable at %s (%s)" % (url, exc)) from exc


def _positive_decimal(raw):
    """A billing money string ("8.50") as a positive Decimal, or None when it is absent or unusable."""
    if not isinstance(raw, str):
        return None
    try:
        value = Decimal(raw.strip())
    except ArithmeticError:
        return None
    return value if value.is_finite() and value > 0 else None


def format_usd(value):
    """Format a Decimal as pt-BR dollars, always with cents (US$ 8,50)."""
    whole, frac = "{:.2f}".format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)).split(".")
    return "US$ %s,%s" % ("{:,}".format(int(whole)).replace(",", "."), frac)


def build_number_price_note(quote):
    """The sentence about a local number's monthly price from the billing's public quote, or None when the quote is
    not usable: unavailable (a reason, never "free"), not a wallet quote, or no positive dollar amount. The amount in
    reais is optional (the billing sends null without a fresh rate); the page then shows dollars only."""
    if not isinstance(quote, dict) or quote.get("unavailable_reason") or quote.get("billing_model") != "wallet":
        return None
    usd = _positive_decimal(quote.get("monthly_price_usd"))
    if usd is None:
        return None
    brl = _positive_decimal(quote.get("monthly_price_brl"))
    price = "%s por mês (%s)" % (format_brl(brl), format_usd(usd)) if brl else "%s por mês" % format_usd(usd)
    return " Um número local no Brasil sai a partir de %s, debitado do saldo." % html.escape(price)


VOICE_TELEPHONY_LABELS = (("inbound", "numa ligação recebida"), ("fixed", "para telefone fixo"), ("mobile", "para celular"))


def build_voice_price_note(quote):
    """The sentence about the telephony price per started minute from the billing's public voice quote, or None when
    it is not usable: not the v4 minute, or none of the three call types has a positive price (null is never free).
    Each price is in reais, or in dollars when the billing sends no reais amount (no fresh rate)."""
    if not isinstance(quote, dict) or quote.get("price_version") != "v4" or quote.get("unit") != "started_minute":
        return None
    telephony = quote.get("telephony")
    if not isinstance(telephony, dict):
        return None
    parts = []
    for key, label in VOICE_TELEPHONY_LABELS:
        money = telephony.get(key)
        if not isinstance(money, dict):
            continue
        brl, usd = _positive_decimal(money.get("brl")), _positive_decimal(money.get("usd"))
        if brl:
            parts.append("%s* %s" % (format_brl(brl), label))  # converted at the PTAX: the page's asterisk
        elif usd:
            parts.append("%s %s" % (format_usd(usd), label))
    if not parts:
        return None
    joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]
    return " Pela PTAX mais recente, a telefonia por minuto sai a %s." % html.escape(joined)


def build_voice_price(quote):
    """The voice minute in reais with the PTAX asterisk from the billing's public voice quote, or None when the quote
    is not usable (not the v4 minute, no price, or no reais amount: the page then keeps the reference price)."""
    if not isinstance(quote, dict) or quote.get("price_version") != "v4" or quote.get("unit") != "started_minute":
        return None
    voice = quote.get("voice")
    brl = _positive_decimal(voice.get("brl")) if isinstance(voice, dict) else None
    return None if brl is None else "%s*" % format_brl(brl)


def fetch_number_quote(base_url, opener=urllib.request.urlopen, timeout=TIMEOUT_SECONDS):
    """GET the public number quote; raise PlanUnavailable on any failure (the caller keeps the page text)."""
    return _fetch_public_quote(base_url + NUMBER_PRICE_PATH, opener, timeout)


def fetch_voice_quote(base_url, opener=urllib.request.urlopen, timeout=TIMEOUT_SECONDS):
    """GET the public voice minute quote; raise PlanUnavailable on any failure (the caller keeps the page text)."""
    return _fetch_public_quote(base_url + VOICE_PRICE_PATH, opener, timeout)


def _fetch_public_quote(url, opener, timeout):
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with opener(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            if status != 200:
                raise PlanUnavailable("billing answered HTTP %s at %s" % (status, url))
            return json.loads(response.read(MAX_BODY_BYTES).decode("utf-8"))
    except PlanUnavailable:
        raise
    except urllib.error.HTTPError as exc:
        raise PlanUnavailable("billing answered HTTP %s at %s" % (exc.code, url)) from exc
    except (OSError, ValueError) as exc:
        raise PlanUnavailable("billing unreachable or unreadable at %s (%s)" % (url, exc)) from exc


def _replace(match, config, live):
    name, fallback = match.groups()
    value = config.get(name)
    if value is None:
        return html.escape(fallback)
    key = LIVE_KEYS.get(name)
    if live and key:
        return '<span data-plan="%s">%s</span>' % (key, value)
    return value


def render(text, config):
    """Replace every known token with its value, or with its fallback text.

    Values outside JSON-LD blocks are wrapped in a data-plan span for the live refresh;
    inside JSON-LD (odd parts of the split) they stay plain text so the JSON is valid.
    """
    blocks = {"": config.get("plans_cards"), "home": config.get("plans_cards_home")}
    text = PLANS_BLOCK.sub(lambda m: blocks.get(m.group(1) or "") or m.group(0), text)
    parts = LD_JSON_PATTERN.split(text)
    return "".join(
        TOKEN_PATTERN.sub(lambda m: _replace(m, config, live=index % 2 == 0), part)
        for index, part in enumerate(parts)
    )


def _api_base(env):
    raw = (env.get("PUBLIC_API_BASE") or "").strip()
    if not raw:
        return DEFAULT_API_BASE
    if not API_BASE_PATTERN.fullmatch(raw):
        raise PlanUnavailable("PUBLIC_API_BASE is invalid (expected https://host), billing not queried")
    return raw


def main(argv, env=None, opener=urllib.request.urlopen):
    if len(argv) != 2:
        print("usage: render_pricing.py <site_dir>", file=sys.stderr)
        return 2
    env = os.environ if env is None else env
    try:
        base = _api_base(env)
        config = build_config(fetch_plan(base, opener=opener))
        config["plan_endpoint"] = base + PLAN_PATH
        config["plan_price_from"] = config["plan_price"]
        try:
            plans = build_plans(fetch_plans(base, opener=opener))
            config["plans_cards"] = plans["cards"]
            config["plans_cards_home"] = plans["cards_home"]
            config["plan_price_from"] = plans["plan_price_from"]
            config["plan_price_number"] = plans["plan_price_number"]  # JSON-LD offers.price = the same lowest fee
        except PlanUnavailable as exc:
            print("warning: plans not rendered, keeping the single-plan card: %s" % exc, file=sys.stderr)
        try:
            voice_quote = fetch_voice_quote(base, opener=opener)
            voice_note = build_voice_price_note(voice_quote)
            voice_price = build_voice_price(voice_quote)
            if voice_price:
                config["voice_price"] = voice_price
            if voice_note:
                config["voice_price_note"] = voice_note
            else:
                print("warning: voice price not rendered, the quote is not usable", file=sys.stderr)
        except PlanUnavailable as exc:
            print("warning: voice price not rendered, keeping the page text: %s" % exc, file=sys.stderr)
        try:
            note = build_number_price_note(fetch_number_quote(base, opener=opener))
            if note:
                config["number_price_note"] = note
            else:
                print("warning: number price not rendered, the quote is not usable", file=sys.stderr)
        except PlanUnavailable as exc:
            print("warning: number price not rendered, keeping the page text: %s" % exc, file=sys.stderr)
    except PlanUnavailable as exc:
        print("error: site not rendered: %s" % exc, file=sys.stderr)
        return 1
    rendered, failures = {}, []
    for path in sorted(Path(argv[1]).rglob("*.html")):
        try:
            original = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            failures.append("%s unreadable (%s)" % (path, type(exc).__name__))
            continue
        out = render(original, config)
        if "{{" in out:
            failures.append("%s still contains '{{' after rendering" % path)
        rendered[path] = (original, out)
    if failures:
        print("error: site not rendered: %s" % "; ".join(failures), file=sys.stderr)
        return 1
    for path, (original, out) in rendered.items():
        if out != original:
            path.write_text(out, encoding="utf-8")
    print("pricing rendered from billing: %s" % ", ".join(sorted(k for k in config if k != "plans_cards")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
