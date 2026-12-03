import json
import pathlib
import unittest

from ai.matching import scoring

W = {"image": 0.35, "description": 0.40, "structured": 0.25}
CASES = json.loads((pathlib.Path(__file__).parents[2] / "sample_data/matching_cases.json").read_text())


class ScoringTests(unittest.TestCase):
    def test_cosine(self):
        self.assertAlmostEqual(scoring.cosine([1, 0], [1, 0]), 1.0)
        self.assertAlmostEqual(scoring.cosine([1, 0], [0, 1]), 0.0)
        self.assertIsNone(scoring.cosine([1], [1, 2]))
        self.assertIsNone(scoring.cosine(None, [1]))

    def test_missing_image_is_not_faked(self):
        s = scoring.score_pair(CASES[0]["lost"], CASES[0]["found"], W)
        self.assertFalse(s["imageUsed"])
        self.assertIsNone(s["components"]["image"])

    def test_image_used_when_embeddings_exist(self):
        a = {**CASES[0]["lost"], "imageEmbedding": [1, 0, 0]}
        b = {**CASES[0]["found"], "imageEmbedding": [1, 0, 0]}
        s = scoring.score_pair(a, b, W)
        self.assertTrue(s["imageUsed"])
        self.assertEqual(s["components"]["image"], 1.0)

    def test_cases(self):
        totals = {c["name"]: scoring.score_pair(c["lost"], c["found"], W) for c in CASES}
        self.assertGreater(totals["strong match"]["total"], 0.5)
        self.assertLess(totals["contradicting brand and colour"]["total"], 0.3)
        self.assertEqual(sorted(totals["contradicting brand and colour"]["contradictions"]), ["brand", "colour", "model"])
        mid = totals["missing optional fields not rejected"]["total"]
        self.assertGreater(mid, 0.35)  # missing optional attributes are NOT a rejection

    def test_rank_top_k_and_threshold(self):
        src = CASES[0]["lost"]
        cands = [CASES[0]["found"], CASES[1]["found"]] * 4
        top = scoring.rank(src, cands, W, min_score=0.3, top_k=5)
        self.assertLessEqual(len(top), 5)
        self.assertTrue(all(t[0] >= 0.3 for t in top))

    def test_rule_evaluation_never_confirms(self):
        s = scoring.score_pair(CASES[0]["lost"], CASES[0]["found"], W)
        ev = scoring.rule_based_evaluation(CASES[0]["lost"], CASES[0]["found"], s)
        self.assertNotIn("confirmed", json.dumps(ev).lower())
        self.assertIn("image comparison", ev["missing_information"])


if __name__ == "__main__":
    unittest.main()
