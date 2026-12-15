export type Fault = {
  id: number;
  kind: string;
  title: string;
  severity: string;
  service: string;
  start: number;
  end: number | null;
};
export type Plan = {
  id: number;
  status: string;
  revision: string;
  provider: string;
  action: string;
  title: string;
  impact: string;
  diagnosis: string;
  evidence: Record<string, string | number>;
  probes: string[];
  log: string;
  note: string;
  verification?: {
    verified: boolean;
    checks: Record<string, boolean>;
    sample: number[];
  };
};
export type State = {
  source: string;
  gemini: boolean;
  now: number;
  active: Fault | null;
  history: Fault[];
  services: { name: string; status: string; ms: number | null }[];
  cases: Fault[];
  tools: string[];
  audit: {
    seq: number;
    at: number;
    name: string;
    source: string;
    elapsed: number;
    outcome: string;
    incident: number | null;
  }[];
  plans: Plan[];
  sample: number[];
  logs: [number, string, string, string][];
} & Record<"15m" | "1h" | "6h", number[][]>;
export const clock = (n: number, seconds = true) =>
  new Date(n * 1000).toTimeString().slice(0, seconds ? 8 : 5);
export function duration(n: number) {
  const s = Math.max(0, Math.floor(n));
  return s < 60
    ? s + "s"
    : s < 3600
      ? Math.floor(s / 60) + "m " + (s % 60) + "s"
      : Math.floor(s / 3600) + "h " + (Math.floor(s / 60) % 60) + "m";
}
