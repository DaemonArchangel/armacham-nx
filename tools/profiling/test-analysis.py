import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

trace = load("analyze-frame-trace")
symbol = load("symbolize-stack-log")

class AnalysisTests(unittest.TestCase):
    def test_hitches(self):
        rows = [
            dict(swap="1", elapsed_us="0", interval_us="0", vblank="0", custom="0"),
            dict(swap="2", elapsed_us="30000", interval_us="30000", vblank="2", custom="2"),
            dict(swap="3", elapsed_us="110000", interval_us="80000", vblank="7", custom="10"),
            dict(swap="4", elapsed_us="170000", interval_us="60000", vblank="10", custom="6"),
        ]
        h = trace.hitch_analysis(rows, 50, 1)
        self.assertEqual(h["slow_count"], 2)
        self.assertEqual(h["normal_count"], 1)
        self.assertEqual(h["metric_comparison"]["custom"]["ratio"], 4)
        self.assertEqual(h["worst_intervals"][0]["swap"], 3)
        self.assertEqual(len(h["worst_intervals"]), 1)
        self.assertEqual(trace.hitch_analysis(rows, 100)["metric_comparison"], {})
        with self.assertRaises(ValueError):
            trace.hitch_analysis(rows, float("nan"))

    def test_symbolization(self):
        s = symbol.Symbols(
            "00001000 T _start\n"
            "00001100 00000020 T sub_82123456\n"
            "00001100 00000020 T __imp__sub_82123456\n"
            "00001200 00000010 t native_fn\n"
        )
        self.assertEqual(s.lookup(0x105), ("__imp__sub_82123456", 5))
        self.assertIsNone(s.lookup(0x120))
        self.assertEqual(s.lookup(0x20f), ("native_fn", 15))
        text = s.annotate("pc imagen+0x105 lr imagen+0x120 0x123456")
        self.assertIn("PPC function 0x82123456", text)
        self.assertIn("imagen+0x120 [unresolved]", text)
        self.assertTrue(text.endswith("0x123456"))
        with self.assertRaises(ValueError):
            symbol.Symbols("00001000 00000010 T other")

if __name__ == "__main__":
    unittest.main()
