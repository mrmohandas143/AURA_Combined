# -*- coding: utf-8 -*-
"""
Concurrent Launcher: Campus Monitor + AURA Voice Assistant
==========================================================
Starts both projects concurrently in their own virtual environments and
connects Campus Monitor face recognition events to AURA's recognition bridge.

Usage:
    python run_concurrent.py
    python run_concurrent.py --camera 0 --port 8765
    python run_concurrent.py --text          # Launch AURA in text mode instead of mic mode
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
AURA_DIR = ROOT_DIR / "AURA-Experimental"
CAMPUS_DIR = ROOT_DIR / "Campus_Monitor-Experimental"

def _venv_python(venv_dir: Path) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


AURA_PYTHON = _venv_python(AURA_DIR / ".venv")
CAMPUS_PYTHON = _venv_python(CAMPUS_DIR / "venv")


def _resolve_python(venv_py: Path) -> str:
    return str(venv_py) if venv_py.exists() else sys.executable


def _wait_for_bridge(port: int, timeout: float = 15.0) -> bool:
    url = f"http://127.0.0.1:{port}/health"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Campus Monitor and AURA Voice Assistant concurrently."
    )
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0)")
    parser.add_argument("--every", type=int, default=3, help="Process every Nth frame (default: 3)")
    parser.add_argument("--port", type=int, default=8765, help="AURA bridge port (default: 8765)")
    parser.add_argument("--cooldown", type=float, default=60.0, help="AURA greeting cooldown in seconds")
    parser.add_argument("--cuda", action="store_true", help="Enable CUDA for Campus Monitor")
    parser.add_argument("--text", action="store_true", help="Run AURA in text mode (aura_text_mode.py)")
    args = parser.parse_args()

    aura_py = _resolve_python(AURA_PYTHON)
    campus_py = _resolve_python(CAMPUS_PYTHON)

    aura_script = "aura_text_mode.py" if args.text else "aura.py"
    aura_cmd = [
        aura_py,
        "-u",
        aura_script,
        "--bridge-port",
        str(args.port),
        "--greeting-cooldown",
        str(args.cooldown),
    ]

    campus_cmd = [
        campus_py,
        "-u",
        "cli/main.py",
        "monitor",
        "--camera",
        str(args.camera),
        "--every",
        str(args.every),
        "--aura-url",
        f"http://127.0.0.1:{args.port}/event",
    ]
    if args.cuda:
        campus_cmd.append("--cuda")

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    print("=" * 65)
    print("  Starting AURA + Campus Monitor concurrently")
    print(f"  AURA   : {aura_script} (bridge port {args.port})")
    print(f"  Monitor: camera={args.camera}, every={args.every}")
    print("  Press Ctrl+C (or Q in camera window) to stop.")
    print("=" * 65)

    aura_proc = subprocess.Popen(aura_cmd, cwd=str(AURA_DIR), env=env)
    _wait_for_bridge(args.port, timeout=15.0)
    campus_proc = subprocess.Popen(campus_cmd, cwd=str(CAMPUS_DIR), env=env)

    campus_stopped_notified = False
    try:
        while True:
            aura_rc = aura_proc.poll()
            if aura_rc is not None:
                break

            campus_rc = campus_proc.poll()
            if campus_rc is not None and not campus_stopped_notified:
                campus_stopped_notified = True
                print("\n[Campus Monitor stopped] AURA Voice Assistant is still running. Say 'exit' or press Ctrl+C to stop AURA.")

            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping both AURA and Campus Monitor...")
    finally:
        for proc in (campus_proc, aura_proc):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
