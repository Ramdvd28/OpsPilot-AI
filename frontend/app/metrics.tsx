import { useState } from "react";
import { Cpu, MemoryStick, Timer, CircleAlert } from "lucide-react";
import { State, clock } from "./types";

const labels = ["CPU usage", "Memory usage", "Latency", "Error rate"];
const units = ["%", "%", "ms", "%"];
const colors = ["#b6ee79", "#b39aff", "#f2bd73", "#ff797c"];
const icons = [Cpu, MemoryStick, Timer, CircleAlert];

function line(
  values: number[],
  w: number,
  h: number,
  min: number,
  max: number,
) {
  const y = (v: number) => +(h - ((v - min) * h) / (max - min)).toFixed(2);
  const step = w / (values.length - 1);
  return values
    .map((v, i) => {
      const x = +(i * step).toFixed(2),
        center = +(x - step / 2).toFixed(2);
      return i === 0
        ? "M0 " + y(v)
        : "C" +
            center +
            " " +
            y(values[i - 1]) +
            " " +
            center +
            " " +
            y(v) +
            " " +
            x +
            " " +
            y(v);
    })
    .join(" ");
}

export function Cards({ s }: { s: State }) {
  return (
    <div className="metrics">
      {labels.map((label, i) => {
        const Icon = icons[i],
          color = colors[i],
          values = s["15m"].filter((_, j) => j % 2 === 0).map((p) => p[i + 1]);
        const d = line(
          values,
          130,
          38,
          Math.min(...values) * 0.96,
          Math.max(...values) * 1.05,
        );
        return (
          <div className="card stat" key={label}>
            <div className="row dim">
              <Icon size={16} color={color} />
              {label}
            </div>
            <div className="between">
              <div className="num">
                {s.sample[i + 1]}
                <span>{units[i]}</span>
              </div>
              <svg
                aria-hidden="true"
                viewBox="0 -3 130 47"
                preserveAspectRatio="none"
              >
                <defs>
                  <linearGradient id={"m" + i} x2="0" y2="1">
                    <stop stopColor={color} stopOpacity=".23" />
                    <stop offset="1" stopColor={color} stopOpacity="0" />
                  </linearGradient>
                </defs>
                <path d={d + " L130 44 H0 Z"} fill={"url(#m" + i + ")"} />
                <path
                  d={d}
                  fill="none"
                  stroke={color}
                  strokeWidth="1.55"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function Chart({ s }: { s: State }) {
  const [range, setRange] = useState<"15m" | "1h" | "6h">("15m");
  const [hover, setHover] = useState<number | null>(null);
  const [shown, toggle] = useState([true, true]);
  const points = s[range];
  const ix = hover ?? 90;
  const point = points[ix];
  return (
    <section className="card chart">
      <div className="between">
        <h2>Resource usage</h2>
        <div className="segments">
          {(["15m", "1h", "6h"] as const).map((t) => (
            <button
              key={t}
              aria-pressed={range === t}
              onClick={() => setRange(t)}
            >
              {t}
            </button>
          ))}
        </div>
      </div>
      <div className="row legend">
        {["CPU", "Memory"].map((v, i) => (
          <button
            className="row"
            key={v}
            aria-pressed={shown[i]}
            onClick={() =>
              toggle(shown.map((on, j) => (i === j ? !on : on || shown[i])))
            }
          >
            <i style={{ background: colors[i] }} />
            {v}
          </button>
        ))}
      </div>
      <div
        className="plot"
        onPointerLeave={() => setHover(null)}
        onPointerMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          setHover(
            Math.min(
              90,
              Math.max(
                0,
                Math.round((90 * (e.clientX - rect.left)) / rect.width),
              ),
            ),
          );
        }}
      >
        {[100, 75, 50, 25, 0].map((n) => (
          <div key={n} className="gridline" style={{ top: 100 - n + "%" }}>
            <span>{n}%</span>
          </div>
        ))}
        <svg
          viewBox="0 0 720 200"
          preserveAspectRatio="none"
          role="img"
          aria-label={"CPU and memory utilization for the last " + range}
        >
          {[1, 0].map((i) => {
            const d = line(
              points.map((p) => p[i + 1]),
              720,
              200,
              0,
              100,
            );
            return (
              shown[i] && (
                <g key={i}>
                  <defs>
                    <linearGradient id={"area" + i} x2="0" y2="1">
                      <stop stopColor={colors[i]} stopOpacity=".19" />
                      <stop
                        offset="1"
                        stopColor={colors[i]}
                        stopOpacity=".005"
                      />
                    </linearGradient>
                  </defs>
                  <path d={d + " L720 200 H0 Z"} fill={"url(#area" + i + ")"} />
                  <path
                    d={d}
                    fill="none"
                    stroke={colors[i]}
                    strokeWidth="1.9"
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              )
            );
          })}
        </svg>
        {hover !== null && (
          <div className="hair" style={{ left: (ix / 90) * 100 + "%" }}>
            <div className="tip" style={ix > 47 ? { right: 10 } : { left: 10 }}>
              {clock(point[0])}
              <br />
              CPU {point[1]}%<br />
              Memory {point[2]}%
            </div>
          </div>
        )}
        {[0, 1].map(
          (i) =>
            shown[i] && (
              <i
                key={i}
                className="marker"
                style={{
                  left: (ix / 90) * 100 + "%",
                  top: 100 - point[i + 1] + "%",
                  background: colors[i],
                }}
              />
            ),
        )}
        <div className="ticks between">
          {[0, 18, 36, 54, 72, 90].map((i) => (
            <span key={i}>{i === 90 ? "Now" : clock(points[i][0], false)}</span>
          ))}
        </div>
      </div>
    </section>
  );
}
