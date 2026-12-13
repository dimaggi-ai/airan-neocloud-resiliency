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
