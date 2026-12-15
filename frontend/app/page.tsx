"use client";
import { useEffect, useRef, useState, useCallback } from "react";
import {
  LayoutGrid,
  TriangleAlert,
  Server,
  Network,
  ScrollText,
  FlaskConical,
  RefreshCw,
  X,
  ArrowUpRight,
  ArrowRight,
  Database,
  Layers3,
  Boxes,
  ShieldCheck,
  Cpu,
  Check,
  Sparkles,
  CircleCheck,
  LoaderCircle,
  Terminal,
  Clock3,
  Cable,
  Info,
  Shuffle,
  MemoryStick,
  ChevronRight,
  Menu,
  Download,
  Search,
  FileText,
} from "lucide-react";
import { Cards, Chart } from "./metrics";
import { State, clock, duration } from "./types";

const pages = [
  "Overview",
  "Incidents",
  "Services",
  "MCP tools",
  "Audit log",
  "Connections",
  "Ask OpsPilot",
];
const navIcons = [
  LayoutGrid,
  TriangleAlert,
  Server,
  Network,
  ScrollText,
  Cable,
  Sparkles,
];
const svcIcons = [Network, Database, Layers3, ShieldCheck, Boxes];
const caseIcons = [Database, MemoryStick, Cpu, Layers3];
const actionNames: Record<string, string> = {
  investigate: "Investigating incident",
  simulate: "Starting simulation",
  approve: "Applying recovery",
  verify: "Checking recovery",
  reject: "Rejecting plan",
};

async function request(payload?: object) {
  const res = await fetch(payload ? "/api/command" : "/api/state", {
    cache: "no-store",
    signal: AbortSignal.timeout(payload ? 47000 : 9500),
    ...(payload
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-OpsPilot": "console",
          },
          body: JSON.stringify(payload),
        }
      : {}),
  });
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Refresh and try again.",
    );
  return data;
}
function download(title: string, value: object) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  a.download = title + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 300);
}
function Badge({ value }: { value: string }) {
  const tint = ["Critical", "Down", "Failed", "ERROR", "rejected"].includes(
    value,
  )
    ? "rose"
    : ["High", "Degraded", "Blocked", "WARN", "pending", "executing"].includes(
          value,
        )
      ? "gold"
      : "green";
  return (
    <span className={"badge " + tint}>
      <i />
      {value === "pending" ? "Awaiting approval" : value}
    </span>
  );
}
function Services({ s, more }: { s: State; more?: () => void }) {
  return (
    <section className="card list">
      <div className="between">
        <h2>Service health</h2>
        {more ? (
          <button className="link" onClick={more}>
            View all <ArrowUpRight />
          </button>
        ) : (
          <span className="dim">5 services</span>
        )}
      </div>
      {s.services.map((v, i) => {
        const Icon = svcIcons[i];
        return (
          <div key={v.name} className="svc">
            <span className="row">
              <Icon />
              {v.name}
            </span>
            <span className="mono dim">
              {v.ms === null ? "Timeout" : v.ms + " ms"}
            </span>
            <Badge value={v.status} />
          </div>
        );
      })}
      {!more && (
        <div className="note">
          Simulated health checks refresh every five seconds. A failed
          dependency can also slow the API gateway.
        </div>
      )}
    </section>
  );
}
function Logs({ s }: { s: State }) {
  const [filter, set] = useState("All levels");
  return (
    <section className="card list logs">
      <div className="between">
        <h2>System logs</h2>
        <select
          value={filter}
          aria-label="Filter logs"
          onChange={(e) => set(e.target.value)}
        >
          {["All levels", "ERROR", "WARN", "INFO"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </div>
      <div className="scroll">
        {s.logs
          .filter((l) => filter === "All levels" || l[1] === filter)
          .map(([ts, level, from, message], i) => (
            <div className="log" key={i}>
              <span className="mono dim">{clock(ts)}</span>
              <strong className={level}>{level}</strong>
              <span>
                <b>{from}</b> {message}
              </span>
            </div>
          ))}
        {!s.logs.some((l) => filter === "All levels" || l[1] === filter) && (
          <p>No matching log entries.</p>
        )}
      </div>
    </section>
  );
}
function IncidentCard({ s, open }: { s: State; open: (id: number) => void }) {
  const a = s.active,
    last = s.history[0],
    p = s.plans.find((v) => v.id === last.id);
  return (
    <section className={"card current " + (a ? "danger" : "")}>
      <div className="between">
        <h2>{a ? "Active incident" : "Incident response"}</h2>
        {a ? <Badge value={a.severity} /> : <Badge value="Healthy" />}
      </div>
      <div className="incidentbody">
        <div className="row">
          <div className="signal">
            {a ? <TriangleAlert /> : <CircleCheck />}
          </div>
          <div>
            <div className="mono id">INC-{last.id}</div>
            <h3>{a ? a.title : "All services healthy"}</h3>
          </div>
        </div>
        <p>
          {a
            ? s.logs.find((l) => l[1] === "ERROR")?.[3]
            : "The last simulation has ended. You can review the recovery or start a new scenario."}
        </p>
        <div className="row dim meta">
          <Server />
          {last.service}
          <span />
          <Clock3 />
          {duration((last.end ?? s.now) - last.start)}
          {a ? " ago" : " to recover"}
        </div>
      </div>
      <button className="primary full" onClick={() => open(last.id)}>
        {a ? <Sparkles /> : <FileText />}
        {p?.status === "executing"
          ? "Verify recovery"
          : !a
            ? "View recovery report"
            : p?.status === "pending"
              ? "Review recovery plan"
              : "Investigate incident"}
        <ArrowRight className="ml-auto" />
      </button>
    </section>
  );
}
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="modalinner">
        <div className="between">
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="Close">
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

export default function Home() {
  const [s, setState] = useState<State | null>(null),
    [page, go] = useState(0),
    [modal, show] = useState<number | "sim" | null>(null);
  const [busy, setBusy] = useState(""),
    [problem, setProblem] = useState(""),
    [offline, lost] = useState(""),
    [menu, toggle] = useState(false);
  const [q, search] = useState(""),
    [refresh, spin] = useState(false);
  const gen = useRef(0);
  const load = useCallback(async (manual = false) => {
    const n = ++gen.current;
    if (manual) spin(true);
    try {
      const data = await request();
      if (n === gen.current) {
        setState(data);
        lost("");
      }
    } catch (e) {
      if (n === gen.current)
        lost(
          e instanceof Error && e.message.startsWith("Could")
            ? e.message
            : "Dashboard is disconnected. Start the local server and retry.",
        );
    } finally {
      if (manual) spin(false);
    }
  }, []);
  useEffect(() => {
    if (busy) return;
    let stop = false,
      t: ReturnType<typeof setTimeout>;
    async function poll() {
      if (!document.hidden || gen.current === 0) await load();
      if (!stop) t = setTimeout(poll, 5000);
    }
    poll();
    return () => {
      stop = true;
      clearTimeout(t);
    };
  }, [busy, load]);
  const selected = s?.history.find((i) => i.id === modal);
  const plan = s?.plans.find((p) => p.id === modal);
  function navigate(i: number) {
    go(i);
    toggle(false);
    search("");
    setProblem("");
    window.scrollTo(0, 0);
  }
  function open(id: number | "sim" | null) {
    if (!busy) {
      show(id);
      setProblem("");
    }
  }
  async function act(op: string, kind = "") {
    if (busy) return;
    gen.current++;
    setBusy(op);
    setProblem("");
    try {
      const result = await request({
        op,
        kind,
        incident: selected?.id,
        revision: plan?.revision ?? "",
      });
      await load();
      if (op === "simulate") {
        go(0);
        show(result.id);
      }
    } catch (e) {
      setProblem(e instanceof Error ? e.message : "Request failed. Retry.");
    } finally {
      setBusy("");
    }
  }
  const local = s?.source === "Local Python";
  const filtered =
    s?.audit.filter((x) =>
      (x.name + " " + x.source + " " + (x.incident ?? "") + " " + x.outcome)
        .toLowerCase()
        .includes(q.toLowerCase()),
    ) ?? [];
  const latest = s?.plans.find((p) => p.status === "executing");
  return (
    <div className="shell">
      {menu && (
        <button
          className="shade"
          onClick={() => toggle(false)}
          aria-label="Dismiss navigation"
        />
      )}
      <aside className={menu ? "expanded" : ""}>
        <button className="brand row" onClick={() => navigate(0)}>
          <svg width="32" height="32" viewBox="0 0 40 40" aria-hidden="true">
            <path
              fill="currentColor"
              d="M0 30 13 6H23L10 30ZM15 34 28 10H38L25 34Z"
            />
          </svg>
          OpsPilot<span>AI</span>
        </button>
        <div className="sidegroup">
          <div className="eyebrow">Workspace</div>
          {pages.map((p, i) => {
            const Icon = navIcons[i];
            return (
              <button
                className={"nav " + (i === page ? "chosen" : "")}
                key={p}
                onClick={() => navigate(i)}
              >
                <Icon />
                {p}
                {i === 1 && s?.active && <strong>1</strong>}
              </button>
            );
          })}
        </div>
        <div className="grow" />
        <button className="connection" onClick={() => navigate(5)}>
          <div className="row">
            <i className={"dot " + (!s || offline ? "muted" : "")} />
            {!s ? "Connecting" : offline ? "Disconnected" : s.source}
          </div>
          <span>
            {s && !offline
              ? s.tools.length + (local ? " local methods" : " tools connected")
              : "Check connection"}
          </span>
        </button>
        <div className="profile row">
          <span>
            <ShieldCheck />
          </span>
          <div>
            On-call operator<small>Local workspace</small>
          </div>
        </div>
      </aside>
      <main>
        <header className="between">
          <div className="row">
            <button
              className="mobile icon"
              aria-label="Open navigation"
              onClick={() => toggle(true)}
            >
              <Menu />
            </button>
            <span className="crumb">Workspace</span>
            <ChevronRight className="crumb" />
            {pages[page]}
          </div>
          <div className="row righttop">
            <span className="sandbox row">
              <FlaskConical />
              Sandbox
            </span>
            <span className="row live">
              <i className={"dot " + (!s || offline ? "muted" : "")} />
              {offline ? "Offline" : s ? "Live" : "Connecting"}
            </span>
          </div>
        </header>
        <div className="content">
          <div className="between heading">
            <div>
              <h1>{page === 0 ? "System overview" : pages[page]}</h1>
              <div className="sub">
                {page === 0
                  ? s
                    ? "Updated at " +
                      clock(s.now) +
                      "  •  Auto-refresh every 5s"
                    : "Connecting to the simulator…"
                  : [
                      "",
                      "Investigate and review recovery decisions.",
                      "Monitor application dependencies.",
                      "Inspect the methods available to the agent.",
                      "Review tool calls and operator decisions.",
                      "Check the runtime and diagnosis provider.",
                      "Ask a question and inspect the evidence returned by each tool.",
                    ][page]}
              </div>
            </div>
            <div className="row actions">
              <button
                className="icon"
                title="Refresh"
                aria-label="Refresh"
                disabled={!!busy || refresh}
                onClick={() => load(true)}
              >
                <RefreshCw className={refresh ? "animate-spin" : ""} />
              </button>
              {page < 2 && (
                <button
                  className="primary"
                  disabled={!s || !!offline}
                  onClick={() => open("sim")}
                >
                  <FlaskConical />
                  Simulate incident
                </button>
              )}
              {page === 4 && (
                <button
                  className="secondary"
                  onClick={() => download("opspilot-audit", filtered)}
                >
                  <Download />
                  Export JSON
                </button>
              )}
            </div>
          </div>
          {offline && (
            <div className="warning between" role="alert">
              {offline}
              <button onClick={() => load(true)}>Retry</button>
            </div>
          )}
          {!s && !offline && (
            <div className="card row">
              <LoaderCircle className="animate-spin" />
              Reading service telemetry…
            </div>
          )}
          {s && (
            <>
              {page === 0 && (
                <>
                  <Cards s={s} />
                  <div className="mainrow">
                    <Chart s={s} />
                    <IncidentCard s={s} open={open} />
                  </div>
                  <div className="bottomrow">
                    <Services s={s} more={() => navigate(2)} />
                    <Logs s={s} />
                  </div>
                </>
              )}
              {page === 1 && (
                <section className="card list">
                  <h2>Incident history</h2>
                  {s.history.map((f) => (
                    <button
                      key={f.id}
                      className="history"
                      onClick={() => open(f.id)}
                    >
                      <span className="mono dim">INC-{f.id}</span>
                      <div>
                        {f.title}
                        <small>
                          {new Date(f.start * 1000).toLocaleString()} ·{" "}
                          {f.service}
                        </small>
                      </div>
                      <Badge
                        value={
                          s.plans.find((p) => p.id === f.id)?.status ??
                          f.severity
                        }
                      />
                      <ChevronRight />
                    </button>
                  ))}
                </section>
              )}
              {page === 2 && (
                <div className="bottomrow">
                  <Services s={s} />
                  <Logs s={s} />
                </div>
              )}
              {page === 3 && (
                <section className="card list">
                  <div className="between">
                    <h2>
                      {s.tools.length}{" "}
                      {local ? "local methods" : "discovered tools"}
                    </h2>
                    <Badge value={s.source} />
                  </div>
                  {local && (
                    <p className="note">
                      Local mode is active. Start with --mode gateway to use
                      Graftcode MCP.
                    </p>
                  )}
                  {s.tools.map((name) => (
                    <div className="tool between" key={name}>
                      <span className="row mono">
                        <Terminal />
                        {name}
                      </span>
                      <span className="dim">
                        {name === "execute_recovery"
                          ? "Signed approval"
                          : name.startsWith("simulate")
                            ? "Simulation"
                            : "Read only"}
                      </span>
                    </div>
                  ))}
                </section>
              )}
              {page === 4 && (
                <section className="card list">
                  <label className="row search">
                    <Search />
                    <input
                      placeholder="Search calls, sources or incident IDs"
                      value={q}
                      onChange={(e) => search(e.target.value)}
                    />
                  </label>
                  {filtered.map((x) => (
                    <div className="audit" key={x.seq}>
                      <span className="mono dim">{clock(x.at)}</span>
                      <div className="mono">
                        {x.name}
                        <small>
                          {x.source}
                          {x.incident ? " · INC-" + x.incident : ""}
                        </small>
                      </div>
                      <span className="dim">{x.elapsed} ms</span>
                      <Badge value={x.outcome} />
                    </div>
                  ))}
                  {!filtered.length && <p>No matching entries.</p>}
                </section>
              )}
              {page === 6 && <AskPanel s={s} open={open} />}
              {page === 5 && (
                <div className="connections">
                  {[
                    [
                      s.source,
                      local
                        ? "Direct calls to the Python simulator. Launch with --mode gateway to use Graftcode."
                        : "MCP discovery succeeded. " +
                          s.tools.length +
                          " tools are available through the gateway.",
                    ],
                    [
                      s.gemini ? "Gemini configured" : "Local retrieval",
                      s.gemini
                        ? "Gemini selects diagnostic probes. The agent validates recommendations against local runbooks."
                        : "The agent matches incident logs to runbooks with TF-IDF and checks service telemetry. Set GEMINI_API_KEY in .env to enable Gemini.",
                    ],
                    [
                      "Simulation only",
                      "Recovery requires operator approval. All changes affect a local SQLite simulation.",
                    ],
                  ].map(([name, text]) => (
                    <section className="card" key={name}>
                      <h2 className="row">
                        <Info />
                        {name}
                      </h2>
                      <p>{text}</p>
                    </section>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </main>
      {s && modal !== null && (
        <Modal
          title={modal === "sim" ? "Simulate incident" : "Incident details"}
          close={() => open(null)}
        >
          {problem && (
            <div className="warning" role="alert">
              {problem}
            </div>
          )}
          {modal === "sim" ? (
            <>
              <p>Select a fault to inject into the sandbox.</p>
              {(s.active || latest) && (
                <div className="note">
                  Only one incident can run at a time.{" "}
                  <button
                    className="link"
                    onClick={() => open(s.active?.id ?? latest!.id)}
                  >
                    Review INC-{s.active?.id ?? latest?.id} <ArrowRight />
                  </button>
                </div>
              )}
              {[
                ...s.cases,
                {
                  kind: "random",
                  title: "Random incident",
                  service: "Choose a scenario for me",
                },
              ].map((v, i) => {
                const Icon = caseIcons[i] ?? Shuffle;
                return (
                  <button
                    key={v.kind}
                    className="option"
                    disabled={!!s.active || !!latest || !!busy}
                    onClick={() => act("simulate", v.kind)}
                  >
                    <Icon />
                    <div>
                      {v.title}
                      <small>{v.service}</small>
                    </div>
                    <ChevronRight />
                  </button>
                );
              })}
            </>
          ) : (
            selected && (
              <>
                <div className="row mt-4">
                  <span className="mono dim">INC-{selected.id}</span>
                  <Badge
                    value={selected.end ? "Recovered" : selected.severity}
                  />
                </div>
                <h3 className="mt-3">{selected.title}</h3>
                <p>
                  {selected.service} ·{" "}
                  {new Date(selected.start * 1000).toLocaleString()}
                </p>
                {plan && (
                  <>
                    <section className="inset">
                      <div className="between">
                        <h4 className="row">
                          <Sparkles />
                          Diagnosis
                        </h4>
                        <span className="dim">{plan.provider}</span>
                      </div>
                      <p>{plan.diagnosis}</p>
                      {plan.note && <small>{plan.note}</small>}
                      <div className="quote">{plan.log}</div>
                      <details>
                        <summary>
                          Evidence from {plan.probes.length} probes
                        </summary>
                        {plan.probes.map((n) => (
                          <small className="mono" key={n}>
                            {n}
                          </small>
                        ))}
                        <p>
                          {Object.entries(plan.evidence)
                            .map(([k, v]) => k.replaceAll("_", " ") + " " + v)
                            .join(" · ")}
                        </p>
                      </details>
                    </section>
                    <h4 className="mt-5">Recovery plan</h4>
                    <div className="step">
                      <b>1</b>
                      <div>
                        {plan.title}
                        <p>{plan.impact}</p>
                      </div>
                    </div>
                    <div className="step">
                      <b>2</b>
                      <div>
                        Verify service health
                        <p>
                          Check all services, latency below 200 ms and error
                          rate below 1%.
                        </p>
                      </div>
                    </div>
                    {plan.status === "pending" && (
                      <>
                        <div className="note">
                          Approval applies this change to the simulation only.
                        </div>
                        <div className="row mt-4">
                          <button
                            className="secondary"
                            disabled={!!busy}
                            onClick={() => act("reject")}
                          >
                            Reject
                          </button>
                          <button
                            disabled={!!busy}
                            className="primary flex-1"
                            onClick={() => act("approve")}
                          >
                            <Check />
                            Approve recovery
                          </button>
                        </div>
                      </>
                    )}
                    {plan.status === "rejected" && (
                      <div className="warning">
                        Plan rejected. The incident remains active.
                      </div>
                    )}
                    {plan.status === "executing" && (
                      <button
                        className="primary full"
                        disabled={!!busy}
                        onClick={() => act("verify")}
                      >
                        Retry approved recovery and verify
                      </button>
                    )}
                    {plan.status === "verified" && (
                      <>
                        <div className="verified">
                          <h4 className="row">
                            <CircleCheck />
                            Recovery verified
                          </h4>
                          <p>
                            5 healthy services · {plan.verification?.sample[3]}{" "}
                            ms latency · {plan.verification?.sample[4]}% errors
                          </p>
                        </div>
                        <button
                          className="secondary full"
                          onClick={() =>
                            download("INC-" + selected.id, {
                              incident: selected,
                              plan,
                            })
                          }
                        >
                          <Download />
                          Export report
                        </button>
                      </>
                    )}
                  </>
                )}
                {(!plan || plan.status === "rejected") && !selected.end && (
                  <>
                    <p>
                      The agent will check error logs, service health and
                      resource usage before proposing a recovery plan.
                    </p>
                    <button
                      className="primary full"
                      disabled={!!busy}
                      onClick={() => act("investigate")}
                    >
                      <Sparkles />
                      {plan ? "Investigate again" : "Run investigation"}
                    </button>
                  </>
                )}
              </>
            )
          )}
          {busy && (
            <p role="status" className="row">
              <LoaderCircle className="animate-spin" />
              {actionNames[busy]}…
            </p>
          )}
        </Modal>
      )}
    </div>
  );
}

type AgentReply = {
  answer: string;
  provider: string;
  source: string;
  note: string;
  trace: Record<string, unknown>;
};

const prompts = [
  "Which services are unhealthy? Check the latest error logs.",
  "Compare CPU and memory usage. Is there resource pressure?",
  "Check latency and error rate. Is the system healthy?",
];

function AskPanel({s, open}: {s: State; open: (id: number) => void}) {
  const [query, setQuery] = useState(prompts[0]);
  const [reply, setReply] = useState<AgentReply | null>(null);
  const [sent, setSent] = useState("");
  const [running, setRunning] = useState(false);
  const [failure, setFailure] = useState("");
  async function submit() {
    if (running || !query.trim()) return;
    setRunning(true);
    setSent(query.trim());
    setReply(null);
    setFailure("");
    try {
      setReply(await request({op: "ask", question: query.trim()}));
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Unable to run checks.");
    } finally {
      setRunning(false);
    }
  }
  return (
    <div className="mainrow">
      <section className="card">
        <div className="between">
          <h2 className="row"><Sparkles color="var(--lime)"/>Diagnostic assistant</h2>
          <Badge value="Read only"/>
        </div>
        <p>Ask about the simulated services, resource usage or recent failures.</p>
        <textarea className="question" aria-label="Question" value={query} maxLength={600}
          onChange={e => setQuery(e.target.value)} disabled={running}/>
        <div className="between">
          <small>{s.gemini ? "Questions and observations go to Gemini. Leave out secrets." : "Running locally with keyword rules."}</small>
          <button className="primary" disabled={running || !query.trim()} onClick={submit}>
            {running ? <LoaderCircle className="animate-spin"/> : <ArrowRight/>}
            {running ? "Checking…" : "Ask agent"}
          </button>
        </div>
        {failure && <div className="warning" role="alert">{failure}</div>}
        {reply && <section className="inset" aria-live="polite">
          <div className="between"><h4>{sent}</h4><Badge value={reply.provider}/></div>
          <p>{reply.answer}</p>
          {reply.note && <div className="warning">{reply.note}</div>}
          <h4>{reply.source} · {Object.keys(reply.trace).length} calls</h4>
          {Object.entries(reply.trace).map(([name, data]) => (
            <details key={name} className="probe">
              <summary className="mono">{name}</summary>
              <pre>{JSON.stringify(data, null, 2)}</pre>
            </details>
          ))}
          <button className="link mt-4" onClick={()=>download("OpsPilot-evidence",{question:sent,...reply})}>
            <Download/>Export evidence
          </button>
        </section>}
      </section>
      <section className="card">
        <h2>Try a question</h2>
        {prompts.map(p=><button className="option" key={p} disabled={running}
          onClick={()=>setQuery(p)}>{p}<ChevronRight/></button>)}
        {s.active && <button className="secondary full" onClick={()=>open(s.active!.id)}>
          Review INC-{s.active.id}<ArrowRight/>
        </button>}
        <p>Questions cannot change services. Review and approve any recovery in the incident panel.</p>
      </section>
    </div>
  );
}
