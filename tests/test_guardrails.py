import json

from test_verify import ROOT, VERIFY, ThemeRepo

SYNC = ROOT / "sync-to-theme.py"
CHECK = ROOT / "check-themes.py"
STATE = ".tmp/shopify-harness-sync.json"
POLICY = ".agents/shopify-harness-policy.json"


class PolicyAndStatusTests(ThemeRepo):
    def setUp(self):
        super().setUp()
        self.write(".gitignore", "AGENTS.md\nCLAUDE.md\n.agents/\n.tmp/\n")

    def test_missing_and_incomplete_policy(self):
        self.cli(SYNC, str(self.root))
        verifier = self.root / ".agents/scripts/verify-changes.py"
        self.write("snippets/dataLayer-cart.liquid", "data")
        self.git("add", "snippets/dataLayer-cart.liquid")
        (self.root / POLICY).unlink()
        for args in [(), ("--staged",), ("--allow-protected", "--allow-stylesheet")]:
            self.assertIn("Missing EcoFlow policy", self.cli(verifier, *args, expect=1))
        self.write(POLICY, "{}")
        self.assertIn("differs from sync baseline", self.cli(verifier, expect=1))
        self.write(STATE, "{}")
        self.assertIn("Incomplete EcoFlow policy", self.cli(verifier, expect=1))
        self.write(POLICY, (ROOT / "profiles/ecoflow/policy.json").read_text())
        self.assertIn("Protected path", self.cli(verifier, expect=1))

    def test_read_only_status_across_install_upgrade_conflict(self):
        def row(expect=1):
            return json.loads(self.cli(CHECK, "--json", str(self.root), expect=expect))["themes"][0]

        self.assertEqual(row()["status"], "install")
        self.assertFalse((self.root / ".agents").exists())
        self.cli(SYNC, str(self.root))
        self.assertEqual(row(0)["status"], "current")
        state = json.loads((self.root / STATE).read_text())
        name = ".agents/scripts/theme_template.py"
        del state[name]
        self.write(STATE, json.dumps(state))
        self.assertEqual(row()["status"], "update")
        self.assertEqual(row()["pending"], [])
        self.assertNotIn(name, json.loads((self.root / STATE).read_text()))
        (self.root / name).unlink()
        self.assertEqual(row()["pending"], [name])
        self.assertFalse((self.root / name).exists())
        self.cli(SYNC, str(self.root))
        self.assertEqual(row(0)["status"], "current")
        self.write(name, "local edit")
        self.assertEqual(row()["status"], "blocked")
        self.assertIn(name, row()["conflicts"][0])
        self.assertEqual((self.root / name).read_text(), "local edit")

    def test_generic_and_invalid_target_are_independent(self):
        self.cli(SYNC, "--profile", "generic", str(self.root))
        report = self.cli(CHECK, "--json", "--profile", "generic",
                          str(self.root / "absent"), str(self.root), expect=1)
        self.assertEqual(json.loads(report)["counts"], {"current": 1, "error": 1})


class TemplateTests(ThemeRepo):
    def test_reference_errors(self):
        for data, expected in [
            ({"sections": {}, "order": ["ghost"]}, "unknown ID 'ghost'"),
            ({"sections": {"s": {"type": "hero"}}, "order": ["s", "s"]}, "duplicate ID"),
            ({"sections": {"s": {"type": "hero"}}, "order": []}, "missing ID"),
            ({"sections": {"s": {"type": "missing"}}, "order": ["s"]}, "missing sections/missing"),
            ({"sections": {"s": {"type": "hero", "block_order": ["bad"]}}, "order": ["s"]}, "block_order"),
            ({"sections": {"s": {"type": "hero", "blocks": {"b": {"type": "x"}}}},
              "order": ["s"]}, "missing ID 'b'"),
            ({"sections": [], "order": []}, "map IDs"),
        ]:
            with self.subTest(expected=expected):
                self.write("templates/index.json", json.dumps(data))
                self.assertIn(expected, self.cli(VERIFY, expect=1))

    def test_static_nested_blocks_and_platform_wrappers(self):
        block = {"type": "row", "static": True, "blocks": {"b": {"type": "text"}}, "block_order": ["b"]}
        data = {"sections": {"s": {"type": "_blocks", "blocks": {"a": block}},
                             "app": {"type": "apps", "disabled": True}}, "order": ["s", "app"]}
        self.write("sections/header-group.json", json.dumps(data))
        self.cli(VERIFY)
        block["block_order"] = ["wrong"]
        self.write("sections/header-group.json", json.dumps(data))
        self.assertIn("unknown ID 'wrong'", self.cli(VERIFY, expect=1))

    def test_market_parent_and_section_use_index(self):
        self.write("templates/index.context.us.json",
                   '{"parent":"index.json","sections":{"main":{"disabled":true}}}')
        self.git("add", "templates")
        self.write("templates/index.json", "{broken")
        self.cli(VERIFY, "--staged")
        self.write("templates/index.json", '{"sections":{"s":{"type":"new"}},"order":["s"]}')
        self.git("add", "templates/index.json")
        self.write("sections/new.liquid", "in working tree only")
        self.assertIn("missing sections/new.liquid", self.cli(VERIFY, "--staged", expect=1))

    def test_deleted_section_unchanged_template(self):
        self.git("rm", "-q", "sections/hero.liquid")
        self.assertIn("templates/index.json", self.cli(VERIFY, expect=1))
        self.write("sections/hero.liquid", "restored in working tree")
        self.assertIn("references deleted", self.cli(VERIFY, "--staged", expect=1))
        self.cli(VERIFY)

    def test_schema_uses_staged_section_and_warns_on_retired_keys(self):
        self.write("sections/hero.liquid", '{% schema %}{"blocks":[{"type":"card"}]}{% endschema %}')
        self.write("templates/index.json", json.dumps({
            "sections": {"main": {"type": "hero", "settings": {"legacy": True},
                                   "blocks": {"x": {"type": "card"}}, "block_order": ["x"]}},
            "order": ["main"]}))
        self.git("add", "sections", "templates")
        self.write("sections/hero.liquid", '{% schema %}{"blocks": []}{% endschema %}')
        self.assertIn("legacy", self.cli(VERIFY, "--staged"))
        self.assertIn("type 'card' absent", self.cli(VERIFY, expect=1))
