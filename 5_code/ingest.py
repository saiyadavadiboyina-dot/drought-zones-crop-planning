"""Download ERA5-Land in small pieces, convert to monthly values, then remove the raw file.

Precipitation and potential evaporation are running daily totals in ERA5-Land. The value
at 00:00 UTC holds the full total of the PREVIOUS day, so one reading per day is enough.
"""
import csv
import datetime as dt
import os
import shutil
import zipfile

import dask
import numpy as np
import pandas as pd
import xarray as xr

import config as c

dask.config.set(scheduler="threads", num_workers=2)
NAMES = {"valid_time": "time", "lat": "latitude", "lon": "longitude"}


def months(start, end):
    return [str(p) for p in pd.period_range(start, end, freq="M")]


def open_raw(path):
    """Open a Copernicus file (NetCDF, or a zip of NetCDFs) in small Dask blocks."""
    if zipfile.is_zipfile(path):
        folder = path.with_suffix(".unzipped")
        folder.mkdir(exist_ok=True)
        files = []
        with zipfile.ZipFile(path) as z:
            for i, info in enumerate(n for n in z.infolist() if n.filename.endswith(".nc")):
                files.append(folder / f"{i}.nc")
                with z.open(info) as src, open(files[-1], "wb") as dst:
                    shutil.copyfileobj(src, dst)
    else:
        files = [path]
    parts, closers = [], []
    for f in files:
        ds = source = xr.open_dataset(f, chunks={}, engine="h5netcdf")
        closers.append(source.close)
        ds = ds.rename({k: v for k, v in NAMES.items() if k in ds.dims or k in ds.coords})
        ds = ds.drop_vars(["number", "expver"], errors="ignore")
        ds = ds.squeeze([d for d in ds.dims if ds.sizes[d] == 1 and d not in ("time", "latitude", "longitude")], drop=True)
        if "time" not in ds.dims:
            ds = ds.expand_dims("time")
        parts.append(ds)
    merged = xr.merge(parts, compat="override", join="exact").sortby("time")
    # Windows cannot delete an open file, so closing the result must close every source file
    merged.set_close(lambda: [close() for close in closers])
    return merged


def check_times(ds, expected, label):
    found = pd.DatetimeIndex(ds.time.values)
    if not found.equals(pd.DatetimeIndex(expected)):
        missing = pd.DatetimeIndex(expected).difference(found)
        raise ValueError(f"{label}: expected {len(expected)} time steps, found {len(found)}, missing {len(missing)}")


def hourly_to_month(month, state, *flux):
    """state: hourly file of the month; flux: 00:00 files that cover day 2 to day 1 of the next month."""
    p = pd.Period(month, "M")
    check_times(state, pd.date_range(p.start_time, periods=p.days_in_month * 24, freq="h"), "hourly data")
    days = pd.date_range(p.start_time + pd.Timedelta(days=1), periods=p.days_in_month)
    flux = [f.sel(time=slice(days[0], days[-1])) for f in flux]
    flux = xr.concat([f for f in flux if f.sizes["time"]], "time").sortby("time")
    check_times(flux, days, "daily totals")
    # skipna=False: a gap in the data gives a gap in the result, never a silent wrong total
    return build(
        month,
        flux.tp.sum("time", skipna=False) * 1000,
        -flux.pev.sum("time", skipna=False) * 1000,
        state.t2m.mean("time", skipna=False),
        state.swvl1.mean("time", skipna=False),
        state.swvl2.mean("time", skipna=False),
    )


def means_to_month(month, ds):
    """Monthly means store rain and evaporation as metres per day."""
    p = pd.Period(month, "M")
    d = ds.sel(time=ds.time.dt.strftime("%Y-%m") == month)
    if d.sizes["time"] != 1:
        raise ValueError(f"{month}: expected 1 monthly field, found {d.sizes['time']}")
    d = d.isel(time=0, drop=True)
    n = p.days_in_month * 1000
    return build(month, d.tp * n, -d.pev * n, d.t2m, d.swvl1, d.swvl2)


def build(month, precip, pet, t2m, sm1, sm2):
    ds = xr.Dataset({"precip_mm": precip, "pet_mm": pet, "t2m_c": t2m - 273.15, "sm1": sm1, "sm2": sm2})
    ds = ds.drop_vars("time", errors="ignore").astype("float32")
    return ds.expand_dims(time=[pd.Timestamp(f"{month}-01")]).sortby("latitude")


def check_values(ds):
    land = np.isfinite(ds.t2m_c)
    if not bool(land.any()):
        raise ValueError("no land values")
    for v, (lo, hi) in c.LIMITS.items():
        if not bool((np.isfinite(ds[v]) == land).all()):
            raise ValueError(f"{v}: gaps on land")
        if float(ds[v].min()) < lo or float(ds[v].max()) > hi:
            raise ValueError(f"{v}: outside {lo} to {hi}")


def save_checked(ds, path, source):
    """Write to a temporary name, read back, check, then rename."""
    ds = ds.compute()
    check_values(ds)
    ds.attrs = {"source": c.DATASET[source], "source_type": source,
                "created": dt.datetime.now().isoformat(timespec="seconds")}
    tmp = path.with_suffix(".part")
    ds.to_netcdf(tmp, engine="h5netcdf", encoding={v: {"zlib": True, "complevel": 4} for v in ds.data_vars})
    with xr.open_dataset(tmp, engine="h5netcdf") as back:
        check_values(back.load())
    os.replace(tmp, path)


def log(paths, period, dataset, file, action):
    new = not paths.log.exists()
    with open(paths.log, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["when", "dataset", "period", "file", "size_mb", "action"])
        size = round(file.stat().st_size / 1e6, 2) if file.exists() else ""
        w.writerow([dt.datetime.now().isoformat(timespec="seconds"), dataset, period, file.name, size, action])


def fetch(client, paths, name, period, request):
    """Download once. A half-finished file keeps the .part name and is fetched again."""
    target = paths.raw / name
    if target.exists():
        return target
    if shutil.disk_usage(paths.raw).free < c.MIN_FREE_GB * 1e9:
        raise RuntimeError(f"Less than {c.MIN_FREE_GB} GB free, download stopped")
    dataset = c.DATASET[paths.source]
    request = {**request, "data_format": "netcdf", "download_format": "unarchived", "area": c.AREA}
    tmp = target.with_name(name + ".part")
    client.retrieve(dataset, request, str(tmp))
    os.replace(tmp, target)
    log(paths, period, dataset, target, "downloaded")
    return target


def remove_raw(paths, files, period):
    """Only files inside this source's raw folder can be removed."""
    for f in files:
        if f.exists() and f.parent.resolve() == paths.raw.resolve():
            log(paths, period, c.DATASET[paths.source], f, "deleted after check")
            f.unlink()
            shutil.rmtree(f.with_suffix(".unzipped"), ignore_errors=True)


def flux_file(client, paths, year, start, end):
    """One small request per year for the 00:00 daily totals, including the day after the last month."""
    p = pd.period_range(start, end, freq="M")
    need = [m for m in p.union(p + 1) if m.year == year]
    last_only = len(need) == 1 and need[0] not in p
    return fetch(client, paths, f"flux_{need[0]}_{need[-1]}.nc", str(year), {
        "variable": c.FLUX_VARS, "year": str(year), "month": [f"{m.month:02d}" for m in need],
        "day": ["01"] if last_only else [f"{d:02d}" for d in range(1, 32)], "time": ["00:00"]})


def run_hourly(client, paths, start, end, keep):
    all_months = pd.period_range(start, end, freq="M")
    for p in all_months:
        m = str(p)
        if not paths.month(m).exists():
            files = [fetch(client, paths, f"state_{m}.nc", m, {
                "variable": c.STATE_VARS, "year": str(p.year), "month": f"{p.month:02d}",
                "day": [f"{d:02d}" for d in range(1, p.days_in_month + 1)],
                "time": [f"{h:02d}:00" for h in range(24)]})]
            files += [flux_file(client, paths, y, start, end) for y in sorted({p.year, (p + 1).year})]
            opened = [open_raw(f) for f in files]
            try:
                save_checked(hourly_to_month(m, *opened), paths.month(m), "hourly")
            finally:
                for d in opened:
                    d.close()
            if m != keep:
                remove_raw(paths, files[:1], m)
            print(f"{m} done", flush=True)
        # A year of daily totals is finished once its December, or the last month asked for, is saved
        if (p.month == 12 or p == all_months[-1]) and str(p.year) != keep[:4]:
            remove_raw(paths, list(paths.raw.glob(f"flux_{p.year}-*.nc")), str(p.year))


def run_monthly(client, paths, start, end, keep):
    wanted = [m for m in months(start, end) if not paths.month(m).exists()]
    for year in sorted({m[:4] for m in wanted}):
        todo = [m for m in wanted if m[:4] == year]
        f = fetch(client, paths, f"means_{todo[0]}_{todo[-1]}.nc", year, {
            "product_type": ["monthly_averaged_reanalysis"], "variable": c.STATE_VARS + c.FLUX_VARS,
            "year": year, "month": [m[5:] for m in todo], "time": ["00:00"]})
        files, faulty = [f], [m for m in todo if c.FAULTY_MONTHS[0] <= m <= c.FAULTY_MONTHS[1]]
        with open_raw(f) as ds:
            if faulty:
                files.append(fetch(client, paths, f"fluxfix_{faulty[0]}_{faulty[-1]}.nc", year, {
                    "product_type": ["monthly_averaged_reanalysis_by_hour_of_day"], "variable": c.FLUX_VARS,
                    "year": year, "month": [m[5:] for m in faulty], "time": ["00:00"]}))
            for m in todo:
                if m in faulty:
                    with open_raw(files[1]) as fix:
                        good = ds.drop_vars(["tp", "pev"]).sel(time=ds.time.dt.strftime("%Y-%m") == m)
                        right = fix.sel(time=fix.time.dt.strftime("%Y-%m") == m).assign_coords(time=good.time)
                        save_checked(means_to_month(m, xr.merge([good, right], join="exact")), paths.month(m), "monthly")
                else:
                    save_checked(means_to_month(m, ds), paths.month(m), "monthly")
        if keep not in todo:
            remove_raw(paths, files, year)
        print(f"{year} done", flush=True)


def run(source, start=c.START, end=c.END, keep=None, client=None, data=c.DATA):
    paths = c.Paths(source, data)
    if client is None:
        import cdsapi
        client = cdsapi.Client()
    keep = keep or start  # one raw sample stays as evidence
    (run_hourly if source == "hourly" else run_monthly)(client, paths, start, end, keep)
