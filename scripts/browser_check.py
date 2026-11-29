"""Actual Chromium interactions, screenshots and optional video; owns its server."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lakehouse.serve import server
from lakehouse.source import ROOT, save_json
from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    http = server(0)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    checks = []
    errors = []
    screenshots = ROOT / "docs/screenshots"
    recordings = ROOT / "docs/recordings"
    screenshots.mkdir(parents=True, exist_ok=True)
    recordings.mkdir(parents=True, exist_ok=True)
    cache = ROOT / ".cache/video"
    cache.mkdir(parents=True, exist_ok=True)

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def shot(page, name):
        if args.capture:
            page.wait_for_timeout(800)  # Deliberate recording pace, not readiness detection.
            page.screenshot(path=str(screenshots / name), full_page=True)
            page.wait_for_timeout(1500)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            options = {"viewport": {"width": 1500, "height": 1080}, "reduced_motion": "reduce"}
            if args.capture:
                options["record_video_dir"] = str(cache)
                options["record_video_size"] = {"width": 1500, "height": 1080}
            context = browser.new_context(**options)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{http.server_port}")
            page.wait_for_selector("#flow-chart svg")
            check(
                "default station is Bow River at Calgary",
                page.locator("#station-id").inner_text() == "05BH004",
            )
            check("all 390 stations available", page.locator(".station").count() == 390)
            check("five years of coverage", page.locator(".coverage-row").count() == 6)
            check(
                "all default daily observations reported",
                "1,827" in page.locator("#record-stats").inner_text(),
            )
            check(
                "flag markers are actual plotted points",
                page.locator("#flow-chart circle").count() > 100,
            )
            shot(page, "bow-river-record.png")
            page.locator("#show-flags").uncheck()
            check(
                "flag toggle removes only markers",
                page.locator("#flow-chart circle").count() == 0
                and page.locator("#flow-chart path").count() == 1,
            )
            page.locator("#show-flags").check()
            page.locator("#year").select_option("2024")
            check(
                "leap-year filter uses 366 days",
                "366" in page.locator("#record-stats").inner_text(),
            )
            check("single-year coverage", page.locator(".coverage-row").count() == 2)
            box = page.locator("#flow-chart").bounding_box()
            page.mouse.move(box["x"] + box["width"] * 0.55, box["y"] + 100)
            check(
                "date cursor shows a real reading",
                "2024-" in page.locator("#chart-reading").inner_text(),
            )
            shot(page, "single-year-detail.png")
            page.locator("#year").select_option("all")
            page.locator("#station-search").fill("05AA004")
            check("station search narrows exact identifier", page.locator(".station").count() == 1)
            page.locator(".station").click()
            expect(page.locator("#station-id")).to_have_text("05AA004")
            check("source gaps remain visible", page.locator(".cell.none").count() > 0)
            check("partial source months visible", page.locator(".cell.partial").count() > 0)
            shot(page, "source-gaps.png")
            page.locator(".readings summary").click()
            check("monthly table has real records", page.locator("#monthly-values tr").count() > 40)
            page.locator("#station-search").fill("no-such-station-xyz")
            check(
                "no-results state",
                "No matching stations" in page.locator("#station-list").inner_text(),
            )
            page.locator("#station-search").fill("")
            page.locator("#gaps-only").check()
            check(
                "gaps filter excludes complete station",
                not page.locator(".station").filter(has_text="05BH004").count(),
            )
            page.get_by_role("button", name="Snapshot review", exact=True).click()
            check("all executed checks displayed", page.locator(".check").count() == 15)
            check(
                "compaction evidence displays actual files",
                "30" in page.locator("#maintenance").inner_text()
                and "19" in page.locator("#maintenance").inner_text(),
            )
            check(
                "controlled fixture is labelled",
                "test fixture" in page.locator(".fixture").inner_text().lower(),
            )
            check(
                "snapshot ids retain exact precision",
                all(
                    isinstance(row["snapshot_id"], str)
                    for row in json.loads(page.locator("#snapshot-json").text_content())
                ),
            )
            shot(page, "snapshot-review.png")
            if args.capture:
                page.locator(".fixture").scroll_into_view_if_needed()
                page.wait_for_timeout(1000)
            page.get_by_role("button", name="Source & method", exact=True).click()
            check(
                "authentic source counts shown",
                "538,300" in page.locator("#source-counts").inner_text(),
            )
            check(
                "licence attribution present",
                "Open Government Licence" in page.locator("#source").inner_text(),
            )
            shot(page, "source-method.png")
            check(
                "desktop has no horizontal overflow",
                page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            )
            video = page.video
            context.close()
            if args.capture and video:
                recorded = Path(video.path())
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-i",
                        str(recorded),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "medium",
                        "-crf",
                        "23",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        str(recordings / "station-and-snapshot-walkthrough.mp4"),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            mobile = browser.new_page(
                viewport={"width": 390, "height": 844},
                reduced_motion="reduce",
                is_mobile=True,
                has_touch=True,
            )
            mobile.on("pageerror", lambda error: errors.append(str(error)))
            mobile.goto(f"http://127.0.0.1:{http.server_port}")
            mobile.wait_for_selector("#flow-chart svg")
            check(
                "mobile has no horizontal overflow",
                mobile.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            )
            check("mobile chart retains data", mobile.locator("#flow-chart path").count() == 1)
            shot(mobile, "mobile-record.png")
            mobile.get_by_role("button", name="Snapshot review", exact=True).click()
            check(
                "mobile evidence has no horizontal overflow",
                mobile.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            )
            shot(mobile, "mobile-evidence.png")
            mobile.close()
            browser.close()
        check("no browser JavaScript errors", not errors)
        save_json(
            ROOT / "reports/browser-checks.json",
            {
                "passed": True,
                "checks": checks,
                "count": len(checks),
                "captured": args.capture,
                "browser": "Chromium via Playwright 1.58.0",
                "errors": errors,
            },
        )
        print(f"Passed {len(checks)} browser checks")
    finally:
        http.shutdown()
        http.server_close()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
