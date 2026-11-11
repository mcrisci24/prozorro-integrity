# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Word version of deliverables/Product_Strategy.md, using the methods document's builder.

    py -3.12 analysis/run.py build_strategy_docx
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import DELIV  # noqa: E402
from build_methods_docx import build  # noqa: E402

if __name__ == "__main__":
    build(DELIV / "Product_Strategy.md", DELIV / "Product_Strategy.docx")
