"""Reads the exported results. Arrays stay on disk and only the needed part is loaded."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

DATA = Path(__file__).parent / "data"
FEATURES = ["spei3", "sm1_z", "sm2_z", "t2m_z"]
LABELS = {"spei3": "SPEI-3", "sm1_z": "Soil moisture, 0-7 cm", "sm2_z": "Soil moisture, 7-28 cm", "t2m_z": "Temperature"}
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]


class Store:
    def __init__(self, folder=DATA):
        self.meta = json.loads((folder / "meta.json").read_text())
        self.outline = json.loads((folder / "outline.json").read_text())
        g = np.load(folder / "grid.npz")
        self.lat, self.lon = g["lat"], g["lon"]
        self.scale = self.meta["scale"]
        self.raw = {v: np.load(folder / f"{v}.npy", mmap_mode="r") for v in [*self.scale, "zone"]}
        self.months = self.meta["months"]
        self.time = pd.to_datetime(self.months)
        self.year, self.month = self.time.year.values, self.time.month.values
        self.lats = np.round(np.arange(self.lat.min(), self.lat.max() + 0.05, 0.1), 1)
        self.lons = np.round(np.arange(self.lon.min(), self.lon.max() + 0.05, 0.1), 1)
        self.iy = np.rint((self.lat - self.lats[0]) * 10).astype(int)
        self.ix = np.rint((self.lon - self.lons[0]) * 10).astype(int)

    def field(self, name, t):
        return self.raw[name][t] / self.scale.get(name, 1)

    def series(self, name, cell):
        return np.asarray(self.raw[name][:, cell]) / self.scale.get(name, 1)

    def grid(self, values):
        out = np.full((len(self.lats), len(self.lons)), np.nan)
        out[self.iy, self.ix] = values
        return out

    def index(self, year, month):
        return self.months.index(f"{year}-{month:02d}")

    def when(self, years, months):
        return np.flatnonzero(np.isin(self.year, years) & np.isin(self.month, months))

    def box(self, b):
        south, north, west, east = b
        return np.flatnonzero((self.lat >= south) & (self.lat <= north) & (self.lon >= west) & (self.lon <= east))

    def nearest(self, lat, lon):
        km = 111.2 * np.hypot(self.lat - lat, (self.lon - lon) * np.cos(np.radians(lat)))
        i = int(km.argmin())
        return i, float(km[i])

    def around(self, lat, lon, km):
        d = 111.2 * np.hypot(self.lat - lat, (self.lon - lon) * np.cos(np.radians(lat)))
        return np.flatnonzero(d <= km)

    def share(self, times, cells=None):
        """Percentage of cell-months in each zone."""
        z = np.asarray(self.raw["zone"][times] if cells is None else self.raw["zone"][np.ix_(times, cells)])
        return np.array([100 * (z == k).mean() for k in range(1, self.meta["k"] + 1)])


@st.cache_resource
def load():
    return Store()


@st.cache_data
def share_table(_s, months, box=None):
    """Zone shares for the same months in every year."""
    cells = None if box is None else _s.box(box)
    rows = {int(y): _s.share(_s.when([y], months), cells) for y in np.unique(_s.year) if len(_s.when([y], months)) == len(months)}
    return pd.DataFrame(rows, index=range(1, _s.meta["k"] + 1)).T


def season_times(s, parts, year):
    """Month positions for one season. A part (1, 1) means January of the following year."""
    names = [f"{year + shift}-{m:02d}" for shift, m in parts]
    return [s.months.index(n) for n in names] if all(n in s.months for n in names) else None


@st.cache_data(max_entries=60)
def season_table(_s, cells, parts):
    cells, rows = np.array(cells), {}
    for year in np.unique(_s.year):
        t = season_times(_s, parts, int(year))
        if t:
            z = np.asarray(_s.raw["zone"][np.ix_(t, cells)])
            rows[int(year)] = {"zone1": 100 * (z == 1).mean(), "rest": 100 * (z[1:] == 1).mean(),
                               **{f: float(_s.raw[f][np.ix_(t, cells)].mean() / 1000) for f in FEATURES},
                               **{f"start_{f}": float(_s.raw[f][t[0], cells].mean() / 1000) for f in FEATURES}}
    return pd.DataFrame(rows).T


def month_shares(s, cells, parts, year):
    t = season_times(s, parts, year)
    return pd.DataFrame({MONTH_NAMES[s.month[i] - 1][:3]: s.share([i], np.array(cells)) for i in t}).T


def similar_years(s, cells, parts, year, n=5):
    x = season_table(s, cells, parts)[[f"start_{f}" for f in FEATURES]]
    d = np.sqrt((((x - x.loc[year]) / x.std()) ** 2).sum(axis=1)).drop(year)
    return list(d.nsmallest(n).index)


@st.cache_resource
def evidence():
    with np.load(DATA / "evidence.npz") as f:
        return {k: f[k] for k in f.files}


@st.cache_data
def national(_s, months):
    return pd.Series({int(y): float(_s.raw["spei3"][_s.when([y], months)].mean() / 1000) for y in np.unique(_s.year)})


@st.cache_data
def disagreement(_s):
    a = b = both = 0
    for t in range(len(_s.months)):
        dry, soil = _s.raw["spei3"][t] <= -1000, _s.raw["sm2_z"][t] <= -1000
        a, b, both = a + dry.sum(), b + soil.sum(), both + (dry & soil).sum()
    return 100 * (1 - both / a), 100 * (1 - both / b)


@st.cache_data(max_entries=20, show_spinner=False)
def live_run(_s, first, last, months, k, features, rows=20_000, seed=42):
    """The zoning steps on a sample: select, standardise, K-Means, silhouette, order, describe."""
    times = _s.when(range(first, last + 1), months)
    n = len(_s.lat)
    pick = np.sort(np.random.default_rng(seed).choice(len(times) * n, min(rows, len(times) * n), replace=False))
    t, cell = times[pick // n], pick % n
    x = np.column_stack([_s.raw[f][t, cell] / 1000 for f in features])
    scaler = StandardScaler().fit(x)
    model = KMeans(k, n_init=5, random_state=seed).fit(scaler.transform(x))
    score = silhouette_score(scaler.transform(x), model.labels_, sample_size=4000, random_state=seed)
    centre = scaler.inverse_transform(model.cluster_centers_)
    dry = sum(centre[:, i] * (1 if f == "t2m_z" else -1) for i, f in enumerate(features))
    rank = np.empty(k, int)
    rank[np.argsort(-dry)] = np.arange(1, k + 1)
    table = pd.DataFrame(centre, columns=[LABELS[f] for f in features])
    table.insert(0, "Group", rank)
    table["Share of sample (%)"] = [100 * (model.labels_ == i).mean() for i in range(k)]
    return {"rows": len(x), "months": len(times), "raw": x[:5], "scaled": scaler.transform(x[:5]), "score": score,
            "table": table.sort_values("Group").round(2), "scaler": scaler, "model": model, "rank": rank}


def apply_run(s, run, t, features):
    x = np.column_stack([s.field(f, t) for f in features])
    return run["rank"][run["model"].predict(run["scaler"].transform(x))]
