"""Optional Codex workflow. All installs target temporary Git themes."""
import hashlib
import json

from test_install import LOCAL_LOCK, LOCK, RULES, SYNC
from test_verify import ROOT, ThemeRepo

CHECK = ROOT / "check-themes.py"
CODEX = ("--agents", "codex")
GENERIC = ("--profile", "generic")
CONFIG = ".codex/config.toml"
DEVELOPER = ".codex/agents/developer.toml"
REVIEWER = ".codex/agents/reviewer.toml"
LOG = "docs/experiments.md"
IGNORES = "AGENTS.md\nCLAUDE.md\n.agents/\n.tmp/\n.codex/\ndocs/\n"


class AgentTests(ThemeRepo):
    def sync(self, *args, expect=0):
        return self.cli(SYNC, *args, str(self.root), expect=expect)

    def test_opt_in_and_remember_module_on_old_commands(self):
        self.write(".gitignore", IGNORES)
        self.sync()
        old = json.loads((self.root / LOCAL_LOCK).read_text())
        self.assertNotIn(CONFIG, old)
        self.assertFalse((self.root / LOG).exists())
        row = json.loads(self.cli(CHECK, *CODEX, "--json", str(self.root), expect=1))["themes"][0]
        self.assertEqual(row["status"], "update")
        self.assertEqual(set(row["pending"]), {"AGENTS.md", CONFIG, DEVELOPER, REVIEWER, LOG})
        row.pop("theme")
        self.assertEqual(json.loads(self.sync(*CODEX, "--json")), row)
        self.sync(*CODEX, "--dry-run")
        self.assertFalse((self.root / ".codex").exists())
        self.assertFalse((self.root / LOG).exists())
        self.assertEqual(json.loads((self.root / LOCAL_LOCK).read_text()), old)

        self.sync(*CODEX)
        state = json.loads((self.root / LOCAL_LOCK).read_text())
        self.assertEqual(set(state) - set(old), {CONFIG, DEVELOPER, REVIEWER})
        self.assertNotIn(LOG, state)
        self.assertEqual((self.root / LOG).read_bytes(), (ROOT / "agents/templates/experiments.md").read_bytes())
        self.assertIn("](docs/experiments.md)", (self.root / "AGENTS.md").read_text())
        self.assertIn("EcoFlow Shopify", (self.root / DEVELOPER).read_text())
        self.assertEqual((self.root / RULES).read_bytes(), (ROOT / RULES).read_bytes())
        self.assertIn("需要复制 0 项", self.sync())
        self.assertIn("需要复制 0 项", self.sync(*CODEX))
        self.cli(CHECK, str(self.root))

        # Upgrade a managed role with no opt-in flag. Keep the local log independent.
        log = self.write(LOG, "local record")
        original = (self.root / REVIEWER).read_bytes()
        old_role = self.write(REVIEWER, "previous version")
        state[REVIEWER] = hashlib.sha256(old_role.read_bytes()).hexdigest()
        self.write(LOCAL_LOCK, json.dumps(state))
        self.sync()
        self.assertEqual(old_role.read_bytes(), original)
        self.assertEqual(log.read_text(), "local record")
        log.unlink()
        state = json.loads((self.root / LOCAL_LOCK).read_text())
        del state[CONFIG]
        self.write(LOCAL_LOCK, json.dumps(state))
        self.assertIn("需要复制 0 项", self.sync())
        self.assertIn(CONFIG, json.loads((self.root / LOCAL_LOCK).read_text()))
        self.sync(*CODEX)
        self.assertFalse(log.exists())

    def test_us_existing_files_require_only_a_baseline_change(self):
        self.write(".gitignore", IGNORES)
        self.sync("--store", "ecoflow-tech")
        log = self.write(LOG, "site history")
        workflow = (ROOT / "agents/workflow.md").read_text()
        entry = self.root / "AGENTS.md"
        self.write("AGENTS.md", entry.read_text() + "\n" + workflow)
        for name, effort in [(CONFIG, "high"), (DEVELOPER, "high"), (REVIEWER, "xhigh")]:
            text = (ROOT / "agents/codex" / name.split("/")[-1]).read_text()
            self.assertIn('model = "gpt-6.3-astra"', text)
            self.assertIn(f'model_reasoning_effort = "{effort}"', text)
            self.write(name, text.replace("{{prefix}}", "EcoFlow US "))
        self.assertIn("max_concurrent_threads_per_session = 2", (self.root / CONFIG).read_text())
        self.assertIn("EcoFlow US Shopify", (self.root / REVIEWER).read_text())
        row = json.loads(self.sync(*CODEX, "--json"))
        self.assertTrue(row["baseline_changed"])
        self.assertEqual(row["pending"], [])
        self.assertIn("需要复制 0 项", self.sync(*CODEX))
        self.assertEqual(log.read_text(), "site history")
        self.assertEqual(json.loads(self.sync("--json"))["status"], "current")

    def test_generic_team_keeps_own_entry_and_clones_both_roles(self):
        entry = self.write("AGENTS.md", "Team rules: read .agents/shopify-harness.md")
        self.write("CLAUDE.md", "Team Claude rules")
        self.sync(*GENERIC, *CODEX)
        self.assertTrue(entry.read_text().startswith("Team rules"))
        self.assertEqual((self.root / "CLAUDE.md").read_text(), "Team Claude rules")
        self.assertIn("](../docs/experiments.md)", (self.root / RULES).read_text())
        for name in (DEVELOPER, REVIEWER):
            self.assertIn('description = "Shopify ', (self.root / name).read_text())
        self.git("add", ".")
        self.git("commit", "-qm", "install fixture")
        clone = self.root / "clone"
        self.git("clone", "-q", str(self.root), str(clone))
        self.cli(CHECK, *GENERIC, str(clone))
        self.cli(clone / ".agents/scripts/discover-theme.py", "--root", str(clone), "--doctor")
        self.git("rm", "-q", REVIEWER)
        self.assertIn(REVIEWER, self.sync(*GENERIC, expect=1))
        self.assertFalse((self.root / REVIEWER).exists())

    def test_custom_config_never_enables_module_or_gets_replaced(self):
        config = self.write(CONFIG, "custom")
        notes = self.write(".codex/notes.md", "unrelated legacy file")
        self.write(LOCK, json.dumps({".codex/notes.md": hashlib.sha256(notes.read_bytes()).hexdigest()}))
        self.sync(*GENERIC)
        self.assertEqual(notes.read_text(), "unrelated legacy file")
        self.assertNotIn(CONFIG, json.loads((self.root / LOCK).read_text()))
        before = (self.root / RULES).read_bytes()
        self.assertIn(CONFIG, self.sync(*GENERIC, *CODEX, expect=1))
        self.assertEqual((self.root / RULES).read_bytes(), before)
        self.assertEqual(config.read_text(), "custom")
        self.assertFalse((self.root / DEVELOPER).exists())
        self.assertFalse((self.root / LOG).exists())

    def test_local_protects_all_new_paths_and_deletions(self):
        args = (*GENERIC, "--mode", "local", *CODEX)
        self.write(".gitignore", ".agents/\n.tmp/\n")
        error = self.sync(*args, expect=1)
        for name in (CONFIG, LOG):
            self.assertIn(name, error)
        self.assertFalse((self.root / RULES).exists())
        self.write(".gitignore", IGNORES)
        self.sync(*args)
        self.git("add", "-f", DEVELOPER)
        self.assertIn(DEVELOPER, self.sync(*args, expect=1))
        (self.root / REVIEWER).unlink()
        self.assertIn(REVIEWER, self.sync(*args, expect=1))
        self.assertFalse((self.root / REVIEWER).exists())

    def test_team_ignore_and_symlink_conflicts_precede_writes(self):
        self.write(".gitignore", ".codex/\n")
        self.assertIn(CONFIG, self.sync("--mode", "team", *CODEX, expect=1))
        self.assertFalse((self.root / LOCK).exists())
        self.write(".gitignore", "")
        self.write(LOG, "custom")
        (self.root / ".codex").symlink_to(self.root / "docs")
        self.sync("--mode", "team", *CODEX, expect=1)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / CONFIG).exists())

    def test_log_deletion_blocks_first_install(self):
        self.write(LOG, "previous experiments")
        self.git("add", LOG)
        self.git("commit", "-qm", "log fixture")
        self.git("rm", "-q", LOG)
        self.assertIn(LOG, self.sync(*GENERIC, *CODEX, expect=1))
        self.assertFalse((self.root / RULES).exists())
        self.assertFalse((self.root / LOG).exists())
