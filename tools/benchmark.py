"""Compare three specified reading paths on the fictional library project."""

import argparse
from fractions import Fraction
from pathlib import Path


LIBRARY = Path(__file__).resolve().parents[1] / "examples" / "library"
DRAFTS = ("cover.md", "script.md", "captions.srt")
GUIDED = ("README.md",) + DRAFTS


def measure(root, encoder=None):
    """Count each file body independently, preserving its original line endings."""
    files = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if name == "transfer.md" or path.suffix not in (".md", ".srt") or not path.is_file():
            continue
        data = path.read_bytes()
        body = data.decode("utf-8")
        if name == "README.md":
            for draft in DRAFTS:
                if "](" + draft + ")" not in body:
                    raise ValueError("Missing direct link in the example README to " + draft)
        files[name] = (len(data), len(encoder.encode_ordinary(body)) if encoder else None)
    missing = set(GUIDED) - files.keys()
    if missing:
        raise ValueError("Missing example file(s): " + ", ".join(sorted(missing)))

    def total(names):
        size = sum(files[name][0] for name in names)
        tokens = sum(files[name][1] for name in names) if encoder else None
        return len(names), size, tokens

    return {"all": total(files), "guided": total(GUIDED), "direct": total(DRAFTS)}


def payoff(baseline, guided, fixed_cost, probability, fallback_cost, runs):
    """Use rational arithmetic so exact break-even is never reported as a gain."""
    delta = baseline - guided - probability * fallback_cost
    first_positive = fixed_cost // delta + 1 if delta > 0 else None
    return delta, runs * delta - fixed_cost, first_positive


def nonnegative(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("expected a non-negative integer")
    return number


def probability(value):
    try:
        p = Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise argparse.ArgumentTypeError("expected a probability such as 0.1")
    if not 0 <= p <= 1:
        raise argparse.ArgumentTypeError("probability must be between 0 and 1")
    return p


def display(value):
    return str(int(value)) if value == int(value) else format(float(value), ".10g")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compare file-body input for a location check in examples/library.",
        epilog="Give both costs in UTF-8 bytes, or in o200k_base tokens with --tokens. "
               "Defaults model one read with zero overhead and no fallback.")
    parser.add_argument("--tokens", action="store_true",
                        help="also count o200k_base tokens and use them in the model "
                             "(requires tiktoken, which may download and cache the encoding)")
    parser.add_argument("--runs", type=nonnegative, default=1, metavar="N",
                        help="number of repeated checks")
    parser.add_argument("--fixed-cost", type=nonnegative, default=0, metavar="C",
                        help="total setup and maintenance overhead across these checks")
    parser.add_argument("--fallback-probability", type=probability, default=Fraction(0),
                        metavar="P", help="chance of needing extra reading after the guided path")
    parser.add_argument("--fallback-cost", type=nonnegative, default=0, metavar="F",
                        help="extra input per fallback, excluding files already counted")
    args = parser.parse_args(argv)

    encoder = None
    if args.tokens:
        try:
            import tiktoken
            encoder = tiktoken.get_encoding("o200k_base")
        except ImportError:
            parser.error("--tokens needs tiktoken on the Python import path")
        except Exception as exc:
            parser.error("could not load o200k_base: " + str(exc))
    try:
        rows = measure(LIBRARY, encoder)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print("Do all three current drafts name the same location?")
    print("All = every .md and .srt under examples/library, including work/, except transfer.md.")
    print("Direct = " + ", ".join(DRAFTS) + ". Guided = README.md plus Direct.")
    print("File bodies counted separately. Common prompt, paths and tool wrappers excluded.")
    print()
    print(f"{'Reading path':<22}{'Files':>8}{'UTF-8 bytes':>14}" +
          (f"{'o200k_base tokens':>20}" if args.tokens else ""))
    for key, label in (("all", "All"), ("guided", "Guided"), ("direct", "Direct (known paths)")):
        count, size, tokens = rows[key]
        print(f"{label:<22}{count:>8}{size:>14}" + (f"{tokens:>20}" if args.tokens else ""))

    unit = "o200k_base tokens" if args.tokens else "UTF-8 bytes"
    index = 2 if args.tokens else 1
    print(f"\nExpected input saved by Guided ({unit})")
    print(f"N={args.runs} checks, C={args.fixed_cost} fixed overhead, "
          f"p={display(args.fallback_probability)} fallback chance, F={args.fallback_cost} extra input")
    print("D = baseline - Guided - p*F per check. Net = N*D - C.")
    print(f"{'Baseline':<22}{'D':>14}{'Net':>14}{'First positive N':>20}")
    for key, label in (("all", "All"), ("direct", "Direct (known paths)")):
        delta, net, first = payoff(rows[key][index], rows["guided"][index], args.fixed_cost,
                                   args.fallback_probability, args.fallback_cost, args.runs)
        print(f"{label:<22}{display(delta):>14}{display(net):>14}{str(first or 'never'):>20}")
    print("Assumed paths and costs. No agent run, accuracy, latency, cache or API bill measured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
