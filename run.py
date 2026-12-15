"""Launch one local dashboard and, when installed, one Graftcode Gateway."""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def ready(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def main():
    os.chdir(ROOT)
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=["auto", "gateway", "local", "external"], default="auto"
    )
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    if ready(args.port):
        raise SystemExit("Dashboard port in use. Try python run.py --port 8090")
    if args.build or not (ROOT / "frontend/out/index.html").exists():
        npm = shutil.which("npm")
        if not npm:
            raise SystemExit("Install Node.js 22+ to compile the dashboard.")
        for command in [["ci"], ["run", "build"]]:
            subprocess.run([npm, *command], cwd=ROOT / "frontend", check=True)
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    os.environ["OPSPILOT_DB"] = str(data / "simulation.sqlite")
    gg = shutil.which("gg")
    mode = args.mode if args.mode != "auto" else ("gateway" if gg else "local")
    os.environ["OPS_MODE"] = mode
    if mode == "external":
        if not os.getenv("OPS_SIGNING_KEY"):
            raise SystemExit("Set OPS_SIGNING_KEY to match the external Gateway.")
    else:
        os.environ["OPS_SIGNING_KEY"] = secrets.token_urlsafe(32)
    child = None
    try:
        if mode == "gateway":
            if not gg:
                raise SystemExit(
                    "Install gg from Graftcode releases or use --mode local."
                )
            if ready(8765) or ready(8766):
                raise SystemExit(
                    "Gateway ports 8765 or 8766 are busy. Stop the old Gateway."
                )
            os.environ["MCP_URL"] = "http://127.0.0.1:8765/mcp"
            flags = [] if os.getenv("GC_PROJECT_KEY") else ["--GSMU=0"]
            env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
            child = subprocess.Popen(
                [
                    gg,
                    "--modules",
                    "./backend/receiver/",
                    "--port",
                    "8765",
                    "--httpPort",
                    "8766",
                    *flags,
                ],
                env=env,
            )
            for _ in range(120):
                if child.poll() is not None:
                    raise SystemExit(
                        "Gateway stopped. Check the error above or run python run.py --mode local."
                    )
                if ready(8765):
                    break
                time.sleep(0.5)
            else:
                raise SystemExit(
                    "Gateway startup timed out. Check Python runtime and networking."
                )
        elif mode == "local":
            print(
                "Local Python mode. Install gg and relaunch with --mode gateway for MCP."
            )
        url = f"http://127.0.0.1:{args.port}"
        print("OpsPilot AI", url, flush=True)
        if not args.no_browser:
            threading.Timer(1.6, webbrowser.open, args=(url,)).start()
        uvicorn.run(
            "backend.api:app", host="127.0.0.1", port=args.port, access_log=False
        )
    finally:
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(5)
            except subprocess.TimeoutExpired:
                child.kill()


if __name__ == "__main__":
    main()
