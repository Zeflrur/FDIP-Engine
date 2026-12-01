# Copyright (c) 2026 Zeflrur. Licensed under the GNU Affero General Public License v3.0 or later (see LICENSE).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Repository health checks. Zero dependencies:   python3 -m unittest discover -s tests -t "." -v
(Checks that need Node.js are skipped automatically if `node` is not installed.)
"""
import ast
import http.client
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import socketserver

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NODE = shutil.which("node")
PLUGIN_DIRS = [os.path.join(ROOT, "plugins"), os.path.join(ROOT, "sandbox_plugins")]


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestSourceFiles(unittest.TestCase):
    def test_python_files_parse(self):
        for fn in ("fdip_host.py", "fdip_sandbox.py", "fdip_launcher.py", "bundle_fdip.py", "install_launcher.py",
                   os.path.join("tools", "make_screenshots.py")):
            with open(os.path.join(ROOT, fn), encoding="utf-8") as f:
                ast.parse(f.read(), filename=fn)

    def test_no_case_insensitive_duplicate_plugin_names(self):
        for folder in PLUGIN_DIRS:
            names = [n.lower() for n in os.listdir(folder) if n.endswith(".js")]
            self.assertEqual(len(names), len(set(names)), f"case-duplicate filenames in {folder}")

    def test_no_tombstone_or_empty_plugin_files_committed(self):
        for folder in PLUGIN_DIRS:
            for n in os.listdir(folder):
                if n.endswith(".js"):
                    code = read_text(os.path.join(folder, n))
                    self.assertTrue(code.strip(), f"{n} is empty")
                    self.assertFalse(code.lstrip().startswith(("// Deleted", "// removed")), f"{n} is a tombstone")

    def test_every_plugin_has_valid_javascript_syntax(self):
        if not NODE:
            self.skipTest("node not installed")
        for folder in PLUGIN_DIRS:
            for n in sorted(os.listdir(folder)):
                if n.endswith(".js"):
                    res = subprocess.run([NODE, "--check", os.path.join(folder, n)], capture_output=True, text=True)
                    self.assertEqual(res.returncode, 0, f"{n}: {res.stderr.strip()[:300]}")

    def test_host_plugins_follow_skeleton_contract(self):
        import re
        for n in os.listdir(PLUGIN_DIRS[0]):
            code = read_text(os.path.join(PLUGIN_DIRS[0], n))
            if "const MODULE" in code:
                for needle in ("meta:", "validate(", "mount("):
                    self.assertIn(needle, code, f"{n} is missing '{needle}'")
                self.assertRegex(code, r'name\s*:\s*["\']' + re.escape(n[:-3]) + r'["\']', f"{n}: meta.name should match file name")

    def test_sandbox_plugins_do_not_contain_raw_host_api_string(self):
        needle = "window." + "FDIP"
        for n in os.listdir(PLUGIN_DIRS[1]):
            if n.endswith(".js") and n != "unified_sandbox_ui.js":   # the router itself has to mention it
                code = read_text(os.path.join(PLUGIN_DIRS[1], n))
                self.assertNotIn(needle, code, f"{n} would be mis-routed as a host plugin")


class TestLicenseHeaders(unittest.TestCase):
    SPDX = "SPDX-License-Identifier: AGPL-3.0-or-later"

    def test_every_source_file_declares_agpl(self):
        files = [os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.endswith(".py")]
        files += [os.path.join(ROOT, "tests", "test_repo.py"), os.path.join(ROOT, "tests", "__init__.py"),
                  os.path.join(ROOT, "tools", "make_screenshots.py")]
        for folder in PLUGIN_DIRS:
            files += [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".js")]
        for path in files:
            head = "\n".join(read_text(path).split("\n")[:8])
            self.assertIn(self.SPDX, head, f"{os.path.relpath(path, ROOT)} is missing the AGPL SPDX header")
            self.assertNotIn("SPDX-License-Identifier: MIT", head)

    def test_no_documentation_still_claims_mit_for_current_code(self):
        for name in ("README.md", "CONTRIBUTING.md"):
            for line in read_text(os.path.join(ROOT, name)).splitlines():
                if "MIT" in line:   # only the explicit history note may mention it
                    self.assertIn("released before", line, f"{name} still presents MIT as current: {line[:80]}")

    def test_bundler_summary_ignores_license_line(self):
        bundler = load_module("bundle_t2", "bundle_fdip.py")
        meta = bundler.extract_meta("x.js", "// @visualTitle: X\n// Copyright (c) 2026\n// SPDX-License-Identifier: AGPL-3.0-or-later\n// Plugin: x.js - does a thing\n(function(){})();")
        self.assertEqual(meta["summary"], "Plugin: x.js - does a thing")
        plain = bundler.extract_meta("y.js", "// @visualTitle: Y Title\n// Plugin: y.js - another\n(function(){})();")
        self.assertEqual(plain["summary"], "Plugin: y.js - another")   # the title line must never become the summary


class ServerHarness(unittest.TestCase):
    """Starts a real handler on a random port in a background thread."""
    handler = None
    module = None

    @classmethod
    def start(cls, handler_cls):
        cls.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler_cls)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "httpd", None):
            cls.httpd.shutdown()
            cls.httpd.server_close()

    def request(self, method, path, body=None, headers=None, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        h.update(headers or {})
        conn.putrequest(method, path, skip_host=True)
        for k, v in h.items():
            conn.putheader(k, v)
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            conn.putheader("Content-Length", str(len(data)))
        conn.endheaders(data)
        resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        return resp.status, raw


class TestHostServer(ServerHarness):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module("fdip_host_t", "fdip_host.py")
        cls.tmp = tempfile.mkdtemp()
        cls.module.PLUGIN_DIR = cls.tmp
        cls.start(cls.module.ModularHandler)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    JSON = {"Content-Type": "application/json"}

    def test_plugins_endpoint_accepts_query_string(self):
        status, raw = self.request("GET", "/api/plugins?t=12345")
        self.assertEqual(status, 200)
        self.assertIsInstance(json.loads(raw), list)

    def test_install_roundtrip_and_name_sanitising(self):
        status, raw = self.request("POST", "/api/install_plugin", {"name": "../../evil name", "code": "// hi"}, self.JSON)
        self.assertEqual(status, 200)
        saved = json.loads(raw)["saved"]
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, saved)))
        self.assertNotIn("..", saved)
        self.assertNotIn("/", saved)

    def test_tombstones_are_not_served(self):
        self.request("POST", "/api/install_plugin", {"name": "gone", "code": "// removed"}, self.JSON)
        _, raw = self.request("GET", "/api/plugins")
        self.assertNotIn("gone", [p["name"] for p in json.loads(raw)])

    def test_cross_site_post_is_rejected(self):
        status, _ = self.request("POST", "/api/install_plugin", {"name": "x", "code": "1"},
                                 {**self.JSON, "Origin": "https://evil.example"})
        self.assertEqual(status, 403)

    def test_foreign_host_header_is_rejected(self):
        status, _ = self.request("GET", "/api/plugins", host="evil.example:80")
        self.assertEqual(status, 403)

    def test_non_json_content_type_is_rejected(self):
        status, _ = self.request("POST", "/api/install_plugin", b'{"name":"x","code":"1"}', {"Content-Type": "text/plain"})
        self.assertEqual(status, 400)

    def test_unknown_endpoints_404(self):
        self.assertEqual(self.request("GET", "/api/nope")[0], 404)
        self.assertEqual(self.request("POST", "/api/nope", {}, self.JSON)[0], 404)

    def test_safe_mode_serves_no_plugins(self):
        self.request("POST", "/api/install_plugin", {"name": "p1", "code": "console.log(1)"}, self.JSON)
        self.module.SAFE_MODE = True
        try:
            _, raw = self.request("GET", "/api/plugins")
            self.assertEqual(json.loads(raw), [])
        finally:
            self.module.SAFE_MODE = False


class TestSandboxServer(ServerHarness):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module("fdip_sandbox_t", "fdip_sandbox.py")
        cls.tmp_sb, cls.tmp_host = tempfile.mkdtemp(), tempfile.mkdtemp()
        cls.module.SANDBOX_PLUGIN_DIR, cls.module.HOST_PLUGIN_DIR = cls.tmp_sb, cls.tmp_host
        cls.start(cls.module.SandboxHandler)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(cls.tmp_sb, ignore_errors=True)
        shutil.rmtree(cls.tmp_host, ignore_errors=True)

    def test_promote_and_install_route_to_correct_folders(self):
        j = {"Content-Type": "application/json"}
        self.assertEqual(self.request("POST", "/api/promote", {"name": "a", "code": "1"}, j)[0], 200)
        self.assertEqual(self.request("POST", "/api/install_sandbox_plugin", {"name": "b", "code": "2"}, j)[0], 200)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp_host, "a.js")))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp_sb, "b.js")))

    def test_cross_site_post_is_rejected(self):
        status, _ = self.request("POST", "/api/promote", {"name": "x", "code": "1"},
                                 {"Content-Type": "application/json", "Origin": "https://evil.example"})
        self.assertEqual(status, 403)


class TestLauncher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_module("fdip_launcher_t", "fdip_launcher.py")

    def test_status_does_not_crash_and_lists_builds(self):
        st = self.m.get_workspace_status()
        self.assertIn("host_builds", st)
        self.assertIn("sandbox_builds", st)

    def test_script_names_are_whitelisted(self):
        r = self.m.resolve_script
        self.assertEqual(r("host", "fdip_host.py"), "fdip_host.py")
        for bad in ("../evil.py", "/etc/passwd", "evil.py", "fdip_host.py; rm -rf", "fdip_sandbox.py"):
            self.assertIsNone(r("host", bad), bad)
        self.assertIsNone(r("bogus", "fdip_host.py"))

    def test_expression_validator_accepts_builtin_presets(self):
        for expr in ("r_step * sqrt(n + offset)", "n * tau / (phi ** 2)", "r_step * (1 + floor(n / 6) + offset)",
                     "(n % 6) * (tau / 6) + floor(n / 6) * 0.25", "r_step * log(n + 2 + offset) * 2.1"):
            self.m.validate_expression(expr, "t")

    def test_expression_validator_rejects_code_execution_and_bombs(self):
        for bad in ("__import__('os').system('echo hi')", "().__class__.__bases__", "[x for x in range(9)]",
                    "open('f')", "9**9**9", "lambda: 1", "n.real", "sqrt(n, x=1)"):
            with self.assertRaises((ValueError, SyntaxError), msg=bad):
                self.m.validate_expression(bad, "t")

    def test_headless_sweep_runs(self):
        out = self.m.run_headless_sweep({"target_n": 12, "steps": 3, "r0": 10, "R": 80})
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["winner"]), 1)
        self.assertTrue(out["winner"][0]["units"])
        self.assertNotIn("units", out["top5"][0])


class TestBundler(unittest.TestCase):
    def test_bundle_in_scratch_copy(self):
        tmp = tempfile.mkdtemp()
        try:
            for f in ("fdip_host.py", "fdip_sandbox.py"):
                shutil.copy(os.path.join(ROOT, f), tmp)
            shutil.copytree(os.path.join(ROOT, "plugins"), os.path.join(tmp, "plugins"))
            shutil.copytree(os.path.join(ROOT, "sandbox_plugins"), os.path.join(tmp, "sandbox_plugins"))
            # junk the bundler must refuse to bake in
            for fname, text in (("gone.js", "// removed"),
                                ("Step3_Series.js", "// duplicate by case\n(function(){})();"),
                                ("tagged.js", "// @failedAutoDetect: true\n(function(){})();")):
                with open(os.path.join(tmp, "plugins", fname), "w") as fh:
                    fh.write(text)
            bundler = load_module("bundle_t", "bundle_fdip.py")
            res = bundler.bundle_target(tmp, "fdip_host.py", "plugins", "fdip_standalone.py", "fetchAndLoadPlugins();", "FDIP", "fdip_host")
            self.assertNotIn("gone", res["plugins"])
            self.assertNotIn("tagged", res["plugins"])
            self.assertEqual(len([p for p in res["plugins"] if p.lower() == "step3_series"]), 1)
            self.assertEqual(len(res["warnings"]) >= 2, True)
            self.assertEqual(res["version"], f"V1.{len(res['plugins']):02d}")
            with open(os.path.join(tmp, "fdip_standalone.py"), encoding="utf-8") as f:
                ast.parse(f.read())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestSolver(unittest.TestCase):
    @unittest.skipUnless(NODE, "node not installed")
    def test_clumping_never_overlaps_at_zero_tolerance(self):
        """Rigid Gauss-Seidel clumping (roadmap 1.2): no pair may overlap by more than rounding error,
        a failed compaction must revert rather than ship an invalid layout, and N=400 must stay fast."""
        res = subprocess.run([NODE, os.path.join(ROOT, "tests", "compaction_check.js")], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr[-300:])
        data = json.loads(res.stdout.strip().splitlines()[-1])
        for name, r in data.items():
            self.assertLess(r["worstOverlapUnits"], 1e-3, f"{name}: {r}")
            self.assertFalse(r["reverted"], f"{name} fell back to the uncompacted layout: {r}")
            self.assertLess(r["ms"], 2000, f"{name} too slow: {r}")


class TestDocs(unittest.TestCase):
    def test_readme_images_exist_and_are_valid(self):
        import re
        readme = read_text(os.path.join(ROOT, "README.md"))
        refs = set(re.findall(r"\]\((docs/[^)\s]+)\)", readme)) | set(re.findall(r'src="(docs/[^"]+)"', readme))
        self.assertTrue(refs, "README references no images")
        for ref in refs:
            path = os.path.join(ROOT, ref)
            self.assertTrue(os.path.isfile(path), f"README references a missing file: {ref}")
            with open(path, "rb") as f:
                magic = f.read(8)
            self.assertTrue(magic.startswith(b"\x89PNG") or magic.startswith(b"GIF8"), f"{ref} is not a PNG/GIF")

    def test_image_size_budget(self):
        folder = os.path.join(ROOT, "docs", "images")
        sizes = {n: os.path.getsize(os.path.join(folder, n)) for n in os.listdir(folder)}
        for name, size in sizes.items():
            self.assertLess(size, 600 * 1024, f"{name} is {size // 1024} KB; keep README images light")
        self.assertLess(sum(sizes.values()), 2500 * 1024, "docs/images is getting heavy")

    def test_local_markdown_links_resolve(self):
        import re
        for name in ("README.md", "CONTRIBUTING.md", "ROADMAP.md", "IDEAS.md", "HANDOFF_PASSOFF.md"):
            for target in re.findall(r"\]\(([^)#\s]+)\)", read_text(os.path.join(ROOT, name))):
                if target.startswith(("http://", "https://", "mailto:")) or target == "LICENSE":   # LICENSE is kept by the maintainer
                    continue
                self.assertTrue(os.path.exists(os.path.join(ROOT, target)), f"{name} links to a missing path: {target}")

    def test_versions_agree(self):
        import re
        versions = {fn: re.search(r'^VERSION = "([^"]+)"', read_text(os.path.join(ROOT, fn)), re.M).group(1)
                    for fn in ("fdip_host.py", "fdip_sandbox.py", "fdip_launcher.py")}
        self.assertEqual(len(set(versions.values())), 1, versions)
        newest = re.search(r"^## (\d+\.\d+\.\d+)", read_text(os.path.join(ROOT, "CHANGELOG.md")), re.M).group(1)
        self.assertEqual(newest, next(iter(versions.values())), "CHANGELOG's newest entry must match the code version")


class TestAbout(unittest.TestCase):
    """The About dialog (license notice, source link, credits) must exist in every FDIP page."""
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
            cls._pw = sync_playwright().start()
            cls._browser = cls._pw.chromium.launch()
        except Exception as exc:
            raise unittest.SkipTest(f"playwright/chromium unavailable: {exc}")
        cls._procs = []

    @classmethod
    def tearDownClass(cls):
        for proc in getattr(cls, "_procs", []):
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
        if getattr(cls, "_browser", None):
            cls._browser.close()
            cls._pw.stop()

    def serve(self, script, extra_env=None):
        import re
        env = dict(os.environ, FDIP_NO_BROWSER="1", **(extra_env or {}))
        args = [sys.executable, "-u", os.path.join(ROOT, script)] + (["0"] if script == "fdip_host.py" else [])
        proc = subprocess.Popen(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True)
        self._procs.append(proc)
        return re.search(r"http://127\.0\.0\.1:\d+", proc.stdout.readline()).group(0)

    def check_about(self, script, extra_env=None, expect_source="https://github.com/Zeflrur/FDIP-Engine"):
        url = self.serve(script, extra_env)
        pg = self._browser.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url)
        pg.wait_for_timeout(1200)
        version = read_text(os.path.join(ROOT, script)).split('VERSION = "')[1].split('"')[0]
        self.assertIn("v" + version, pg.inner_text("#fdipAboutLink"))
        pg.click("#fdipAboutLink")
        text = pg.inner_text("#fdipAboutModal")
        for needle in ("GNU Affero General Public License", "ABSOLUTELY NO WARRANTY", "Zeflrur", "Gemini", "Claude", "version " + version):
            self.assertIn(needle, text)
        hrefs = pg.eval_on_selector_all("#fdipAboutModal a", "els => els.map(a => a.href)")
        self.assertIn(expect_source, hrefs)
        self.assertIn(expect_source + "/issues", hrefs)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(150)
        self.assertIsNone(pg.query_selector("#fdipAboutModal"), "Escape should close the dialog")
        self.assertEqual(errors, [])
        pg.close()

    def test_host_about(self):
        self.check_about("fdip_host.py")

    def test_sandbox_about(self):
        self.check_about("fdip_sandbox.py")

    def test_launcher_about(self):
        self.check_about("fdip_launcher.py")

    def test_source_url_can_be_overridden_for_forks(self):
        self.check_about("fdip_host.py", {"FDIP_SOURCE_URL": "https://example.org/my-fork"}, "https://example.org/my-fork")


class TestSandboxBrowser(unittest.TestCase):
    """Every host plugin must pass the Sandbox's own validation (keeps the mock host API honest)."""
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
            cls._pw = sync_playwright().start()
            cls._browser = cls._pw.chromium.launch()
        except Exception as exc:
            raise unittest.SkipTest(f"playwright/chromium unavailable: {exc}")
        env = dict(os.environ, FDIP_NO_BROWSER="1")
        cls._proc = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "fdip_sandbox.py")],
                                     cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True)
        import re
        cls.url = re.search(r"http://127\.0\.0\.1:\d+", cls._proc.stdout.readline()).group(0)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "_proc", None):
            cls._proc.terminate()
            cls._proc.wait(timeout=5)
            cls._proc.stdout.close()
        if getattr(cls, "_browser", None):
            cls._browser.close()
            cls._pw.stop()

    def test_every_host_plugin_validates_in_the_sandbox(self):
        failures = []
        for name in sorted(os.listdir(PLUGIN_DIRS[0])):
            code = read_text(os.path.join(PLUGIN_DIRS[0], name))
            if "const MODULE" not in code:
                continue
            pg = self._browser.new_page()
            pg.goto(self.url)
            pg.wait_for_timeout(700)
            pg.fill("#codeArea", code)
            pg.click("#testBtn")
            pg.wait_for_timeout(400)
            report = pg.inner_text("#reportBox")
            if "PASS" not in report:
                failures.append(f"{name}: {report[:160]}")
            pg.close()
        self.assertEqual(failures, [])


class TestBrowser(unittest.TestCase):
    """Real-browser regression tests. Skipped unless the optional `playwright` package + Chromium exist."""
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
            cls._pw = sync_playwright().start()
            cls._browser = cls._pw.chromium.launch()
        except Exception as exc:
            raise unittest.SkipTest(f"playwright/chromium unavailable: {exc}")
        env = dict(os.environ, FDIP_NO_BROWSER="1")
        cls._proc = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "fdip_host.py"), "0"],
                                     cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True)
        import re
        cls.url = re.search(r"http://127\.0\.0\.1:\d+", cls._proc.stdout.readline()).group(0)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "_proc", None):
            cls._proc.terminate()
            cls._proc.wait(timeout=5)
            cls._proc.stdout.close()
        if getattr(cls, "_browser", None):
            cls._browser.close()
            cls._pw.stop()

    def page(self):
        pg = self._browser.new_page(viewport={"width": 1280, "height": 800})
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.goto(self.url)
        pg.wait_for_timeout(2000)
        return pg

    def test_results_menu_does_not_grow_when_reopened(self):
        pg = self.page()
        counts = []
        for _ in range(4):
            pg.click("#pluginToolbar button:has-text('Results & Analysis')")
            pg.wait_for_timeout(300)
            counts.append(len(pg.query_selector_all("#pluginModalBody button")))
            pg.click("#pluginModalBackdrop.open button:has-text('Close')")
        self.assertEqual(len(set(counts)), 1, f"menu button counts changed between presses: {counts}")
        self.assertEqual(self.errors, [])

    def test_hot_reload_does_not_duplicate_buttons_or_hooks(self):
        pg = self.page()
        for _ in range(3):
            pg.evaluate("""async () => {
              const list = await (await fetch('/api/plugins')).json();
              for (const p of list) if (['tolerance_and_clumping','step2b_graph','step3_series'].includes(p.name))
                new Function('FDIP', p.code)(window.FDIP);
            }""")
        labels = pg.eval_on_selector_all("#pluginToolbar button", "els => els.map(e => e.dataset.fdipLabel || e.textContent.trim())")
        self.assertEqual(len(labels), len(set(labels)), labels)
        self.assertEqual(pg.evaluate("() => pluginHooks.onSweepComplete.length"), 1)

    # --- rendering foundation (roadmap 1.1 + 1.2) -------------------------------------------
    OUTLINE_BBOX = """(sel) => {
      const c = document.querySelector(sel), x = c.getContext('2d');
      const d = x.getImageData(0, 0, c.width, c.height).data;
      let minx = 1e9, miny = 1e9, maxx = -1, maxy = -1;
      for (let y = 0; y < c.height; y++) for (let xx = 0; xx < c.width; xx++) {
        const i = (y * c.width + xx) * 4;
        if (d[i] < 110 && d[i + 1] > 140 && d[i + 2] > 120) {        // container outline (sky blue, or blue blended with the green R_eff ring)
          if (xx < minx) minx = xx; if (xx > maxx) maxx = xx; if (y < miny) miny = y; if (y > maxy) maxy = y;
        }
      }
      return { w: maxx - minx + 1, h: maxy - miny + 1, bufW: c.width, cssW: c.clientWidth };
    }"""
    SHAPE_RATIO = (("circle", 1.0), ("square", 1.0), ("hexagon", 2 / 3 ** 0.5))

    def bbox(self, pg, selector):
        box = pg.evaluate(self.OUTLINE_BBOX, selector)
        self.assertGreater(box["w"], 50, f"no container outline found on {selector}: {box}")   # an empty box must never pass
        self.assertGreater(box["h"], 50, f"no container outline found on {selector}: {box}")
        return box

    def run_small_sweep(self, pg):
        pg.fill("#targetNNum", "20")
        pg.fill("#innerRNum", "16")
        pg.click("#toggleRunBtn")
        for _ in range(80):
            pg.wait_for_timeout(500)
            done = pg.evaluate("""() => { const w = FDIP.getLeader && FDIP.getLeader();
              return !!(w && w.units && w.units.length) && document.getElementById('toggleRunBtn').textContent.includes('Start'); }""")
            if done:
                return
        self.fail("sweep did not finish")

    def test_viewport_circles_stay_round_for_every_container_shape(self):
        pg = self.page()
        for shape, want in self.SHAPE_RATIO:
            pg.select_option("#shapeSelect", shape)
            pg.wait_for_timeout(250)
            box = self.bbox(pg, "canvas.attempt-canvas")
            self.assertAlmostEqual(box["w"] / box["h"], want, delta=0.03, msg=f"{shape} is distorted: {box}")

    def test_every_viewport_canvas_matches_its_display_aspect(self):
        """With several viewports the cards share the row; every canvas bitmap must have the shape it is shown at."""
        pg = self.page()
        pg.fill("#viewportCountNum", "3")
        self.run_small_sweep(pg)
        info = pg.evaluate("""() => Array.from(document.querySelectorAll('canvas.attempt-canvas')).map(c =>
          ({ buf: c.width / c.height, shown: c.clientWidth / c.clientHeight, w: c.clientWidth }))""")
        self.assertGreaterEqual(len(info), 3, info)
        for c in info:
            self.assertAlmostEqual(c["buf"], c["shown"], delta=0.02, msg=f"a viewport canvas is stretched: {info}")
        pg.set_viewport_size({"width": 800, "height": 800})            # reflow to a different column count
        pg.wait_for_timeout(500)
        info = pg.evaluate("""() => Array.from(document.querySelectorAll('canvas.attempt-canvas')).map(c =>
          ({ buf: c.width / c.height, shown: c.clientWidth / c.clientHeight }))""")
        for c in info:
            self.assertAlmostEqual(c["buf"], c["shown"], delta=0.02, msg=f"canvas stretched after resize: {info}")

    def test_canvas_buffer_matches_screen_size_on_hidpi(self):
        ctx = self._browser.new_context(viewport={"width": 1000, "height": 800}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(self.url)
        pg.wait_for_timeout(1500)
        box = self.bbox(pg, "canvas.attempt-canvas")
        ctx.close()
        self.assertEqual(box["bufW"], box["cssW"] * 2, "buffer should be 2x the CSS size on a 2x display")
        self.assertAlmostEqual(box["w"] / box["h"], 1.0, delta=0.03)

    def test_click_to_draw_polygon_lands_where_you_click(self):
        pg = self.page()
        pg.check("#drawToggle")
        box = pg.eval_on_selector("canvas.attempt-canvas", "e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
        targets = [(80, -60), (-90, 50), (10, 100)]                # offsets in screen pixels from the canvas centre
        for dx, dy in targets:
            pg.mouse.click(box[0] + box[2] / 2 + dx, box[1] + box[3] / 2 + dy)
            pg.wait_for_timeout(120)
        found = pg.evaluate("""(targets) => {
          const c = document.querySelector('canvas.attempt-canvas'), x = c.getContext('2d'), dpr = c.width / c.clientWidth;
          return targets.map(([dx, dy]) => {
            // look for the orange point marker (245,158,11) within 5 css px of where the click happened
            const cx = Math.round((c.clientWidth / 2 + dx) * dpr), cy = Math.round((c.clientHeight / 2 + dy) * dpr), r = Math.round(5 * dpr);
            const d = x.getImageData(cx - r, cy - r, 2 * r, 2 * r).data;
            for (let i = 0; i < d.length; i += 4) if (d[i] > 200 && d[i + 1] > 120 && d[i + 1] < 190 && d[i + 2] < 60) return true;
            return false;
          });
        }""", [list(t) for t in targets])
        self.assertEqual(found, [True, True, True], "polygon points are not drawn where they were clicked")
        self.assertEqual(self.errors, [])

    def test_container_outline_api(self):
        pg = self.page()
        res = pg.evaluate("""() => {
          const out = {};
          for (const s of ['circle', 'square', 'hexagon']) {
            document.getElementById('shapeSelect').value = s;
            const o = FDIP.getContainerOutline();
            out[s] = { shape: o.shape, n: o.vertices ? o.vertices.length : 0, area: Math.round(o.area), extent: Math.round(o.extent) };
          }
          customPolygon.length = 0; customPolygon.push([0, 0], [10, 0]);
          document.getElementById('shapeSelect').value = 'custom';
          out.custom2 = FDIP.getContainerOutline().shape;                    // fewer than 3 points: behaves as a circle
          customPolygon.push([10, 10], [0, 10]);
          const c4 = FDIP.getContainerOutline();
          out.custom4 = { shape: c4.shape, n: c4.vertices.length, area: Math.round(c4.area) };
          return out;
        }""")
        self.assertEqual(res["circle"]["n"], 0)
        self.assertEqual((res["square"]["shape"], res["square"]["n"], res["square"]["area"]), ("square", 4, 4 * 160 * 160))
        self.assertEqual((res["hexagon"]["shape"], res["hexagon"]["n"]), ("hexagon", 6))
        self.assertEqual(res["custom2"], "circle")
        self.assertEqual(res["custom4"], {"shape": "custom", "n": 4, "area": 100})

    def test_theoretical_radius_ignores_tiny_interstitial_units(self):
        pg = self.page()
        res = pg.evaluate("""() => {
          const units = [];
          for (let i = 0; i < 30; i++) units.push({ x: i, y: 0, r: 16, gen: 0 });
          for (let i = 0; i < 1000; i++) units.push({ x: i, y: 5, r: 1, gen: 1 });
          return { fixed: FDIP.theoreticalRadiusFor(units),
                   naive: FDIP.theoreticalMinRadius(units.length, 16),
                   primaryOnly: FDIP.theoreticalMinRadius(30, 16) };
        }""")
        self.assertLess(res["fixed"], res["naive"] * 0.5, res)
        self.assertGreater(res["fixed"], res["primaryOnly"])          # tiny units still add a little area
        self.assertLess(res["fixed"], res["primaryOnly"] * 1.15, res)

    def test_results_and_replay_draw_non_circular_containers(self):
        pg = self.page()
        pg.select_option("#shapeSelect", "hexagon")
        self.run_small_sweep(pg)
        pg.click("button:has-text('View Test Results')")
        pg.wait_for_timeout(900)
        pg.click("#step2cModalResetBtn")                              # few units on screen: outline fully visible
        pg.wait_for_timeout(250)
        box = self.bbox(pg, "#step2aCanvas")
        self.assertAlmostEqual(box["w"] / box["h"], 2 / 3 ** 0.5, delta=0.04, msg=str(box))
        metrics = pg.inner_text("#step2aMetricsCol")
        self.assertNotIn("R_theo", metrics, "R_theo is a circle estimate and must not be shown for a hexagon")
        self.assertIn("Hexagon", metrics)
        pg.click("#step2cModalStepBtn")
        pg.wait_for_timeout(150)
        self.assertIn("Step 2", pg.inner_text("#step2cModalCalcReadout"))
        graph = pg.evaluate("() => { const c = document.getElementById('step2bModalCanvas'); return [c.width / c.clientWidth, c.height / c.clientHeight]; }")
        self.assertAlmostEqual(graph[0], graph[1], delta=0.01, msg="graph canvas is stretched")
        self.assertEqual(self.errors, [])

    def test_results_circle_ring_toggle_and_round_canvas(self):
        pg = self.page()
        self.run_small_sweep(pg)
        pg.click("button:has-text('View Test Results')")
        pg.wait_for_timeout(900)
        pg.click("#step2cModalResetBtn")
        pg.wait_for_timeout(250)
        box = self.bbox(pg, "#step2aCanvas")
        self.assertAlmostEqual(box["w"] / box["h"], 1.0, delta=0.03, msg=str(box))
        before = self.bbox(pg, "#step2aCanvas")["w"]
        pg.check("#step2aShowTheo")                                   # widening the view to include R_theo shrinks the layout
        pg.wait_for_timeout(250)
        self.assertTrue(pg.evaluate("() => FDIP.layoutPrefs.showRTheo"))
        pg.uncheck("#step2aShowTheo")
        pg.wait_for_timeout(250)
        self.assertEqual(self.bbox(pg, "#step2aCanvas")["w"], before)
        self.assertEqual(self.errors, [])

    def test_sidebar_tab_stays_behind_open_popups(self):
        pg = self.page()
        pg.click("#pluginToolbar button:has-text('Results & Analysis')")
        pg.wait_for_timeout(300)
        top_is_popup = pg.evaluate("""() => {
          const r = document.getElementById('fdipSidebarToggleHandle').getBoundingClientRect();
          const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return !!el.closest('#pluginModalBackdrop');
        }""")
        self.assertTrue(top_is_popup, "the sidebar tab is drawn on top of the open popup")

    def test_h_key_toggles_sidebar_once(self):
        pg = self.page()
        before = pg.inner_text("#fdipSidebarToggleHandle")
        pg.keyboard.press("h")
        pg.wait_for_timeout(200)
        self.assertNotEqual(before, pg.inner_text("#fdipSidebarToggleHandle"))


if __name__ == "__main__":
    unittest.main()
