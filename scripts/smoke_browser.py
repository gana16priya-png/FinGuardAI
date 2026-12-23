"""Browser smoke test. pip install playwright && playwright install chromium."""
import os
from pathlib import Path
import subprocess
import sys
import time
import httpx
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
url = "http://127.0.0.1:8766"
server = subprocess.Popen([sys.executable, "-m", "uvicorn", "finguard.api:app", "--host", "127.0.0.1", "--port", "8766"], cwd=root)
try:
    for _ in range(100):
        try:
            if httpx.get(url + "/api/health", trust_env=False).status_code == 200:
                break
        except (httpx.HTTPError, OSError):
            time.sleep(.2)
    else:
        raise RuntimeError("API startup timed out")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("FINGUARD_CHROMIUM") or None, headless=True, args=["--disable-dev-shm-usage", "--no-sandbox"])
        page = browser.new_page(viewport={"width":1440,"height":1080},device_scale_factor=1,accept_downloads=True)
        errors = []; page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="networkidle")
        page.locator("#assessment .score-line").wait_for()
        assert "SIM-SHARED" in page.locator("#caseId").inner_text()
        assert page.locator("#caseList .case-row").count() == 16
        page.locator("#resetGraph").click(); page.locator("#graph").focus(); page.keyboard.press("ArrowRight")
        assert "visible link" in page.locator("#nodeInspector").inner_text()
        page.locator("#resetGraph").click()
        page.locator('#caseSearch').fill('nonexistent-transaction'); assert page.locator('.empty-list').is_visible()
        page.locator('#caseSearch').fill(''); page.locator('[data-filter="cross"]').click(); assert 0 < page.locator('.case-row').count() < 16
        page.locator('[data-filter="all"]').click()
        page.locator('.case-row[data-case="1"]').click(); page.wait_for_function("document.getElementById('caseId').textContent.startsWith('TX-') && !document.getElementById('download').disabled")
        with page.expect_download() as d:
            page.locator('#download').click()
        assert d.value.suggested_filename.startswith('finguard-TX-')
        page.locator('.case-row[data-case="0"]').click(); page.wait_for_function("document.getElementById('caseId').textContent.startsWith('SIM-SHARED') && !document.getElementById('download').disabled")
        page.locator('#caseEditor > summary').click();page.locator('#amount').fill('1250');page.locator('#analyze').click();page.wait_for_function("document.getElementById('caseId').textContent.startsWith('SIM-CUSTOM') && !document.getElementById('download').disabled")
        page.locator('#caseEditor > summary').click(); page.locator('.case-row[data-case="0"]').click(); page.wait_for_function("document.getElementById('caseId').textContent.startsWith('SIM-SHARED') && !document.getElementById('download').disabled")
        page.wait_for_timeout(700)
        page.locator("#toast").wait_for(state="hidden")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        page.evaluate("document.activeElement?.blur(); window.scrollTo(0,0)")
        height = page.evaluate("document.documentElement.scrollHeight")
        page.set_viewport_size({"width":1440,"height":height})
        page.wait_for_timeout(200)
        page.screenshot(path=str(root/'docs/investigation.png'),animations='disabled')
        page.set_viewport_size({"width":1440,"height":1080})
        page.locator('.nav[data-view="evaluate"]').click(); page.locator('#evalContent .matrix').wait_for()
        page.get_by_role('button',name='Gradient boosting',exact=False).click(); assert 'Gradient boosting' in page.locator('.eval-grid .panel').nth(1).inner_text()
        page.get_by_role('button',name='Logistic regression',exact=False).click()
        page.get_by_role('button',name='Top 5% alerts').click(); assert '33.8%' in page.locator('.capacity-stats').inner_text();page.get_by_role('button',name='F2 threshold').click()
        page.evaluate("document.activeElement?.blur(); window.scrollTo(0,0)")
        height = page.evaluate("document.documentElement.scrollHeight")
        page.set_viewport_size({"width":1440,"height":height})
        page.wait_for_timeout(200)
        page.screenshot(path=str(root/'docs/evaluation.png'),animations='disabled')
        page.set_viewport_size({"width":390,"height":844}); page.locator('.nav[data-view="investigate"]').click(); page.wait_for_timeout(200)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        page.screenshot(path='/tmp/finguard_mobile.png',full_page=True,animations='disabled')
        page.locator('.nav[data-view="evaluate"]').click();assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        assert not errors,errors
        browser.close()
    print("PASS: desktop/mobile layout, search and filter, investigation selection, custom case, JSON export, graph keyboard selection, model comparison, review capacity and JavaScript console checks.")
finally:
    server.terminate();server.wait(timeout=10)
