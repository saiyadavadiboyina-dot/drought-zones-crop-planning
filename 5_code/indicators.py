"""SPEI-3 and standardised anomalies for each location and calendar month."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
import xarray as xr
from scipy.special import ndtri

import config as c
from ingest import months


def boundary_shape(folder=c.BOUNDARY):
    """India boundary from the single GeoJSON file (longitude and latitude)."""
    files = sorted(folder.glob("*.geojson"))
    if len(files) != 1:
        raise FileNotFoundError(f"Put exactly one India boundary .geojson file in {folder} (found {len(files)})")
    data = json.loads(files[0].read_text(encoding="utf-8"))
    shape = shapely.union_all([shapely.geometry.shape(f["geometry"]) for f in data["features"]])
    shapely.prepare(shape)
    return shape


def india_mask(ds, folder=c.BOUNDARY):
    x, y = np.meshgrid(ds.longitude.values, ds.latitude.values)
    return xr.DataArray(shapely.contains_xy(boundary_shape(folder), x, y), dims=("latitude", "longitude"),
                        coords={"latitude": ds.latitude, "longitude": ds.longitude})


def pack(source, start=c.START, end=c.END, data=c.DATA, boundary=c.BOUNDARY):
    """Save the monthly values as one small file per year, keeping India only."""
    paths = c.Paths(source, data)
    paths.packed = Path(data) / "input"
    paths.packed.mkdir(exist_ok=True)
    mask = None
    for year in sorted({m[:4] for m in months(start, end)}):
        parts = []
        for m in months(max(start, f"{year}-01"), min(end, f"{year}-12")):
            with xr.open_dataset(paths.month(m), engine="h5netcdf") as ds:
                parts.append(ds.load())
        ds = xr.concat(parts, "time")
        if mask is None:
            mask = india_mask(ds, boundary)
        out = ds.where(mask).astype("float32")
        out.attrs = {"source": c.DATASET[source], "source_type": source, "area": "India"}
        out.to_netcdf(paths.year_file(year), engine="h5netcdf",
                      encoding={v: {"zlib": True, "complevel": 6, "shuffle": True} for v in out.data_vars})
    print("Packed", source, "input data")


def open_month(paths, m):
    """One month from the monthly files, or from the packed yearly file."""
    if paths.month(m).exists():
        with xr.open_dataset(paths.month(m), engine="h5netcdf") as ds:
            return ds.load()
    with xr.open_dataset(paths.year_file(m[:4]), engine="h5netcdf") as ds:
        return ds.sel(time=[f"{m}-01"]).load()


def available(paths, m):
    if paths.month(m).exists():
        return True
    if not paths.year_file(m[:4]).exists():
        return False
    with xr.open_dataset(paths.year_file(m[:4]), engine="h5netcdf") as ds:
        return np.datetime64(f"{m}-01") in ds.time.values


def load_cells(paths, start, end, boundary):
    """Read month by month and keep only India land cells, so memory stays low."""
    wanted = months(start, end)
    missing = []
    for m in wanted:
        try:
            if not available(paths, m):
                missing.append(m)
        except OSError as e:
            raise ValueError(f"The climate data for {m[:4]} is damaged. Unzip the project again to replace it") from e
    if missing:
        raise FileNotFoundError(f"{len(missing)} months missing, first: {missing[0]}")
    keep = None
    out = {}
    for i, m in enumerate(wanted):
        try:
            ds = open_month(paths, m)
        except (OSError, RuntimeError, KeyError) as e:
            raise ValueError(f"The climate data for {m[:4]} is damaged. Unzip the project again to replace it") from e
        if ds.attrs.get("source_type") != paths.source:
            raise ValueError(f"{m} is not from the {paths.source} source")
        if keep is None:
            land = np.isfinite(ds.t2m_c.isel(time=0).values)
            keep = land & india_mask(ds, boundary).values
            if not keep.any():
                raise ValueError("The boundary does not overlap the data")
            iy, ix = np.nonzero(keep)
            lat, lon = ds.latitude.values[iy], ds.longitude.values[ix]
            out = {v: np.empty((len(wanted), len(iy)), "float32") for v in c.LIMITS}
        for v, (low, high) in c.LIMITS.items():
            out[v][i] = ds[v].values[0][keep]
            if out[v][i].min() < low or out[v][i].max() > high:
                raise ValueError(f"{m}: {v} has values that are not possible, the input file may be damaged")
    if not all(np.isfinite(a).all() for a in out.values()):
        raise ValueError("Gaps found inside India")
    return pd.DatetimeIndex([f"{m}-01" for m in wanted]), lat, lon, out


def assessed(v, month):
    """Cells that are warm enough for crops and have changing soil moisture."""
    warmest = np.stack([v["t2m_c"][month == m].mean(0) for m in range(1, 13)]).max(0)
    ok = warmest >= c.MIN_WARMEST_MONTH_C
    for name in ("sm1", "sm2"):
        for m in range(1, 13):
            ok &= np.ptp(v[name][month == m], axis=0) > 1e-4
    return ok


def thornthwaite(t2m, lat, time):
    """Monthly potential evapotranspiration (mm) from temperature only, used as a cross-check."""
    month = time.month.values
    warm = np.maximum(t2m, 0)
    climate = np.stack([warm[month == m].mean(0) for m in range(1, 13)])
    heat = np.maximum(((climate / 5) ** 1.514).sum(0), 1e-3)
    a = 6.75e-7 * heat**3 - 7.71e-5 * heat**2 + 1.792e-2 * heat + 0.49239
    pet = np.where(warm > 26.5, -415.85 + 32.24 * warm - 0.43 * warm**2, 16 * (10 * warm / heat) ** a)
    tilt = 0.409 * np.sin(2 * np.pi * (time.day_of_year.values + 14) / 365 - 1.39)  # mid-month
    daylight = 24 / np.pi * np.arccos(np.clip(-np.tan(np.radians(lat)) * np.tan(tilt)[:, None], -1, 1))
    return (pet * daylight / 12 * time.days_in_month.values[:, None] / 30).astype("float32")


def spei(balance, limit=3.0):
    """SPEI from a (years, cells) array: three-parameter log-logistic fit by L-moments.

    Written in the equivalent generalised logistic form, which also handles zero skew.
    """
    x = np.sort(balance.astype("float64"), axis=0)
    n = len(x)
    i = np.arange(1, n + 1)[:, None]
    b0 = x.mean(0)
    b1 = ((i - 1) / (n - 1) * x).mean(0)
    b2 = ((i - 1) * (i - 2) / ((n - 1) * (n - 2)) * x).mean(0)
    l2, l3 = 2 * b1 - b0, 6 * b2 - 6 * b1 + b0
    if (l2 <= 0).any():
        raise ValueError("Water balance does not vary, SPEI cannot be fitted")
    k = -l3 / l2
    k = np.where(np.abs(k) < 1e-6, 1e-6, k)
    scale = l2 * np.sin(k * np.pi) / (k * np.pi)
    loc = b0 - scale * (1 / k - np.pi / np.sin(k * np.pi))
    inner = 1 - k * (balance - loc) / scale
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        y = -np.log(np.maximum(inner, 0)) / k  # outside the fitted range gives +/- infinity
        z = ndtri(1 / (1 + np.exp(-y)))
    return np.clip(z, -limit, limit).astype("float32")


def zscore(x):
    sd = x.std(0, ddof=1, dtype="float64")
    if (sd < 1e-8).any():
        raise ValueError("A cell never changes, anomaly cannot be calculated")
    return ((x - x.mean(0, dtype="float64")) / sd).astype("float32")


def by_month(fn, x, month):
    out = np.empty_like(x, dtype="float32")
    for m in np.unique(month):
        rows = month == m
        if rows.sum() < 10:
            raise ValueError("At least 10 years are needed for each calendar month")
        out[rows] = fn(x[rows])
    return out


def run(source, start=c.START, end=c.END, data=c.DATA, boundary=c.BOUNDARY):
    paths = c.Paths(source, data)
    time, lat, lon, v = load_cells(paths, start, end, boundary)
    month = time.month.values
    ok = assessed(v, month)
    all_cells = len(ok)
    lat, lon, v = lat[ok], lon[ok], {name: a[:, ok] for name, a in v.items()}
    rain, fields = v.pop("precip_mm"), {}
    # spei3 uses ERA5-Land potential evaporation; spei3_temp repeats it with temperature-based PET
    pet_model = v.pop("pet_mm")
    for name, pet in (("spei3", pet_model), ("spei3_temp", thornthwaite(v["t2m_c"], lat, time))):
        d = rain - pet
        fields[name] = by_month(spei, d[:-2] + d[1:-1] + d[2:], month[2:])  # three-month sum
    fields["rain_mm"], fields["pet_mm"] = rain[2:], pet_model[2:]
    for name, new in (("sm1", "sm1_z"), ("sm2", "sm2_z"), ("t2m_c", "t2m_z")):
        fields[new] = by_month(zscore, v.pop(name), month)[2:]
    ds = xr.Dataset({k: (("time", "cell"), a) for k, a in fields.items()},
                    coords={"time": time[2:], "latitude": ("cell", lat), "longitude": ("cell", lon)},
                    attrs={"source": c.DATASET[source], "source_type": source,
                           "reference_period": f"{start} to {end}", "cells_in_boundary": all_cells,
                           "spei": "SPEI-3, log-logistic, L-moments, limited to -3 to 3"})
    ds.to_netcdf(paths.results / "indicators.nc", engine="h5netcdf",
                 encoding={k: {"zlib": True, "complevel": 4} for k in fields})
    print(f"Indicators: {ds.sizes['time']} months, {ds.sizes['cell']} India cells")
    return ds
