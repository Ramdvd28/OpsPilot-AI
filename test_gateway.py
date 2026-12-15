"""Launch a disposable keyless Gateway, exercise all four scenarios and tear down."""

import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from run import ready


def main():
    binary = shutil.which("gg")
    if not binary:
        raise SystemExit("Install gg first.")
    if ready(8765) or ready(8766):
        raise SystemExit("Stop the running Gateway before this test.")
    os.chdir(Path(__file__).parent)
    with tempfile.TemporaryDirectory() as directory:
        env = dict(
            os.environ,
            OPS_TEST_GATEWAY="1",
            OPS_MODE="gateway",
            MCP_URL="http://127.0.0.1:8765/mcp",
            OPSPILOT_DB=str(Path(directory) / "simulation.sqlite"),
            OPS_SIGNING_KEY=secrets.token_hex(32),
        )
        for key in ("GC_PROJECT_KEY", "GEMINI_API_KEY"):
            env.pop(key, None)
        child = subprocess.Popen(
            [
                binary,
                "--modules",
                "./backend/receiver/",
                "--port",
                "8765",
                "--httpPort",
                "8766",
                "--GSMU=0",
            ],
            env=env,
        )
        try:
            for _ in range(120):
                if child.poll() is not None:
                    raise SystemExit("Gateway startup failed.")
                if ready(8765):
                    break
                time.sleep(0.5)
            else:
                raise SystemExit("Gateway startup timed out.")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "-v",
                    "tests.test_workflow.Workflow.test_all_incidents",
                ],
                env=env,
                check=True,
            )
        finally:
            child.terminate()
            try:
                child.wait(5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    main()
