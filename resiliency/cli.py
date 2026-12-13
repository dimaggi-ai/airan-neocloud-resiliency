"""airan-resiliency: what does each rung of the resilience ladder buy?

Subcommands:
  ladder [--years N] [--seed S]     P0->P4, per-class availability + cost
  policy -p P [--years N]           one policy in detail
  transports                        the calibrated failure catalog
"""

import argparse
import sys

from .classes import CLASSES
from .policies import LADDER, policy
from .sim import _validate_years, ladder, simulate
from .transports import CATALOG

# The study's reseeding registry (validation.py, YEARS) compares policies
# at this horizon. It is a reporting convention, not a confidence test.
COMPARISON_YEARS = 2000


def _sample_note(args) -> None:
    print(f"SIMULATED: {args.years} years/policy, seed {args.seed}. "
          "Single-seed estimates, uncertainty not quantified.")


def _fmt_avail(cr) -> str:
    if cr.availability == 1.0:
        return "100% (no outage)" if cr.episodes == 0 else "~100% (rounded)"
    pct = cr.availability * 100
    return f"{pct:.4f}% ({cr.nines:.1f} nines)"


def _cmd_ladder(args) -> int:
    results = ladder(LADDER, years=args.years, seed=args.seed)
    base = results[0]
    _sample_note(args)
    hdr = (f"{'policy':<8}{'$/mo':>7}   "
           + "".join(f"{c.name+' avail':<22}" for c in CLASSES)
           + "R2 retention")
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        row = f"{r.policy:<8}{r.monthly_usd:>7,.0f}   "
        for c in CLASSES:
            row += f"{_fmt_avail(r.classes[c.name]):<22}"
        row += f"{r.classes['R2'].retention * 100:.3f}%"
        print(row)
        print(f"         ({r.label})")
    first, last = base.classes["R2"], results[-1].classes["R2"]
    print(f"\nR2 outage episodes: P0 {first.episodes}, P4 {last.episodes}")
    if first.episodes == 0 or last.episodes == 0:
        print("\nR2 gain unavailable. At least one endpoint had no outage in this run.")
        return 0
    if args.years < COMPARISON_YEARS:
        print(f"R2 gain unavailable. Below the study comparison horizon "
              f"of {COMPARISON_YEARS:,} years. Short runs can be dominated by one outage.")
        return 0
    if first.availability == 1.0 or last.availability == 1.0:
        print("R2 gain unavailable. Endpoint downtime below numeric resolution.")
        return 0
    r2_gain = last.nines - first.nines
    dollars = results[-1].monthly_usd - base.monthly_usd
    print(f"P0 -> P4 in this run: {r2_gain:.1f} extra nines of R2 for "
          f"${dollars:,.0f}/month more")
    return 0


def _cmd_policy(args) -> int:
    p = policy(args.policy)
    r = simulate(p, years=args.years, seed=args.seed)
    _sample_note(args)
    print(f"{p.name}: {p.label}  (${r.monthly_usd:,.0f}/month)\n")
    for c in CLASSES:
        cr = r.classes[c.name]
        print(f"  {c.name}: {_fmt_avail(cr)}")
        print(f"      downtime {cr.downtime_h_yr:.1f} h/yr, "
              f"{cr.episodes} total episodes ({cr.episodes_per_year:.2f}/yr), "
              f"mean restore {cr.ettr_h:.1f} h, usable capacity "
              f"{cr.retention * 100:.2f}%")
    return 0


def _cmd_transports(_args) -> int:
    for t in CATALOG.values():
        print(f"{t.name} ({t.kind}): {t.capacity_gbps:g} Gbps, "
              f"{t.rtt_ms:g} ms RTT, carries {'/'.join(t.carries)}, "
              f"${t.monthly_usd:,.0f}/mo"
              + (", grid-dependent" if t.grid_dependent else ""))
        for m in t.modes:
            kind = ("hard outage" if m.capacity_factor == 0.0
                    else f"degrades to {m.capacity_factor:.0%}")
            print(f"    {m.name}: {m.rate_per_year:g}/yr x "
                  f"{m.mttr_h:g} h ({kind})")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="airan-resiliency",
        description="Monte Carlo resilience of the AI-RAN last mile.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    lad = sub.add_parser("ladder", help="P0->P4 comparison")
    pol = sub.add_parser("policy", help="one policy in detail")
    pol.add_argument("-p", "--policy", required=True,
                     choices=[p.name for p in LADDER])
    sub.add_parser("transports", help="failure catalog")

    for s in (lad, pol):
        s.add_argument("--years", type=int, default=COMPARISON_YEARS)
        s.add_argument("--seed", type=int, default=7)

    args = ap.parse_args(argv)
    if args.cmd in ("ladder", "policy"):
        try:
            _validate_years(args.years)
        except ValueError as exc:
            ap.error(str(exc))
    return {"ladder": _cmd_ladder, "policy": _cmd_policy,
            "transports": _cmd_transports}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
