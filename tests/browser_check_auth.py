"""Disposable hosted-auth browser smoke test (Playwright + Chromium required)."""
import os, subprocess, sys, tempfile, time, urllib.request, socket
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as t:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    p=subprocess.Popen([sys.executable,"app.py","--port",str(port),"--public-demo","--public-accounts"],cwd=ROOT,env={**os.environ,"JOURNEYIQ_WORKSPACES":str(Path(t)/"workspaces"),"JOURNEYIQ_SECURE_COOKIE":"0"},stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url+"/api/health",timeout=1):break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("Test server did not start")
        with sync_playwright() as pw:
            system_browser=os.environ.get("CHROMIUM_EXECUTABLE")
            browser=pw.chromium.launch(headless=True,**({"executable_path":system_browser} if system_browser else {}))
            ctx=browser.new_context(viewport={"width":1440,"height":900})
            page=ctx.new_page();errors=[];page.on("pageerror",lambda exc:errors.append(str(exc)))
            page.goto(url);page.get_by_role("heading",name="Welcome back").wait_for()
            assert page.locator("#shell").is_hidden()
            if os.environ.get("AUTH_SCREENSHOT"):page.screenshot(path=os.environ["AUTH_SCREENSHOT"])
            page.get_by_role("button",name="Create account",exact=True).click()
            page.get_by_role("heading",name="Create your account").wait_for()
            page.locator("#authName").fill("Browser Member")
            page.locator("#authEmail").fill("browsermember@example.test")
            page.locator("#authOrganization").fill("Demo University")
            page.locator("#authPassword").fill("browser-demo-long-password")
            page.get_by_role("button",name="Show password").click()
            assert page.locator("#authPassword").get_attribute("type")=="text"
            page.get_by_role("button",name="Hide password").click()
            page.locator("#authConfirmPassword").fill("browser-password-mismatch")
            page.locator("#authForm button[type=submit]").click()
            page.get_by_text("Passwords must match.").wait_for()
            page.locator("#authConfirmPassword").fill("browser-demo-long-password")
            page.locator("#authForm button[type=submit]").click()
            page.get_by_role("heading",name="Signal Observatory.").wait_for()
            assert page.locator("#workspaceMode").inner_text()=="Member workspace"
            page.get_by_role("link",name="✦ AI assistant").click()
            page.get_by_role("button",name="Which journeys are high risk?").click()
            page.get_by_text("200 journeys have scores",exact=False).wait_for()
            page.locator("#accountEntry").click();page.get_by_role("heading",name="Welcome back").wait_for()
            page.locator("#authEmail").fill("browsermember@example.test");page.locator("#authPassword").fill("incorrect")
            page.locator("#authForm button[type=submit]").click();page.get_by_text("Invalid email or password",exact=True).wait_for()
            page.locator("#authPassword").fill("browser-demo-long-password")
            page.locator("#authForm button[type=submit]").click();page.get_by_role("heading",name="Signal Observatory.").wait_for()
            page.reload();page.get_by_role("heading",name="Signal Observatory.").wait_for()
            page.locator("#accountEntry").click();page.get_by_role("heading",name="Welcome back").wait_for()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2")
            if os.environ.get("AUTH_MOBILE_SCREENSHOT"):page.screenshot(path=os.environ["AUTH_MOBILE_SCREENSHOT"])
            page.get_by_role("button",name="Create account",exact=True).click();page.get_by_role("heading",name="Create your account").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2")
            page.get_by_role("button",name="Explore as guest").click();page.get_by_role("heading",name="Signal Observatory.").wait_for()
            assert page.locator("#workspaceMode").inner_text()=="Isolated guest sandbox"
            page.locator("#accountEntry").click();page.get_by_role("heading",name="Welcome back").wait_for()
            assert not errors,errors
            print("PASS desktop and mobile authentication, validation, guest access, account persistence, logout and AI assistant")
            browser.close()
    finally:p.terminate();p.wait(timeout=10)
