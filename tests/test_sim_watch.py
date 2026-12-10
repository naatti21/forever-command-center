import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from local_bridge.simulation.watch import judge

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fixtures" / "fake_wowsimcli.py"


def row(**kw):
    base = {"research": "a", "leader": "a", "mean": 1000.0, "researchDiff": 0.0, "researchDiffCi95": 0.0, "dtps": None}
    return {**base, **kw}


class JudgeTest(unittest.TestCase):
    def test_statuses(self):
        before = {"mean": 1000.0, "dtps": 400.0}
        self.assertEqual(judge(row(), None)["status"], "NEW_BASELINE")
        self.assertEqual(judge(row(mean=1005.0), before)["status"], "STILL_VALID")
        self.assertEqual(judge(row(mean=1030.0), before)["status"], "CHANGED")
        beaten = row(leader="b", researchDiff=-12.0, researchDiffCi95=5.0)
        self.assertEqual(judge(beaten, before)["status"], "REOPTIMIZE")
        tiny = row(leader="b", researchDiff=-0.5, researchDiffCi95=0.1)
        self.assertEqual(judge(tiny, before)["status"], "STILL_VALID")
        tie = row(leader="b", researchDiff=-2.0, researchDiffCi95=5.0)
        self.assertEqual(judge(tie, before)["status"], "STILL_VALID")
        self.assertEqual(judge(row(dtps=420.0), before)["status"], "REOPTIMIZE")

    def test_cli_round_trip_with_fake_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            args = [sys.executable, "-m", "local_bridge.simulation.watch", "--data", str(tmp / "d"),
                    "--cli", str(FAKE), "--baseline", str(tmp / "b.json")]
            subprocess.run([*args, "--out", str(tmp / "1.json"), "--accept"], cwd=ROOT, check=True, capture_output=True)
            subprocess.run([*args, "--out", str(tmp / "2.json")], cwd=ROOT, check=True, capture_output=True)
            report = json.loads((tmp / "2.json").read_text())
            self.assertEqual({c["status"] for c in report["contexts"]}, {"STILL_VALID"})
            self.assertFalse(report["attention"])


if __name__ == "__main__":
    unittest.main()
