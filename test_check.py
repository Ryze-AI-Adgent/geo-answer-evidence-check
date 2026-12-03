import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class EvidenceTest(unittest.TestCase):
    def run_cli(self, gold="examples/gold.jsonl"):
        return subprocess.run(
            [sys.executable, "-B", "check.py", "examples/answers.jsonl", "examples/sources.jsonl",
             "--target-page", "https://example.com/guide", "--target-repo", "example-owner/evidence-demo",
             "--gold", gold],
            cwd=Path(__file__).parent, capture_output=True, text=True,
        )

    def test_evidence_signals_are_independent(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        rows = report["answers"]
        labels = ["EXACT_SUPPORTED", "OTHER_PATH", "DOMAIN_ONLY", "EXACT_SPAN_MISMATCH", "SOURCE_UNKNOWN"]
        self.assertEqual([row["label"] for row in rows], labels)
        self.assertEqual([row["target_repo_best_rank"] for row in rows], [1, None, 2, None, None])
        self.assertEqual([row["target_host_mentioned"] for row in rows], [True, True, True, False, None])
        self.assertEqual([row["target_page_cited"] for row in rows], [True, False, False, True, None])
        self.assertEqual([row["target_page_opened"] for row in rows], [True, False, None, False, None])
        self.assertEqual([row["target_repo_root_opened"] for row in rows], [False, False, None, False, None])
        self.assertTrue(rows[0]["target_repo_detail_opened"])
        self.assertTrue(rows[1]["target_page_search_hit"])
        self.assertFalse(rows[1]["target_repo_recommended"])
        self.assertIsNone(rows[4]["target_repo_recommended"])
        self.assertEqual(rows[3]["evidence"]["captured"], "2026-11-21")
        self.assertIn("45 minutes", rows[3]["evidence"]["span"])
        self.assertEqual(len(report["review_queue"]), 4)
        self.assertEqual(report["confusion"], {label: {label: 1} for label in labels})

    def test_distinct_first_place_tie_is_not_an_unambiguous_win(self):
        target = "example-owner/evidence-demo"
        contested = [{"rank": 1, "target": target}, {"rank": 1, "target": "other-owner/comparison"}]
        equivalent = [{"rank": 1, "target": target}, {"rank": 1, "target": "https://github.com/" + target}]
        examples = [
            {"id": "tie", "recommendations": contested},
            {"id": "same-project", "recommendations": equivalent},
            {"id": "no-observation"},
            {"id": "none", "recommendations": []},
        ]
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp, "recommendations.jsonl")
            path.write_text("\n".join(map(json.dumps, examples)), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", "check.py", str(path), "examples/sources.jsonl",
                 "--target-page", "https://example.com/guide", "--target-repo", target],
                cwd=Path(__file__).parent, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        rows = json.loads(result.stdout)["answers"]
        self.assertEqual([row["target_repo_best_rank"] for row in rows], [1, 1, None, None])
        self.assertEqual([row["rank_1_ambiguous"] for row in rows], [True, False, None, False])
        self.assertEqual([row["target_repo_unambiguous_top1"] for row in rows], [None, True, None, False])

    def test_missing_gold_file(self):
        result = self.run_cli("examples/missing.jsonl")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing.jsonl", result.stderr)
        self.assertEqual(result.stdout, "")
