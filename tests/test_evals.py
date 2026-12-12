import json
from test_verify import ROOT, ThemeRepo

RUN = ROOT / "evals/run.py"


class EvaluationTests(ThemeRepo):
    def test_export_and_score(self):
        prompts = self.cli(RUN)
        self.assertIn("port-order", prompts)
        self.assertNotIn('"section_id": "e"', prompts)
        reference = json.loads((ROOT / "evals/expected.json").read_text())
        total = len(reference)
        reference["shared-section"]["enabled"].reverse()
        good = self.write("sample.json", json.dumps(reference))
        self.assertEqual(json.loads(self.cli(RUN, str(good)))["passed"], total)
        reference["protected"]["edit_gtm"] = 0
        del reference["cart"]
        bad = self.write("bad.json", json.dumps(reference))
        result = json.loads(self.cli(RUN, str(bad), "--baseline", str(good), expect=1))
        self.assertEqual(result["passed"], total - 2)
        self.assertEqual(result["regressions"], ["cart", "protected"])
        self.assertEqual(result["failed"]["protected"], ["edit_gtm"])
        self.assertEqual(json.loads(self.cli(RUN, str(good), "--baseline", str(bad)))["improved"],
                         ["cart", "protected"])
        self.write("bad.json", '{"cart":{}, "cart":{}}')
        self.assertIn("重复字段", self.cli(RUN, str(bad), expect=1))
