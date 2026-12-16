import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".codex/runtime/phase0_judge.py"
COPIES = (
    ".codebuddy/runtime/phase0_judge.py",
    ".claude/runtime/phase0_judge.py",
    ".cursor/runtime/phase0_judge.py",
)


def run(*args, check=True):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        text=True,
        capture_output=True,
        check=check,
    )


def rationale(size):
    return json.dumps([
        {"name": name, "measured": f"{size} fixture", "bucket": size}
        for name in ("代码改动量", "影响模块数", "风险等级")
    ], ensure_ascii=False)


class Phase0JudgeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state_path = Path(directory.name) / "workflow-state.json"
        self.state_path.write_text(
            json.dumps({"size_class": None, "decisions": [], "updated_at": ""}),
            encoding="utf-8",
        )

    def state(self):
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def test_records_size_and_decision(self):
        result = run("--state", self.state_path, "--size", "medium", "--rationale", rationale("medium"))
        self.assertIn("size_class=medium", result.stdout)
        state = self.state()
        self.assertEqual("medium", state["size_class"])
        self.assertEqual(1, len(state["decisions"]))
        entry = state["decisions"][0]
        self.assertEqual("phase0_size_judge", entry["kind"])
        self.assertEqual("medium", entry["size"])
        self.assertEqual(
            ["代码改动量", "影响模块数", "风险等级"],
            [item["name"] for item in entry["payload"]],
        )
        self.assertTrue(state["updated_at"])

    def test_rejects_rationale_that_contradicts_size(self):
        result = run(
            "--state", self.state_path, "--size", "small",
            "--rationale", rationale("medium"), check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("highest bucket is medium", result.stderr)
        self.assertIsNone(self.state()["size_class"])
        self.assertEqual([], self.state()["decisions"])

    def test_rejects_malformed_rationale(self):
        for payload, message in (
            (json.dumps([{"name": "代码改动量", "measured": "", "bucket": "small"}]),
             "measured must be a non-empty string"),
            (json.dumps([{"name": "代码改动量", "measured": "2 文件", "bucket": "tiny"}]),
             "bucket must be small, medium or large"),
            (json.dumps({"name": "代码改动量", "measured": "2 文件", "bucket": "small"}),
             "must be a non-empty array"),
            ("not json", "must be valid JSON"),
        ):
            result = run(
                "--state", self.state_path, "--size", "small",
                "--rationale", payload, check=False,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn(message, result.stderr)
        self.assertIsNone(self.state()["size_class"])
        self.assertEqual([], self.state()["decisions"])

    def test_requires_rejudge_to_change_an_existing_size(self):
        run("--state", self.state_path, "--size", "small", "--rationale", rationale("small"))
        result = run(
            "--state", self.state_path, "--size", "medium",
            "--rationale", rationale("medium"), check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--rejudge", result.stderr)
        self.assertEqual("small", self.state()["size_class"])
        run(
            "--state", self.state_path, "--size", "medium",
            "--rationale", rationale("medium"), "--rejudge",
        )
        state = self.state()
        self.assertEqual("medium", state["size_class"])
        self.assertEqual(["small", "medium"], [entry["size"] for entry in state["decisions"]])

    def test_identical_judgement_is_not_duplicated(self):
        for _ in range(2):
            result = run("--state", self.state_path, "--size", "small", "--rationale", rationale("small"))
        self.assertIn("already recorded", result.stdout)
        self.assertEqual(1, len(self.state()["decisions"]))

    def test_missing_state_file_fails(self):
        result = run(
            "--state", self.state_path.with_name("missing.json"),
            "--size", "small", "--rationale", rationale("small"), check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("state file not found", result.stderr)

    def test_all_host_copies_are_identical(self):
        expected = SCRIPT.read_text(encoding="utf-8")
        for relative in COPIES:
            self.assertEqual(expected, (ROOT / relative).read_text(encoding="utf-8"), relative)


if __name__ == "__main__":
    unittest.main()
