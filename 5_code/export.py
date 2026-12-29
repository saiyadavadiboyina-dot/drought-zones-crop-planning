"""Write small files for the app. Values are whole numbers and are read from disk only when needed."""
import json
import shutil

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

import config as c

SCALE = {"spei3": 1000, "spei3_temp": 1000, "sm1_z": 1000, "sm2_z": 1000, "t2m_z": 1000, "rain_mm": 1, "pet_mm": 1}


def lag_strength(spei, soil, lags=(0, 1, 2, 3)):
    """Correlation of soil moisture with SPEI-3 of the same month and of earlier months, for every cell."""
    out = []
    for lag in lags:
        x, y = spei[max(lags) - lag: len(spei) - lag], soil[max(lags):]
        x, y = x - x.mean(0), y - y.mean(0)
        out.append((x * y).sum(0) / np.sqrt((x**2).sum(0) * (y**2).sum(0)))
    return np.array(out, "float32")


def run(source, data=c.DATA, boundary=c.BOUNDARY, out=c.ROOT / "6_app" / "data"):
    r = c.Paths(source, data).results
    tmp = out.with_name("data_new")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    with xr.open_dataset(r / "indicators.nc", engine="h5netcdf") as ds, xr.open_dataset(r / "zones.nc", engine="h5netcdf") as zs:
        if ds.sizes != zs.sizes:
            raise ValueError("Zones and indicators do not match, run the cluster step again")
        for v, scale in SCALE.items():
            a = np.rint(ds[v].values * scale)
            if abs(a).max() > 32767:
                raise ValueError(f"{v} does not fit")
            np.save(tmp / f"{v}.npy", a.astype("int16"))
        np.save(tmp / "zone.npy", zs.zone.values.astype("int8"))
        sp = ds.spei3.values
        np.savez(tmp / "evidence.npz", layer1=lag_strength(sp, ds.sm1_z.values), layer2=lag_strength(sp, ds.sm2_z.values),
                 temperature=lag_strength(sp, ds.t2m_z.values))
        np.savez(tmp / "grid.npz", lat=ds.latitude.values.round(2), lon=ds.longitude.values.round(2))
        meta = {"months": [str(t)[:7] for t in ds.time.values], "scale": SCALE,
                "cells_in_boundary": int(ds.attrs["cells_in_boundary"])}
    meta |= json.loads((r / "run_info.json").read_text())
    meta["profiles"] = pd.read_csv(r / "zone_profiles.csv").to_dict("records")
    meta["k_comparison"] = pd.read_csv(r / "k_comparison.csv").to_dict("records")
    (tmp / "meta.json").write_text(json.dumps(meta, indent=1))
    shape = gpd.read_file(next(p for p in boundary.iterdir() if p.suffix in (".geojson", ".shp", ".gpkg", ".json")))
    line = shape.to_crs(4326).dissolve().geometry.iloc[0].simplify(0.03)
    parts = [g for g in getattr(line, "geoms", [line]) if g.area > 0.02]
    x, y = [], []
    for g in parts:
        gx, gy = g.exterior.xy
        x += [round(i, 3) for i in gx] + [None]
        y += [round(i, 3) for i in gy] + [None]
    (tmp / "outline.json").write_text(json.dumps({"x": x, "y": y}))
    old = out.with_name("data_old")
    shutil.rmtree(old, ignore_errors=True)
    if out.exists():
        try:
            out.rename(old)  # fails without changing anything if the app still has the files open
        except OSError as e:
            raise RuntimeError("Close the app first, then run the export step again") from e
    tmp.rename(out)
    shutil.rmtree(old, ignore_errors=True)
    print("App data:", round(sum(f.stat().st_size for f in out.iterdir()) / 1e6), "MB")
