"""Optional full visual/browser test. Install playwright and its Chromium browser first.
Run: python tests/browser_check.py
This uses its own temporary SQLite DB, not your working database.
"""
from pathlib import Path
import os, subprocess, sys, tempfile,time,urllib.request
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
PAGES=["overview","journeys","friction","products","opportunity","recovery","impact","assistant","feedback","model","reports","data","store","lab","guide","settings","recoveryiq","timingiq","profitguard","frictiondna","whatifiq","learnloop","experimentiq","trustguard","automation","connectors"]
def wait_server(port):
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health",timeout=1):return
        except OSError:time.sleep(.25)
    raise RuntimeError("Server unavailable")

with tempfile.TemporaryDirectory() as tmp:
    port=8877
    with open(Path(tmp)/"server.log","w") as log:
        proc=subprocess.Popen([sys.executable,"app.py","--local-demo","--port",str(port),"--db",str(Path(tmp)/"browser.db")],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        try:
            wait_server(port)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,**({"executable_path":os.environ["CHROMIUM_EXECUTABLE"]} if os.environ.get("CHROMIUM_EXECUTABLE") else {}))
                page=browser.new_page(viewport={"width":1440,"height":900})
                errors=[];page.on("pageerror",lambda exc:errors.append(str(exc)))
                url=f"http://127.0.0.1:{port}/"
                page.goto(url)
                page.get_by_role("heading",name="Signal Observatory.").wait_for()
                page.locator("[data-reached=checkout]").first.click()
                page.locator(".filter-banner").wait_for()
                page.get_by_role("button",name="Export filtered journeys").click()
                page.goto(url+"#overview")
                page.locator("[data-run-guide]").first.click()
                page.locator("#replayTimeline").wait_for()
                page.locator("[data-action=replay]").click()
                page.locator("#playbackStatus").wait_for()
                page.locator("[data-queue]").first.click()
                page.get_by_text("Queued for approval",exact=True).wait_for()
                page.get_by_role("button",name="Close",exact=True).click()
                page.goto(url+"#recovery")
                page.locator("[data-move][data-status=approved]").first.click()
                page.locator("[data-move][data-status=sent]").first.click()
                page.locator("[data-move][data-status=recovered]").first.click()
                page.get_by_text("Recovered",exact=True).first.wait_for()
                page.locator("[data-case]").first.click()
                page.locator("#caseNote").fill("Browser test note")
                page.get_by_role("button",name="Save note").click()
                page.get_by_text("Browser test note",exact=True).wait_for()
                page.get_by_role("button",name="Close",exact=True).click()
                for viewport in [{"width":1440,"height":900},{"width":390,"height":844}]:
                    page.set_viewport_size(viewport)
                    for name in PAGES:
                        page.goto(url+"#"+name)
                        page.locator("main h1").first.wait_for()
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),"Horizontal viewport overflow: "+name
                        print("PASS",viewport["width"],name)
                page.keyboard.press("Control+k");page.locator("#commandInput").wait_for();page.keyboard.press("Escape")
                assert not errors,errors
                browser.close()
        finally:
            proc.terminate();proc.wait(timeout=10)
