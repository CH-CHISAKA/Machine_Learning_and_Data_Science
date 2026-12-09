#!/usr/bin/env python3
"""Fetch the real public data the project runs on. Nothing here is simulated.

    python scripts/fetch_data.py            fetch what is missing (raw downloads are cached in data/raw/)
    python scripts/fetch_data.py --refresh  download everything again

Sources:
* FAOSTAT Crops and livestock products (QCL), Africa bulk file: area harvested, production and yield for the six
  crops in six East African countries, 1961-2024, with FAO's flag for each value (official, estimated, imputed).
* World Bank World Development Indicators, SP.POP.TOTL: population, for production per person.
* NASA POWER daily agro-climatology (MERRA-2 meteorology, CERES radiation; free, no restrictions): daily
  temperature, bias-corrected rain, humidity, wind and solar radiation, 1981-2024, at three farming sites per
  country. Reference evapotranspiration (ET0) is computed from them with FAO-56 Penman-Monteith (agritwin/et0.py).

Outputs: data/processed/{yields,population,climate_daily}.parquet and data/manifest.json.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agritwin.crops import CROPS  # noqa: E402
from agritwin.et0 import penman_monteith  # noqa: E402
from agritwin.sites import COUNTRIES, SITES  # noqa: E402

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
FIRST, LAST = 1961, 2024
UA = {"User-Agent": "agritwin-research/1.0"}
FAOSTAT = "https://fenixservices.fao.org/faostat/static/bulkdownloads/Production_Crops_Livestock_E_Africa.zip"
WORLD_BANK = "https://api.worldbank.org/v2/country/{iso}/indicator/SP.POP.TOTL"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_PARAMS = "T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,ALLSKY_SFC_SW_DWN,RH2M,WS2M"
CLIMATE_FIRST = 1981          # NASA POWER daily meteorology starts in 1981


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def download(url: str, cache: Path, refresh: bool, params: dict | None = None) -> bytes:
    if cache.exists() and not refresh:
        return cache.read_bytes()
    last: Exception | None = None
    for attempt in range(8):
        try:
            r = httpx.get(url, params=params, headers=UA, timeout=httpx.Timeout(600, connect=30), follow_redirects=True)
            r.raise_for_status()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(r.content)
            log(f"downloaded {cache.name} ({len(r.content) / 1e6:.1f} MB)")
            return r.content
        except httpx.HTTPError as err:
            last = err
            log(f"{cache.name}: attempt {attempt + 1} failed ({err!r}); retrying")
            time.sleep(min(120, 20 * (attempt + 1)))
    raise RuntimeError(f"could not download {url}: {last!r}")


def yields(refresh: bool) -> pd.DataFrame:
    z = zipfile.ZipFile(io.BytesIO(download(FAOSTAT, RAW / "faostat_qcl_africa.zip", refresh)))
    raw = pd.read_csv(z.open("Production_Crops_Livestock_E_Africa.csv"), encoding="latin-1")
    areas = {v[0]: k for k, v in COUNTRIES.items()}
    items = {c.faostat_item: c.key for c in CROPS.values()}
    raw = raw[raw["Area"].isin(areas) & raw["Item"].isin(items)
              & raw["Element"].isin(["Area harvested", "Production", "Yield"])]
    rows = []
    for _, r in raw.iterrows():
        for y in range(FIRST, LAST + 1):
            v = r.get(f"Y{y}")
            if pd.notna(v):
                rows.append((areas[r["Area"]], items[r["Item"]], y, r["Element"], r["Unit"], float(v), r.get(f"Y{y}F")))
    long = pd.DataFrame(rows, columns=["country", "crop", "year", "element", "unit", "value", "flag"])
    units = long.groupby("element")["unit"].unique().to_dict()
    log(f"FAOSTAT units: {units}")
    wide = long.pivot_table(index=["country", "crop", "year"], columns="element", values="value").reset_index()
    flags = long[long["element"] == "Yield"].set_index(["country", "crop", "year"])["flag"]
    wide = wide.rename(columns={"Area harvested": "area_ha", "Production": "production_t", "Yield": "yield_kg_ha"})
    wide["yield_t_ha"] = wide["yield_kg_ha"] / 1000.0
    wide["flag"] = wide.set_index(["country", "crop", "year"]).index.map(flags.to_dict()).fillna("")
    wide = wide.dropna(subset=["yield_t_ha"])
    wide = wide[wide["yield_t_ha"] > 0]
    return wide[["country", "crop", "year", "area_ha", "production_t", "yield_t_ha", "flag"]].sort_values(
        ["crop", "country", "year"]).reset_index(drop=True)


def population(refresh: bool) -> pd.DataFrame:
    iso = ";".join(v[1] for v in COUNTRIES.values())
    payload = json.loads(download(WORLD_BANK.format(iso=iso), RAW / "worldbank_population.json", refresh,
                                  {"format": "json", "date": f"{FIRST}:{LAST}", "per_page": 2000}))
    by_iso = {v[1]: k for k, v in COUNTRIES.items()}
    rows = [(by_iso[r["countryiso3code"]], int(r["date"]), r["value"]) for r in payload[1] if r["value"] is not None]
    return pd.DataFrame(rows, columns=["country", "year", "population"]).sort_values(["country", "year"])


def climate(refresh: bool) -> pd.DataFrame:
    frames = []
    for key, (_, country, lat, lon) in SITES.items():
        params = {"parameters": POWER_PARAMS, "community": "AG", "latitude": lat, "longitude": lon,
                  "start": f"{CLIMATE_FIRST}0101", "end": f"{LAST}1231", "format": "JSON"}
        cache = RAW / f"nasa_power_{key}.json"
        fresh = refresh or not cache.exists()
        payload = json.loads(download(POWER, cache, refresh, params))
        elev = float(payload["geometry"]["coordinates"][2])
        p = pd.DataFrame(payload["properties"]["parameter"]).replace(-999.0, float("nan"))
        p.index = pd.to_datetime(p.index, format="%Y%m%d")
        et0, rs = penman_monteith(p["T2M_MAX"], p["T2M_MIN"], p["RH2M"], p["WS2M"], p["ALLSKY_SFC_SW_DWN"], lat, elev,
                                  p.index.dayofyear)
        frames.append(pd.DataFrame({
            "site": key, "country": country, "date": p.index, "tmax": p["T2M_MAX"].to_numpy(),
            "tmin": p["T2M_MIN"].to_numpy(), "tmean": p["T2M"].to_numpy(), "rain_mm": p["PRECTOTCORR"].to_numpy(),
            "et0_mm": et0, "radiation_mj": rs, "radiation_estimated": p["ALLSKY_SFC_SW_DWN"].isna().to_numpy(),
            "rh": p["RH2M"].to_numpy(), "wind_ms": p["WS2M"].to_numpy(), "elevation_m": elev}))
        if fresh:
            time.sleep(2)
    df = pd.concat(frames, ignore_index=True)
    df["site"] = df["site"].astype("category")
    df["country"] = df["country"].astype("category")
    return df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    y = yields(a.refresh)
    y.to_parquet(OUT / "yields.parquet", index=False)
    log(f"yields: {len(y)} country-crop-years")
    p = population(a.refresh)
    p.to_parquet(OUT / "population.parquet", index=False)
    log(f"population: {len(p)} country-years")
    c = climate(a.refresh)
    c.to_parquet(OUT / "climate_daily.parquet", index=False)
    log(f"climate: {len(c):,} site-days at {c['site'].nunique()} sites")
    manifest = {
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": {
            "yields": {"name": "FAOSTAT Crops and livestock products (QCL)", "url": FAOSTAT,
                       "licence": "CC BY 4.0 (FAO)", "rows": len(y)},
            "population": {"name": "World Bank WDI SP.POP.TOTL", "url": WORLD_BANK.format(iso="..."),
                           "licence": "CC BY 4.0", "rows": len(p)},
            "climate_daily": {"name": "NASA POWER daily agro-climatology", "url": POWER,
                              "licence": "Free, no restrictions (NASA)", "rows": len(c),
                              "et0": "FAO-56 Penman-Monteith, computed in agritwin/et0.py"},
        },
    }
    (ROOT / "data" / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
