"""JSON encoding that understands numpy/pandas values and turns NaN/inf into null."""
from __future__ import annotations

import datetime as dt
import decimal
import json
import math
from typing import Any

import numpy as np
from fastapi.responses import JSONResponse


def clean(o: Any) -> Any:
    if o is None or isinstance(o, (str, bool)):
        return o
    if isinstance(o, (int,)) and not isinstance(o, bool):
        return o
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, decimal.Decimal):
        return float(o)
    if isinstance(o, (dt.date, dt.datetime)):
        return o.isoformat()
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return [clean(v) for v in o.tolist()]
    if hasattr(o, "isoformat"):
        return o.isoformat()
    try:
        import pandas as pd
        if o is pd.NaT or (not isinstance(o, (list, dict)) and pd.isna(o)):
            return None
    except (TypeError, ValueError):
        pass
    return str(o)


def register_numpy_encoders() -> None:
    """FastAPI runs jsonable_encoder on every return value before the response class sees it; teach it numpy."""
    from fastapi import encoders

    encoders.ENCODERS_BY_TYPE[np.generic] = lambda o: clean(o)
    encoders.ENCODERS_BY_TYPE[np.ndarray] = lambda o: clean(o)
    try:
        import pandas as pd
        encoders.ENCODERS_BY_TYPE[type(pd.NaT)] = lambda o: None
        encoders.ENCODERS_BY_TYPE[pd.Timestamp] = lambda o: o.isoformat()
    except ImportError:
        pass
    encoders.encoders_by_class_tuples = encoders.generate_encoders_by_class_tuples(encoders.ENCODERS_BY_TYPE)


class BadInput(ValueError):
    """Invalid user input; returned as HTTP 422 with the message."""


class JSONX(JSONResponse):
    def render(self, content: Any) -> bytes:
        return json.dumps(clean(content), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
