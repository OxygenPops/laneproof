"""Optional browser test. Requires Playwright and a local Chromium executable."""
from pathlib import Path
import argparse
import json
import shutil
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import laneproof as lp  # noqa: E402


def check(browser, width, height, photos):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: requests.append(req.url))
    page.set_default_timeout(3000)
    page.goto((ROOT / "index.html").as_uri())
    cards = lp.load_deck()

    def shot(label):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, label)
        if photos:
            page.screenshot(path=str(photos / f"{label}-{width}.png"), full_page=True)

    assert not errors, errors
    assert page.locator("#title").inner_text() == cards[0]["title"]
    shot("practice")
    page.locator("#hint-btn").click()
    assert page.locator("#hint").is_visible()
    page.locator(".answer").nth(1).click()
    assert page.locator(".incorrect").count() == 1
    assert page.locator("#trace").is_visible()
    page.locator("#next-step").click()
    assert page.locator("#step-num").inner_text().startswith("2 /")
    page.locator("#solution-btn").click()
    assert page.locator("#solution").is_visible()
    shot("trace")
    page.reload()
    assert page.locator(".incorrect").count() == 1
    page.locator("#chooser").select_option(str(len(cards)-1))
    page.locator("#next").click()
    assert page.locator("#review li").count() == len(cards)
    page.locator("#retry").click()
    assert page.locator("#attempts").inner_text().startswith("0 of ")
    for i, d in enumerate(cards):
        assert page.locator("#title").inner_text() == d["title"]
        assert page.locator(".src").all_text_contents() == d["code"].splitlines()
        page.locator(".answer").nth(d["answer"]-1).click()
        assert page.locator(".correct").count() == 1
        assert page.locator(".incorrect").count() == 0
        for j, (line, _, state) in enumerate(d["trace"]):
            if j:
                page.locator("#next-step").click()
            assert page.locator(".active .line-n").inner_text() == str(line)
            assert page.locator("#state").inner_text() == state
        if d["id"] == "chunk-owners":
            page.locator("#open-bench").click()
            assert page.locator("#tiles button").count() == 8
            assert page.locator("#formula").inner_text().endswith("= 0")
            page.locator("#practice-tab").click()
        shot("solved-" + d["id"]) if d["id"] == "seeded-reduction" else None
        page.locator("#next").click()
    assert page.locator("#report").inner_text() == f"{len(cards)} of {len(cards)} correct"
    assert not page.locator("#retry").is_visible()
    page.locator("#return").click()
    page.once("dialog", lambda d: d.dismiss())
    page.locator("#reset").click()
    assert page.locator("#score").inner_text() == f"{len(cards)} correct"
    page.once("dialog", lambda d: d.accept())
    page.locator("#reset").click()
    assert page.locator("#score").inner_text() == "0 correct"
    page.locator("#bench-tab").click()
    page.locator("#default-map").click()
    for k, v in (("team", "4"), ("iters", "17"), ("chunk", "3")):
        page.locator("#" + k).fill(v)
    page.locator("#tiles button").nth(15).click()
    assert page.locator("#formula").inner_text().endswith("= 1")
    assert page.locator("#lanes code").nth(1).inner_text() == "3, 4, 5, 15, 16"
    shot("bench")
    # Validate every displayed assignment, including the partial final chunk.
    actual = page.evaluate("""() => {
      const records=[];
      for(let n=1;n<=24;n++) for(let t=1;t<=6;t++) for(let c=1;c<=8;c++){
        setInputs(n,t,c,0);
        records.push(Array.from(document.querySelectorAll('#tiles small'), x=>Number(x.textContent.slice(1))));
      }
      return records;
    }""")
    assert actual == [lp.owners(n,t,c) for n in range(1,25) for t in range(1,7) for c in range(1,9)]
    assert not errors, errors
    assert not [url for url in requests if not url.startswith("file:")], requests
    page.close()
    print(f"PASS: {width}x{height}, {len(cards)} exercises and {len(actual)} scheduler cases, offline")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path, help="existing folder for optional screenshots")
    p.add_argument("--chromium", default=shutil.which("chromium"))
    options = p.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=options.chromium)
        for viewport in [(390, 844), (1280, 900)]:
            check(browser, *viewport, options.screenshots)
        browser.close()
