import importlib.util
import json
import unittest
from pathlib import Path

SCRIPT_PATH = (
    Path(__file__).resolve().parent.parent
    / "skills"
    / "project-map"
    / "scripts"
    / "render_map.py"
)
spec = importlib.util.spec_from_file_location("render_map", SCRIPT_PATH)
render_map = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(render_map)


class TestRenderMap(unittest.TestCase):
    def _sample_spec(self):
        return {
            "title": "Demo <Script> Map",
            "nodes": [
                {
                    "id": "main",
                    "label": "run_main.m",
                    "group": "main",
                    "path": "run_main.m",
                    "summary": "Entry runner",
                    "inputs": ["model.mph"],
                    "outputs": ["data.csv"],
                },
                {
                    "id": "helper",
                    "label": "src/helper.m",
                    "group": "core",
                    "path": "src/helper.m",
                    "summary": "Core extraction",
                },
                {
                    "id": "data",
                    "label": "output/data.csv",
                    "group": "data",
                    "path": "output/data.csv",
                    "summary": "Merged table",
                },
            ],
            "edges": [
                {"from": "helper", "to": "main", "kind": "call", "label": "calls"},
                {"from": "main", "to": "data", "kind": "data", "label": "outputs"},
            ],
        }

    def test_render_html_preserves_direction_and_escapes_xss(self):
        html_zh = render_map.render_html(self._sample_spec(), lang="zh")
        self.assertIn('<html lang="zh-CN">', html_zh)
        self.assertIn("Demo \\u003cScript> Map", html_zh) if "\\u003c" in html_zh else self.assertIn("&lt;Script&gt;", html_zh)

        for line in html_zh.splitlines():
            if line.startswith("const RAW_NODES = "):
                nodes = json.loads(line[len("const RAW_NODES = "):-1])
                by_id = {n["id"]: n for n in nodes}
                self.assertEqual(by_id["main"]["size"], 40.0)
                self.assertEqual(by_id["helper"]["size"], 25.0)
            elif line.startswith("const RAW_EDGES = "):
                edges = json.loads(line[len("const RAW_EDGES = "):-1])
                self.assertEqual(edges[0]["from"], "helper")
                self.assertEqual(edges[0]["to"], "main")
                self.assertEqual(edges[0]["dashes"], [6, 4])
                self.assertEqual(edges[1]["dashes"], False)

    def test_unknown_edge_endpoint_raises(self):
        bad = self._sample_spec()
        bad["edges"].append({"from": "main", "to": "missing", "kind": "data", "label": "x"})
        with self.assertRaises(ValueError):
            render_map.render_html(bad, lang="en")


if __name__ == "__main__":
    unittest.main()
