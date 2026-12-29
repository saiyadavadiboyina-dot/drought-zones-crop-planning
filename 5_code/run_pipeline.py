"""Examples
  python run_pipeline.py download --source hourly --start 2000-01 --end 2000-01   (one-month test)
  python run_pipeline.py all --source monthly
  python run_pipeline.py cluster --source hourly --k 4 --reason "..."
"""
import argparse

import config as c


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=["download", "pack", "indicators", "cluster", "export", "all"])
    p.add_argument("--source", choices=["monthly", "hourly"], required=True)
    p.add_argument("--start", default=c.START)
    p.add_argument("--end", default=c.END)
    p.add_argument("--k", type=int)
    p.add_argument("--reason", default="")
    a = p.parse_args()
    if a.step in ("download", "all"):
        import ingest
        ingest.run(a.source, a.start, a.end)
    if a.step == "pack":
        import indicators
        indicators.pack(a.source, a.start, a.end)
    if a.step in ("indicators", "all"):
        import indicators
        indicators.run(a.source, a.start, a.end)
    if a.step in ("cluster", "all"):
        import cluster
        cluster.run(a.source, a.k, a.reason)
    if a.step in ("export", "all"):
        import export
        export.run(a.source)


if __name__ == "__main__":
    main()
