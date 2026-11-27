"""Run the whole pipeline end to end.

    python run_all.py                  # download latest feed, then every step
    python run_all.py --no-download    # use the archive as it is (CI, offline)
    python run_all.py --from sql       # resume from a step

Steps: download -> calendar -> checks -> clean -> enrich -> sql -> export ->
figures -> memo. Each step writes its outputs to disk, so any step can be
rerun on its own (see the `python src/<module>.py` entry points).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))


def step_download(osm_only: bool = False) -> None:
    cmd = [sys.executable, str(ROOT / "scripts" / "download_data.py")]
    if osm_only:
        cmd.append("--osm-only")
    subprocess.run(cmd, check=True)


def main(argv: list[str] | None = None) -> int:
    import calendar_data
    import checks
    import clean
    import enrich
    import export_powerbi
    import figures
    import run_sql
    sys.path.insert(0, str(ROOT / "report"))
    import build_memo

    steps = {
        "download": None,
        "calendar": calendar_data.build_all,
        "checks": checks.run,
        "clean": clean.run,
        "enrich": enrich.run,
        "sql": run_sql.run,
        "export": export_powerbi.run,
        "figures": figures.run,
        "memo": build_memo.run,
    }
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-download", action="store_true",
                    help="skip fetching the feed (OSM is still fetched if missing)")
    ap.add_argument("--from", dest="start", choices=list(steps), default="download")
    args = ap.parse_args(argv)

    names = list(steps)
    t0 = time.time()
    for name in names[names.index(args.start):]:
        t = time.time()
        print(f"\n=== {name} ===", flush=True)
        if name == "download":
            step_download(osm_only=args.no_download)
        else:
            steps[name]()
        print(f"--- {name} done in {time.time() - t:.1f}s", flush=True)
    print(f"\nAll steps done in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
