"""Live click-test: opens the real site in a browser and checks every link and button works.

    python e2e/check_site.py                       # all skins
    SITE=slimmekoppenzonderkoppijn.nl RUN_DEMO=1 python e2e/check_site.py

Leads submitted here use the honeypot field, so the form flow is tested without creating a real lead.
RUN_DEMO=1 also runs one real demo end-to-end (costs one LLM run).
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from urllib.parse import urljoin, urlparse

from playwright.async_api import Page, async_playwright, expect

SITE = os.environ.get("SITE", "slimmekoppenzonderkoppijn.nl")
HOSTS = [SITE, f"sanne.{SITE}", f"henk.{SITE}", f"noor.{SITE}", f"felix.{SITE}"]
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
    ok(f"home loads (skin={skin}, lang={lang})")
    german = lang == "de"
    sample_btn = "Beispiel einfügen" if german else "Voorbeeld invullen"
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

    # demo form interactions (no run is started)
    async def demo_form():
        await page.locator("#demo").scroll_into_view_if_needed()
        tiles = page.locator(".task-tile")
        n = await tiles.count()
        assert n >= 5, f"only {n} task tiles"
        for i in range(n):
            await tiles.nth(i).click()
            assert await tiles.nth(i).get_attribute("aria-checked") == "true", f"tile {i} not selectable"
        await tiles.filter(has_text=re.compile("Klantvraag|Kundenanfrage")).first.click()  # inquiry (needs input)
        await page.get_by_role("button", name=sample_btn).click()
        assert len(await page.locator("#sk-text").input_value()) > 20, "sample not filled"
        await page.locator("#sk-website").fill("")
        await page.locator(".studio-submit .btn-primary").click()
        await expect(page.locator(".studio-submit .form-msg.error")).to_contain_text(re.compile("website", re.I))

    await check("demo: task tiles, ‘Voorbeeld invullen’, validation", demo_form, host)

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


async def demo_run(browser, sub: str = "sanne") -> None:
    host = f"{sub}.{SITE}"
    german = sub == "felix"
    print(f"\n{host} — real demo run")
    page = await browser.new_page(viewport={"width": 1366, "height": 900})
    await page.goto(f"https://{host}/#demo", wait_until="networkidle")
    await page.locator(".task-tile").filter(has_text=re.compile("Klantvraag|Kundenanfrage")).first.click()
    await page.locator("#sk-website").fill(SITE)
    await page.get_by_role("button", name="Beispiel einfügen" if german else "Voorbeeld invullen").click()
    await page.locator(".studio-submit .btn-primary").click()
    try:
        await expect(page.locator(".console-log li").first).to_be_visible(timeout=20000)
        ok("live log streams")
        await expect(page.locator(".result")).to_be_visible(timeout=180000)
        ok("result delivered: " + (await page.locator(".result h3").inner_text()))
        if german:
            log = await page.locator(".console-log").inner_text()
            res = await page.locator(".result-body").inner_text()
            assert "Auftrag erhalten" in log and "Unternehmen analysieren" in log, "live log not German"
            assert "Betreff" in res, "result not German"
            ok("live log and result are German")
        await expect(page.locator(".after-run .roi")).to_be_visible()
        await page.locator(".result-actions button").first.click()
        ok("ROI + copy button")
    except Exception as e:  # noqa: BLE001
        err = await page.locator(".run-error").inner_text() if await page.locator(".run-error").count() else ""
        fail(host, f"demo run: {err or str(e).splitlines()[0]}")
    await page.close()


async def opportunities_run(browser) -> None:
    """The showcase job against a real company with lots of public tenders (cleaning)."""
    host = f"sanne.{SITE}"
    print(f"\n{host} — real 'opdrachten & aanbestedingen' run (hago.nl)")
    page = await browser.new_page(viewport={"width": 1366, "height": 900})
    await page.goto(f"https://{host}/#demo", wait_until="networkidle")
    await page.locator(".task-tile").filter(has_text="aanbestedingen").first.click()
    await page.locator("#sk-website").fill("hago.nl")
    await page.locator(".studio-submit .btn-primary").click()
    try:
        await expect(page.locator(".result")).to_be_visible(timeout=240000)
        log = await page.locator(".console-log").inner_text()
        for line in log.splitlines():
            if any(w in line for w in ("TenderNed", "TED", "Web “", "Nieuws “", "passende", "Beste match", "Zoektermen", "CPV")):
                print("    " + line.strip())
        links = await page.locator(".result-body h4 a").count()
        assert links >= 1, "no opportunities in the result"
        first = await page.locator(".result-body h4 a").first.get_attribute("href")
        ok(f"{links} opportunities, first: {first}")
    except Exception as e:  # noqa: BLE001
        err = await page.locator(".run-error").inner_text() if await page.locator(".run-error").count() else ""
        fail(host, f"opportunities run: {err or str(e).splitlines()[0]}")
    await page.close()


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for h in HOSTS:
            await test_host(browser, h)
        if RUN_DEMO:
            await demo_run(browser, "sanne")
            await demo_run(browser, "felix")
            await opportunities_run(browser)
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
