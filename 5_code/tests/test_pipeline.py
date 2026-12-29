"""All tests use made-up data in a temporary folder. No real data is touched."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from shapely.geometry import box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cluster
import config as c
import indicators
import ingest

LAT, LON = np.arange(20.4, 19.95, -0.1), np.arange(75.0, 75.65, 0.1)


class FakeCopernicus:
    """Writes files in the Copernicus layout from one hidden 'truth'."""

    def __init__(self, drop_hour=False):
        self.calls, self.drop_hour = 0, drop_hour

    def day(self, d):
        rng = np.random.default_rng(d.toordinal())
        s = np.sin(2 * np.pi * d.day_of_year / 365)
        return {"tp": 0.004 + 0.003 * s + rng.gamma(1, 0.002, (len(LAT), len(LON))),
                "pev": -(0.005 + rng.random((len(LAT), len(LON))) * 0.002),
                "t2m": 298 + 5 * s + rng.normal(0, 1, (len(LAT), len(LON))),
                "swvl1": 0.25 + 0.05 * s + rng.normal(0, 0.02, (len(LAT), len(LON))),
                "swvl2": 0.28 + 0.04 * s + rng.normal(0, 0.02, (len(LAT), len(LON)))}

    def retrieve(self, dataset, r, target):
        self.calls += 1
        names = {"2m_temperature": "t2m", "volumetric_soil_water_layer_1": "swvl1", "volumetric_soil_water_layer_2": "swvl2",
                 "total_precipitation": "tp", "potential_evaporation": "pev"}
        v = [names[x] for x in r["variable"]]
        if dataset.endswith("monthly-means"):
            t = pd.DatetimeIndex([f"{r['year']}-{m}-01" for m in r["month"]])
            days = [[self.day(d) for d in pd.date_range(m, periods=m.days_in_month)] for m in t]
            a = {n: np.array([np.mean([d[n] for d in ds], 0) for ds in days]) for n in v}
        else:
            mo = r["month"] if isinstance(r["month"], list) else [r["month"]]
            t = pd.to_datetime([f"{r['year']}-{m}-{d} {h}" for m in mo for d in r["day"] for h in r["time"]], errors="coerce")
            t = pd.DatetimeIndex(t.dropna())  # Copernicus ignores dates such as 31 February
            if self.drop_hour and len(r["time"]) == 24:
                t = t.delete(50)
            # 00:00 carries the total of the day before
            a = {n: np.array([self.day((x - pd.Timedelta(days=1)) if n in ("tp", "pev") else x.normalize())[n] for x in t]) for n in v}
        a = {n: (("valid_time", "latitude", "longitude"), np.where(np.arange(len(LON)) == 0, np.nan, x).astype("float32")) for n, x in a.items()}
        xr.Dataset(a, coords={"valid_time": t, "latitude": LAT, "longitude": LON, "number": 0,
                              "expver": ("valid_time", ["0001"] * len(t))}).to_netcdf(target, engine="netcdf4")


def test_hourly_equals_monthly_and_raw_is_removed(tmp_path):
    for s in ("hourly", "monthly"):
        ingest.run(s, "2000-12", "2001-02", client=FakeCopernicus(), data=tmp_path)
    h, m = c.Paths("hourly", tmp_path), c.Paths("monthly", tmp_path)
    for mo in ("2000-12", "2001-01", "2001-02"):
        a, b = xr.load_dataset(h.month(mo)), xr.load_dataset(m.month(mo))
        for v in c.LIMITS:
            np.testing.assert_allclose(a[v], b[v], rtol=1e-3, atol=1e-3)
    assert sorted(f.name for f in h.raw.iterdir()) == ["flux_2000-12_2000-12.nc", "state_2000-12.nc"]
    assert "deleted after check" in h.log.read_text()


def test_missing_hour_keeps_raw_and_writes_no_result(tmp_path):
    with pytest.raises(ValueError, match="missing 1"):
        ingest.run("hourly", "2001-01", "2001-01", keep="none", client=FakeCopernicus(drop_hour=True), data=tmp_path)
    p = c.Paths("hourly", tmp_path)
    assert len(list(p.raw.glob("*.nc"))) == 2 and not p.month("2001-01").exists()


def test_restart_does_not_download_again(tmp_path):
    f = FakeCopernicus()
    ingest.run("hourly", "2001-01", "2001-01", client=f, data=tmp_path)
    ingest.run("hourly", "2001-01", "2001-01", client=f, data=tmp_path)
    assert f.calls == 2


def test_dry_soil_rounding_is_allowed_but_real_negatives_are_not():
    ok = xr.Dataset({v: (("y", "x"), np.full((2, 2), 0.3)) for v in c.LIMITS})
    ok["sm2"][0, 0] = -6e-22
    ingest.check_values(ok)
    ok["sm2"][0, 0] = -0.01
    with pytest.raises(ValueError, match="sm2"):
        ingest.check_values(ok)


def test_spei_recovers_known_distribution():
    k, scale, loc = -0.15, 40.0, 10.0
    from scipy.special import ndtri
    u = np.random.default_rng(1).random((4000, 3))
    x = loc + scale / k * (1 - (1 / u - 1) ** k)
    z = indicators.spei(x)
    np.testing.assert_allclose(z, np.clip(ndtri(u), -3, 3), atol=0.12)
    assert abs(z.mean()) < 0.03 and abs(z.std() - 1) < 0.03


def test_spei_dry_is_negative_with_26_years():
    x = np.random.default_rng(2).normal(0, 50, (26, 500))
    x[5] = -300
    z = indicators.spei(x)
    assert np.isfinite(z).all() and (z[5] < -1.5).all()


def test_thornthwaite_gives_realistic_values():
    time = pd.date_range("2000-01-01", periods=120, freq="MS")
    t = 25 + 8 * np.sin(2 * np.pi * (time.month.values - 3) / 12)[:, None] * np.ones((1, 2))
    pet = indicators.thornthwaite(t.astype("float32"), np.array([10.0, 28.0]), time)
    assert (pet > 5).all() and (pet < 260).all()
    assert pet[5].mean() > pet[0].mean()


def test_ice_and_lakes_are_not_assessed():
    month = np.tile(np.arange(1, 13), 12)
    rng = np.random.default_rng(4)
    v = {n: rng.normal(m, s, (144, 3)) for n, m, s in (("t2m_c", 25, 2), ("sm1", 0.3, 0.02), ("sm2", 0.3, 0.02))}
    v["t2m_c"][:, 0] = -5   # glacier
    v["sm1"][:, 1] = 0.35   # lake
    assert indicators.assessed(v, month).tolist() == [False, False, True]


def test_damaged_input_gives_a_plain_message(tmp_path):
    (tmp_path / "input").mkdir()
    (tmp_path / "input" / "era5land_monthly_2000.nc").write_bytes(b"broken")
    with pytest.raises(ValueError, match="damaged"):
        indicators.run("monthly", "2000-01", "2011-12", data=tmp_path)


def test_lag_strength_finds_the_right_delay():
    import export
    x = np.random.default_rng(5).normal(size=(200, 3))
    soil = np.vstack([np.zeros((2, 3)), x[:-2]])  # soil follows two months later
    r = export.lag_strength(x, soil)
    assert (r.argmax(0) == 2).all() and (r[2] > 0.99).all()


def test_kmeans_finds_known_groups_and_orders_them():
    rng = np.random.default_rng(3)
    x = np.vstack([rng.normal(m, 0.3, (300, 4)) for m in (-3, 0, 3)])
    t = cluster.compare_k(x, range(2, 6))
    assert t.loc[t.silhouette.idxmax(), "k"] == 3


def test_full_run(tmp_path):
    b = tmp_path / "boundary"
    b.mkdir()
    area = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": mapping(box(75.25, 19.9, 75.8, 20.5))}]}
    (b / "area.geojson").write_text(json.dumps(area))
    ingest.run("monthly", "2000-01", "2011-12", client=FakeCopernicus(), data=tmp_path)
    ds = indicators.run("monthly", "2000-01", "2011-12", data=tmp_path, boundary=b)
    # the packed yearly files give the same result as the monthly files
    indicators.pack("monthly", "2000-01", "2011-12", data=tmp_path, boundary=b)
    for f in c.Paths("monthly", tmp_path).monthly.glob("*.nc"):
        f.unlink()
    again = indicators.run("monthly", "2000-01", "2011-12", data=tmp_path, boundary=b)
    np.testing.assert_array_equal(ds.spei3.values, again.spei3.values)
    assert ds.sizes["time"] == 142 and float(ds.longitude.min()) > 75.25
    prof = cluster.run("monthly", ks=range(2, 5), data=tmp_path)
    assert prof.share_percent.sum() == pytest.approx(100)
    assert prof.spei3.iloc[0] < prof.spei3.iloc[-1]
    with pytest.raises(ValueError, match="reason"):
        cluster.run("monthly", k=3, data=tmp_path)
