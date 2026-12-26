"""Headless smoke test for the example, import and growing-file views."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time

from playwright.sync_api import sync_playwright
from studio import serve
from test_studio import append


def main():
    with TemporaryDirectory() as tmp, serve() as app, sync_playwright() as pw:
        threading.Thread(target=app.serve_forever,daemon=True).start()
        browser = pw.chromium.launch()
        errors = []
        tab = browser.new_page(viewport=dict(width=1360, height=970))
        tab.on("pageerror", lambda e: errors.append(str(e)))
        try:
            tab.goto("http://"+app.host)
            tab.locator("#position").filter(has_text="CCF").wait_for()
            assert tab.request.get("http://"+app.host+"/Label%20audit.html").ok
            tab.get_by_text("Full span",exact=True).click()
            tab.get_by_text("Original training",exact=True).click()
            assert "46 mice" in tab.locator("#tableTitle").inner_text()
            tab.get_by_text("Expanded training",exact=True).click()
            tab.locator("#zones button").last.click()
            assert tab.locator("#layer").inner_text()=="Thalamus"
            for text in ("Allen","Cell-sensitive","Gamma ICA","24.6 s","Dentate candidates"):
                tab.get_by_text(text,exact=True).click()
            tab.locator("#plot").press("ArrowDown")
            assert "Allen" in tab.locator("#title").inner_text()
            tab.set_viewport_size(dict(width=390,height=850))
            assert tab.evaluate("document.body.scrollWidth <= innerWidth")
            tab.set_viewport_size(dict(width=1360,height=970))
            file = Path(tmp)/"example.dat"
            append(file,12)
            tab.get_by_text("Open recording",exact=True).click()
            tab.locator("#scope").select_option("full")
            tab.locator("#blocks").select_option("12")
            assert tab.locator("#cells").is_disabled()
            for key, v in dict(path=str(file),channels="32",scale=".25",fs="1250").items():
                tab.locator("#"+key).fill(v)
            tab.locator("#awake").check()
            tab.locator("#go").click()
            tab.locator("#readstate").filter(has_text="Complete").wait_for()
            assert tab.locator("#workspace").is_visible() and tab.locator("#performance").is_hidden()
            assert "Full span" in tab.locator("#context").text_content()
            tab.locator("#scope").select_option("local")
            tab.get_by_text("Live stream",exact=True).click()
            tab.locator("#go").click()
            deadline = time.monotonic()+20
            while not app.session.snapshot().get("connected"):
                if time.monotonic() > deadline:
                    raise RuntimeError("Live session did not connect")
                tab.wait_for_timeout(200)
            append(file,12)
            tab.locator("#title").filter(has_text="Live placement").wait_for()
            tab.locator("#stop").click()
            tab.locator("#stop").wait_for(state="hidden")
            tab.get_by_text("Examples",exact=True).click()
            assert tab.locator("#performance").is_visible()
            assert not errors, errors
            print("Browser passed for atlas, rule, evidence, playback, phone width, import, live reader and stop.")
        finally:
            print("Last state",app.session.snapshot().get("phase"),errors)
            browser.close()
            app.session.stop()
            app.shutdown()


if __name__ == "__main__":
    main()
