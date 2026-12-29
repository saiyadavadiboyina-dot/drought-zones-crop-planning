#!/bin/bash
# Sets up the project inside its own folder, then opens it.
MODE="${1:-start}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/.runtime"
UV_VERSION="0.14.0"
PYTHON_VERSION="3.12.16"
LEVEL=full; [ "$MODE" = start ] && LEVEL=app

problem() {
  printf '\nPROBLEM: %s\n' "$1"
  echo "Nothing is damaged. Fix the problem and open the same file again. It continues where it stopped."
  exit 1
}
find_python() { ls -d "$RUN"/py/cpython-"$PYTHON_VERSION"*/bin/python3.12 2>/dev/null | head -1; }

if [ "$(uname -m)" = arm64 ]; then
  ARCH=aarch64; HASH=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1
else
  ARCH=x86_64; HASH=07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45
fi
LIST="$ROOT/tools/requirements-$LEVEL.txt"
MARKER="$RUN/ready-$LEVEL.txt"
WANT="$PYTHON_VERSION $(shasum -a 256 "$LIST" | cut -c1-64)"
PYTHON="$(find_python)"

if [ -z "$PYTHON" ] || [ "$(cat "$MARKER" 2>/dev/null)" != "$WANT" ]; then
  echo "First-time setup. This needs the internet and takes a few minutes. Please keep this window open."
  mkdir -p "$RUN" || problem "This folder cannot be written to. Move the project folder to Documents."
  export UV_CACHE_DIR="$RUN/cache" UV_PYTHON_INSTALL_DIR="$RUN/py" UV_PYTHON_INSTALL_BIN=0 UV_PYTHON_PREFERENCE=only-managed UV_LINK_MODE=copy UV_NO_CONFIG=1
  UV="$RUN/uv-$UV_VERSION/uv"
  if [ ! -x "$UV" ]; then
    echo "Step 1 of 3: getting the installer"
    curl -fsSL --retry 3 -o "$RUN/uv.tar.gz" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$ARCH-apple-darwin.tar.gz" || problem "The download did not work. Check the internet connection."
    [ "$(shasum -a 256 "$RUN/uv.tar.gz" | cut -c1-64)" = "$HASH" ] || { rm -f "$RUN/uv.tar.gz"; problem "The downloaded installer was incomplete."; }
    rm -rf "$RUN/uv-part"; mkdir -p "$RUN/uv-part"
    tar -xzf "$RUN/uv.tar.gz" --strip-components 1 -C "$RUN/uv-part" || problem "The installer could not be opened."
    mv "$RUN/uv-part" "$RUN/uv-$UV_VERSION"; rm -f "$RUN/uv.tar.gz"
  fi
  echo "Step 2 of 3: installing Python inside this folder"
  if [ -z "$PYTHON" ]; then
    "$UV" python install "cpython-$PYTHON_VERSION-macos-$ARCH-none" || problem "Python could not be installed. Check the internet connection and that there is at least 2 GB of free space."
    PYTHON="$(find_python)"
  fi
  [ -n "$PYTHON" ] || problem "Python could not be installed."
  echo "Step 3 of 3: installing the required packages"
  "$UV" pip install --python "$PYTHON" --system --break-system-packages --only-binary :all: -r "$LIST" || problem "Installing the packages did not finish. Check the internet connection and that there is at least 2 GB of free space."
  echo "$WANT" > "$MARKER"
  rm -rf "$RUN/cache"
  echo "Setup finished."
fi
export PYTHONUTF8=1 PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME
"$PYTHON" "$ROOT/tools/launch.py" "$MODE"
