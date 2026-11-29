"""Run one of the explicitly gated Stage 8 phases."""

import argparse

from dart_ev.stage8.analysis import summarize
from dart_ev.stage8.development import develop
from dart_ev.stage8.fresh import forecast, run_fresh
from dart_ev.stage8.retrospective import retrospect
from dart_ev.stage8.seal import lock

if __name__ == "__main__":
    phases = {
        "develop": develop,
        "lock": lock,
        "forecast": forecast,
        "run": run_fresh,
        "retrospect": retrospect,
        "analyze": summarize,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=phases)
    phases[parser.parse_args().phase]()
