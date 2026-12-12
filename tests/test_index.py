import json
from test_verify import ROOT, SCRIPTS, ThemeRepo

BUILD = SCRIPTS / "build-theme-index.py"
FIND = SCRIPTS / "find-usages.py"
IMPACT = SCRIPTS / "analyze-impact.py"


class IndexTests(ThemeRepo):
    def report(self, tool, *args):
        return json.loads(self.cli(tool, "--json", *args))

    def test_installed_tools_and_cache(self):
        self.cli(ROOT / "sync-to-theme.py", "--profile", "generic", str(self.root))
        scripts = self.root / ".agents/scripts"
        self.cli(scripts / BUILD.name, "--output", "index.json")
        data = self.report(scripts / FIND.name, "hero", "--index", "index.json")
        self.assertEqual(data["enabled_templates"], ["templates/index.json"])
        self.cli(BUILD, "--output", "index.json", expect=1)
        self.write("sections/hero.liquid", "edited")
        self.assertIn("过期", self.cli(FIND, "hero", "--index", "index.json", expect=1))
        self.assertIn("templates/index.json", self.report(scripts / IMPACT.name)["after"])

    def test_transitive_refs_cycles_and_disabled(self):
        self.write("sections/hero.liquid", """{% comment %}{% render 'ignored' %}{% endcomment %}
          {%- liquid
            render 'card'
            include 'copy'
          -%}
          {% content_for 'block', type: 'icon', id: 'x' %}""")
        self.write("snippets/card.liquid", "{% render 'copy' %}{{ 'card.css' | asset_url }}")
        self.write("snippets/copy.liquid", "{% include 'card' %}")
        self.write("assets/card.css", "p{background:url('./cover.png')}")
        self.write("assets/cover.png", "fixture")
        self.write("blocks/icon.liquid", "icon")
        self.write("templates/product.json", '''/* comment */{
          "sections":{"b":{"type":"hero","disabled":true},"a":{"type":"hero"}},
          "order":["b","a",],}''')
        self.write("templates/product.context.us.json",
                   '{"parent":"product.json","sections":{"a":{"disabled":true}}}')
        data = self.report(FIND, "hero")
        self.assertEqual(data["multiple"], ["templates/product.context.us.json", "templates/product.json"])
        self.assertEqual(data["enabled_templates"], ["templates/index.json", "templates/product.json"])
        self.assertEqual([i["id"] for i in data["instances"] if i["template"] == "templates/product.json"], ["b", "a"])
        self.assertEqual(data["dependencies"], ["assets/card.css", "assets/cover.png", "blocks/icon.liquid",
                                                "snippets/card.liquid", "snippets/copy.liquid"])
        image = self.report(FIND, "assets/cover.png")
        self.assertEqual(image["templates"], data["templates"])
        self.assertEqual(image["paths"]["templates/index.json"],
                         ["templates/index.json", "sections/hero.liquid", "snippets/card.liquid",
                          "assets/card.css", "assets/cover.png"])
        self.assertEqual(self.report(FIND, "templates/product.json")["templates"], ["templates/product.context.us.json"])

    def test_layout_group_and_nested_blocks(self):
        self.write("layout/theme.liquid", "{% sections 'header-group' %}")
        self.write("sections/header-group.json", '''{"sections":{"h":{"type":"hero",
            "blocks":{"a":{"type":"row","blocks":{"b":{"type":"icon"}}}}}},"order":["h"]}''')
        self.write("blocks/icon.liquid", "example")
        self.write("templates/page.liquid", "{% layout none %}")
        self.assertEqual(self.report(FIND, "blocks/icon.liquid")["templates"], ["templates/index.json"])
        self.write("templates/page.json", '{"sections": ')
        self.assertIn("templates/page.json", self.report(BUILD)["warnings"][0])

    def test_deleted_and_renamed_callers_and_staged_context(self):
        self.write("sections/hero.liquid", "{% render 'card' %}")
        self.write("snippets/card.liquid", "example")
        self.git("add", ".")
        self.git("commit", "-qm", "add card")
        self.git("mv", "snippets/card.liquid", "snippets/renamed.liquid")
        self.write("templates/index.json", '{"sections":{},"order":[]}')
        self.write("templates/product.json", '{"sections":{"s":{"type":"hero"}},"order":["s"]}')
        staged = self.report(IMPACT, "--staged")
        self.assertEqual(staged["changed"], ["snippets/card.liquid", "snippets/renamed.liquid"])
        self.assertEqual(staged["before"], ["templates/index.json"])
        self.assertEqual(staged["missing_after"], ["snippets/card.liquid"])
        sample = staged["recommendations"][0]
        self.assertEqual(sample["template"], "templates/index.json")
        self.assertNotIn("模板直接变更", sample["reasons"])
        self.assertEqual(sample["path"], ["templates/index.json", "sections/hero.liquid", "snippets/card.liquid"])
        self.assertIn("templates/product.json", self.report(IMPACT)["templates"])
        self.git("add", ".")
        self.git("commit", "-qm", "change templates")
        self.assertEqual(self.report(IMPACT)["changed"], [])
        self.assertIn("templates/product.json", self.report(IMPACT, "--base", "HEAD~1")["changed"])

    def test_disabled_only_and_new_missing_dependency(self):
        self.write("templates/index.json", '{"sections":{"a":{"type":"hero","disabled":true}},"order":["a"]}')
        self.git("add", ".")
        self.git("commit", "-qm", "disabled")
        self.write("sections/hero.liquid", "{% render 'absent' %}")
        result = self.report(IMPACT)
        self.assertEqual(result["after"], ["templates/index.json"])
        self.assertEqual(result["missing_after"], ["snippets/absent.liquid"])
        self.assertEqual(result["recommendations"], [])

    def test_market_override_and_representative_template(self):
        self.write("templates/index.context.us.json",
                   '{"parent":"index.json","sections":{"main":{"disabled":true}}}')
        self.write("templates/product.json", json.dumps({
            "sections": {"one": {"type": "hero", "disabled": True}, "two": {"type": "hero"}},
            "order": ["one", "two"]}))
        self.git("add", ".")
        self.git("commit", "-qm", "market and repeated instances")
        self.write("sections/hero.liquid", "<p>edited</p>")
        report = self.report(IMPACT)
        self.assertEqual(report["enabled_after"], ["templates/index.json", "templates/product.json"])
        self.assertIn("templates/index.context.us.json", report["after"])
        product = report["recommendations"][0]
        self.assertEqual(product["template"], "templates/product.json")
        self.assertEqual(product["reasons"], ["product", "多实例", "含禁用实例"])

    def test_layout_does_not_hide_narrower_changes(self):
        self.write("sections/hero.liquid", "{% render 'card' %}")
        self.write("snippets/card.liquid", "before")
        self.git("add", ".")
        self.git("commit", "-qm", "card")
        self.write("layout/theme.liquid", "changed layout")
        self.write("snippets/card.liquid", "after")
        examples = self.report(IMPACT)["examples_by_change"]
        self.assertEqual(examples["layout/theme.liquid"], ["templates/index.json", "layout/theme.liquid"])
        self.assertEqual(examples["snippets/card.liquid"],
                         ["templates/index.json", "sections/hero.liquid", "snippets/card.liquid"])
