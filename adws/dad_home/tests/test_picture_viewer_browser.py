"""Browser coverage. Run with Playwright and its Chromium browser available."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from dad_home.tests import test_images

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "Playwright is required for browser checks")
class PictureViewerBrowserTest(unittest.TestCase):
    def test_dashboard_navigation_folder_links_and_mobile_controls(self):
        # Reuse the isolated Dad Home HTTP fixture without collecting its tests here.
        fixture = test_images.ImagesHttpTest("test_viewer_page_tab_and_catalog")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        equipment = fixture.images / "church_audio_equipment"
        first = equipment / "Speaker_1"
        second = equipment / "Speaker_2 & stand"
        first.mkdir(parents=True)
        second.mkdir()
        (first / "Photo 10.png").write_bytes(test_images.PNG)
        (first / "Photo 2.png").write_bytes(test_images.PNG)
        base = f"http://localhost:{fixture.port}"
        direct = f"{base}/picture_viewer.html?folder=church_audio_equipment%2FSpeaker_2%20%26%20stand"

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
            page.goto(base)
            tabs = page.locator("#tabs")
            expect(tabs.get_by_role("link", name="Currently Working On")).to_have_attribute("href", "/current-note")
            tabs.get_by_role("link", name="Picture Viewer").click()
            expect(page.locator("#position")).to_have_text("1 of 2")
            expect(page.locator("#filename")).to_have_text("Photo 2.png")
            page.wait_for_function("document.querySelector('#photo').naturalWidth > 0")
            self.assertEqual(page.locator("#photo").evaluate("(image) => getComputedStyle(image).objectFit"), "contain")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth === innerWidth"))

            page.get_by_role("button", name="Next image").tap()
            expect(page.locator("#position")).to_have_text("2 of 2")
            expect(page.locator("#filename")).to_have_text("Photo 10.png")
            page.keyboard.press("ArrowLeft")
            expect(page.locator("#position")).to_have_text("1 of 2")
            page.locator("#stage").evaluate("""stage => {
              const point = (x) => new Touch({identifier: 1, target: stage, clientX: x, clientY: 100});
              stage.dispatchEvent(new TouchEvent("touchstart", {touches: [point(250)]}));
              stage.dispatchEvent(new TouchEvent("touchend", {changedTouches: [point(110)]}));
            }""")
            expect(page.locator("#position")).to_have_text("2 of 2")
            page.get_by_role("button", name="Previous image").click()
            expect(page.locator("#position")).to_have_text("1 of 2")

            folder = page.get_by_label("Equipment folder")
            folder.select_option(label="Speaker 2 & stand")
            self.assertIn("folder=church_audio_equipment%2FSpeaker_2+%26+stand", page.url)
            expect(page.locator("#status")).to_have_text("This folder has no pictures.")
            expect(page.locator("#photo")).to_be_hidden()
            page.go_back()
            expect(page.locator("#position")).to_have_text("1 of 2")
            page.goto(direct)
            expect(folder).to_have_value("church_audio_equipment/Speaker_2 & stand")
            expect(page.locator("#position")).to_have_text("0 of 0")
            (second / "Other.png").write_bytes(test_images.PNG)
            expect(page.locator("#filename")).to_have_text("Other.png", timeout=8000)
            expect(page.locator("#position")).to_have_text("1 of 1")
            self.assertEqual(page.url, direct)
            page.goto(f"{base}/picture_viewer.html?folder=..%2F..%2F")
            expect(page.locator("#status")).to_contain_text("folder was not found")
            expect(page.locator("#photo")).to_be_hidden()

            bad = second / "Broken.png"
            bad.write_bytes(test_images.PNG[:12])
            page.goto(direct)
            expect(page.locator("#status")).to_have_text("This picture could not be opened.")
            expect(page.locator("#photo")).to_be_hidden()
            browser.close()


    def test_local_voice_command_updates_already_open_viewer(self):
        fixture = test_images.ImagesHttpTest("test_viewer_page_tab_and_catalog")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        equipment = fixture.images / "church_audio_equipment"
        for folder_name, images in {
            "Peavey_115-TF_Speaker_1": ["Same.png"],
            "Peavey_115-TF_Speaker_2": ["Same.png"],
            "Peavey_Q215F_Equalizer": ["EQ1.png", "EQ2.png"],
            "Empty_Mixer": [],
        }.items():
            folder = equipment / folder_name
            folder.mkdir(parents=True)
            for name in images:
                (folder / name).write_bytes(test_images.PNG)

        state = fixture.home / "picture-viewer"
        env = dict(os.environ, DAD_HOME_IMAGE_ROOT=str(fixture.images), DAD_HOME_VIEWER_STATE_DIR=str(state))

        def command(action, equipment=None):
            request = {"action": action}
            if equipment is not None:
                request["equipment"] = equipment
            result = subprocess.run([sys.executable, "-m", "dad_home.viewer_control"],
                                    input=json.dumps(request), text=True, capture_output=True,
                                    env=env, cwd=Path(__file__).resolve().parents[2], timeout=5)
            self.assertIn(result.returncode, (0, 2), result.stderr)
            return json.loads(result.stdout)

        base = f"http://localhost:{fixture.port}"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.goto(base + "/picture_viewer.html")
            expect(page.locator("#position")).to_have_text("0 of 0")
            page.evaluate("window.sameViewerDocument = true")
            eq = command("select", "Peavey Q215F")
            self.assertEqual((eq["status"], eq["image_count"], eq["image_number"]), ("ok", 2, 1))
            expect(page.locator("#filename")).to_have_text("EQ1.png", timeout=8000)
            self.assertEqual(command("next")["image_number"], 2)
            expect(page.locator("#filename")).to_have_text("EQ2.png", timeout=8000)
            self.assertEqual(command("previous")["image_number"], 1)
            expect(page.locator("#filename")).to_have_text("EQ1.png", timeout=8000)

            prior = (state / "selection.json").read_bytes()
            ambiguous = command("select", "Peavey")
            self.assertEqual(ambiguous["status"], "ambiguous")
            self.assertGreater(len(ambiguous["options"]), 1)
            self.assertEqual(command("select", "../../etc")["status"], "not_found")
            self.assertEqual(command("select", "x; touch /tmp/x")["status"], "invalid_request")
            self.assertEqual((state / "selection.json").read_bytes(), prior)
            self.assertEqual(state.stat().st_mode & 0o777, 0o700)
            self.assertEqual((state / "selection.json").stat().st_mode & 0o777, 0o600)
            self.assertEqual(fixture.request("/dad/api/picture-viewer", method="POST",
                                             **{"X-Dad-Home": "1"})[0], 404)

            group = command("select", "Peavey speakers")
            self.assertEqual(group["image_count"], 2)
            expect(page.locator("#filename")).to_contain_text("Speaker 1 · Same.png", timeout=8000)
            result = command("next")
            expect(page.locator("#filename")).to_contain_text("Speaker 2 · Same.png", timeout=8000)
            page.wait_for_function("document.querySelector('#photo').naturalWidth > 0")
            self.assertIn("Speaker_2", page.locator("#photo").get_attribute("src"))
            link = urlsplit(result["viewer_url"])
            linked = browser.new_page()
            linked.goto(f"{base}{link.path}?{link.query}")
            expect(linked.locator("#filename")).to_contain_text("Speaker 2 · Same.png")
            linked.close()

            page.get_by_role("button", name="Previous image").click()
            expect(page.locator("#filename")).to_contain_text("Speaker 1 · Same.png")
            second = command("select", "speaker 2")
            self.assertEqual(second["id"], "church_audio_equipment/Peavey_115-TF_Speaker_2")
            expect(page.locator("#folder")).to_have_value(second["id"], timeout=8000)
            self.assertEqual(command("select", second["id"])["id"], second["id"])
            empty = command("select", "Empty Mixer")
            self.assertEqual((empty["status"], empty["image_count"]), ("no_images", 0))
            expect(page.locator("#status")).to_have_text("This folder has no pictures.", timeout=8000)
            self.assertTrue(page.evaluate("window.sameViewerDocument"))
            self.assertEqual(page.url, base + "/picture_viewer.html")
            browser.close()
