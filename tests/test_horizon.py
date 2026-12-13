"""The simulation horizon must represent at least one sampled year."""
import contextlib
import io
import unittest
from unittest.mock import patch

from resiliency.cli import main
from resiliency.policies import P0
from resiliency.sim import ladder, simulate


class TestHorizon(unittest.TestCase):
    def test_invalid_horizon_refused_before_sampling(self):
        with patch("resiliency.sim.random.Random") as rng:
            for value in (-1, 0, True, False, 1.5, "2", None):
                with self.subTest(years=value):
                    with self.assertRaisesRegex(ValueError, "years must be a positive integer"):
                        simulate(P0, years=value)
                    with self.assertRaisesRegex(ValueError, "years must be a positive integer"):
                        ladder([], years=value)
            rng.assert_not_called()
        self.assertEqual(ladder([P0], years=1), [simulate(P0, years=1)])

    def test_cli_refusal_and_recovery(self):
        for args in (["ladder"], ["policy", "-p", "P0"]):
            for years in ("-1", "0"):
                with self.subTest(args=args, years=years):
                    err, out = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                        with self.assertRaises(SystemExit) as exc:
                            main(args + ["--years", years])
                    self.assertEqual(exc.exception.code, 2)
                    self.assertIn("years must be a positive integer", err.getvalue())
                    self.assertEqual(out.getvalue(), "")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(args + ["--years", "10", "--seed", "7"]), 0)
            self.assertIn("P0", out.getvalue())

    def test_short_horizon_does_not_turn_no_outage_into_a_gain(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main(["ladder", "--years", "1", "--seed", "7"])
        text = out.getvalue()
        self.assertIn("no outage", text)
        self.assertNotIn("9.0 nines", text)
        self.assertNotIn("extra nines", text)

    def test_sparse_endpoint_gain_suppressed_even_with_outages(self):
        for years, count in ((5, 25), (10, 57)):
            with self.subTest(years=years), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["ladder", "--years", str(years), "--seed", "1"]), 0)
                text = out.getvalue()
                self.assertIn("SIMULATED", text)
                self.assertIn("uncertainty not quantified", text)
                self.assertIn(f"R2 outage episodes: P0 {count}, P4 1", text)
                self.assertIn("R2 gain unavailable", text)
                self.assertIn("2,000", text)
                self.assertNotIn("extra nines", text)

    def test_total_counts_are_not_recovered_from_rounded_rates(self):
        from resiliency.policies import P4
        r2 = simulate(P4, years=7, seed=4).classes["R2"]
        self.assertEqual(r2.episodes, 2)
        self.assertNotEqual(r2.episodes_per_year * 7, r2.episodes)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["policy", "-p", "P4", "--years", "7", "--seed", "4"]), 0)
        self.assertIn("2 total episodes", out.getvalue())
        self.assertIn("uncertainty not quantified", out.getvalue())

    def test_comparison_horizon_and_recovery(self):
        from validation import YEARS
        self.assertEqual(YEARS, 2000)
        for years in (YEARS - 1, YEARS):
            with self.subTest(years=years), contextlib.redirect_stdout(io.StringIO()) as out:
                args = ["ladder"] if years == YEARS else ["ladder", "--years", str(years)]
                self.assertEqual(main(args), 0)
                text = out.getvalue()
                self.assertIn("R2 outage episodes", text)
                self.assertIn("uncertainty not quantified", text)
                self.assertEqual("extra nines" in text, years == YEARS)
                self.assertEqual("R2 gain unavailable" in text, years < YEARS)
