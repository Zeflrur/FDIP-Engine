#!/usr/bin/env python3
# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Regenerates the README images in docs/images/ from the real running apps.

This is a DEVELOPER tool, not part of FDIP itself (FDIP stays zero-dependency). It needs:

    pip install playwright pillow
    python3 -m playwright install chromium

Usage:   python3 tools/make_screenshots.py            (writes docs/images/*.png and replay.gif)

The sweeps are deterministic, so running it twice produces the same pictures. Re-run it
(and commit the images) whenever the interface changes noticeably.
"""
import io
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images")
VIEWPORT = {"width": 1280, "height": 800}


def need(module, hint):
    try:
        return __import__(module, fromlist=["*"])
    except ImportError:
        sys.exit(f"Missing '{module}'. {hint}")


def start_server(script, *args):
    env = dict(os.environ, FDIP_NO_BROWSER="1")
    proc = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, script), *args], cwd=ROOT, env=env,
                            stdout=subprocess.PIPE, text=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        line = proc.stdout.readline()
        m = re.search(r"http://127\.0\.0\.1:\d+", line or "")
        if m:
            return proc, m.group(0)
    proc.kill()
    sys.exit(f"{script} did not start")


def stop(proc):
    proc.terminate()
    proc.wait(timeout=5)
    proc.stdout.close()


def save_png(Image, png_bytes, name):
    """Quantise to a small palette: the dark UI compresses very well and the repo stays light."""
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    im = im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    path = os.path.join(OUT, name)
    im.save(path, optimize=True)
    print(f"  {name}: {os.path.getsize(path) // 1024} KB")


def run_sweep(pg, shape="circle", units=40, viewports=2):
    pg.select_option("#shapeSelect", shape)
    pg.fill("#viewportCountNum", str(viewports))
    pg.fill("#targetNNum", str(units))
    pg.fill("#innerRNum", "16")
    pg.click("#toggleRunBtn")
    for _ in range(120):
        pg.wait_for_timeout(500)
        done = pg.evaluate("""() => { const w = FDIP.getLeader && FDIP.getLeader();
          return !!(w && w.units && w.units.length) && document.getElementById('toggleRunBtn').textContent.includes('Start'); }""")
        if done:
            pg.wait_for_timeout(400)
            return
    sys.exit("sweep did not finish")


def main():
    pw = need("playwright.sync_api", "pip install playwright pillow && python3 -m playwright install chromium")
    pil = need("PIL.Image", "pip install pillow")
    Image = pil
    os.makedirs(OUT, exist_ok=True)

    host, host_url = start_server("fdip_host.py", "0")
    sandbox, sandbox_url = start_server("fdip_sandbox.py")
    launcher, launcher_url = start_server("fdip_launcher.py")
    try:
        with pw.sync_playwright() as p:
            browser = p.chromium.launch()
            print("Capturing:")

            # 1. The main app after a sweep (two viewports racing, leader highlighted)
            pg = browser.new_page(viewport=VIEWPORT)
            pg.goto(host_url)
            pg.wait_for_timeout(1500)
            run_sweep(pg, "circle", 40, 2)
            save_png(Image, pg.screenshot(), "host-sweep.png")

            # 2. Results + analysis + slow-motion replay, circle container
            pg.click("button:has-text('View Test Results')")
            pg.wait_for_timeout(900)
            pg.click("#step2cModalResetBtn")
            pg.click("#step2cModalStepBtn")
            pg.click("#step2cModalStepBtn")
            pg.wait_for_timeout(300)
            save_png(Image, pg.screenshot(), "results-circle.png")
            pg.close()

            # 3. Same for a hexagon container, plus the replay animation
            pg = browser.new_page(viewport=VIEWPORT)
            pg.goto(host_url)
            pg.wait_for_timeout(1500)
            run_sweep(pg, "hexagon", 30, 1)
            pg.click("button:has-text('View Test Results')")
            pg.wait_for_timeout(900)
            pg.evaluate("document.getElementById('step2cModalScrub').value = 3; document.getElementById('step2cModalScrub').dispatchEvent(new Event('input'))")
            pg.wait_for_timeout(300)
            save_png(Image, pg.screenshot(), "results-hexagon.png")

            primary = pg.evaluate("() => FDIP.getLeader().units.filter(u => (u.gen || 0) === 0).length")
            total = pg.evaluate("() => FDIP.getLeader().units.length")
            canvas = pg.query_selector("#step2aCanvas")
            frames, durations = [], []
            for count in list(range(1, primary + 1)) + [total]:
                pg.evaluate(f"""() => {{ const s = document.getElementById('step2cModalScrub');
                  s.value = {count}; s.dispatchEvent(new Event('input')); }}""")
                pg.wait_for_timeout(40)
                im = Image.open(io.BytesIO(canvas.screenshot())).convert("RGB").resize((340, 340), Image.LANCZOS)
                frames.append(im.quantize(colors=48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
                durations.append(130)
            durations[-1] = 2200                                  # hold the finished layout
            gif = os.path.join(OUT, "replay.gif")
            frames[0].save(gif, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
            print(f"  replay.gif: {os.path.getsize(gif) // 1024} KB ({len(frames)} frames)")
            pg.close()

            # 4. Control Center
            pg = browser.new_page(viewport=VIEWPORT)
            pg.goto(launcher_url)
            pg.wait_for_timeout(1800)
            save_png(Image, pg.screenshot(), "launcher.png")
            pg.close()

            # 5. Sandbox validating a plugin
            pg = browser.new_page(viewport=VIEWPORT)
            pg.goto(sandbox_url)
            pg.wait_for_timeout(1200)
            with open(os.path.join(ROOT, "plugins", "step3_series.js"), encoding="utf-8") as f:
                pg.fill("#codeArea", f.read())
            pg.click("#testBtn")
            pg.wait_for_timeout(700)
            save_png(Image, pg.screenshot(), "sandbox.png")
            pg.close()

            browser.close()
    finally:
        for proc in (host, sandbox, launcher):
            stop(proc)
    print(f"Done. Images are in {os.path.relpath(OUT, ROOT)}/")


if __name__ == "__main__":
    main()
