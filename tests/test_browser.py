"""Clicks through the web page in a real browser.

Needs:  pip install -e ".[browser]"  and  playwright install chromium
Skipped automatically when Playwright is not installed.
"""

import threading
from http.server import ThreadingHTTPServer

import pytest

from stegtexthider import webui

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), webui._Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def page(browser, url):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    yield page
    page.close()
    assert errors == []


def hide(page, secret="the secret", password="Testing123"):
    page.fill("#enc-cover", "See you at lunch tomorrow.")
    page.fill("#enc-message", secret)
    page.fill("#enc-password", password)
    page.fill("#enc-confirm", password)
    page.click("#enc-submit")
    page.wait_for_selector("#enc-result-block", state="visible")
    return page.input_value("#enc-result")


def test_hide_download_upload_reveal(page, tmp_path):
    hide(page)
    with page.expect_download() as info:
        page.click("#enc-download")
    saved = tmp_path / "message.txt"
    info.value.save_as(saved)
    page.click("[data-tab=decode]")
    page.set_input_files("#dec-upload", str(saved))
    page.wait_for_function("document.querySelector('#dec-stego').value.length > 0")
    page.fill("#dec-password", "Testing123")
    page.click("#dec-submit")
    page.wait_for_selector("#dec-result-block", state="visible")
    assert page.input_value("#dec-result") == "the secret"


def test_wrong_password_and_missing_fields(page):
    page.click("#enc-submit")
    assert "secret message first" in page.text_content("#enc-status")
    stego = hide(page)
    page.click("[data-tab=decode]")
    page.fill("#dec-stego", stego)
    page.fill("#dec-password", "wrong")
    page.click("#dec-submit")
    page.wait_for_selector("#dec-status.err")
    assert not page.is_visible("#dec-result-block")


@pytest.mark.parametrize("password,confirm,words", [
    ("Testing123", "Testing124", "do not match"),
    ("Testing123", "", "do not match"),
    ("Test123", "Test123", "at least 8 characters"),
    ("Testingabc", "Testingabc", "one digit"),
    ("testing123", "testing123", "one uppercase"),
    ("TESTING123", "TESTING123", "one lowercase"),
])
def test_bad_new_password_is_refused(page, password, confirm, words):
    page.fill("#enc-message", "the secret")
    page.fill("#enc-password", password)
    page.fill("#enc-confirm", confirm)
    page.click("#enc-submit")
    assert words in page.text_content("#enc-status.err")
    assert not page.is_visible("#enc-result-block")


def test_password_rules_and_warning_are_shown(page):
    assert page.is_visible("text=At least 8 characters")
    assert page.is_visible("text=A forgotten password cannot be recovered")


def test_backspace_removes_hidden_characters(page):
    stego = hide(page)
    page.click("[data-tab=check]")
    page.fill("#chk-stego", "Hi" + stego[len("See "):].split("y")[0])
    page.press("#chk-stego", "End")
    page.press("#chk-stego", "Backspace")
    assert page.input_value("#chk-stego") == "H"


def test_check_tab(page):
    stego = hide(page)
    page.click("[data-tab=check]")
    page.fill("#chk-stego", stego)
    page.click("#chk-submit")
    page.wait_for_selector("#chk-status.ok")
    page.fill("#chk-stego", "a\u200bb")
    page.click("#chk-submit")
    page.wait_for_selector("#chk-status.info")
    assert "1 invisible" in page.text_content("#chk-status")


def test_show_password(page):
    page.click("[data-target=enc-password]")
    assert page.get_attribute("#enc-password", "type") == "text"


def test_fits_a_phone_screen(page):
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
