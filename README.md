# OpsPilot AI

**Build with Graftcode • PS11 • AI Agents & MCP**

OpsPilot investigates incidents in a simulated service stack. It gathers telemetry through Graftcode, proposes one recovery, waits for the operator and verifies the outcome. The dashboard records which methods the agent invoked and how the operator responded.

## Try the PS11 workflow

1. Start the app in Gateway mode using the steps below. Open **MCP tools** to see all 11 methods returned by the Gateway.
2. In **Ask OpsPilot**, send “Check both CPU and memory usage. Give both percentages.” Expand the two tool calls and compare the measurements with the answer.
3. Ask “Check service status and the latest error logs. Which services need attention?” Inspect the evidence and use **Export evidence** to save the exact response, source and tool outputs.
4. Open the active incident. Run the investigation, approve a simulated fix, then inspect **execute_recovery** and **verify_recovery** in **Audit log**.

The question panel sends the operator's question and selected simulated observations to Gemini when configured. It restricts selection to read-only methods from the discovered catalog and validates the choice before invoking anything. Avoid entering confidential information. Without a model, the panel labels the rule-based response **Local rules**. Only the incident panel can approve a recovery.

## Windows quick start

For a source checkout install Node.js 22.12+ with npm, Python 3.12 and the Graftcode Gateway. From PowerShell run:

```powershell
git clone https://github.com/Ramdvd28/OpsPilot-AI.git
Set-Location OpsPilot-AI
Copy-Item .env.example .env
notepad .env
# Save both keys locally, then check that the Gateway is on PATH.
gg --help
.\Start-Windows.bat --mode gateway
```

Leave the terminal open. In a second terminal in the same folder, run ` .\Verify-PS11.bat ` to check two natural-language tasks against the live app. A successful check requires Gemini, Graftcode MCP, 11 discovered tools and the expected observations for both prompts. The verifier never approves recovery.

## Run the packaged build on Windows

1. Install 64-bit Python 3.12 or 3.13 with the Python launcher. Extract the whole ZIP to a writable folder.
2. Double-click **Start-Windows.bat**. The first run installs Python packages from PyPI. Keep the terminal open. The dashboard opens at [127.0.0.1:8080](http://127.0.0.1:8080).
3. The launcher selects Graftcode when `gg` is on PATH. Otherwise it selects local Python mode, which runs the same simulator directly. Check **Connections** for the actual runtime. Use the Gateway instructions below for the PS11 demonstration.
4. Press Ctrl+C in the terminal to stop. Local history survives restarts.

The separately packaged ZIP includes the prebuilt dashboard. The GitHub source checkout builds it on first launch. A fresh source checkout needs Node.js 22.12+ and npm to rebuild it. Use the following commands from the project root for manual setup.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

### Linux or macOS

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

## Run PS11 with Graftcode

1. Install the [Graftcode Gateway](https://github.com/grft-dev/graftcode-gateway/releases). Make sure `gg --help` works in a new terminal. Linux users may need the matching Python development library, such as libpython3-dev. The app process and Gateway can use different Python installations.
2. Create the hackathon project in the [Graftcode portal](https://portal.graftcode.com). Copy .env.example to .env locally and set GC_PROJECT_KEY. To enable Gemini, add GEMINI_API_KEY and select a model your account supports. The default is gemini-3.1-flash-lite. Keep keys out of chat, recordings, Git, browser code and command arguments.
3. Start with `Start-Windows.bat --mode gateway` from a terminal, or `python run.py --mode gateway` in an activated environment. The launcher passes GC_PROJECT_KEY through the Gateway environment. With no key it passes --GSMU=0 for a local MCP demonstration without portal registration. The hackathon guide requires the registered project for submission.
4. Open [Vision](http://127.0.0.1:8765/GV). Verify the Operations class, then open **MCP tools** in OpsPilot and check for **11 discovered tools** and **Graftcode MCP**. The endpoint is http://127.0.0.1:8765/mcp. See the [official Python MCP quick start](https://docs.graftcode.com/quick-start/expose-mcp/python).
5. Optionally enable the bundled .cursor/mcp.json in Cursor, or use the server configuration from Vision in another MCP client. Try the prompt below. Keep recovery approval in the dashboard.

> Inspect system health, get the latest error logs and check affected services. Explain the likely cause with evidence. Recommend a recovery and wait for human review. Do not change the simulation.

## Demo sequence

- On first launch, INC-1001 simulates a PostgreSQL connection pool failure. Select **Investigate incident** and **Run investigation**. Expand the evidence and inspect the probes.
- Reject the first plan. The incident stays active. Investigate again, review the impact and approve. The dashboard checks closure, service health, latency under 200 ms and errors under 1%. Export the JSON report.
- Start another incident from **Simulate incident**. Choose CPU overload to see the agent query CPU usage. Test a worker memory leak, a cache failure or a random fault. Only one fault runs at a time.
- Use **Incidents** for historical plans and **Audit log** to search by incident number, source or tool. Export the filtered view. The dashboard refreshes every five seconds.

## Architecture

```mermaid
flowchart TD
    UI[Next.js dashboard] --> App[FastAPI workflow coordinator]
    App --> Agent[Incident agent]
    Agent --> Index[TF-IDF runbook retrieval]
    Agent --> Gemini[Optional Gemini planner]
    App --> Client[Python MCP SDK]
    Agent --> Client
    Client -->|Streamable HTTP| GG[Graftcode Gateway]
    GG -->|Automatic discovery and invocation| Ops[Python Operations class]
    Ops --> DB[(Simulation SQLite)]
    App --> History[(Plans and audit SQLite)]
```

The Gateway hosts backend/receiver/ using its pyproject.toml and annotated static methods. Graftcode supplies the MCP server and schemas. The client in backend/transport.py uses the standard initialize, tools/list and tools/call flow. No hand-written MCP server or per-method HTTP routes are needed. FastAPI serves the built UI, a consolidated state view and a command endpoint for operator decisions.

| Capability | Methods |
| --- | --- |
| Observe | get_system_snapshot, get_system_health, get_cpu_usage, get_memory_usage, get_service_status, get_error_logs |
| Simulate | list_incident_types, simulate_incident, simulate_random_incident |
| Recover | execute_recovery, verify_recovery |

The local agent ranks four short runbooks with TF-IDF cosine similarity, checks the affected service and selects relevant probes. With a Gemini key, the model can select extra read-only tools from the live catalog and produce a diagnosis grounded in observations. Unexpected outputs or provider failures fall back to the local runbook with a visible notice. Gemini receives synthetic evidence only when configured. The local retrieval fallback does not run an LLM. Transport and model selection are independent.

An approval is tied to a specific incident and plan revision. The coordinator signs the incident and permitted action with a process-local HMAC key. The receiver checks both the signature and the runbook. A retry can safely repeat the approved action after a connection interruption. Rejection leaves service state untouched. The agent cannot request a write through its model tool selection.

## Scope and operations

This is a single-operator training sandbox. Telemetry, logs, failures and fixes are synthetic. Recovery changes SQLite state only. The console binds to loopback. Keep Gateway ports 8765 and 8766 on a trusted machine behind a firewall. Gateway may listen on other interfaces. Its project key identifies the project. This demo has no user authentication and should stay off the public internet.

The dashboard shows the latest 100 incidents and 200 audit entries. SQLite keeps up to 3,000 recent events including monitoring reads. To start a fresh demonstration, stop both processes and move the data directory to a backup location. A new run creates fresh databases. Only the most recent plan per incident is retained. Rejections remain in the audit log until rotated.

| Issue | Action |
| --- | --- |
| Port already in use | Stop previous instances or launch with --port 8090 for the dashboard. Gateway mode needs both 8765 and 8766. |
| Dashboard disconnected | Keep the launcher open. Check its terminal, open /api/state on the dashboard origin and verify the local Gateway in Vision. Retry from the dashboard. |
| Gateway cannot find Python | Install a supported Python runtime with its shared library. Check gg --help and the Gateway startup log. Use --mode local for a direct simulator run. |
| Source edits are missing | Run python run.py --build after changing the frontend. This runs npm ci and the production Next.js export. |
| Gemini unavailable | Check the model, account access and quota. Restart after changing .env. The local agent remains usable. |

For a separately launched Gateway use --mode external, set MCP_URL and provide the same private OPS_SIGNING_KEY to the console and receiver processes. The receiver also needs OPSPILOT_DB pointing to a writable absolute SQLite file path. Use a separate data directory per independent deployment to keep IDs isolated.

## Verification

From an activated environment in the project root, run the following.

```bash
python -m unittest discover -v
python test_gateway.py
```

The first command uses temporary databases and mocked model responses. The second requires gg and free ports 8765 and 8766. It starts an isolated keyless Gateway, checks the catalog, rejects stale approvals, exercises all four recoveries and shuts down. It leaves dashboard history untouched.

The original incident workflow was exercised on Linux with Gateway 1.5.2 and on Windows with a registered Gateway and Gemini. The automated tests use a simulated model response for Gemini. Use the live checks below to verify your own configuration.

```bash
python verify_ps11.py
```

This check requires a running dashboard. For Gateway testing without a Gemini account, add --allow-local-planner. The local planner does not demonstrate a live Gemini response.


## Project

Built by Ram Dwivedi for Build with Graftcode, PS11. #BuildWithGraftCode
