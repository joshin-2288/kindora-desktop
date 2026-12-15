"""Start Kindora.

    python run_app.py              (opens the app in your browser)
    python run_app.py streamlit    (the same thing, kept for older notes)

On a Mac the built-in `python3` is often an old copy without Streamlit. When
that happens this script looks for the project's own environment (`.venv`) and
runs the app with that interpreter instead, so the command in the README works
as written.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "apps" / "streamlit_app.py"
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def venv_python() -> Path | None:
    """The project environment's interpreter, when it exists and is not us."""
    try:
        if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
            return VENV_PYTHON
    except OSError:
        pass
    return None


def hand_over(python: Path) -> int | None:
    """Run the app in the project environment. None when that cannot work."""
    if not python.exists():
        return None
    probe = subprocess.run([str(python), "-c", "import streamlit"], capture_output=True)
    if probe.returncode != 0:
        return None
    return subprocess.call([str(python), str(Path(__file__)), *sys.argv[1:]])


def missing_help() -> int:
    print("Kindora needs the 'streamlit' package, and this Python does not have it.")
    print()
    print("Set up the project environment once, then try again:")
    print()
    if os.name == "nt":
        print(r"    py -3 -m venv .venv")
        print(r"    .venv\Scripts\python -m pip install -r requirements.txt")
        print()
        print("Then run the same command again:")
        print(r"    .venv\Scripts\python run_app.py")
    else:
        print("    python3 -m venv .venv")
        print("    source .venv/bin/activate")
        print("    python -m pip install -r requirements.txt")
        print()
        print("Then run the same command again:")
        print("    python run_app.py")
    print()
    print(f"This machine is using {sys.executable}")
    return 2


def run_streamlit() -> int:
    import streamlit.web.cli as stcli

    # A first launch on a new computer stops to ask for an email address, which
    # looks like the app has hung. Kindora has nothing to send, so turn it off.
    # Environment variables are used because Streamlit ignores the ones it does
    # not know, while an unknown command-line flag would stop it.
    os.environ["STREAMLIT_SERVER_SHOW_EMAIL_PROMPT"] = "false"
    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    os.environ.setdefault("STREAMLIT_SERVER_FILE_WATCHER_TYPE", "none")
    extra = sys.argv[1:]
    if extra and extra[0] == "streamlit":
        extra = extra[1:]
    # Streamlit reads its own arguments from sys.argv. The address is pinned to
    # this computer: Kindora is a local app and is never served to the network.
    sys.argv = [
        "streamlit",
        "run",
        str(TARGET),
        "--server.address=127.0.0.1",
        "--server.headless=false",
        *extra,
    ]
    return int(stcli.main() or 0)


def main() -> int:
    first = sys.argv[1] if len(sys.argv) > 1 else ""
    if first and not first.startswith("-") and first != "streamlit":
        print("Usage: python run_app.py [streamlit options]")
        return 2
    if not TARGET.is_file():
        print(f"Cannot find {TARGET}. Run this from the Kindora folder.")
        return 2

    # Streamlit reads .streamlit/config.toml from the current folder, so start
    # from the project folder however the command was typed.
    try:
        os.chdir(ROOT)
    except OSError:
        pass

    if not has("streamlit"):
        python = venv_python()
        if python is not None:
            code = hand_over(python)
            if code is not None:
                return code
        return missing_help()

    return run_streamlit()


if __name__ == "__main__":
    raise SystemExit(main())
