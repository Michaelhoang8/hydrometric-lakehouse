"""Draws on the river page on a desktop and a phone. FILM=file.webp also saves a short film of it."""

import io
import math
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).parent / "index.html").resolve().as_uri()


def draw(page, bend, shot):
    box = page.locator("#chart .hole").bounding_box()
    steps = 24
    for i in range(steps + 1):
        t = i / steps
        x = box["x"] + 3 + t * (box["width"] - 6)
        y = box["y"] + box["height"] * (0.62 - bend * math.sin(t * math.pi))
        page.mouse.move(x, y)
        if i == 0:
            page.mouse.down()
        if i % 3 == 0:
            shot(110)
    page.mouse.up()


def play(page, shot):
    shot(1500)
    page.evaluate("scrollTo(0, document.querySelector('#name').offsetTop - 16)")
    shot(1100)
    for bend in (0.22, 0.12):
        draw(page, bend, shot)
        shot(500)
        page.locator("#check").click()
        shot(3000)
        assert "was off by" in page.locator("#say").inner_text()
        page.locator("#next").click()
        page.evaluate("scrollTo(0, document.querySelector('#name').offsetTop - 16)")
        shot(600)
    page.evaluate("scrollTo(0, document.querySelectorAll('section')[1].offsetTop)")
    for days in (3, 14, 60):
        page.locator(f"#lengths [data-days='{days}']").click()
        shot(1200)
    page.evaluate("scrollTo(0, document.querySelectorAll('section')[2].offsetTop)")
    shot(2600)


def main():
    film = os.environ.get("FILM")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in ((1280, 900), (390, 844)):
            page = browser.new_page(
                viewport={"width": width, "height": height}, accept_downloads=True
            )
            errors, frames = [], []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto(PAGE)
            page.evaluate("document.fonts.ready")

            def shot(ms, page=page, frames=frames, on=film and width == 1280):
                if on:
                    frames.append((page.screenshot(), ms))

            play(page, shot)
            page.locator("#chart").focus()
            page.keyboard.press("ArrowRight")
            page.keyboard.press("ArrowUp")
            assert page.locator("#check").is_enabled()
            assert page.locator("#fixes li").count() == 2
            with page.expect_download() as event:
                page.locator("#save").click()
            rows = Path(event.value.path()).read_text(encoding="utf-8-sig").splitlines()
            assert sum(r.endswith("straight line") for r in rows) == 3
            assert sum(r.endswith("copied the neighbour") for r in rows) == 10
            page.locator("#mine").fill("4\n\n6\n7")
            assert "straight line" in page.locator("#fixes").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert not errors, errors
            if frames:
                from PIL import Image

                pictures = [
                    Image.open(io.BytesIO(f)).convert("RGB").resize((960, 675), Image.LANCZOS)
                    for f, _ in frames
                ]
                pictures[0].save(
                    film,
                    save_all=True,
                    append_images=pictures[1:],
                    duration=[ms for _, ms in frames],
                    loop=0,
                    quality=72,
                    method=6,
                )
            page.close()
        browser.close()
    print("river page works on a desktop and a phone")


if __name__ == "__main__":
    main()
