"""The viewer app (#82, app/) in a real headless Chromium, served by `gen app serve` with test data.

Needs the built app (cd app && npm ci && npm run build): skipped without it, unless IMAGEGEN_REQUIRE_APP=1
(CI builds it first). Same Playwright/Chromium rules as test_contact_sheet_browser.py.
"""
import os
import threading

import pytest

import appserve
from test_appserve import world  # noqa: F401 - the shared project/character/runs fixture
from test_contact_sheet_browser import browser  # noqa: F401 - the shared module-scoped fixture


def _built() -> bool:
    if (appserve.APP_DIR / "index.html").is_file():
        return True
    if os.environ.get("IMAGEGEN_REQUIRE_APP") == "1":
        pytest.fail("app/build missing: cd app && npm ci && npm run build")
    return False


pytestmark = pytest.mark.skipif(not _built(), reason="app not built (cd app && npm ci && npm run build)")


@pytest.fixture
def app(browser, world):  # noqa: F811
    srv = appserve.make_server(0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    base = f"http://127.0.0.1:{srv.server_port}"

    def go(path="/"):
        page.goto(base + path)
        page.wait_for_load_state("networkidle")
        page.evaluate("document.querySelectorAll('img').forEach(i => { i.loading = 'eager'; })")
        page.wait_for_function("[...document.images].every(i => i.complete)")
        return page

    yield go, page, errors
    page.close()
    srv.shutdown()
    srv.server_close()


def images_ok(page) -> bool:
    return page.evaluate("[...document.images].every(i => i.naturalWidth > 0)")


def test_home(app):
    go, page, errors = app
    go("/")
    assert "latest wallpaper" in page.locator(".hero").inner_text().lower()
    assert "synthwave beach" in page.locator(".hero").inner_text()
    assert "1 project · 1 character · 4 runs · 8 images" in page.locator(".stats").inner_text()
    tile = page.locator("a.tile[href='/projects/walls']")
    assert "Walls" in tile.inner_text() and "converge" in tile.inner_text().lower()
    assert "1 picked" in tile.inner_text()
    assert page.locator("a.tile[href='/characters/tulu']").count() == 1
    assert images_ok(page)
    assert not errors, errors


def test_project_board_filters_and_lightbox(app):
    go, page, errors = app
    go("/")
    page.locator("a.tile[href='/projects/walls']").click()
    page.wait_for_url("**/projects/walls")
    page.wait_for_selector("article.pass")
    assert page.locator("h1").inner_text() == "Walls v3"
    assert page.locator("article.pass header strong").all_inner_texts() == ["Pass 2", "Pass 1"]
    assert page.locator(".cell").count() == 3  # 1:2 is a reject: hidden
    assert "the light!" in page.locator(".cell.pick").inner_text()
    page.get_by_role("button", name="Picks 1").click()
    assert page.locator(".cell").count() == 1
    page.get_by_role("button", name="All").click()
    page.get_by_label("hide rejects").uncheck()
    assert page.locator(".cell").count() == 4
    assert "go warmer" in page.locator("aside").inner_text()
    assert "hero" in page.locator("figcaption").all_inner_texts()[-1]

    page.locator(".cell.pick button.thumb").click()
    lb = page.locator(".lb")
    assert lb.is_visible() and "2:1 · pick" in lb.inner_text() and "1 / 4" in lb.inner_text()
    page.keyboard.press("ArrowRight")
    assert "2 / 4" in lb.inner_text()
    page.keyboard.press("Escape")
    assert page.locator(".lb").count() == 0
    assert not errors, errors


def test_rate_from_the_board(app):
    """#136: the buttons under an image rate it, the pick count moves, and board.json (what the dataset reads) agrees."""
    import boards
    import projects
    go, page, errors = app
    go("/projects/walls")
    page.wait_for_selector("article.pass")
    assert "1 picked" in page.locator(".picks").inner_text()
    cell = page.locator(".cell", has=page.locator("img[alt='2:2']"))
    cell.get_by_role("button", name="Pick", exact=True).click()
    page.wait_for_function("document.querySelector('.picks').innerText.includes('2 picked')")
    assert cell.get_by_role("button", name="Pick", exact=True).get_attribute("aria-pressed") == "true"
    key = boards.resolve(projects.load("walls"), "2:2")[0]
    for _ in range(100):  # the click shows at once; the save lands a moment later
        if boards.load("walls")["images"].get(key, {}).get("rating") == "pick":
            break
        page.wait_for_timeout(50)
    assert boards.load("walls")["images"][key]["rating"] == "pick"
    cell.get_by_role("button", name="Pick", exact=True).click()  # again: clears
    page.wait_for_function("document.querySelector('.picks').innerText.includes('1 picked')")
    for _ in range(100):  # the click shows at once; the save lands a moment later
        if key not in boards.load("walls")["images"]:
            break
        page.wait_for_timeout(50)
    assert key not in boards.load("walls")["images"]
    assert not errors, errors


def test_character_links_to_its_board(app):
    go, page, errors = app
    go("/characters/tulu")
    assert "1 picked" in page.locator("a.chip[href='/projects/walls']").inner_text()


def test_character(app):
    go, page, errors = app
    go("/characters/tulu")
    assert page.locator("h1").inner_text() == "lil tulu v2"
    assert "chibi cthulhu" in page.locator(".info").inner_text()
    assert page.locator(".stages li.now").inner_text().lower() == "converge"
    assert page.locator(".timeline > li").count() == 2
    assert page.locator("a[href='/projects/walls']").count() == 2  # the project name and its pick-count chip
    assert images_ok(page)
    assert not errors, errors


def test_wallpapers(app):
    go, page, errors = app
    go("/wallpapers")
    assert page.locator(".wall").count() == 2
    assert "daily" in page.locator(".wall").first.inner_text().lower()
    log = page.locator(".log li")
    assert log.count() == 2 and "ok" in log.first.inner_text() and "failed" in log.nth(1).inner_text()
    page.locator(".wall").first.click()
    assert "with a boombox" in page.locator(".lb").inner_text()
    page.get_by_role("link", name="Details").click()
    page.wait_for_url("**/runs/2026-11-17/*")
    assert "daily wallpaper" in page.locator(".chips").inner_text()
    assert not errors, errors


def test_project_and_character_filters_live_in_the_url(app):
    import characters
    import projects

    projects.new("icons", "Icons", "OS theme icons", prompt="flat icon")
    characters.new("tapio", "Tapio", description="deadpan tapir")
    go, page, errors = app
    go("/projects")
    assert page.locator("a.tile").count() == 2
    page.get_by_label("Search").fill("theme")
    page.wait_for_url("**/projects?q=theme")
    page.wait_for_function("document.querySelectorAll('a.tile').length === 1")
    assert "Icons" in page.locator("a.tile").inner_text()
    assert "theme" in page.locator(".active-chip").inner_text()
    page.reload()  # the URL restores the same view
    page.wait_for_selector("a.tile")
    assert page.locator("a.tile").count() == 1
    assert page.get_by_label("Search").input_value() == "theme"
    page.get_by_role("button", name="Remove filter").click()
    page.wait_for_function("document.querySelectorAll('a.tile').length === 2")
    page.get_by_role("button", name="tulu 1").click()  # cast filter, with its count
    page.wait_for_url("**/projects?cast=tulu")
    assert page.locator("a.tile").count() == 1 and "Walls" in page.locator("a.tile").inner_text()
    page.get_by_role("button", name="Has stale assets 0").click()
    page.wait_for_function("document.querySelectorAll('a.tile').length === 0")
    assert "No projects match" in page.locator(".empty").inner_text()
    page.get_by_role("button", name="Clear filters").click()
    page.wait_for_function("document.querySelectorAll('a.tile').length === 2")
    assert page.url.endswith("/projects")

    go("/characters?stage=converge")
    assert page.locator("a.tile").count() == 1 and "tulu" in page.locator("a.tile").inner_text().lower()
    page.get_by_role("button", name="Clear all").click()
    page.wait_for_function("document.querySelectorAll('a.tile').length === 2")
    page.get_by_role("button", name="walls 1").click()  # project filter
    page.wait_for_url("**/characters?project=walls")
    assert page.locator("a.tile").count() == 1
    assert not errors, errors


def test_runs_search_and_detail(app):
    go, page, errors = app
    go("/runs")
    assert page.locator("article.run").count() == 4
    page.get_by_label("Search").fill("fox")
    page.wait_for_url("**/runs?q=fox")
    page.wait_for_function("document.querySelectorAll('article.run').length === 1")
    page.locator("article.run a.label").click()
    page.wait_for_url("**/runs/2026-11-01/090000-draft-a-red-fox")
    page.wait_for_selector("dl")
    assert "width" in page.locator("dl").inner_text()
    assert page.locator("figure").count() == 2
    assert not errors, errors


def test_unknown_project_shows_the_error(app):
    go, page, errors = app
    go("/projects/nope")
    assert "404" in page.locator("h1").inner_text()
    assert "not found" in page.locator(".empty").inner_text()
    errors[:] = [e for e in errors if "404" not in e]  # the failed fetch itself is logged by Chromium
    assert not errors, errors


def test_installable(app):
    go, page, errors = app
    go("/")
    assert page.evaluate("fetch('/manifest.webmanifest').then(r => r.json()).then(m => m.display)") == "standalone"
    assert page.evaluate("navigator.serviceWorker.ready.then(r => !!r.active)")
    assert not errors, errors


def test_prompts_page(app):
    go, page, errors = app
    go("/prompts")
    text = page.locator("main").inner_text()
    for part in ("Daily wallpaper", "Themes", "Props", "Styles", "Presets", "Daily templates", "Character stages",
                 "chibi cthulhu", "misty fjord, warm light", "synthwave"):
        assert part in text, part
    assert page.locator("a[href='/characters/tulu']").count() == 1
    assert page.locator("a[href='/projects/walls']").count() == 1
    # the filter narrows themes, props and styles, and clears again
    n = page.locator("#themes li").count()
    page.fill("input[type=search]", "heist")
    assert 0 < page.locator("#themes li").count() < n
    assert page.locator("#styles .panel").count() == 0
    page.fill("input[type=search]", "")
    assert page.locator("#themes li").count() == n
    # the nav has a Prompts link
    assert page.locator("nav a[href='/prompts']").count() == 1
    assert errors == []


def test_lightbox_zoom_and_pan(app, make_image):
    go, page, errors = app
    # The fixture runs are 64x48, too small to pan once zoomed: serve a 4:3 picture for every image.
    big = str(make_image("big.png", size=(1600, 1200)))
    page.route("**/files/**", lambda route: route.fulfill(path=big, content_type="image/png"))
    go("/wallpapers")
    page.locator(".wall").first.click()
    lb = page.locator(".lb")
    img = lb.locator(".stage img")
    zoom = lb.locator(".zoom-level")
    assert zoom.inner_text() == "Fit"
    box = img.bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    page.mouse.move(cx, cy)
    page.mouse.wheel(0, -300)  # wheel up = zoom in, around the cursor
    assert zoom.inner_text() != "Fit"
    zoomed = img.get_attribute("style")
    assert "scale(1)" not in zoomed

    page.mouse.move(cx, cy)
    page.mouse.down()
    page.mouse.move(cx - 60, cy - 40, steps=5)
    page.mouse.up()
    panned = img.get_attribute("style")
    assert panned != zoomed and "translate(0px, 0px)" not in panned

    page.keyboard.press("0")  # back to fit
    assert zoom.inner_text() == "Fit"
    assert "scale(1)" in img.get_attribute("style")

    page.keyboard.press("+")
    assert zoom.inner_text() != "Fit"
    page.get_by_role("button", name="Zoom out (-)").click()
    page.get_by_role("button", name="Zoom out (-)").click()
    assert zoom.inner_text() == "Fit"

    page.locator(".stage").click(position={"x": 4, "y": 4})  # empty stage closes
    assert page.locator(".lb").count() == 0
    assert not errors, errors


def test_lightbox_fits_a_tall_image_vertically(app, make_image):
    go, page, errors = app
    tall = str(make_image("tall.png", size=(600, 1800)))
    page.route("**/files/**", lambda route: route.fulfill(path=tall, content_type="image/png"))
    go("/wallpapers")
    page.locator(".wall").first.click()
    box = page.locator(".lb .stage img").bounding_box()
    stage = page.locator(".lb .stage").bounding_box()
    assert box["height"] <= stage["height"] + 1 and box["width"] < 400  # fits the height, not the natural 1800px
    assert box["y"] >= stage["y"] - 1
    assert not errors, errors


def test_review_mode_keys_and_compare(app):
    """#138: the viewer rates with 1/2/3, moves on after a rating, shift+arrows compare."""
    import boards
    import projects
    go, page, errors = app
    go("/projects/walls")
    page.wait_for_selector("article.pass")
    page.get_by_role("button", name="Review images").click()
    lb = page.locator(".lb")
    assert lb.is_visible() and "unrated" in lb.inner_text().lower()
    first = lb.locator("strong").inner_text()
    page.keyboard.press("1")  # pick, then on to the next image
    assert lb.locator("strong").inner_text() != first
    page.keyboard.press("3")  # reject that one
    page.keyboard.press("ArrowLeft")
    assert "pick" in lb.locator(".mark").inner_text().lower()
    assert lb.locator(".stage img").count() == 1
    page.keyboard.press("Shift+ArrowRight")  # compare with the neighbour
    assert lb.locator(".stage.compare img").count() == 2
    assert lb.locator("figure.active").count() == 1 and lb.locator("figure").nth(0).get_attribute("class").endswith("active")
    left = lb.locator("figure figcaption").nth(0).inner_text()
    page.keyboard.press("ArrowRight")  # arrows only switch which of the two is rated
    assert lb.locator("figure").nth(1).get_attribute("class").endswith("active")
    assert lb.locator("figure figcaption").nth(0).inner_text() == left  # nothing moved on
    page.keyboard.press("2")  # maybe on the right image; no advance while comparing
    assert "maybe" in lb.locator("figure figcaption").nth(1).inner_text().lower()
    assert lb.locator(".stage.compare img").count() == 2
    page.keyboard.press("Escape")  # leaves compare, viewer stays
    assert lb.is_visible() and lb.locator(".stage.compare").count() == 0
    page.keyboard.press("Escape")
    assert page.locator(".lb").count() == 0
    proj = projects.load("walls")
    ratings = [e.get("rating") for e in boards.load("walls")["images"].values()]
    for _ in range(100):  # saves land a moment after the keys
        ratings = [e.get("rating") for e in boards.load("walls")["images"].values()]
        if ratings.count("pick") >= 2 and ratings.count("reject") >= 2:
            break
        page.wait_for_timeout(50)
    assert ratings.count("pick") >= 2 and ratings.count("reject") >= 2, ratings
    assert not errors, errors


def test_live_page_and_banner(app, comfy, out_dir):
    import json
    import time

    import livestate
    go, page, errors = app
    go("/live")
    page.wait_for_selector("text=Nothing rendering")
    assert page.locator("a.bar").count() == 0  # no banner while idle
    live = out_dir / livestate.DIR
    live.mkdir(parents=True, exist_ok=True)
    (live / "r.json").write_text(json.dumps({
        "pid": os.getpid(), "updated": time.time() + 3600, "started": time.time() - 5, "run": "2026-12-13/120000-klein-x",
        "preset": "klein", "mode": "", "prompt": "a live fox", "count": 4, "done": 1, "stage": "sample",
        "step": 3, "steps": 8, "stage_order": []}))
    page.wait_for_selector("section.run", timeout=15000)
    assert "image 2 of 4" in page.locator("section.run p").first.inner_text().lower()
    assert "sample step 3/8" in page.locator("section.run p").first.inner_text()
    page.wait_for_selector("a.bar")
    assert "klein" in page.locator("a.bar").inner_text()
    (live / "r.json").unlink()
    page.wait_for_selector("text=Just ended", timeout=15000)
    assert not errors, errors
