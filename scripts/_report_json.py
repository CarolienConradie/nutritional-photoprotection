"""Write generated JSON reports at a precision that means something.

These files are committed, so every regeneration produces a diff. Storing floats at full
binary precision made that diff unreadable: a numpy or scipy patch release would move
`min_adjusted_p` from 0.38182873971854525 to 0.3818287397185448 -- the seventeenth
significant figure, in a p-value derived from 41 samples -- and that churn sat in the same
diff as changes that actually matter.

Twelve significant figures is far more than any of these quantities support and still leaves
a float that round-trips to the same double for practical purposes, while cutting the noise
that came from the last two or three digits.

Imported as `from _report_json import dumps` -- these scripts are run as `python3
scripts/x.py`, so their own directory is on sys.path.
"""
from __future__ import annotations

import json
from typing import Any

SIGNIFICANT_FIGURES = 12


def round_floats(obj: Any, sig: int = SIGNIFICANT_FIGURES) -> Any:
    """Recursively round every float, leaving ints, strings and structure untouched."""
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")) or obj == 0:
            return obj
        return float(f"%.{sig}g" % obj)
    if isinstance(obj, dict):
        return {k: round_floats(v, sig) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [round_floats(v, sig) for v in obj]
    return obj


def dumps(payload: Any, **kwargs: Any) -> str:
    """json.dumps with floats rounded and a trailing newline, for committed reports."""
    kwargs.setdefault("indent", 2)
    return json.dumps(round_floats(payload), **kwargs) + "\n"
