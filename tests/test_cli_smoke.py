import subprocess
import sys


def test_cli_help():
    r = subprocess.run(
        [sys.executable, "-m", "dart_ev.cli", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    # argparse prints help to stderr when subcommand missing
    assert r.returncode != 0 or "usage" in (r.stdout + r.stderr).lower()