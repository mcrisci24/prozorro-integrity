# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Fill the two HTML templates with their data and write them to deliverables/.

There was no script for this: the templates were being filled by an ad-hoc one-liner,
which is how the template ended up sitting next to the output looking openable. Now the
template lives beside this script, the output goes to the one folder a human opens, and
the step is a named command like every other.

    py -3.12 analysis/run.py build_visuals

Inputs are the JSON files written by build_network_data.py and build_pairs_data.py, so
run those first if the underlying data changed.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DELIV  # noqa: E402

HERE = _Path(__file__).resolve().parent

JOBS = [
    ("network_template.html", AMCU / "network_data.json", "ownership_network.html"),
    ("pairs_template.html", AMCU / "pairs_data.json", "cobidding_pairs.html"),
]


def main() -> None:
    DELIV.mkdir(parents=True, exist_ok=True)
    for tmpl, data, out in JOBS:
        tp, op = HERE / tmpl, DELIV / out
        if not data.exists():
            print(f"  SKIP {out}: {data.name} missing, run its build_*_data script first")
            continue
        html = tp.read_text(encoding="utf-8").replace(
            "__DATA__", data.read_text(encoding="utf-8"))
        assert "__DATA__" not in html, f"{tmpl} still has a placeholder after filling"
        op.write_text(html, encoding="utf-8")
        print(f"  wrote {out}  ({op.stat().st_size / 1024 / 1024:.2f} MB)"
              f"  from {tmpl} + {data.name}")
    print(f"\nall visuals in {DELIV}")


if __name__ == "__main__":
    main()
