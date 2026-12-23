"""Optional real browser smoke test. Run locally with Playwright Chromium installed.
Uses its own disposable server and database."""
from pathlib import Path
import os, sys, subprocess, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
PAGES={
 "overview":"Signal Observatory.","recoveryiq":"RecoveryIQ","timingiq":"TimingIQ","profitguard":"ProfitGuard",
 "frictiondna":"FrictionDNA","whatifiq":"WhatIfIQ","learnloop":"LearnLoop","experimentiq":"ExperimentIQ",
 "trustguard":"TrustGuard","automation":"Automation center","connectors":"Integrations"
}
with tempfile.TemporaryDirectory() as t:
 port=8888
 p=subprocess.Popen([sys.executable,"app.py","--local-demo","--port",str(port),"--db",str(Path(t)/"test.db")],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
 url=f"http://127.0.0.1:{port}"
 try:
  for _ in range(60):
   try:
    with urllib.request.urlopen(url+"/api/health",timeout=1):break
   except OSError:time.sleep(.2)
  else:raise RuntimeError("Server not available")
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,**({"executable_path":os.environ["CHROMIUM_EXECUTABLE"]} if os.environ.get("CHROMIUM_EXECUTABLE") else {}))
   page=browser.new_page(viewport={"width":1440,"height":900})
   errors=[];page.on("pageerror",lambda exc:errors.append(str(exc)))
   page.on("dialog",lambda d:d.accept())
   for view in [{"width":1440,"height":900},{"width":390,"height":844}]:
    page.set_viewport_size(view)
    for route,title in PAGES.items():
     page.goto(url+"/#"+route)
     page.get_by_role("heading",name=title,exact=True).wait_for()
     page.get_by_text("Loading the research and automation workspace.",exact=True).wait_for(state="hidden")
     assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),"Horizontal overflow: "+route
     print("PASS",view["width"],route)
   page.set_viewport_size({"width":1440,"height":900})
   page.goto(url+"/#automation");page.locator("#fxPolicy").wait_for()
   page.locator("#fx_enabled").check();page.locator("#fx_auto_approve").check()
   page.get_by_role("button",name="Save recovery policy").click()
   page.get_by_text("Recovery policy saved",exact=True).wait_for()
   page.goto(url+"/#lab");page.locator("[data-scenario=payment]").click()
   page.locator("#replayTimeline").wait_for()
   page.get_by_role("button",name="Close",exact=True).click()
   page.goto(url+"/#automation");page.locator("[data-state=advance]").first.wait_for()
   page.locator("[data-state=advance]").first.click()
   page.get_by_text("Job updated",exact=True).wait_for()
   page.goto(url+"/#experimentiq");page.locator("#fxExpN").fill("120")
   page.get_by_role("button",name="Run randomized simulation").click()
   page.get_by_text("Independent simulation saved",exact=True).wait_for()
   page.get_by_text("Trial #1",exact=True).wait_for()
   assert not errors,errors
   browser.close()
 finally:p.terminate();p.wait(timeout=10)
