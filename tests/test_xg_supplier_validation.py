import math
import unittest

from spielraum.adapters.validate_xg_supplier import compare_supplier, parse_supplier


class SupplierValidationTests(unittest.TestCase):
    def setUp(self):
        self.reference = {"fixture_id": "2627-01-fcb-vfb", "home": "bayern", "away": "stuttgart",
            "kickoff_utc": "2026-08-28T19:30:00+00:00", "home_goals": 5, "away_goals": 1,
            "home_xg": 4.07897, "away_xg": 1.24951, "source": "Understat cached"}
        self.row = {"home": "bayern", "away": "stuttgart", "date": "2026-08-28",
            "goals": (5, 1), "xg": (4.08, 1.25)}

    def test_both_teams_must_match_at_published_precision(self):
        result = compare_supplier([self.row], [self.reference])
        self.assertTrue(result["matches_existing_values"])
        self.assertFalse(result["fallback_enabled"])
        self.row["xg"] = (4.08, 0.78)
        self.assertFalse(compare_supplier([self.row], [self.reference])["matches_existing_values"])

    def test_missing_stale_or_reversed_fixtures_never_pass(self):
        for rows in ([], [{**self.row, "date": "2025-08-28"}],
                     [{**self.row, "home": "stuttgart", "away": "bayern"}]):
            result = compare_supplier(rows, [self.reference])
            self.assertFalse(result["matches_existing_values"])
            self.assertEqual(result["missing_fixtures"], [self.reference["fixture_id"]])

    def test_scores_and_duplicates_are_checked(self):
        result = compare_supplier([{**self.row, "goals": (3, 1)}], [self.reference])
        self.assertFalse(result["matches_existing_values"])
        self.assertEqual(result["score_conflicts"], [self.reference["fixture_id"]])
        with self.assertRaises(ValueError):
            compare_supplier([self.row, self.row], [self.reference])

    def test_empty_reference_or_nonfinite_values_never_pass(self):
        self.assertFalse(compare_supplier([self.row], [])["matches_existing_values"])
        for value in (math.nan, math.inf, -1):
            with self.assertRaises(ValueError):
                compare_supplier([{**self.row, "xg": (value, 1.25)}], [self.reference])

    def test_csv_missing_xg_is_not_zero_and_zero_is_a_real_value(self):
        header = b'Date,HomeTeam,AwayTeam,FTHG,FTAG,HxG,AxG\n'
        missing = b'28/08/2026,Bayern Munich,Stuttgart,5,1,,1.25\n'
        zero = b'28/08/2026,Bayern Munich,Stuttgart,5,1,0,1.25\n'
        self.assertEqual(parse_supplier(header + missing, "football-data"), [])
        self.assertEqual(parse_supplier(header + zero, "football-data")[0]["xg"], (0, 1.25))

    def test_sportmonks_only_accepts_completed_fixtures(self):
        raw = b'status,home,away,date,home_goals,away_goals,home_xg,away_xg\n'
        raw += b'full_time,FC Union Berlin,FSV Mainz 05,2026-09-01,0,0,0.2,0.3\n'
        raw += b'not_started,Bayern Munich,Stuttgart,2026-12-01,,,,\n'
        rows = parse_supplier(raw, "xgtables-sportmonks")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["home"], rows[0]["away"]), ("union", "mainz"))
