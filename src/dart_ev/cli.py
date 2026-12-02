"""Command line interface for the index and the authoritative release."""

import sys
from .incremental.cli import main as index_cli


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["reproduce"]:
        from .release_publication import reproduce
        reproduce()
        return 0
    if args == ["report"]:
        from .release_publication import RESULTS, build
        build(RESULTS)
        return 0
    if args == ["benchmark"]:
        from .realism.release_benchmark import run
        run()
        return 0
    if args == ["simulate"]:
        from .realism.release_study import physical
        physical()
        return 0
    if args and args[0] in {"reproduce","report","benchmark","simulate"}:
        if args[1:] in (["--help"],["-h"]):
            print(f"Run dart-ev {args[0]} from the repository root. See docs/reproducibility.md.")
            return 0
        print("Custom historical experiment arguments require the archive/pre-final-release checkout.",file=sys.stderr)
        return 2
    return index_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
