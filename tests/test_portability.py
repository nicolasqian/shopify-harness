"""Executable task regressions, shared by generic and branded deployments."""
import json

from test_verify import ROOT, SCRIPTS, VERIFY, ThemeRepo

SYNC = ROOT / "sync-to-theme.py"
DOCTOR = SCRIPTS / "discover-theme.py"
IMPACT = SCRIPTS / "analyze-impact.py"
FIND = SCRIPTS / "find-usages.py"
EXTRACT = ROOT / ".agents/skills/section-port/scripts/extract_section.py"


class PortfolioTests(ThemeRepo):
    def test_helper_parameters_stay_on_the_caller(self):
        self.write("snippets/load.liquid", "{{ name | asset_url }}")
        for section in ("hero", "card"):
            self.write("sections/" + section + ".liquid",
                       "{% render 'load', label: 'ignored.css', name: '" + section + ".css' %}")
            self.write("assets/" + section + ".css", "p{}")
        self.write("sections/other.liquid", "{% render 'load', name: settings.file %}")
        self.write("templates/page.json", '{"sections":{"p":{"type":"card"}},"order":["p"]}')
        self.write("assets/ignored.css", "")
        info = json.loads(self.cli(FIND, "assets/hero.css", "--json"))
        self.assertEqual(info["templates"], ["templates/index.json"])
        self.assertTrue(any("unresolved asset argument" in w for w in info["warnings"]))
        self.assertFalse(json.loads(self.cli(FIND, "assets/ignored.css", "--json"))["callers"])

    def test_overlay_and_raw(self):
        child = self.write("templates/index.context.us.json",
                           '{"parent":"index.json","sections":{"main":{"disabled":true}}}')
        args = (str(child), "--type", "hero", "--list")
        self.assertIn("main (hero) disabled", self.cli(EXTRACT, *args))
        self.assertIn("count=0", self.cli(EXTRACT, *args, "--raw"))
        self.assertIn(str(child.name), self.cli(FIND, "hero", "--json"))

    def test_unchanged_instances_and_staged_contract(self):
        src = "sections/hero.liquid"
        original = '{% schema %}{"blocks":[{"type":"banner"}]}{% endschema %}'
        self.write(src, original)
        self.write("templates/index.json", json.dumps({"sections": {"main": {"type": "hero",
                   "blocks": {"b": {"type": "banner"}}, "block_order": ["b"]}}, "order": ["main"]}))
        self.write("templates/index.context.us.json", '{"parent":"index.json","sections":{}}')
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.write(src, original.replace("banner", "new"))
        self.assertIn("type 'banner' removed", self.cli(VERIFY, expect=1))
        self.git("add", src)
        self.write(src, original)
        report = self.cli(VERIFY, "--staged", expect=1)
        self.assertIn("index.context.us.json", report)
        self.cli(VERIFY)

    def test_plan_default_template_and_scope(self):
        self.write("templates/index.ajax.json", '{"sections":{},"order":[]}')
        self.git("add", ".")
        self.git("commit", "-qm", "empty alternate")
        self.write("layout/theme.liquid", "changed")
        self.git("add", "layout")
        data = json.loads(self.cli(IMPACT, "--plan", "--staged", "--json"))
        self.assertEqual(data["recommendations"][0]["template"], "templates/index.json")
        command = data["verification"][0]["command"]
        self.assertIn("--staged", command)
        self.assertIn("--theme-check", command)
        self.assertTrue(all(x["status"] == "pending" for x in data["verification"]))

    def test_generic_local_isolation(self):
        args = ("--profile", "generic", "--mode", "local", str(self.root))
        self.cli(SYNC, *args, expect=1)
        self.write(".gitignore", ".agents/\n.tmp/\n")
        self.write("AGENTS.md", "Read .agents/shopify-harness.md")
        self.cli(SYNC, *args)
        self.assertIn("需要复制 0 项", self.cli(SYNC, *args))
        self.assertFalse((self.root / ".agents/shopify-harness-store.json").exists())
        self.cli(VERIFY)
        self.cli(DOCTOR, "--doctor")
        self.cli(SYNC, "--profile", "generic", str(self.root), expect=1)

    def test_branded_team_and_conflict(self):
        args = ("--mode", "team", "--store", "ecoflow-tech", str(self.root))
        self.cli(SYNC, *args)
        self.assertIn("需要复制 0 项", self.cli(SYNC, *args))
        self.assertIn("配置路径缺失", self.cli(DOCTOR, "--doctor"))
        self.cli(SYNC, "--profile", "generic", str(self.root), expect=1)
        self.write(".agents/shopify-harness-policy.json", "{}")
        self.cli(VERIFY, expect=1)
        self.cli(SYNC, *args, expect=1)

    def test_doctor_distinguishes_sync_from_readiness(self):
        self.write(".gitignore", ".agents/\n")
        self.cli(SYNC, "--profile", "generic", str(self.root))
        report = json.loads(self.cli(DOCTOR, "--doctor", "--json", expect=1))
        self.assertEqual(len(report["doctor"]["errors"]), 2)
        self.write(".gitignore", "")
        self.write("AGENTS.md", "Read .agents/shopify-harness.md")
        self.write("sections/hero.liquid", "<div x-data='demo'></div>")
        report = json.loads(self.cli(DOCTOR, "--doctor", "--json"))
        self.assertIn("Alpine", report["signals"])
        self.assertIn("sections/hero.liquid", report["entries"]["templates/index.json"])

    def test_edit_task_baseline_candidate_and_regression(self):
        tool = ROOT / "evals/theme-task.py"
        folder = self.root / "trial"
        self.cli(tool, "prepare", str(folder))
        self.cli(tool, "score", str(folder), expect=1)
        path = folder / "sections/banner.liquid"
        body = path.read_text().replace("<h2>", '<h2{% if section.settings.rounded %} class="rounded"{% endif %}>')
        path.write_text(body.replace('"settings": [', '"settings": [{"type":"checkbox","id":"rounded","label":"Round"},'))
        self.assertEqual(json.loads(self.cli(tool, "score", str(folder)))["passed"], 5)
        (folder / "templates/page.json").write_text("{}")
        self.cli(tool, "score", str(folder), expect=1)
