"""Optional browser test. Requires Playwright and a local Chromium executable."""
from pathlib import Path
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urlparse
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
    assert not page.locator("#teach-link").is_visible()  # A single-file build need not have teach.html.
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


def check_routes(browser):
    # Fulfil a hosted-style route locally. No request leaves the machine.
    host = "https://laneproof.example.test/"
    page = browser.new_page(viewport={"width": 320, "height": 780})
    page.set_default_timeout(3000)
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: requests.append(req.url))
    page.route(host, lambda route: route.fulfill(path=str(ROOT / "index.html"), content_type="text/html"))
    cards = lp.load_deck()
    omp = [d for d in cards if d["topic"] == "OpenMP"]
    c = [d for d in cards if d["topic"] == "C"]

    page.goto(host + "#openmp")
    assert page.locator("#teach-link").get_attribute("href") == "teach.html"
    assert page.get_by_role("link", name="12-minute lesson").is_visible()
    assert page.locator("#title").inner_text() == omp[0]["title"]
    assert page.locator('[data-path="openmp"]').get_attribute("aria-pressed") == "true"
    assert page.locator("#chooser option").count() == len(omp)
    assert page.locator("#attempts").inner_text() == f"0 of {len(omp)} answered"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".answer").nth(omp[0]["answer"]-1).click()
    assert page.locator("#score").inner_text() == "1 correct"

    page.locator('[data-path="c"]').click()
    assert page.locator("#chooser option").count() == len(c)
    assert page.locator("#title").inner_text() == c[0]["title"]
    page.locator(".answer").nth(c[0]["answer"]-1).click()
    assert page.locator("#score").inner_text() == "1 correct"

    lesson = omp[-1]
    page.evaluate("(slug) => {location.hash = 'exercise=' + slug}", lesson["id"])
    page.locator(f'#chooser option[value="{cards.index(lesson)}"]').wait_for(state="attached")
    assert page.locator("#title").inner_text() == lesson["title"]
    assert page.locator("#score").inner_text() == "1 correct"
    assert page.locator("#permalink").get_attribute("href") == f"#set=openmp&exercise={lesson['id']}"
    issue = urlparse(page.locator("#report-exercise").get_attribute("href"))
    assert (issue.netloc, issue.path) == ("github.com", "/OxygenPops/laneproof/issues/new")
    assert parse_qs(issue.query)["title"] == ["[Exercise] " + lesson["id"]]
    assert lesson["id"] in parse_qs(issue.query)["body"][0]
    assert f"v{lp.VERSION}" in parse_qs(issue.query)["body"][0]

    page.locator("#next").click()
    assert page.locator("#report").inner_text() == f"1 of {len(omp)} correct"
    assert page.locator("#review li").count() == len(omp)-1
    page.locator("#retry").click()
    assert page.locator("#title").inner_text() == omp[1]["title"]

    page.locator('[data-path="c"]').click()
    assert page.locator("#score").inner_text() == "1 correct"
    page.evaluate("() => {location.hash = 'schedule'}")
    assert page.locator("#bench-title").inner_text() == "Who gets each iteration?"
    page.locator("#bench-title").wait_for(state="visible")
    page.reload()
    assert page.locator("#bench").is_visible()
    page.locator("#practice-tab").click()
    assert page.locator("#score").inner_text() == "1 correct"
    assert page.locator("#chooser option").count() == len(c)

    # Simulate the v0.1 storage format (no practice set) and reload without a fragment.
    page.evaluate("() => {localStorage.setItem(key, JSON.stringify({answers:selected,index:0}));}")
    page.goto("about:blank")
    page.goto(host)
    assert page.locator("#chooser option").count() == len(cards)
    assert page.locator("#score").inner_text() == "2 correct"

    # A stale link must still land in a playable state.
    page.goto(host + "#set=retired&exercise=gone")
    assert page.locator("#question").is_visible()
    assert not errors, errors
    assert all(url == host for url in requests), requests
    page.close()
    print("PASS: 320px topic routes, scoped retries, old progress, stable links and opt-in issue form")


def check_schedule_links(browser):
    host = "https://laneproof.example.test/"
    page = browser.new_page(viewport={"width": 320, "height": 780})
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: requests.append(req.url))
    page.set_default_timeout(4500)
    def serve(route):
        route.fulfill(path=str(ROOT / "index.html"), content_type="text/html")
    page.route(host + "**", serve)
    page.add_init_script("""
      Object.defineProperty(navigator, "clipboard", {value:{
        async writeText(value) {
          if (window.refuseCopy) throw new Error("clipboard permission denied");
          window.copiedSchedule = value;
        }
      }});
    """)
    page.goto(host + "?layout-test=1#openmp")
    first = next(d for d in lp.load_deck() if d["id"] == "chunk-owners")
    page.locator(".answer").nth(first["answer"]-1).click()
    page.locator("#open-bench").click()
    assert page.url.endswith("#schedule=8,3,2,6")
    assert page.locator("#tiles button").nth(6).get_attribute("aria-pressed") == "true"

    for control, value in [("iters","17"), ("team","4"), ("chunk","3")]:
        page.locator("#"+control).fill(value)
    page.locator("#tiles button").nth(15).click()
    shared = host + "#schedule=17,4,3,15"
    assert page.url.endswith("#schedule=17,4,3,15")
    assert page.locator("#formula").inner_text().endswith("= 1")
    page.locator("#share-schedule summary").click()
    assert page.locator("#schedule-url").input_value() == shared
    challenge = host + "#predict=17,4,3,15"
    assert page.locator("#challenge-url").input_value() == challenge
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#copy-schedule").click()
    assert page.evaluate("window.copiedSchedule") == shared
    assert page.locator("#copy-status").inner_text() == "Schedule link copied."
    page.locator("#copy-challenge").click()
    assert page.evaluate("window.copiedSchedule") == challenge
    assert page.locator("#copy-status").inner_text() == "Challenge link copied."

    page.evaluate("window.refuseCopy = true")
    page.locator("#copy-schedule").click()
    assert page.evaluate("document.activeElement.id") == "schedule-url"
    assert page.evaluate("document.activeElement.selectionEnd") == len(shared)
    assert "link is selected" in page.locator("#copy-status").inner_text()
    page.locator("#copy-challenge").click()
    assert page.evaluate("document.activeElement.id") == "challenge-url"
    assert page.evaluate("document.activeElement.selectionEnd") == len(challenge)
    page.reload()
    assert page.locator("#team").input_value() == "4"
    assert page.locator("#tiles button").nth(15).get_attribute("aria-pressed") == "true"
    assert page.locator("#formula").inner_text().endswith("= 1")
    page.locator("#practice-tab").click()
    assert page.locator("#score").inner_text() == "1 correct"

    clean = browser.new_page(viewport={"width": 1280, "height": 900})
    clean.route(host + "**", serve)
    clean.goto(shared)
    assert clean.locator("#bench").is_visible()
    assert [clean.locator("#"+i).input_value() for i in ("iters","team","chunk")] == ["17","4","3"]
    assert clean.locator("#tiles button").nth(15).get_attribute("aria-pressed") == "true"
    clean.locator("#iters").fill("5")
    assert clean.url.endswith("#schedule=5,4,3,4")  # Clamp selection when shrinking the map.
    clean.locator("#default-map").click()
    assert clean.url.endswith("#schedule")
    assert clean.locator("#tiles button").first.get_attribute("aria-pressed") == "true"
    clean.goto(host + "#schedule=8,3,2,8")
    clean.locator("#schedule-notice").wait_for(state="visible")
    assert "default map" in clean.locator("#schedule-notice").inner_text()
    assert clean.locator("#iters").input_value() == "12"
    clean.goto(host + "#schedule=24,6,8,23")
    assert clean.locator("#tiles button").count() == 24
    assert clean.locator("#tiles button").nth(23).get_attribute("aria-pressed") == "true"
    assert not clean.locator("#schedule-notice").is_visible()
    assert not errors, errors
    assert all(url.startswith(host) for url in requests), requests
    clean.close()
    page.close()
    print("PASS: shareable schedule presets, bookmark/reload, clipping, legacy/default/error routes, and clipboard fallback")


def assert_prediction_blind(page, iterations, threads, chunk, iteration):
    title = page.locator("#prediction-title")
    title.wait_for(state="visible")
    assert title.inner_text() == f"Which thread gets iteration {iteration}?"
    thread_label = "thread" if threads == 1 else "threads"
    assert page.locator("#prediction-settings").inner_text() == (
        f"Iterations 0 through {iterations-1}; {threads} {thread_label}; static chunk size {chunk}."
    )
    assert page.get_by_role("radio").count() == threads
    assert not page.locator("#thread-choices input:checked").count()
    for id_ in ("schedule-controls", "schedule-results", "share-schedule", "prediction-result", "practice"):
        assert not page.locator(f"#{id_}").is_visible(), id_
    for id_ in ("tiles", "lanes", "formula", "owner-note", "balance", "sample",
                "copy-status", "prediction-feedback", "prediction-reason"):
        assert not page.locator(f"#{id_}").text_content(), id_
    # Chromium's accessibility tree must not include hidden headings or any ownership labels.
    cdp = page.context.new_cdp_session(page)
    try:
        ax = cdp.send("Accessibility.getFullAXTree")["nodes"]
    finally:
        cdp.detach()
    names = [node.get("name", {}).get("value", "") for node in ax if not node["ignored"]]
    assert title.inner_text() in names
    assert all(f"Thread {i}" in names for i in range(threads))
    assert not any(name.startswith(f"Iteration {iteration}, thread ") for name in names)
    assert not {"Iteration map", "Work per thread", "Equivalent loop", "Explore this schedule"}.intersection(names)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_prediction(browser, photos):
    host = "https://laneproof.example.test/"
    challenge = host + "#predict=8,3,2,2"
    errors, requests = [], []

    def watch(page):
        page.set_default_timeout(4500)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.route(host, lambda route: route.fulfill(path=str(ROOT / "index.html"), content_type="text/html"))
        return page

    desktop = watch(browser.new_page(viewport={"width": 1280, "height": 900}))
    desktop.goto(challenge)
    assert_prediction_blind(desktop, 8, 3, 2, 2)
    storage = desktop.evaluate("JSON.stringify(localStorage)")
    # A blank submission must not reveal anything.
    desktop.get_by_role("button", name="Check prediction").click()
    assert_prediction_blind(desktop, 8, 3, 2, 2)
    assert desktop.get_by_role("radio", name="Thread 0").evaluate("(radio) => radio === document.activeElement")
    desktop.keyboard.press("ArrowRight")
    assert desktop.get_by_role("radio", name="Thread 1").is_checked()
    # Choosing a radio is not the same as checking a prediction.
    assert not desktop.locator("#prediction-result").is_visible()
    assert not desktop.locator("#tiles button").count()
    desktop.keyboard.press("Tab")
    desktop.keyboard.press("Enter")
    assert desktop.locator("#prediction-feedback").inner_text() == "Correct. Thread 1 gets iteration 2."
    assert desktop.evaluate("document.activeElement.id") == "prediction-feedback"
    assert desktop.locator("#owner-note").inner_text().endswith("T1.")
    assert desktop.locator("#formula").inner_text().endswith("= 1")
    assert "not who finishes first" in desktop.locator("#prediction-reason").inner_text()
    assert desktop.locator("#tiles button").nth(2).get_attribute("aria-pressed") == "true"
    if photos:
        desktop.screenshot(path=str(photos / "prediction-result-1280.png"), full_page=True)
    desktop.locator("#tiles button").nth(7).click()
    assert desktop.url == challenge  # Inspecting the map does not change the reusable challenge.
    assert desktop.evaluate("JSON.stringify(localStorage)") == storage
    desktop.reload()
    assert_prediction_blind(desktop, 8, 3, 2, 2)
    desktop.locator("#bench-tab").click()
    assert desktop.url == host + "#schedule"
    assert [desktop.locator("#"+i).input_value() for i in ("iters","team","chunk")] == ["12","3","2"]
    desktop.goto(host + "#schedule=8,3,2,2")
    desktop.locator("#try-prediction").click()
    assert desktop.url == challenge
    assert desktop.evaluate("document.activeElement.id") == "prediction-title"
    assert_prediction_blind(desktop, 8, 3, 2, 2)

    mobile = watch(browser.new_page(viewport={"width": 320, "height": 750}, is_mobile=True, has_touch=True))
    mobile.goto(challenge)
    assert_prediction_blind(mobile, 8, 3, 2, 2)
    if photos:
        mobile.screenshot(path=str(photos / "prediction-prompt-320.png"), full_page=True)
    mobile.get_by_text("Thread 0", exact=True).tap()
    mobile.get_by_role("button", name="Check prediction").tap()
    assert mobile.locator("#prediction-feedback").inner_text() == "Not quite. You chose thread 0. Thread 1 gets iteration 2."
    mobile.get_by_role("button", name="Try again with chunk size 1").tap()
    assert mobile.url == host + "#predict=8,3,1,2"
    assert_prediction_blind(mobile, 8, 3, 1, 2)
    mobile.get_by_text("Thread 2", exact=True).tap()
    mobile.get_by_role("button", name="Check prediction").tap()
    assert mobile.locator("#prediction-feedback").inner_text() == "Correct. Thread 2 gets iteration 2."
    assert mobile.locator("#formula").inner_text().endswith("= 2")
    assert not mobile.locator("#predict-chunk-one").is_visible()
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
    mobile.get_by_role("button", name="Explore this schedule").tap()
    assert mobile.url == host + "#schedule=8,3,1,2"
    assert mobile.evaluate("document.activeElement.id") == "bench-title"
    assert mobile.locator("#chunk").input_value() == "1"
    assert mobile.locator("#tiles button").nth(2).get_attribute("aria-pressed") == "true"

    for fragment in ("#predict=8,3,2,8", "#predict=8,3,2,2&exercise=seeded-reduction", "#predict=%FF"):
        mobile.goto(host + fragment)
        mobile.locator("#prediction-notice").wait_for(state="visible")
        assert_prediction_blind(mobile, 8, 3, 2, 2)
    mobile.goto(host + "#predict=24%2C6%2C8%2C23")
    assert_prediction_blind(mobile, 24, 6, 8, 23)
    assert not mobile.locator("#prediction-notice").is_visible()
    mobile.goto(host + "#exercise=seeded-reduction")
    mobile.locator("#practice").wait_for(state="visible")
    assert mobile.locator("#title").inner_text() == "A head start"

    offline = watch(browser.new_page(viewport={"width": 390, "height": 844}))
    offline.goto((ROOT / "index.html").as_uri() + "#predict")
    assert_prediction_blind(offline, 8, 3, 2, 2)
    offline.get_by_role("radio", name="Thread 1").check()
    offline.get_by_role("button", name="Check prediction").click()
    assert offline.locator("#prediction-feedback").inner_text() == "Correct. Thread 1 gets iteration 2."
    offline.get_by_role("button", name="Explore this schedule").click()
    assert not offline.locator("#share-schedule").is_visible()
    assert not errors, errors
    assert all(url == host or url.startswith("file:") for url in requests), requests
    for page in (desktop, mobile, offline):
        page.close()
    print("PASS: blind challenge accessibility tree, keyboard, touch, wrong/correct feedback, chunk comparison, malformed and offline routes")


def check_preview(browser):
    card = lp.load_deck()[0]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "draft.html"
        path.write_text(lp.render_site([card], preview=True), encoding="utf8")
        page = browser.new_page()
        page.set_default_timeout(3000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(path.as_uri() + "#schedule")
        assert page.locator("#draft-note").is_visible()
        assert page.locator("#title").inner_text() == card["title"]
        page.goto(path.as_uri() + "#predict=8,3,2,2")
        assert page.locator("#practice").is_visible()
        assert not page.locator("#predict-chunk-one").is_visible()
        assert page.locator("#chooser option").count() == 1
        assert not page.locator("#report-exercise").is_visible()
        assert not page.locator("#contribute").is_visible()
        page.locator(".answer").nth(card["answer"]-1).click()
        assert page.locator("#score").inner_text() == "1 correct"
        page.reload()
        assert page.locator("#score").inner_text() == "0 correct"
        assert not errors, errors
        page.close()
    print("PASS: isolated offline draft preview, no reporting link or persistent answers")


def check_teach(browser, photos):
    host = "https://oxygenpops.github.io/laneproof/"
    handout = host + "teach.html"
    page = browser.new_page(viewport={"width": 320, "height": 820})
    page.set_default_timeout(4500)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.route(handout, lambda r: r.fulfill(path=str(ROOT / "teach.html"), content_type="text/html"))
    page.route(host, lambda r: r.fulfill(path=str(ROOT / "index.html"), content_type="text/html"))
    page.goto(handout)
    assert page.get_by_role("heading", level=1).inner_text() == "From pointers to OpenMP chunks"
    assert not page.locator("#answer-offset-window").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.get_by_role("columnheader", name="Iteration", exact=True).evaluate("""cell => {
        const text = document.createRange();
        text.selectNodeContents(cell);
        return text.getBoundingClientRect().right < cell.getBoundingClientRect().right;
    }""")
    if photos:
        page.screenshot(path=str(photos / "teach-320.png"), full_page=True)
    summary = page.locator("#instructor-notes summary")
    summary.focus()
    summary.press("Enter")
    assert page.locator("#answer-offset-window").inner_text() == "9 7"
    assert page.locator("#answer-chunk-owners").is_visible()
    assert page.locator("#answer-chunk-one").is_visible()
    page.set_viewport_size({"width": 1280, "height": 900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.emulate_media(media="print")
    assert not page.locator("#instructor-notes").is_visible()
    assert not page.get_by_role("heading", name="Tell us what was confusing").is_visible()
    assert page.locator("#code-offset-window").is_visible()
    assert page.locator("#code-chunk-owners").is_visible()
    assert page.get_by_role("heading", name="What if the chunk size is 1?").is_visible()
    renderer = shutil.which("pdftotext")
    for paper in ("Letter", "A4"):
        pdf = page.pdf(format=paper)
        assert len(re.findall(rb"/Type\s*/Page\b", pdf)) == 1, paper
        if renderer:
            txt = subprocess.check_output([renderer, "-", "-"], input=pdf).decode()
            assert "A shifted window" in txt and "Who gets the tail?" in txt
            assert "Instructor notes" not in txt and "The output is" not in txt
            assert "GitHub" not in txt and "What if the chunk size is 1?" in txt
    page.emulate_media(media="screen")
    draft = urlparse(page.get_by_role("link", name="Open a feedback draft on GitHub").get_attribute("href"))
    assert (draft.netloc, draft.path) == ("github.com", "/OxygenPops/laneproof/issues/new")
    params = parse_qs(draft.query)
    assert params["title"] == ["[Mini-lesson] Worksheet feedback"]
    assert "What was unclear?" in params["body"][0]
    for label, slug, title in (
        ("Check your prediction and trace the C exercise", "offset-window", "A shifted window"),
        ("Check the OpenMP exercise", "chunk-owners", "Who gets the tail?"),
    ):
        page.get_by_role("link", name=label).click()
        page.get_by_role("heading", name=title, exact=True).wait_for(state="visible")
        assert parse_qs(urlparse(page.url).fragment).get("exercise") == [slug], page.url
        page.go_back()
        assert page.url == handout
    page.get_by_role("link", name="try the one-iteration challenge without seeing the map first").click()
    assert_prediction_blind(page, 8, 3, 2, 2)
    page.go_back()
    page.get_by_role("link", name="Test your revised guess for iteration 2").click()
    assert_prediction_blind(page, 8, 3, 1, 2)
    page.go_back()
    page.get_by_role("link", name="open the finished map").click()
    assert page.locator("#formula").inner_text().endswith("= 2")
    assert all(url in (host, handout) for url in requests), requests
    page.goto((ROOT / "teach.html").as_uri())
    assert page.get_by_role("heading", name="Who gets the tail?").is_visible()
    assert requests[-1] == (ROOT / "teach.html").as_uri()
    assert not errors, errors
    page.close()
    print("PASS: mini-lesson, keyboard-accessible notes, one-page answer-free Letter/A4 prints, and all five lab links")


def check_author(browser, photos):
    with tempfile.TemporaryDirectory() as tmp:
        page = browser.new_page(accept_downloads=True, viewport={"width": 320, "height": 820})
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda req: requests.append(req.url))
        page.set_default_timeout(4500)
        page.goto((ROOT / "index.html").as_uri())
        page.locator("#author-link").click()
        assert page.url == (ROOT / "author.html").as_uri()
        assert page.locator("h1").inner_text() == "Draft one exercise"
        assert not page.locator("#proposal-guide").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if photos:
            page.screenshot(path=str(photos / "author-320.png"), full_page=True)

        page.locator('button[type="submit"]').click()
        assert page.locator("#errors").is_visible()
        assert page.locator("#download").is_disabled()
        page.locator('#error-list a[href="#slug"]').click()
        assert page.evaluate("document.activeElement.id") == "slug"
        page.locator("#sample").click()
        assert page.locator("#sample-note").is_visible()
        page.locator("#slug").fill("offset-window")
        page.locator('button[type="submit"]').click()
        assert "already used" in page.locator("#errors").inner_text()

        page.locator("#slug").fill("draft-author-regression")
        page.locator("#title").fill('<img src="https://network-must-not-be-used.test/x">')
        page.locator("#add-step").click()
        assert "trace step" in page.locator("#trace-fields button").last.get_attribute("aria-label").lower()
        page.locator("#trace-fields button").last.click()
        page.locator('button[type="submit"]').click()
        assert page.locator("#preview").is_visible()
        guide = page.locator("#proposal-guide")
        assert guide.is_visible()
        assert guide.get_attribute("href") == "https://github.com/OxygenPops/laneproof/tree/main/proposals"
        assert guide.get_attribute("target") == "_blank"
        assert "noopener" in guide.get_attribute("rel").split()
        assert page.locator("#preview-title").inner_text() == '<img src="https://network-must-not-be-used.test/x">'
        assert page.locator("#preview img").count() == 0
        page.locator("#preview-choices button").nth(1).click()
        assert "Not quite" in page.locator("#preview-feedback").inner_text()

        def exported(control):
            with page.expect_download() as event:
                page.locator(control).click()
            assert event.value.suggested_filename == "draft-author-regression.json"
            path = Path(tmp) / event.value.suggested_filename
            event.value.save_as(path)
            [accepted] = lp.load_proposals(lp.load_deck(), Path(tmp))
            return accepted

        exact = exported("#download-reviewed")
        assert exact["stdout"] == "9 7"
        assert exact["choices"][exact["answer"]-1][0] == "9 7"
        page.locator("#reasoning").check()
        assert page.locator("#download").is_disabled()
        assert not page.locator("#preview").is_visible()
        page.locator('button[type="submit"]').click()
        assert exported("#download")["stdout"] is None
        old_solution = page.locator("#solution").input_value()
        page.locator("#solution").fill("a" * (lp.PROPOSAL_MAX_BYTES + 1))
        page.locator('button[type="submit"]').click()
        assert "at most 64 KiB" in page.locator("#errors").inner_text()
        assert page.locator("#download").is_disabled()
        assert not guide.is_visible()
        page.locator("#solution").fill(old_solution)
        page.locator('button[type="submit"]').click()
        assert guide.is_visible()
        page.set_viewport_size({"width": 1280, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if photos:
            page.evaluate("scrollTo(0,0)")
            page.screenshot(path=str(photos / "author-1280.png"), full_page=True)
        assert not errors, errors
        assert not [url for url in requests if not url.startswith("file:")], requests
        page.close()
    print("PASS: author entry point, safe preview, submission guidance and two downloads accepted by proposal validation")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screenshots", type=Path, help="existing folder for optional screenshots")
    p.add_argument("--chromium", default=shutil.which("chromium"))
    options = p.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=options.chromium)
        for viewport in [(390, 844), (1280, 900)]:
            check(browser, *viewport, options.screenshots)
        check_routes(browser)
        check_schedule_links(browser)
        check_prediction(browser, options.screenshots)
        check_preview(browser)
        check_teach(browser, options.screenshots)
        check_author(browser, options.screenshots)
        browser.close()
