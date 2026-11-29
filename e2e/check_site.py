"""Live click-test: opens the real site in a browser and checks every link and button works.

Not part of the per-push deploy: runs in the manual "Live E2E (pre-release)" workflow (.github/workflows/e2e.yml).

    python e2e/check_site.py                       # all skins, no LLM runs
    SITE=slimmekoppenzonderkoppijn.nl RUN_DEMO=1 python e2e/check_site.py

Leads submitted here use the honeypot field, so the form flow is tested without creating a real lead.
RUN_DEMO=1 also runs the wizard for real: company analysis + 3 demos on sanne, analysis + 1 demo on felix (6 LLM runs).
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from urllib.parse import urljoin, urlparse

from playwright.async_api import Page, async_playwright, expect

SITE = os.environ.get("SITE", "slimmekoppenzonderkoppijn.nl")
HOSTS = [SITE, f"sanne.{SITE}", f"henk.{SITE}", f"noor.{SITE}", f"felix.{SITE}", f"stella.{SITE}"]
EXPECTED_SKIN = {SITE: "default", f"sanne.{SITE}": "sanne", f"henk.{SITE}": "henk", f"noor.{SITE}": "noor", f"felix.{SITE}": "felix", f"stella.{SITE}": "stella"}
DUTCH_LEFTOVERS = ["Plan een gesprek", "Probeer het", "Voorbeeld invullen", "jouw ", "Klantvraag", "Offerte", "Besparing", "Prijzen"]
RUN_DEMO = os.environ.get("RUN_DEMO") == "1"

failures: list[str] = []


def fail(host: str, msg: str) -> None:
    failures.append(f"{host}: {msg}")
    print(f"  ✗ {msg}")


def ok(msg: str) -> None:
    print(f"  ✓ {msg}")


async def check(name: str, fn, host: str) -> None:
    try:
        await fn()
        ok(name)
    except Exception as e:  # noqa: BLE001
        fail(host, f"{name}: {str(e).splitlines()[0][:200]}")


async def links_and_anchors(page: Page, host: str, base: str) -> None:
    hrefs = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    seen: set[str] = set()
    for href in hrefs:
        if not href or href in seen or href.startswith(("mailto:", "tel:")):
            continue
        seen.add(href)
        url = urljoin(base, href)
        p = urlparse(url)
        if p.hostname and not p.hostname.endswith(SITE):
            continue  # external
        if p.fragment and p.path in ("", "/"):
            if not await page.locator(f"#{p.fragment}").count():
                fail(host, f"anchor {href} has no target")
            continue
        r = await page.request.get(url)
        if r.status >= 400:
            fail(host, f"link {href} → HTTP {r.status}")
    ok(f"{len(seen)} links/anchors resolve")


async def test_host(browser, host: str) -> None:
    base = f"https://{host}/"
    print(f"\n{host}")
    ctx = await browser.new_context(viewport={"width": 1366, "height": 900})
    page = await ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on(
        "response",
        lambda resp: errors.append(f"{resp.status} {resp.url}")
        if resp.status >= 400 and "/bestaat-niet" not in resp.url and "/beheer/aanvragen/csv" not in resp.url
        else None,
    )

    r = await page.goto(base, wait_until="networkidle")
    if not r or r.status != 200:
        fail(host, f"home → {r.status if r else 'no response'}")
        return
    skin = await page.get_attribute("html", "data-skin")
    lang = await page.get_attribute("html", "lang")
    if skin != EXPECTED_SKIN.get(host, skin):
        fail(host, f"skin is {skin}, expected {EXPECTED_SKIN[host]}")
    ok(f"home loads (skin={skin}, lang={lang})")
    if skin == "default" and not await page.locator(".hero .laptop .hero-console").count():
        fail(host, "default skin: laptop hero missing")
    german = lang == "de"
    if german:
        body = await page.locator("body").inner_text()
        left = [w for w in DUTCH_LEFTOVERS if w in body]
        if left:
            fail(host, f"Dutch text on the German site: {left}")
        else:
            ok("whole page is German")

    await links_and_anchors(page, host, base)

    # header CTA → contact
    async def header_cta():
        await page.locator(".header-cta").click()
        await page.wait_for_url("**/contact**")
        await expect(page.locator("form.contact-form")).to_be_visible()
        await page.go_back(wait_until="networkidle")

    await check("header ‘Plan een gesprek’ opens the contact form", header_cta, host)

    # demo wizard, step 1 (no run is started)
    async def demo_form():
        await page.locator("#demo").scroll_into_view_if_needed()
        assert await page.locator(".wiz-steps li").count() == 3, "wizard steps missing"
        await page.locator("#sk-website").fill("")
        await page.locator(".wiz-site .btn-primary").click()
        await expect(page.locator(".wiz-site .form-msg.error")).to_contain_text(re.compile("website", re.I))

    await check("demo wizard: step 1 + validation", demo_form, host)

    # ROI slider → contact carries the numbers
    async def roi():
        calc = page.locator("#besparing .roi")
        before = await calc.locator(".roi-big strong").inner_text()
        slider = calc.locator("input[type=range]").first
        await slider.fill("600")
        after = await calc.locator(".roi-big strong").inner_text()
        assert before != after, "result did not change"
        await calc.locator(".roi-cta").click()
        await page.wait_for_url("**/contact?**uren=**")
        await expect(page.locator(".contact-roi")).to_be_visible()
        await page.go_back(wait_until="networkidle")

    await check("ROI slider + ‘Bespreek mijn besparing’", roi, host)

    async def faq():
        d = page.locator(".faq details").first
        await d.locator("summary").click()
        assert await d.get_attribute("open") is not None

    await check("FAQ opens", faq, host)

    # pricing buttons
    async def pricing():
        btns = page.locator(".plan .btn")
        n = await btns.count()
        assert n == 4, f"{n} pricing buttons"
        for i in range(n):
            href = await btns.nth(i).get_attribute("href")
            assert href and (href.startswith("#") or href.startswith("/contact")), href

    await check("pricing buttons", pricing, host)

    # contact form end-to-end (honeypot → not stored, but full UI + API path)
    async def contact():
        await page.goto(urljoin(base, "/contact?interesse=maatwerk"), wait_until="networkidle")
        f = page.locator("form.contact-form")
        assert await f.locator("select[name=interest]").input_value() == "maatwerk"
        await f.locator("input[name=name]").fill("E2E Test")
        await f.locator("input[name=email]").fill("e2e@example.com")
        await f.locator("select[name=preferred]").select_option("middag")
        await page.evaluate("document.querySelector('input[name=hp]').value='e2e'")
        await f.locator("input[name=consent]").check()
        await f.locator("button.btn-primary").click()
        await expect(page.locator(".lead-done")).to_be_visible(timeout=15000)

    await check("contact form submits", contact, host)

    async def pages():
        for path in ("/privacy", "/colofon", "/beheer", "/bestaat-niet"):
            rr = await page.goto(urljoin(base, path), wait_until="domcontentloaded")
            want = 404 if path == "/bestaat-niet" else 200
            assert rr and rr.status == want, f"{path} → {rr.status if rr else '?'}"
        await page.goto(urljoin(base, "/beheer"), wait_until="domcontentloaded")
        await page.locator("input[name=username]").fill("e2e")
        await page.locator("input[name=password]").fill("wrong-password")
        await page.locator("form.admin-login button").click()
        await page.wait_for_url("**/beheer?fout=1")
        await expect(page.locator(".admin-login .form-msg.error")).to_be_visible()
        for path in ("/beheer/demos", "/beheer/aanvragen", "/beheer/aanvragen/csv"):
            rr = await page.goto(urljoin(base, path), wait_until="domcontentloaded")
            if path.endswith("csv"):
                assert rr and rr.status == 401, f"{path} not protected"
            else:
                assert await page.locator("input[name=password]").count() == 1, f"{path} not protected"
        rr = await page.request.get(urljoin(base, "/agent/health"))
        assert rr.status == 200 and (await rr.json()).get("ok"), "agent health"

    await check("privacy, colofon, 404, agent health, /beheer locked + wrong login rejected", pages, host)

    # mobile menu
    async def mobile():
        m = await browser.new_page(viewport={"width": 390, "height": 844})
        await m.goto(base, wait_until="networkidle")
        await m.locator(".menu-toggle").click()
        await expect(m.locator(".main-nav")).to_be_visible()
        await m.locator(".main-nav .nav-link").first.click()
        await expect(m.locator(".main-nav")).to_be_hidden()
        await m.close()

    await check("mobile menu opens/closes", mobile, host)

    real = [e for e in errors if "favicon" not in e and "net::ERR_ABORTED" not in e]
    if real:
        fail(host, "browser errors: " + " | ".join(real[:3]))
    else:
        ok("no browser errors")
    await ctx.close()


async def analyze(page: Page, site: str) -> str:
    """Wizard step 1: company analysis → demo cards. Returns the company name shown."""
    await page.locator("#sk-website").fill(site)
    await page.locator(".wiz-site .btn-primary").click()
    await expect(page.locator(".console-log li").first).to_be_visible(timeout=20000)
    ok("step 1: live log streams")
    await expect(page.locator(".demo-card").first).to_be_visible(timeout=210000)
    name = await page.locator(".profile-card h3").inner_text()
    cards = await page.locator(".demo-card").count()
    top = await page.locator(".demo-card.top .demo-main strong").all_inner_texts()
    ok(f"step 2: profile ‘{name}’, {cards} demo cards, top: {' | '.join(top)}")
    return name


async def pick(page: Page, demo: str) -> None:
    """Wizard step 2: start one demo (opens 'show all' when it isn't among the first cards)."""
    card = page.locator(f'.demo-card[data-demo="{demo}"]')
    if not await card.count():
        await page.locator(".wiz-show-all").click()
    await card.locator(".demo-main").click()


async def back_to_demos(page: Page) -> None:
    await page.locator(".pc-other-demo").click()
    await expect(page.locator(".demo-card").first).to_be_visible(timeout=10000)


async def finished(page: Page, timeout: int = 240000) -> str:
    await expect(page.locator(".result")).to_be_visible(timeout=timeout)
    await expect(page.locator(".after-run .roi")).to_be_visible(timeout=timeout)
    return await page.locator(".result-head h3").inner_text()


async def run_failed(page: Page, host: str, what: str, e: Exception) -> None:
    err = await page.locator(".run-error").last.inner_text() if await page.locator(".run-error").count() else ""
    fail(host, f"{what}: {err or str(e).splitlines()[0]}")
    try:  # show where it got stuck
        lines = (await page.locator(".console-log").last.inner_text(timeout=2000)).splitlines()
        for line in lines[-14:]:
            print("      | " + line.strip())
    except Exception:  # noqa: BLE001
        pass


async def demo_run(browser) -> None:
    """sanne: one company, then the showcase demos — tenders, own chat assistant, editable quote."""
    host = f"sanne.{SITE}"
    print(f"\n{host} — real wizard run (hago.nl)")
    page = await browser.new_page(viewport={"width": 1366, "height": 900})
    await page.goto(f"https://{host}/#demo", wait_until="networkidle")
    try:
        await analyze(page, "hago.nl")
    except Exception as e:  # noqa: BLE001
        await run_failed(page, host, "step 1", e)
        await page.close()
        return

    try:  # opportunities & tenders
        await pick(page, "opportunities")
        title = await finished(page)
        log = await page.locator(".console-log").inner_text()
        for line in log.splitlines():
            if any(w in line for w in ("TenderNed", "TED", "passende", "Beste match", "Zoektermen", "CPV", "kandidaten")):
                print("    " + line.strip())
        searched = page.locator(".result-body em", has_text=re.compile("Doorzocht|Durchsucht"))
        if await searched.count():
            print("    " + await searched.first.inner_text())
        links = await page.locator(".result-body h4 a").count()
        assert links >= 1, "no opportunities in the result"
        ok(f"opportunities: {title} — {links} links")
    except Exception as e:  # noqa: BLE001
        await run_failed(page, host, "opportunities", e)

    try:  # own digital employee: chat with the crawled website
        await back_to_demos(page)
        await pick(page, "own_agent")
        await expect(page.locator(".agent-chat")).to_be_visible(timeout=240000)
        before = await page.locator(".ac-bot").count()  # (the typing indicator is .ac-pending)
        await page.locator(".ac-form input").fill("Doen jullie ook glasbewassing?")
        await page.locator(".ac-form button").click()
        await expect(page.locator(".ac-bot")).to_have_count(before + 1, timeout=60000)
        answer = await page.locator(".ac-bot .ac-bubble").last.inner_text()
        ok(f"own agent answers: {answer[:120]!r}")
    except Exception as e:  # noqa: BLE001
        await run_failed(page, host, "own agent", e)

    try:  # quote factory: unknown prices stay editable, totals follow
        await back_to_demos(page)
        await pick(page, "quote_factory")
        await expect(page.locator(".quote-doc")).to_be_visible(timeout=240000)
        total = page.locator(".qd-grand td").last
        before = await total.inner_text()
        empty = page.locator(".qd-missing input.qd-num:not(.qd-qty)")
        n_empty = await empty.count()
        if n_empty:
            await empty.first.fill("125")
            await expect(total).not_to_have_text(before)
        ok(f"quote: {await page.locator('.qd-table tbody tr').count()} lines, {n_empty} to fill in, total {before} → {await total.inner_text()}")
    except Exception as e:  # noqa: BLE001
        await run_failed(page, host, "quote factory", e)
    await page.close()


async def german_run(browser) -> None:
    host = f"felix.{SITE}"
    print(f"\n{host} — real wizard run (German)")
    page = await browser.new_page(viewport={"width": 1366, "height": 900})
    await page.goto(f"https://{host}/#demo", wait_until="networkidle")
    try:
        await analyze(page, SITE)
        assert "Was soll" in await page.locator(".wiz-pick-head h3").inner_text(), "step 2 not German"
        await pick(page, "inquiry")
        title = await finished(page)
        log = await page.locator(".console-log").inner_text()
        res = await page.locator(".result-body").inner_text()
        assert "Auftrag erhalten" in log, "live log not German"
        assert "Betreff" in res, "result not German"
        ok(f"German inquiry: {title}")
        await page.locator(".result-actions button").first.click()
        ok("copy button")
    except Exception as e:  # noqa: BLE001
        await run_failed(page, host, "German run", e)
    await page.close()


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for h in HOSTS:
            await test_host(browser, h)
        if RUN_DEMO:
            await demo_run(browser)
            await german_run(browser)
        await browser.close()
    print()
    if failures:
        print(f"{len(failures)} problem(s):")
        for f in failures:
            print(" -", f)
        return 1
    print("All buttons and links work.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
