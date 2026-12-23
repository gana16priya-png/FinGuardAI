"""Optional browser smoke test. pip install playwright && playwright install chromium."""
import os
from pathlib import Path
import subprocess
import sys
import time
import httpx
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
url="http://127.0.0.1:8766"
server=subprocess.Popen([sys.executable,"-m","uvicorn","finguard.api:app","--host","127.0.0.1","--port","8766"],cwd=root)
try:
    for _ in range(100):
        try:
            if httpx.get(url+"/api/health",trust_env=False).status_code==200: break
        except (httpx.HTTPError, OSError): time.sleep(.2)
    else: raise RuntimeError("API startup timed out")
    with sync_playwright() as p:
        binary=os.getenv("FINGUARD_CHROMIUM")
        browser=p.chromium.launch(executable_path=binary or None,headless=True,args=["--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":1440,"height":1100})
        errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(url,wait_until="networkidle")
        page.locator("#assessment .gauge").wait_for()
        page.locator("#caseSelect").select_option("1")
        page.locator("#analyze").click()
        page.wait_for_function("!document.getElementById('analyze').disabled")
        assert "TX-" in page.locator("#caseId").inner_text()
        page.locator('[data-view="evaluate"]').click()
        page.locator("#evalContent .matrix").wait_for()
        page.set_viewport_size({"width":390,"height":844})
        page.locator('[data-view="investigate"]').click()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
        assert not errors,errors
        browser.close()
    print("Desktop case, evaluation, mobile width, and JavaScript error checks passed.")
finally:
    server.terminate();server.wait(timeout=10)
