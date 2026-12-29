"""K-Means zones. Each row is one location in one month."""
import json
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
import xarray as xr
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

import config as c

SEED = 42


def compare_k(x, ks, repeats=5, sil_n=10_000):
    """Elbow (inertia), silhouette score, and agreement between repeated starts."""
    rows = []
    for k in ks:
        runs = [KMeans(k, n_init=1, random_state=SEED + r).fit(x) for r in range(repeats)]
        best = min(runs, key=lambda m: m.inertia_)
        same = [adjusted_rand_score(best.labels_, m.labels_) for m in runs if m is not best]
        rows.append({"k": k, "inertia": best.inertia_,
                     "silhouette": silhouette_score(x, best.labels_, sample_size=min(sil_n, len(x)), random_state=SEED),
                     "stability_mean": np.mean(same), "stability_min": np.min(same)})
        print({a: round(float(b), 3) for a, b in rows[-1].items()}, flush=True)
    return pd.DataFrame(rows)


def run(source, k=None, reason="", ks=range(2, 9), sample=100_000, data=c.DATA):
    if k and not reason:
        raise ValueError("Give a reason when choosing K by hand")
    paths = c.Paths(source, data)
    with xr.open_dataset(paths.results / "indicators.nc", engine="h5netcdf") as f:
        ds = f.load()
    nt, nc = ds.sizes["time"], ds.sizes["cell"]
    pick = np.sort(np.random.default_rng(SEED).choice(nt * nc, min(sample, nt * nc), replace=False))
    x = np.column_stack([ds[v].values.ravel()[pick] for v in c.FEATURES])
    scaler = StandardScaler().fit(x)
    xs = scaler.transform(x)
    table = compare_k(xs, ks)
    table.to_csv(paths.results / "k_comparison.csv", index=False)
    chosen = int(k or table.loc[table.silhouette.idxmax(), "k"])
    model = KMeans(chosen, n_init=20, random_state=SEED).fit(xs)

    # Order zones from driest and hottest (1) to wettest and coolest
    centre = scaler.inverse_transform(model.cluster_centers_)
    stress = -centre[:, 0] - centre[:, 1:3].mean(1) + centre[:, 3]
    rank = np.empty(chosen, "int8")
    rank[np.argsort(-stress)] = np.arange(1, chosen + 1)

    zones = np.empty((nt, nc), "int8")
    for t in range(nt):  # one month at a time keeps memory low
        row = np.column_stack([ds[v].values[t] for v in c.FEATURES])
        zones[t] = rank[model.predict(scaler.transform(row))]

    profile = pd.DataFrame({v: [float(ds[v].values[zones == z].mean()) for z in range(1, chosen + 1)] for v in c.FEATURES})
    profile.insert(0, "zone", range(1, chosen + 1))
    profile["share_percent"] = [100 * float((zones == z).mean()) for z in range(1, chosen + 1)]
    profile.to_csv(paths.results / "zone_profiles.csv", index=False)

    ds["zone"] = (("time", "cell"), zones)
    ds[["zone"]].to_netcdf(paths.results / "zones.nc", engine="h5netcdf", encoding={"zone": {"zlib": True}})
    joblib.dump({"scaler": scaler, "model": model, "rank": rank, "features": c.FEATURES}, paths.results / "kmeans.joblib")
    (paths.results / "run_info.json").write_text(json.dumps({
        "dataset": c.DATASET[source], "source_type": source, "reference_period": ds.attrs["reference_period"],
        "k": chosen, "k_reason": reason or "highest silhouette score", "seed": SEED, "rows_used_to_fit": len(x),
        "rows_total": nt * nc,
        "versions": {p: version(p) for p in ("numpy", "xarray", "scikit-learn", "scipy", "dask")}}, indent=2))
    print(profile.round(2).to_string(index=False))
    return profile
