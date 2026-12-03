"""Independent check of the tick-to-Wh migration (review Step 2).

Recomputes every headline statistic from the ORIGINAL deposited decisive
rows and compares each corrected *_wh dataset field by field, using only
dart_ev.realism.unit_audit (which shares no code with the publication
summarizer or the migration script).  Exit code 1 on any discrepancy.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dart_ev.realism.unit_audit import verify_repository

ROOT = Path(__file__).resolve().parents[1]


def main():
    report = verify_repository(ROOT / "results/source")
    print(json.dumps({"statistics_from_originals": report["statistics_from_originals"],
                      "headline_wh": report["headline_wh"],
                      "errors": report["errors"]}, indent=1))
    if report["errors"]:
        print("UNIT CORRECTION CHECK FAILED")
        return 1
    print("unit correction check: all corrected datasets reconcile with the originals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
