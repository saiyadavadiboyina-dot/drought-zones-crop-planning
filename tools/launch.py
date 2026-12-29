"""Opens the app, or repeats the full process first. Used by the one-click files."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP, DATA, RUNTIME = ROOT / "6_app", ROOT / "4_data", ROOT / ".runtime"
STATE = RUNTIME / "app.json"
NEEDED = ["meta.json", "outline.json", "grid.npz", "evidence.npz", "zone.npy", "spei3.npy", "sm1_z.npy", "sm2_z.npy",
          "t2m_z.npy", "rain_mm.npy", "pet_mm.npy", "spei3_temp.npy"]
REASON = ("K = 2 has the highest silhouette score but only separates dry from wet months. K = 4 is the smallest K with a zone "
          "centred below SPEI-3 of -1, the usual drought threshold, and repeated starts agree closely.")


class Problem(Exception):
    """A problem explained in plain words."""


def say(text=""):
    print(text, flush=True)


def healthy(port):
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def recover():
    """If the computer stopped while results were being replaced, put the earlier ones back."""
    data, old = APP / "data", APP / "data_old"
    if not data.exists() and old.exists():
        old.rename(data)


def running():
    """The port of this project's open app. The open app refreshes its note every two seconds."""
    try:
        if time.time() - STATE.stat().st_mtime > 8:
            return None
        port = json.loads(STATE.read_text())["port"]
    except (OSError, ValueError, KeyError):
        return None
    return port if healthy(port) else None


def free_port():
    for port in range(8501, 8600):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise Problem("No free port was found. Restart the computer and try again.")


def open_browser(port):
    if not os.environ.get("NO_BROWSER"):
        webbrowser.open(f"http://localhost:{port}")


def start():
    port = running()
    if port:
        say(f"The app is already open at http://localhost:{port}")
        open_browser(port)
        return
    missing = [n for n in NEEDED if not (APP / "data" / n).exists()]
    if missing:
        raise Problem(f"The saved results are incomplete (missing {missing[0]}). Unzip the project again, or use Run everything.")
    port = free_port()
    say("Opening the app. This takes a few seconds.")
    p = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true", "--server.address",
                          "localhost", "--server.port", str(port), "--logger.level", "error"], cwd=APP, stdout=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if p.poll() is not None:
                raise Problem("The app stopped while opening. The lines above show why.")
            if healthy(port):
                break
            time.sleep(0.5)
        else:
            raise Problem("The app did not open within one minute. Close this window and try again.")
        STATE.write_text(json.dumps({"port": port}))
        say(f"\nThe app is open at http://localhost:{port}")
        say("Keep this window open while you use the app. Close this window to stop it.")
        open_browser(port)
        while p.poll() is None:
            STATE.touch()
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        STATE.unlink(missing_ok=True)
        if p.poll() is None:
            p.terminate()


def run_all():
    if running():
        raise Problem("The app is open. Close its window first, then use Run everything again.")
    if shutil.disk_usage(ROOT).free < 2e9:
        raise Problem("At least 2 GB of free disk space is needed.")
    sys.path.insert(0, str(ROOT / "5_code"))
    import config as c
    years = range(int(c.START[:4]), int(c.END[:4]) + 1)
    source = next((s for s in ("hourly", "monthly") if all(c.Paths(s).year_file(y).exists() for y in years)), None)
    if not source:
        raise Problem("The input climate data is not in 4_data/input. Unzip the project again.")
    import cluster
    import export
    import indicators
    work = DATA / "work"
    shutil.rmtree(work, ignore_errors=True)
    began = time.time()
    try:
        say("\nStep 1 of 4: reading and checking 26 years of climate data, then calculating the indicators")
        indicators.run(source, data=work)
        say("\nStep 2 of 4: comparing numbers of zones")
        say("Step 3 of 4: creating the four zones")
        cluster.run(source, 4, REASON, data=work)
        say("\nStep 4 of 4: saving the results for the app")
        export.run(source, data=work)
        final = c.Paths(source).results
        for n in ("k_comparison.csv", "zone_profiles.csv", "run_info.json", "kmeans.joblib"):
            shutil.copy2(c.Paths(source, work).results / n, final / n)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(APP / "data_new", ignore_errors=True)
    say(f"\nFinished in {(time.time() - began) / 60:.1f} minutes.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    try:
        recover()
        if mode == "run":
            run_all()
            if os.environ.get("NO_APP"):
                return 0
        start()
        return 0
    except KeyboardInterrupt:
        say("\nStopped. The earlier results were kept.")
    except Problem as e:
        say(f"\nPROBLEM: {e}")
    except Exception as e:
        RUNTIME.mkdir(exist_ok=True)
        (RUNTIME / "problem.txt").write_text(traceback.format_exc(), encoding="utf-8")
        say(f"\nPROBLEM: {e}")
        say("Details were saved in .runtime/problem.txt")
        if mode == "run":
            say("The full run did not finish. The earlier results were kept, so Start still works.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
