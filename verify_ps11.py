"""Run two read-only tasks on a running dashboard and check the live MCP trace."""
import argparse
import sys
import httpx


def verify(url, require_gemini):
    with httpx.Client(base_url=url, timeout=55, trust_env=False) as api:
        state = api.get("/api/state").raise_for_status().json()
        names = set(state["tools"])
        if state["source"] != "Graftcode MCP" or len(names) != 11:
            raise RuntimeError("Expected Graftcode MCP with all 11 methods.")
        print("Discovered", len(names), "tools through Graftcode MCP.")
        for prompt, required in [
            ("Check both CPU and memory usage. Give both percentages.",
             {"get_cpu_usage", "get_memory_usage"}),
            ("Check service status and the latest error logs. Which services need attention?",
             {"get_service_status", "get_error_logs"}),
        ]:
            result = api.post("/api/command", headers={"X-OpsPilot":"console"},
                              json={"op":"ask","question":prompt}).raise_for_status().json()
            print(prompt, result["provider"], list(result["trace"]), sep="\n")
            observed = set(result["trace"])
            if result["source"] != "Graftcode MCP" or not required <= observed <= names:
                raise RuntimeError("Missing expected MCP observations for this task.")
            if require_gemini and result["provider"] != "Gemini":
                raise RuntimeError("Local fallback detected. Check Gemini availability and retry.")
            if not result["answer"].strip():
                raise RuntimeError("Empty response.")
    print("PASS — both prompts returned the expected tool evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--allow-local-planner", action="store_true")
    args = parser.parse_args()
    try:
        verify(f"http://127.0.0.1:{args.port}", not args.allow_local_planner)
    except (httpx.HTTPError, RuntimeError) as error:
        sys.exit(str(error))
