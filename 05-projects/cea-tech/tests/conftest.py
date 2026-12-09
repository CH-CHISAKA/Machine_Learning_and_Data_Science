import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agritwin import data  # noqa: E402


def _have(*names: str) -> bool:
    return all((data.PROCESSED / f"{n}.parquet").exists() for n in names)


requires_data = pytest.mark.skipif(not _have("yields", "population", "climate_daily"),
                                   reason="real data not fetched: python scripts/fetch_data.py")
requires_results = pytest.mark.skipif(not (data.RESULTS / "yield_models.json").exists(),
                                      reason="results not built: python scripts/build_results.py")
