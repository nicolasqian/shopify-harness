import hashlib
import json
import re

from test_verify import ROOT, ThemeRepo

STORE = ".agents/shopify-harness-store.json"
BASELINE = ".tmp/shopify-harness-sync.json"
SYNC = ROOT / "sync-to-theme.py"
CHECK = ROOT / "check-themes.py"
EXTRACT = ".agents/skills/section-port/scripts/extract_section.py"
LESSONS = ".agents/skills/shopify-performance/references/ecoflow-lessons.md"


class StoreTests(ThemeRepo):
    def setUp(self):
        super().setUp()
        self.write(".gitignore", "AGENTS.md\nCLAUDE.md\n.agents/\n.tmp/\n")

    def test_site_detection_dry_run_and_variant_order(self):
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "ignore local harness")
        theme = self.root / "ecoflow-germany"
        self.git("clone", "-q", str(self.root), str(theme))
        row = json.loads(self.cli(CHECK, "--json", str(theme), expect=1))["themes"][0]
        self.assertEqual(row["store"], "ecoflow-germany")
        self.assertFalse((theme / STORE).exists())
        self.cli(SYNC, str(theme))
        self.assertEqual(json.loads((theme / STORE).read_text())["store"], row["store"])
        self.assertEqual(json.loads(self.cli(CHECK, "--json", str(theme)))["counts"], {"current": 1})
        template = theme / "templates/product.json"
        template.write_text(json.dumps({"sections": {
            "local": {"type": "pdp-slideshow-v2", "disabled": True},
            "foreign": {"type": "pdp-slideshow-gen4"},
            "common": {"type": "pdp-slideshow-new"},
            "main": {"type": "pdp-slideshow"}},
            "order": ["local", "foreign", "common", "main"]}))
        args = (theme / EXTRACT, str(template), "--editor-name", "PDP Slideshow", "--list", "--nth", "1")
        self.assertIn("id=main", self.cli(*args))
        result = self.cli(*args, "--include-variants")
        self.assertIn("count=3", result)
        self.assertIn("id=local", result)
        self.assertIn("disabled=True", result)

    def test_netherland_uses_brand_slideshow_variants(self):
        self.cli(SYNC, "--store", "ecoflow-netherland", str(self.root))
        self.assertEqual(json.loads((self.root / STORE).read_text())["store"], "ecoflow-netherland")
        template = self.root / "templates/product.json"
        variants = ["pdp-slideshow", "pdp-slideshow-new", "pdp-slideshow-alter"]
        types = variants + ["pdp-slideshow-v2"]
        template.write_text(json.dumps({
            "sections": {name: {"type": name} for name in types}, "order": types,
        }))
        result = self.cli(self.root / EXTRACT, str(template), "--editor-name", "PDP Slideshow",
                          "--list", "--include-variants")
        self.assertIn("count=3", result)
        self.assertNotIn("id=pdp-slideshow-v2", result)

    def test_custom_checkout_upgrade_switch_and_conflict(self):
        self.cli(SYNC, "--store", "ecoflow-japan", str(self.root))
        self.assertIn("需要复制 0 项", self.cli(SYNC, str(self.root)))
        row = json.loads(self.cli(CHECK, "--store", "ecoflow-tech", "--json",
                                  str(self.root), expect=1))["themes"][0]
        self.assertEqual(row["pending"], [STORE])
        self.assertEqual(json.loads((self.root / STORE).read_text())["store"], "ecoflow-japan")
        self.cli(SYNC, "--store", "ecoflow-tech", str(self.root))
        self.assertEqual(json.loads((self.root / STORE).read_text())["market"], "US")
        self.write(STORE, "local edits")
        self.assertIn(STORE, self.cli(SYNC, "--store", "ecoflow-uk", str(self.root), expect=1))
        self.assertEqual((self.root / STORE).read_text(), "local edits")

    def test_legacy_lessons_upgrade_and_link_targets(self):
        old = self.write(LESSONS, "Previous history")
        self.write(BASELINE, json.dumps({LESSONS: hashlib.sha256(old.read_bytes()).hexdigest()}))
        self.cli(SYNC, "--dry-run", str(self.root))
        self.assertEqual(old.read_text(), "Previous history")
        self.cli(SYNC, str(self.root))
        self.assertEqual(json.loads((self.root / STORE).read_text()), {"store": "default"})
        links = re.findall(r'\]\((lessons/[^)]+)\)', old.read_text())
        self.assertEqual(set(links), {str(p.relative_to(old.parent)) for p in (old.parent / "lessons").glob("*.md")})
        self.assertTrue(links)
        self.assertIn("需要复制 0 项", self.cli(SYNC, str(self.root)))

    def test_store_file_must_be_ignored_and_untracked(self):
        self.write(".gitignore", "AGENTS.md\nCLAUDE.md\n.agents/*\n!.agents/shopify-harness-store.json\n.tmp/\n")
        self.assertIn(STORE, self.cli(SYNC, str(self.root), expect=1))
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.write(STORE, (ROOT / "profiles/ecoflow/stores/default.json").read_text())
        self.git("add", STORE)
        self.write(".gitignore", "AGENTS.md\nCLAUDE.md\n.agents/\n.tmp/\n")
        self.assertIn(STORE, self.cli(SYNC, str(self.root), expect=1))
        self.assertFalse((self.root / BASELINE).exists())

    def test_generic_isolation_and_unknown_store(self):
        self.cli(SYNC, "--store", "../policy", str(self.root), expect=1)
        self.cli(SYNC, "--profile", "generic", "--store", "ecoflow-uk", str(self.root), expect=2)
        self.assertFalse((self.root / ".agents").exists())
        self.cli(SYNC, "--profile", "generic", str(self.root))
        self.assertTrue((self.root / ".agents/skills/shopify-debug/SKILL.md").is_file())
        self.assertFalse((self.root / STORE).exists())
        self.assertFalse((self.root / LESSONS).exists())
