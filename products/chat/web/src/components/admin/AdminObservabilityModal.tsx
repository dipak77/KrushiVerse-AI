import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
} from "react";
import type { UserInfo } from "../../types";
import { cn } from "../../lib/cn";
import { fetchAdminObservability } from "../../lib/api";

/* ------------------------------------------------------------------ *
 *  Real contract — merged super solid
 * ------------------------------------------------------------------ */

export type HttpStatusBucket = "all" | "2xx" | "4xx" | "5xx" | "429" | "grounding_fail" | "safety_block";
export type TimeRange = "5m" | "15m" | "1h" | "6h" | "24h" | "all";
export type Tab = "overview" | "telemetry" | "traces" | "failures" | "errors" | "eval" | "qa" | "safety" | "cost" | "feedback" | "posttrain" | "lake" | "cloud";

export type TraceSpan = {
  node: string;
  duration_ms: number;
  status?: string;
  tool?: string;
  actions_emitted?: number;
  error?: string;
};

export type SafetyViolation = {
  code: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  description?: string;
  message?: string;
  chemical?: string;
  flagged_token?: string;
};

export type GroundingInfo = {
  numerals_supported?: boolean;
  sources_retrieved?: boolean;
  status?: string;
  claim_verification?: string;
};

export interface RequestLog {
  requestId: string;
  traceId?: string;
  spanId?: string;
  parentSpanId?: string;
  timestamp: string;
  method: string;
  endpoint: string;
  statusCode: number;
  latencyMs: number | null;
  intent?: string;
  crop?: string;
  language?: string;
  model?: string;
  cached?: boolean;
  querySnippet?: string;
  fullQuery?: string;
  finalAnswer?: string;
  grounded?: boolean;
  neural_used?: boolean;
  evidence_class?: string;
  citations_count?: number;
  actions_count?: number;
  trace_events?: TraceSpan[];
  safety_violations?: SafetyViolation[];
  grounding?: GroundingInfo;
  error?: string;
  errorFingerprint?: string;
  upstreamCause?: string;
  tokensIn?: number;
  tokensOut?: number;
  tokens_in?: number;
  tokens_out?: number;
  costUsd?: number;
  cost_usd?: number;
  retries?: number;
  region?: string;
  revision?: string;
  farm_known?: boolean;
}

export interface LatencyStats {
  p50?: number;
  p90?: number;
  p95?: number;
  p99?: number;
  avg?: number;
  max?: number;
  avgLatencyMs?: number;
  histogram?: Array<{ bucket: string; count: number }>;
}

export interface ErrorCluster {
  fingerprint: string;
  type: string;
  message: string;
  count: number;
  firstSeen: string;
  lastSeen: string;
  sampleRequestIds: string[];
  route?: string;
}

export interface ModelEvalMetrics {
  available?: boolean;
  looked_in?: string[];
  hallucinationRatePct?: number;
  groundednessPct?: number;
  citationCoveragePct?: number;
  toxicityPct?: number;
  refusalAccuracyPct?: number;
  answerRelevancePct?: number;
  contextPrecisionPct?: number;
  contextRecallPct?: number;
  judgeModel?: string;
  evaluatedAt?: string;
  sampleSize?: number;
  grounding_rate?: number;
  hallucination_rate?: number;
  safety_block_rate?: number;
}

export interface PostTrainCandidate {
  id: string;
  kind: "SFT" | "DPO" | "RM" | "REJECTION";
  prompt: string;
  chosen?: string;
  rejected?: string;
  rewardSignal?: number;
  source: string;
  createdAt: string;
}

export interface ObservabilityPayload {
  langfuse?: {
    enabled?: boolean;
    host?: string;
    configured?: boolean;
    status?: string;
    retention_days?: number;
    dashboard_url?: string;
  };
  telemetry?: {
    totalRequests?: number;
    success2xx?: number;
    clientError4xx?: number;
    serverError5xx?: number;
    rateLimit429?: number;
    successRatePct?: number;
    errorRatePct?: number;
    avgLatencyMs?: number;
    latency?: LatencyStats;
    cacheHits?: number;
    cacheHitRatePct?: number;
    intentCounts?: Record<string, number>;
    endpointCounts?: Record<string, number>;
    modelCounts?: Record<string, number>;
    recentLogs?: RequestLog[];
  };
  system?: {
    uptime_seconds?: number;
    memory_mb?: { rss?: number; heapUsed?: number; heapTotal?: number };
    node_env?: string;
    cpu_pct?: number;
    eventLoopLagMs?: number;
    circuit_breaker?: { state?: string; failureCount?: number; tripHistory?: Array<{ at: string; reason: string }> };
  };
  errors?: { clusters?: ErrorCluster[] };
  evaluation?: ModelEvalMetrics;
  qa_evaluation?: {
    available?: boolean;
    looked_in?: string[];
    sprint?: string;
    version?: string;
    created_at?: string;
    counts?: { total?: number; train?: number; val?: number; test?: number };
    by_language?: Record<string, number>;
    by_category?: Record<string, number>;
    by_pack?: Record<string, number>;
    qualityGates?: Array<{ id: string; label: string; state: string }>;
    metrics?: { grounding_rate?: number; p95_latency_ms?: number; p99_latency_ms?: number; accuracy_by_intent?: Record<string, number>; accuracy_by_language?: Record<string, number> };
  };
  user_feedback?: {
    available?: boolean;
    looked_in?: string[];
    stats?: { total?: number; avg_rating?: number; low_rating_count?: number; with_correction?: number; updated_at?: string; computed_live?: boolean };
    needs_review_count?: number;
    quarantined_count?: number;
    recent?: Array<{ id: string; rating: number; query: string; correction?: string; createdAt?: string }>;
  };
  post_training?: { available?: boolean; candidates?: PostTrainCandidate[]; rewardHistogram?: Array<{ bucket: string; count: number }> };
  availability?: Record<string, { available?: boolean; looked_in?: string[] }>;
  data_lake?: { files?: Array<{ path: string; exists: boolean; bytes: number; rows?: number; invalid_rows?: number; mtime?: string }> };
}

/* ------------------------------------------------------------------ *
 *  Utils
 * ------------------------------------------------------------------ */

const REFRESH_MS = 4000;
const SEARCH_DEBOUNCE_MS = 250;
const ERROR_BANNER_DISMISS_MS = 8000;

const RANGE_MS: Record<TimeRange, number> = {
  "5m": 5 * 60_000,
  "15m": 15 * 60_000,
  "1h": 60 * 60_000,
  "6h": 6 * 60 * 60_000,
  "24h": 24 * 60 * 60_000,
  all: Number.POSITIVE_INFINITY,
};

function fmtInt(n: unknown): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toLocaleString() : "—";
}
function fmtPct(part: unknown, whole: unknown): string {
  return typeof part === "number" && typeof whole === "number" && whole > 0 ? `${((part / whole) * 100).toFixed(1)}%` : "—";
}
function fmtMs(n: unknown): string {
  return typeof n === "number" && Number.isFinite(n) ? `${Math.round(n)}ms` : "—";
}
function fmtPctNum(n: unknown): string {
  return typeof n === "number" && Number.isFinite(n) ? `${n.toFixed(2)}%` : typeof n === "number" && n <= 1 ? `${(n * 100).toFixed(1)}%` : "—";
}
function nowMs() {
  return Date.now();
}
function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
function usePersistedState<T>(key: string, initial: T) {
  const [v, setV] = useState<T>(() => {
    try {
      const raw = sessionStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    try {
      sessionStorage.setItem(key, JSON.stringify(v));
    } catch { }
  }, [key, v]);
  return [v, setV] as const;
}
async function fetchWithRetry(signal: AbortSignal, attempts = 3): Promise<ObservabilityPayload> {
  let lastErr: unknown;
  for (let i = 0; i < attempts; i++) {
    try {
      return (await fetchAdminObservability({ signal })) as ObservabilityPayload;
    } catch (err) {
      lastErr = err;
      if (signal.aborted) break;
      await new Promise((r) => setTimeout(r, 300 * 2 ** i));
    }
  }
  throw lastErr;
}
function download(filename: string, content: string, mime = "application/json") {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
function toCsv(rows: RequestLog[]): string {
  if (!rows.length) return "";
  const cols = ["requestId", "traceId", "timestamp", "statusCode", "latencyMs", "intent", "crop", "language", "grounded", "tokensIn", "tokensOut", "costUsd", "error"] as const;
  const head = cols.join(",");
  const body = rows.map((r: any) => cols.map((c) => {
    const v = r[c] ?? r[c.replace("tokensIn", "tokens_in").replace("costUsd", "cost_usd") as any] ?? "";
    const s = String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  }).join(",")).join("\n");
  return `${head}\n${body}`;
}
function useFocusTrap(ref: React.RefObject<HTMLElement>, active: boolean): void {
  useEffect(() => {
    if (!active || !ref.current) return;
    const root = ref.current;
    const selector = 'a[href],button:not([disabled]),textarea,input,select,[tabindex]:not([tabindex="-1"])';
    const first = root.querySelector<HTMLElement>(selector);
    first?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return;
      const nodes = Array.from(root.querySelectorAll<HTMLElement>(selector));
      if (!nodes.length) return;
      const firstEl = nodes[0];
      const lastEl = nodes[nodes.length - 1];
      if (e.shiftKey && document.activeElement === firstEl) {
        e.preventDefault();
        lastEl.focus();
      } else if (!e.shiftKey && document.activeElement === lastEl) {
        e.preventDefault();
        firstEl.focus();
      }
    };
    root.addEventListener("keydown", onKey);
    return () => root.removeEventListener("keydown", onKey);
  }, [active, ref]);
}

/* ------------------------------------------------------------------ *
 *  Main — super merged
 * ------------------------------------------------------------------ */

export function AdminObservabilityModal({
  open,
  onClose,
  user,
}: {
  open: boolean;
  onClose: () => void;
  user: UserInfo | null;
}) {
  const isAdmin = Boolean(user?.email && (user.email.toLowerCase().trim() === "haranedipak@gmail.com" || user.email.toLowerCase().includes("haranedipak")));
  const dialogRef = useRef<HTMLDivElement>(null);

  const [activeTab, setActiveTab] = usePersistedState<Tab>("adminobs.tab", "overview");
  const [data, setData] = useState<ObservabilityPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const [autoRefresh, setAutoRefresh] = usePersistedState("adminobs.autorefresh", true);
  const [statusFilter, setStatusFilter] = useState<HttpStatusBucket>("all");
  const [timeRange, setTimeRange] = useState<TimeRange>("all");
  const [intentFilter, setIntentFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const debouncedSearch = useDebounced(searchQuery, SEARCH_DEBOUNCE_MS);
  const [selectedLog, setSelectedLog] = useState<RequestLog | null>(null);
  const [inspectorTab, setInspectorTab] = useState<"request" | "traces" | "tools" | "safety" | "grounding" | "raw">("request");
  const [copied, setCopied] = useState<string | null>(null);
  const [copiedQuery, setCopiedQuery] = useState(false);
  const [hiddenSince, setHiddenSince] = useState<number | null>(null);
  const inFlightRef = useRef<AbortController | null>(null);

  const loadData = useCallback(async (silent = false) => {
    if (!isAdmin) return;
    inFlightRef.current?.abort();
    const ac = new AbortController();
    inFlightRef.current = ac;
    if (!silent) setLoading(true);
    try {
      const res = await fetchWithRetry(ac.signal);
      if (ac.signal.aborted) return;
      setData(res);
      setError(null);
      setLastUpdated(nowMs());
    } catch (err: unknown) {
      if (ac.signal.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load");
    } finally {
      if (!ac.signal.aborted && !silent) setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    if (!open) return;
    void loadData(false);
    return () => inFlightRef.current?.abort();
  }, [open, loadData]);

  useEffect(() => {
    if (!open || !autoRefresh || !isAdmin) return;
    let id: ReturnType<typeof setInterval> | null = null;
    const start = () => {
      if (id) return;
      id = setInterval(() => {
        if (document.visibilityState === "visible") void loadData(true);
      }, REFRESH_MS);
    };
    const stop = () => {
      if (id) clearInterval(id);
      id = null;
    };
    const onVis = () => {
      if (document.visibilityState === "visible") {
        void loadData(true);
        setHiddenSince(null);
        start();
      } else {
        setHiddenSince(nowMs());
        stop();
      }
    };
    start();
    document.addEventListener("visibilitychange", onVis);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [open, autoRefresh, isAdmin, loadData]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (selectedLog) setSelectedLog(null);
        else onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose, selectedLog]);

  useFocusTrap(dialogRef, open && isAdmin);

  useEffect(() => {
    if (!error) return;
    const t = setTimeout(() => setError(null), ERROR_BANNER_DISMISS_MS);
    return () => clearTimeout(t);
  }, [error]);

  const tel = data?.telemetry ?? {};
  const sys = data?.system ?? {};
  const qa = data?.qa_evaluation ?? {};
  const feedback = data?.user_feedback ?? {};
  const lakeFiles = data?.data_lake?.files ?? [];
  const errorClusters = data?.errors?.clusters ?? [];
  const evalMetrics = data?.evaluation ?? {};
  const postTrain = data?.post_training ?? {};
  const latency = tel.latency ?? {};
  const allLogs = tel.recentLogs ?? [];

  const intentOptions = useMemo(() => {
    const s = new Set<string>();
    allLogs.forEach((l) => l.intent && s.add(l.intent));
    Object.keys(tel.intentCounts || {}).forEach((k) => s.add(k));
    return ["all", ...Array.from(s).sort()];
  }, [allLogs, tel.intentCounts]);

  const logs = useMemo(() => {
    const cutoff = timeRange === "all" ? -Infinity : nowMs() - RANGE_MS[timeRange];
    const q = debouncedSearch.trim().toLowerCase();
    return allLogs.filter((log) => {
      if (log.timestamp) {
        const t = Date.parse(log.timestamp);
        if (Number.isFinite(t) && t < cutoff) return false;
      }
      const sc = log.statusCode ?? 0;
      if (statusFilter === "2xx" && (sc < 200 || sc >= 300)) return false;
      if (statusFilter === "429" && sc !== 429) return false;
      if (statusFilter === "4xx" && (sc < 400 || sc >= 500 || sc === 429)) return false;
      if (statusFilter === "5xx" && (sc < 500 || sc >= 600)) return false;
      if (statusFilter === "grounding_fail" && log.grounded !== false) return false;
      if (statusFilter === "safety_block" && !(log.safety_violations && log.safety_violations.length > 0)) return false;
      if (intentFilter !== "all" && log.intent !== intentFilter) return false;
      if (!q) return true;
      const hay = `${log.querySnippet || ""} ${log.fullQuery || ""} ${log.intent || ""} ${log.model || ""} ${log.requestId || ""} ${log.traceId || ""} ${log.crop || ""} ${log.error || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [allLogs, statusFilter, timeRange, intentFilter, debouncedSearch]);

  const failureAnalysis = useMemo(() => {
    const byIntent: Record<string, number> = {};
    const byNode: Record<string, { count: number; avgMs: number }> = {};
    const bySafetyCode: Record<string, number> = {};
    let groundingFails = 0;
    let safetyBlocks = 0;
    let timeouts = 0;
    allLogs.forEach((log) => {
      if (log.statusCode >= 400 || log.grounded === false) {
        if (log.intent) byIntent[log.intent] = (byIntent[log.intent] || 0) + 1;
      }
      if (log.grounded === false) groundingFails++;
      if (log.safety_violations?.length) {
        safetyBlocks++;
        log.safety_violations.forEach((v) => {
          bySafetyCode[v.code] = (bySafetyCode[v.code] || 0) + 1;
        });
      }
      if (log.error?.toLowerCase().includes("timeout")) timeouts++;
      log.trace_events?.forEach((sp) => {
        if (sp.duration_ms > 500 || sp.status === "ERROR" || sp.error) {
          const cur = byNode[sp.node] || { count: 0, avgMs: 0 };
          byNode[sp.node] = { count: cur.count + 1, avgMs: (cur.avgMs * cur.count + sp.duration_ms) / (cur.count + 1) };
        }
      });
    });
    return { byIntent, byNode, bySafetyCode, groundingFails, safetyBlocks, timeouts };
  }, [allLogs]);

  const costStats = useMemo(() => {
    let totalTokens = 0;
    let totalCost = 0;
    let totalIn = 0;
    let totalOut = 0;
    allLogs.forEach((l: any) => {
      const ti = l.tokensIn ?? l.tokens_in ?? 0;
      const to = l.tokensOut ?? l.tokens_out ?? 0;
      const cost = l.costUsd ?? l.cost_usd ?? 0;
      totalTokens += ti + to;
      totalCost += cost;
      totalIn += ti;
      totalOut += to;
    });
    return { totalTokens, totalCost, totalIn, totalOut };
  }, [allLogs]);

  const sloHealth = useMemo(() => {
    const err = tel.errorRatePct ?? 0;
    const p95 = latency.p95 ?? tel.avgLatencyMs ?? 0;
    const burn = err > 5 ? "critical" : err > 2 ? "warn" : p95 > 2000 ? "warn" : "ok";
    return { burn, err, p95 };
  }, [tel.errorRatePct, latency.p95, tel.avgLatencyMs]);

  const exportPostTraining = () => {
    const payload = logs.map((l) => ({
      requestId: l.requestId,
      traceId: l.traceId,
      spanId: l.spanId,
      timestamp: l.timestamp,
      language: l.language,
      intent: l.intent,
      crop: l.crop,
      query: l.fullQuery || l.querySnippet,
      finalAnswer: l.finalAnswer,
      grounded: l.grounded,
      evidence_class: l.evidence_class,
      citations_count: l.citations_count,
      actions_count: l.actions_count,
      safety_violations: l.safety_violations,
      trace_events: l.trace_events,
      grounding: l.grounding,
      tokens_in: (l as any).tokensIn ?? (l as any).tokens_in,
      tokens_out: (l as any).tokensOut ?? (l as any).tokens_out,
      cost_usd: (l as any).costUsd ?? (l as any).cost_usd,
      error: l.error,
      farm_known: l.farm_known,
    }));
    const blob = new Blob([payload.map((r) => JSON.stringify(r)).join("\n")], { type: "application/jsonl" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `krushiverse_posttrain_${new Date().toISOString().slice(0, 10)}_${logs.length}rows.jsonl`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const copy = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopied(id);
    setTimeout(() => setCopied(null), 1500);
  };

  if (!open) return null;

  if (!isAdmin) {
    return (
      <div role="dialog" aria-modal="true" className="fixed inset-0 z-[100] flex items-center justify-center bg-black/80 p-4 backdrop-blur-md">
        <div className="w-full max-w-md rounded-2xl border border-red-500/30 bg-[#080c09] p-6 text-center shadow-2xl">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-red-500/30 bg-red-500/10 text-2xl">🔒</div>
          <h3 className="text-lg font-bold text-white">Admin Only</h3>
          <p className="mt-2 text-xs text-zinc-400">
            Only <strong className="text-red-300">haranedipak@gmail.com</strong> can view.
          </p>
          <p className="mt-1 font-mono text-[10px] text-zinc-500">{user?.email || "unauthorized"}</p>
          <button type="button" onClick={onClose} className="mt-5 w-full rounded-xl bg-zinc-800 py-2.5 text-xs font-semibold text-white hover:bg-zinc-700">
            Close
          </button>
        </div>
      </div>
    );
  }

  const tabs: Array<{ id: Tab; label: string; icon: string; badge?: string }> = [
    { id: "overview", label: "Overview", icon: "📊", badge: tel.totalRequests ? String(tel.totalRequests) : undefined },
    { id: "telemetry", label: "Live Logs", icon: "📡", badge: String(logs.length) },
    { id: "traces", label: "Traces", icon: "🔍", badge: data?.langfuse?.status === "active" ? "Langfuse" : undefined },
    { id: "failures", label: "Failures", icon: "💥", badge: String(failureAnalysis.groundingFails + failureAnalysis.safetyBlocks + (tel.serverError5xx || 0)) },
    { id: "errors", label: "Clusters", icon: "🧯", badge: errorClusters.length ? String(errorClusters.length) : undefined },
    { id: "eval", label: "Model Eval", icon: "🧠", badge: evalMetrics.available ? "live" : undefined },
    { id: "qa", label: "QA Bench", icon: "🧪", badge: qa.counts?.total ? `${(qa.counts.total / 1000).toFixed(1)}k` : undefined },
    { id: "safety", label: "Safety", icon: "🛡", badge: failureAnalysis.safetyBlocks ? String(failureAnalysis.safetyBlocks) : undefined },
    { id: "cost", label: "Cost", icon: "💰", badge: costStats.totalTokens ? `${(costStats.totalTokens / 1000).toFixed(1)}k` : undefined },
    { id: "feedback", label: "Feedback", icon: "⭐", badge: feedback.stats?.total ? String(feedback.stats.total) : undefined },
    { id: "posttrain", label: "Post-Train", icon: "🧬", badge: postTrain.candidates?.length ? String(postTrain.candidates.length) : String(logs.filter((l) => !l.grounded || l.safety_violations?.length).length) },
    { id: "lake", label: "Data Lake", icon: "🗄", badge: lakeFiles.some((f) => f.exists) ? `${lakeFiles.filter((f) => f.exists).length}/${lakeFiles.length}` : undefined },
    { id: "cloud", label: "Cloud", icon: "☁" },
  ];

  return (
    <div role="dialog" aria-modal="true" aria-label="Admin Observability Suite" className="fixed inset-0 z-[100] flex items-center justify-center bg-black/85 p-2 backdrop-blur-xl sm:p-4">
      <div ref={dialogRef} className="relative flex h-[94vh] w-full max-w-[1440px] flex-col overflow-hidden rounded-2xl border border-emerald-500/30 bg-[#060b07] shadow-[0_25px_70px_rgba(0,0,0,0.85)]">
        {/* HEADER */}
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] bg-[#09120b] px-5 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-400/40 bg-emerald-500/20 text-lg">🛡</div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-bold tracking-tight text-white">KrushiVerse-AI Enterprise Observability & Post-Training Lake v6 SUPER-MERGED</h2>
                <span className="rounded-md border border-emerald-500/40 bg-emerald-950/60 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">REAL-TIME</span>
                <span className={cn("rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase", sloHealth.burn === "ok" && "border-emerald-500/40 bg-emerald-950/60 text-emerald-300", sloHealth.burn === "warn" && "border-amber-500/40 bg-amber-950/60 text-amber-300", sloHealth.burn === "critical" && "border-red-500/40 bg-red-950/60 text-red-300")}>
                  SLO {sloHealth.burn} • err {sloHealth.err.toFixed(1)}% • p95 {fmtMs(sloHealth.p95)}
                </span>
                <span className="rounded-md border border-cyan-500/40 bg-cyan-950/60 px-2 py-0.5 font-mono text-[10px] font-bold text-cyan-300">
                  {fmtInt(tel.totalRequests)} reqs • {fmtInt(costStats.totalTokens)} tok • ${costStats.totalCost.toFixed(4)}
                </span>
              </div>
              <p className="text-[11px] text-zinc-400">
                Traces • Grounding • Safety • Cost • QA Gates • Feedback → SFT/DPO/RM {lastUpdated ? `• updated ${new Date(lastUpdated).toLocaleTimeString()}` : ""} {hiddenSince ? "• paused (tab hidden)" : ""}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={() => download(`telemetry-${nowMs()}.json`, JSON.stringify(data, null, 2))} className="hidden rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-semibold text-zinc-200 hover:border-emerald-500/50 sm:inline-flex">
              ⬇ JSON
            </button>
            <button type="button" onClick={() => download(`logs-${nowMs()}.csv`, toCsv(logs), "text/csv")} className="hidden rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-semibold text-zinc-200 hover:border-emerald-500/50 sm:inline-flex">
              ⬇ CSV ({logs.length})
            </button>
            <button type="button" onClick={exportPostTraining} className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-500">
              ⬇ Post-Train JSONL
            </button>
            <button type="button" onClick={() => loadData(false)} disabled={loading} className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-semibold text-zinc-200 hover:border-emerald-500/50 disabled:opacity-50">
              <span className={cn(loading && "animate-spin")}>🔄</span> {loading ? "..." : "Refresh"}
            </button>
            <label className="flex items-center gap-1 text-xs text-zinc-300">
              <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} className="accent-emerald-500" /> Auto
            </label>
            <button type="button" onClick={onClose} aria-label="Close" className="flex h-8 w-8 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.03] text-sm text-zinc-400 hover:text-white">
              ✕
            </button>
          </div>
        </header>

        {/* TABS */}
        <nav role="tablist" className="flex shrink-0 overflow-x-auto border-b border-white/[0.06] bg-[#070e08] px-2 text-xs custom-scrollbar">
          {tabs.map((t) => (
            <button key={t.id} role="tab" aria-selected={activeTab === t.id} type="button" onClick={() => setActiveTab(t.id)} className={cn("flex shrink-0 items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2.5 font-semibold", activeTab === t.id ? "border-emerald-400 bg-emerald-950/20 text-emerald-300" : "border-transparent text-zinc-400 hover:text-zinc-200")}>
              <span>{t.icon}</span>
              <span>{t.label}</span>
              {t.badge && <span className="rounded-full bg-white/[0.08] px-1.5 text-[10px]">{t.badge}</span>}
            </button>
          ))}
        </nav>

        {/* BODY */}
        <div className="custom-scrollbar flex-1 overflow-y-auto bg-[#060b07] p-4">
          {error && (
            <div role="alert" className="mb-3 flex items-center justify-between rounded-xl border border-red-500/40 bg-red-950/30 p-3 text-xs text-red-300">
              <span>⚠ {error}</span>
              <button type="button" onClick={() => setError(null)} className="text-red-300/70 hover:text-white">
                ✕
              </button>
            </div>
          )}

          {activeTab === "overview" && (
            <div className="space-y-4">
              {(!tel.totalRequests || tel.totalRequests === 0) && (
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4 text-center text-xs text-zinc-500">
                  No requests recorded yet
                </div>
              )}
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-8">
                <Kpi label="Total" value={fmtInt(tel.totalRequests)} hint="since boot" />
                <Kpi label="2xx" value={`${tel.successRatePct ?? 100}%`} hint={fmtInt(tel.success2xx)} tone="emerald" />
                <Kpi label="Ground Fail" value={fmtInt(failureAnalysis.groundingFails)} hint={fmtPct(failureAnalysis.groundingFails, tel.totalRequests)} tone="amber" />
                <Kpi label="Safety Block" value={fmtInt(failureAnalysis.safetyBlocks)} hint={`${Object.keys(failureAnalysis.bySafetyCode).length} codes`} tone="red" />
                <Kpi label="429" value={fmtInt(tel.rateLimit429)} hint="throttled" tone="orange" />
                <Kpi label="p95" value={fmtMs(latency.p95 ?? tel.avgLatencyMs)} hint={`p50 ${fmtMs(latency.p50)} p99 ${fmtMs(latency.p99)}`} tone="cyan" />
                <Kpi label="Tokens" value={fmtInt(costStats.totalTokens)} hint={`$${costStats.totalCost.toFixed(4)}`} tone="purple" />
                <Kpi label="Cache Hit" value={`${tel.cacheHitRatePct ?? 0}%`} hint={`${fmtInt(tel.cacheHits)} hits`} tone="emerald" />
              </div>

              <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
                <DistCard title="By Intent (Top 8)" data={tel.intentCounts} />
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200">Failure by Intent</h4>
                  <div className="mt-3 space-y-2">
                    {Object.entries(failureAnalysis.byIntent).sort(([, a]: any, [, b]: any) => b - a).slice(0, 8).map(([intent, count]: any) => (
                      <div key={intent} className="flex items-center justify-between text-xs">
                        <span className="text-zinc-300">{intent}</span>
                        <span className="rounded bg-red-500/20 px-2 py-0.5 font-mono font-bold text-red-300">{count}</span>
                      </div>
                    ))}
                    {Object.keys(failureAnalysis.byIntent).length === 0 && <p className="text-xs text-zinc-500">No failures</p>}
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200">Slow Nodes &gt;500ms</h4>
                  <div className="mt-3 space-y-2">
                    {Object.entries(failureAnalysis.byNode).sort(([, a]: any, [, b]: any) => b.count - a.count).slice(0, 8).map(([node, v]: any) => (
                      <div key={node} className="flex items-center justify-between text-xs">
                        <span className="truncate text-zinc-300">{node}</span>
                        <span className="font-mono text-amber-300">{Math.round(v.avgMs)}ms x{v.count}</span>
                      </div>
                    ))}
                    {Object.keys(failureAnalysis.byNode).length === 0 && <p className="text-xs text-zinc-500">All nodes fast</p>}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 lg:grid-cols-4">
                <div className="rounded-xl border border-purple-500/20 bg-purple-950/10 p-4">
                  <h4 className="text-xs font-bold text-purple-200">Circuit Breaker</h4>
                  <div className="mt-2 flex items-center gap-2 font-mono text-base font-bold text-purple-300">
                    <span className={cn("h-2 w-2 rounded-full", sys.circuit_breaker?.state === "CLOSED" ? "bg-emerald-400" : "animate-ping bg-red-400")} />
                    {sys.circuit_breaker?.state || "CLOSED"} • Fail {sys.circuit_breaker?.failureCount || 0}/5
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3 text-xs">
                  <div className="font-bold text-zinc-200">Event Loop Lag</div>
                  <div className={cn("mt-1 font-mono text-lg font-bold", (sys.eventLoopLagMs ?? 0) > 100 ? "text-red-400" : "text-emerald-400")}>{fmtMs(sys.eventLoopLagMs)}</div>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3 text-xs">
                  <div className="font-bold text-zinc-200">Memory RSS</div>
                  <div className="mt-1 font-mono text-lg font-bold text-white">{sys.memory_mb?.rss || 0} MB</div>
                  <div className="text-[10px] text-zinc-500">Heap {sys.memory_mb?.heapUsed || 0}/{sys.memory_mb?.heapTotal || 0}</div>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3 text-xs">
                  <div className="font-bold text-zinc-200">Grounding Rate</div>
                  <div className="mt-1 font-mono text-lg font-bold text-emerald-400">{qa.metrics?.grounding_rate ? `${(qa.metrics.grounding_rate * 100).toFixed(1)}%` : evalMetrics.groundednessPct ? `${evalMetrics.groundednessPct}%` : "—"}</div>
                </div>
              </div>

              {latency.histogram && latency.histogram.length > 0 && (
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200">Latency Histogram</h4>
                  <div className="mt-3 space-y-1.5">
                    {latency.histogram.map((b) => {
                      const max = Math.max(...latency.histogram!.map((x) => x.count), 1);
                      return (
                        <div key={b.bucket} className="flex items-center gap-2 text-[11px]">
                          <span className="w-20 font-mono text-zinc-400">{b.bucket}</span>
                          <div className="h-2 flex-1 overflow-hidden rounded-full bg-zinc-900">
                            <div className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-500" style={{ width: `${(b.count / max) * 100}%` }} />
                          </div>
                          <span className="w-12 text-right font-mono text-zinc-300">{b.count}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

          {(activeTab === "telemetry" || activeTab === "traces" || activeTab === "failures" || activeTab === "safety" || activeTab === "cost") && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {(["all", "2xx", "4xx", "5xx", "429", "grounding_fail", "safety_block"] as const).map((st) => (
                    <button key={st} onClick={() => setStatusFilter(st)} className={cn("rounded-lg px-2.5 py-1 text-[11px] font-semibold uppercase", statusFilter === st ? "bg-emerald-500 text-black" : "border border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:text-white")}>
                      {st}
                    </button>
                  ))}
                  <span className="ml-2 text-xs text-zinc-400">Window</span>
                  {(["5m", "15m", "1h", "6h", "24h", "all"] as const).map((r) => (
                    <button key={r} onClick={() => setTimeRange(r)} className={cn("rounded-lg px-2 py-1 text-[11px] font-semibold", timeRange === r ? "bg-cyan-500 text-black" : "border border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:text-white")}>
                      {r}
                    </button>
                  ))}
                  <select value={intentFilter} onChange={(e) => setIntentFilter(e.target.value)} className="ml-2 rounded-lg border border-white/[0.08] bg-black/50 px-2 py-1 text-xs text-white">
                    {intentOptions.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </div>
                <input value={searchQuery} onChange={(e: ChangeEvent<HTMLInputElement>) => setSearchQuery(e.target.value)} placeholder="Search id, traceId, query, intent, error..." className="w-72 rounded-xl border border-white/[0.08] bg-black/50 px-3 py-1.5 text-xs text-white placeholder-zinc-500 outline-none focus:border-emerald-500" />
              </div>

              {activeTab === "traces" && (
                <div className="rounded-2xl border border-cyan-500/30 bg-gradient-to-br from-cyan-950/20 via-black to-[#060b07] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-500/10 text-xl">
                        🔍
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-bold text-white">Langfuse Enterprise Cloud Tracing</h3>
                          <span className="rounded border border-cyan-500/40 bg-cyan-950/60 px-2 py-0.5 font-mono text-[10px] font-bold text-cyan-300">
                            {data?.langfuse?.status === "active" ? "CONNECTED (30-DAY RETENTION)" : "ACTIVE"}
                          </span>
                        </div>
                        <p className="text-xs text-zinc-400">
                          Application-level distributed tracing across Node Gateway, Python Farmer API, and LangGraph multi-agent nodes.
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <a
                        href={data?.langfuse?.dashboard_url || "https://jp.cloud.langfuse.com"}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-600 px-4 py-2 text-xs font-bold text-white hover:bg-cyan-500"
                      >
                        Open Langfuse Dashboard ↗
                      </a>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === "failures" && (
                <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
                  <div className="rounded-xl border border-red-500/20 bg-red-950/10 p-4">
                    <h4 className="text-xs font-bold text-red-300">Safety Codes</h4>
                    <div className="mt-2 space-y-1.5 text-xs">
                      {Object.entries(failureAnalysis.bySafetyCode).sort(([, a]: any, [, b]: any) => b - a).map(([code, cnt]: any) => (
                        <div key={code} className="flex justify-between">
                          <span className="font-mono text-zinc-300">{code}</span>
                          <span className="font-bold text-red-300">{cnt}</span>
                        </div>
                      ))}
                      {Object.keys(failureAnalysis.bySafetyCode).length === 0 && <p className="text-zinc-500">No safety blocks</p>}
                    </div>
                  </div>
                  <div className="rounded-xl border border-amber-500/20 bg-amber-950/10 p-4">
                    <h4 className="text-xs font-bold text-amber-300">Grounding Fails: {failureAnalysis.groundingFails} • Timeouts: {failureAnalysis.timeouts}</h4>
                    <p className="mt-2 text-[11px] text-zinc-400">Numeral not in allowlist OR missing citations. Check `structured_numeral_allowlist`.</p>
                  </div>
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                    <h4 className="text-xs font-bold text-zinc-200">Post-Training Candidates</h4>
                    <div className="mt-2 font-mono text-white">{logs.filter((l) => l.grounded === false || (l.safety_violations && l.safety_violations.length > 0) || l.statusCode >= 500).length} flagged</div>
                    <p className="mt-1 text-[10px] text-zinc-500">Export via JSONL button</p>
                  </div>
                </div>
              )}

              {activeTab === "cost" && (
                <div className="grid grid-cols-1 gap-3 lg:grid-cols-4">
                  <Kpi label="Total Tokens" value={fmtInt(costStats.totalTokens)} hint={`In ${fmtInt(costStats.totalIn)} / Out ${fmtInt(costStats.totalOut)}`} tone="purple" />
                  <Kpi label="Est Cost" value={`$${costStats.totalCost.toFixed(4)}`} hint={`per 1k $${costStats.totalTokens ? (costStats.totalCost / (costStats.totalTokens / 1000)).toFixed(4) : "0"}`} tone="emerald" />
                  <Kpi label="Avg Tok/Req" value={tel.totalRequests ? String(Math.round(costStats.totalTokens / tel.totalRequests)) : "0"} hint="Prompt+Completion" tone="cyan" />
                  <Kpi label="Models" value={fmtInt(Object.keys(tel.modelCounts || {}).length)} hint={Object.keys(tel.modelCounts || {}).slice(0, 2).join(", ") || "—"} />
                </div>
              )}

              <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-black/40">
                <div className="grid grid-cols-12 gap-2 border-b border-white/[0.08] bg-[#0a120c] px-3 py-2 text-[10px] font-bold text-zinc-400">
                  <div className="col-span-2">Time • ReqId • TraceId</div>
                  <div className="col-span-1">Status</div>
                  <div className="col-span-1">Latency</div>
                  <div className="col-span-2">Intent • Crop • Lang</div>
                  <div className="col-span-1">Ground • Safety</div>
                  <div className="col-span-1">Tokens • Cost</div>
                  <div className="col-span-4">Query / Error</div>
                </div>
                <div className="max-h-[560px] divide-y divide-white/[0.04] overflow-y-auto custom-scrollbar font-mono text-[11px]">
                  {logs.length === 0 ? (
                    <div className="py-12 text-center text-zinc-500">{allLogs.length === 0 ? "No requests recorded yet" : "No logs match filters"}</div>
                  ) : (
                    logs.map((log, idx) => {
                      const sc = log.statusCode ?? 200;
                      const isOk = sc >= 200 && sc < 300;
                      const isErr = sc >= 500;
                      const ti = (log as any).tokensIn ?? (log as any).tokens_in ?? 0;
                      const to = (log as any).tokensOut ?? (log as any).tokens_out ?? 0;
                      const cost = (log as any).costUsd ?? (log as any).cost_usd ?? 0;
                      return (
                        <div key={log.requestId || idx} onClick={() => { setSelectedLog(log); setInspectorTab("request"); }} className="grid cursor-pointer grid-cols-12 gap-2 px-3 py-2.5 hover:bg-white/[0.04] items-center">
                          <div className="col-span-2 truncate">
                            <div className="font-semibold text-zinc-300">{log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : "--"}</div>
                            <div className="truncate text-[9px] text-zinc-600">{log.requestId}</div>
                            <div className="truncate text-[9px] text-cyan-600">{log.traceId || ""}</div>
                          </div>
                          <div className="col-span-1">
                            <span className={cn("rounded-full border px-2 py-0.5 text-[10px] font-bold", isOk ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-400" : isErr ? "border-red-500/40 bg-red-500/10 text-red-400" : "border-amber-500/40 bg-amber-500/10 text-amber-300")}>{sc}</span>
                          </div>
                          <div className="col-span-1 font-bold">
                            <span className={cn((log.latencyMs ?? 0) < 100 ? "text-emerald-400" : (log.latencyMs ?? 0) < 500 ? "text-cyan-400" : "text-amber-400")}>{log.latencyMs}ms</span>
                            <div className="text-[9px] text-zinc-500">{log.trace_events?.length || 0} spans</div>
                          </div>
                          <div className="col-span-2 truncate">
                            <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px]">{log.intent || "—"}</span>
                            <span className="ml-1 text-zinc-500">{log.crop || ""} {log.language || ""}</span>
                          </div>
                          <div className="col-span-1">
                            <div className={cn("text-[10px] font-bold", log.grounded ? "text-emerald-400" : log.grounded === false ? "text-red-400" : "text-zinc-500")}>{log.grounded ? "✓ ground" : log.grounded === false ? "✗ unground" : "—"}</div>
                            <div className="text-[10px] text-red-400">{log.safety_violations?.length ? `🛡 ${log.safety_violations.length}` : ""}</div>
                          </div>
                          <div className="col-span-1 truncate text-zinc-400">
                            <div>{ti + to} tok</div>
                            <div className="text-[9px]">${cost.toFixed(4)}</div>
                          </div>
                          <div className="col-span-4 truncate text-zinc-300">{log.error ? <span className="text-red-400">⚠ {log.error}</span> : <span>"{log.querySnippet || log.fullQuery || ""}"</span>}</div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          )}

          {activeTab === "errors" && (
            <div className="space-y-3">
              {errorClusters.length === 0 ? <div className="rounded-xl border border-white/[0.08] bg-black/40 p-6 text-center text-xs text-zinc-500">No error clusters</div> : errorClusters.map((c) => (
                <details key={c.fingerprint} className="group rounded-xl border border-red-500/20 bg-red-950/10 p-3 text-xs">
                  <summary className="flex cursor-pointer items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-red-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-red-300">{c.type}</span>
                      <span className="font-mono text-zinc-300">{c.route ?? "—"}</span>
                      <span className="text-zinc-400">{c.message}</span>
                    </div>
                    <div className="text-[11px] text-zinc-500">×<b className="text-red-300">{c.count}</b> last {new Date(c.lastSeen).toLocaleTimeString()}</div>
                  </summary>
                  <div className="mt-2 flex flex-wrap gap-1.5 border-t border-white/[0.06] pt-2">
                    {c.sampleRequestIds.map((rid) => (
                      <button key={rid} onClick={() => {
                        const found = allLogs.find((l) => l.requestId === rid);
                        if (found) { setSelectedLog(found); setInspectorTab("request"); }
                      }} className="rounded border border-white/10 bg-black/50 px-2 py-0.5 font-mono text-[10px] text-cyan-300 hover:border-cyan-400">
                        {rid}
                      </button>
                    ))}
                  </div>
                </details>
              ))}
            </div>
          )}

          {activeTab === "eval" && (
            <div className="space-y-4">
              {!evalMetrics.available && !qa.metrics ? <div className="rounded-2xl border border-amber-500/30 bg-amber-950/20 p-6 text-center text-xs text-zinc-400">No model-eval run found</div> : (
                <>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Metric label="Hallucination" value={fmtPctNum(evalMetrics.hallucinationRatePct ?? evalMetrics.hallucination_rate)} tone="red" invert />
                    <Metric label="Groundedness" value={fmtPctNum(evalMetrics.groundednessPct ?? evalMetrics.grounding_rate ?? qa.metrics?.grounding_rate)} tone="emerald" />
                    <Metric label="Citation coverage" value={fmtPctNum(evalMetrics.citationCoveragePct)} tone="cyan" />
                    <Metric label="Toxicity" value={fmtPctNum(evalMetrics.toxicityPct)} tone="red" invert />
                    <Metric label="Refusal accuracy" value={fmtPctNum(evalMetrics.refusalAccuracyPct)} tone="emerald" />
                    <Metric label="Answer relevance" value={fmtPctNum(evalMetrics.answerRelevancePct)} tone="emerald" />
                    <Metric label="Context precision" value={fmtPctNum(evalMetrics.contextPrecisionPct)} tone="cyan" />
                    <Metric label="Context recall" value={fmtPctNum(evalMetrics.contextRecallPct)} tone="cyan" />
                  </div>
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3 text-[11px] text-zinc-400">
                    Judge: <span className="font-mono text-zinc-200">{evalMetrics.judgeModel ?? "—"}</span> • Samples {fmtInt(evalMetrics.sampleSize)} • {evalMetrics.evaluatedAt ? new Date(evalMetrics.evaluatedAt).toLocaleString() : ""} • P95 {fmtMs(qa.metrics?.p95_latency_ms ?? latency.p95)} P99 {fmtMs(qa.metrics?.p99_latency_ms ?? latency.p99)}
                  </div>
                </>
              )}
            </div>
          )}

          {activeTab === "qa" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/30 to-black p-5">
                <div className="flex justify-between border-b border-emerald-900/40 pb-4">
                  <div>
                    <h3 className="text-base font-extrabold text-white">QA Benchmark & Quality Gates</h3>
                    <p className="text-xs text-zinc-400">Sprint {qa.sprint ?? "—"} • v{qa.version ?? "—"} {qa.created_at ? `• ${new Date(qa.created_at).toLocaleString()}` : ""}</p>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-3xl font-extrabold text-emerald-400">{fmtInt(qa.counts?.total)}</div>
                    <div className="text-[11px] text-zinc-400">Total QA Pairs</div>
                  </div>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-3">
                  <Split label="Train" v={qa.counts?.train} of={qa.counts?.total} color="text-emerald-400" />
                  <Split label="Val" v={qa.counts?.val} of={qa.counts?.total} color="text-cyan-400" />
                  <Split label="Test" v={qa.counts?.test} of={qa.counts?.total} color="text-purple-400" />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200">🌐 Language</h4>
                  <div className="mt-3 space-y-2">
                    {qa.by_language && Object.keys(qa.by_language).length > 0 ? Object.entries(qa.by_language).map(([code, cnt]: any) => (
                      <div key={code} className="flex justify-between text-xs">
                        <span className="text-zinc-300">{code}</span>
                        <span className="font-mono text-white">{fmtInt(cnt)} ({fmtPct(cnt, qa.counts?.total)})</span>
                      </div>
                    )) : <p className="text-xs text-zinc-500">No breakdown</p>}
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200">🛡 Quality Gates</h4>
                  <div className="mt-2 space-y-2">
                    {(qa.qualityGates || []).map((g) => (
                      <div key={g.id} className="flex items-center justify-between rounded-lg border border-emerald-500/20 bg-emerald-950/20 p-2.5 text-xs">
                        <span className="text-zinc-200">{g.label}</span>
                        <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold text-emerald-300">{g.state}</span>
                      </div>
                    ))}
                    {(!qa.qualityGates || qa.qualityGates.length === 0) && <p className="text-xs text-zinc-500">No gates reported</p>}
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "posttrain" && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-violet-500/30 bg-gradient-to-br from-violet-950/20 to-black p-5">
                <h3 className="text-sm font-bold text-white">Post-Training Data Pipeline — SFT / DPO / RM / Rejection</h3>
                <p className="mt-1 text-xs leading-relaxed text-zinc-400">Every failure, correction, low-rating becomes candidate. Export filtered logs as JSONL for next model.</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button onClick={exportPostTraining} className="rounded-xl bg-violet-600 px-4 py-2 text-xs font-bold text-white hover:bg-violet-500">⬇ Export {logs.length} rows JSONL</button>
                  <button onClick={() => copy(JSON.stringify({ flagged: logs.filter((l) => !l.grounded || l.safety_violations?.length || l.statusCode >= 500).length, total: logs.length }, null, 2), "stats")} className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-4 py-2 text-xs text-zinc-300">
                    {copied === "stats" ? "Copied ✓" : "Copy stats"}
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {(["SFT", "DPO", "RM", "REJECTION"] as const).map((k) => {
                  const n = (postTrain.candidates ?? []).filter((c) => c.kind === k).length;
                  return <Kpi key={k} label={k} value={fmtInt(n)} tone={k === "REJECTION" ? "red" : k === "DPO" ? "purple" : "emerald"} />;
                })}
              </div>
              <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                <h4 className="mb-3 text-xs font-bold text-zinc-200">Candidate samples</h4>
                <div className="space-y-2">
                  {(postTrain.candidates ?? []).slice(0, 25).map((c) => (
                    <div key={c.id} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3 text-[11px]">
                      <div className="mb-1 flex items-center justify-between">
                        <span className="rounded bg-cyan-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-cyan-300">{c.kind}</span>
                        <span className="font-mono text-zinc-500">reward={c.rewardSignal ?? "—"} • {new Date(c.createdAt).toLocaleString()}</span>
                      </div>
                      <div className="text-zinc-300"><b>P:</b> {c.prompt}</div>
                      {c.chosen && <div className="mt-1 text-emerald-300"><b>C:</b> {c.chosen}</div>}
                      {c.rejected && <div className="mt-1 text-red-300"><b>R:</b> {c.rejected}</div>}
                    </div>
                  ))}
                  {(!postTrain.candidates || postTrain.candidates.length === 0) && <p className="text-xs text-zinc-500">No candidates — wire post_training extractor server-side. Meanwhile use Live Logs → Export JSONL for manual SFT.</p>}
                </div>
              </div>
            </div>
          )}

          {(activeTab === "feedback" || activeTab === "lake" || activeTab === "cloud") && (
            <div className="space-y-4">
              {activeTab === "feedback" && (
                <>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Kpi label="Total" value={fmtInt(feedback.stats?.total)} hint="farmer + agronomist" />
                    <Kpi label="Avg rating" value={typeof feedback.stats?.avg_rating === "number" ? `${feedback.stats.avg_rating}/5 ⭐` : "—"} tone="amber" />
                    <Kpi label="Low-rated" value={fmtInt(feedback.stats?.low_rating_count)} hint="retrain priority" tone="red" />
                    <Kpi label="With correction" value={fmtInt(feedback.stats?.with_correction)} hint="ground-truth" tone="emerald" />
                  </div>
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                    <h4 className="mb-3 text-xs font-bold text-zinc-200">📝 Recent farmer corrections</h4>
                    <div className="space-y-3">
                      {(feedback.recent ?? []).slice(0, 20).map((item) => (
                        <div key={item.id} className="space-y-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs">
                          <div className="flex justify-between text-[10px]">
                            <span className="font-mono text-zinc-500">{item.id}</span>
                            <span className="font-bold text-amber-400">{"⭐".repeat(item.rating || 0)}</span>
                          </div>
                          <div>
                            <div className="font-semibold text-zinc-300">प्रश्न</div>
                            <p className="mt-0.5 text-zinc-200">{item.query}</p>
                          </div>
                          {item.correction && <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/30 p-2.5"><div className="font-bold text-emerald-300">तज्ञ सुधारणा</div><p className="mt-1 text-emerald-100/90">{item.correction}</p></div>}
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}
              {activeTab === "lake" && (
                <div className="space-y-3">
                  <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] p-3 text-xs text-zinc-400">Data Lake — {lakeFiles.length} files, {lakeFiles.filter((f) => f.exists).length} present. Missing shown as missing — never estimated.</div>
                  <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-black/40">
                    <div className="grid grid-cols-12 gap-2 border-b border-white/[0.08] bg-[#0a120c] px-4 py-2 text-[10px] font-bold text-zinc-400">
                      <div className="col-span-5">File</div>
                      <div className="col-span-2">Status</div>
                      <div className="col-span-2">Size / Rows</div>
                      <div className="col-span-3">Modified</div>
                    </div>
                    <div className="custom-scrollbar max-h-[480px] divide-y divide-white/[0.04] overflow-y-auto font-mono text-xs">
                      {lakeFiles.map((f) => (
                        <div key={f.path} className="grid grid-cols-12 items-center gap-2 px-4 py-2.5">
                          <div className="col-span-5 truncate text-zinc-300" title={f.path}>{f.path}</div>
                          <div className="col-span-2"><span className={cn("rounded-full border px-2 py-0.5 text-[10px] font-bold", f.exists ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-400" : "border-zinc-500/40 bg-zinc-500/10 text-zinc-400")}>{f.exists ? "present" : "missing"}</span></div>
                          <div className="col-span-2 text-zinc-400">{f.exists ? <>{(f.bytes / 1024).toFixed(1)} KB {typeof f.rows === "number" && <span className="text-zinc-200"> • {f.rows.toLocaleString()} rows</span>} {typeof f.invalid_rows === "number" && f.invalid_rows > 0 && <span className="text-red-400"> • {f.invalid_rows} bad</span>}</> : <span className="text-zinc-600">—</span>}</div>
                          <div className="col-span-3 text-zinc-500">{f.mtime ? new Date(f.mtime).toLocaleString() : "—"}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
              {activeTab === "cloud" && (
                <div className="space-y-5">
                  <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/20 to-black p-5">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5">
                        <span className="relative flex h-3 w-3">
                          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75"></span>
                          <span className="relative inline-flex h-3 w-3 rounded-full bg-emerald-500"></span>
                        </span>
                        <h3 className="text-sm font-bold text-white">Langfuse AI Observability (30-Day Cloud Retention)</h3>
                      </div>
                      <span className="rounded-md border border-emerald-500/40 bg-emerald-950/60 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                        {data?.langfuse?.status === "active" ? "CONNECTED" : "ACTIVE"}
                      </span>
                    </div>
                    <p className="mt-2 text-xs text-zinc-400">
                      Full-stack LLM tracing across Node Gateway, Python FastAPI backend, and LangGraph Multi-Agent Orchestrator. Traces, sessions, token usage, latency percentiles, and feedback are persisted for 30+ days.
                    </p>
                    <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
                      <div className="rounded-lg border border-white/[0.08] bg-black/50 px-3 py-1.5 font-mono text-zinc-300">
                        Host: <span className="text-emerald-400">{data?.langfuse?.host || "https://jp.cloud.langfuse.com"}</span>
                      </div>
                      <div className="rounded-lg border border-white/[0.08] bg-black/50 px-3 py-1.5 font-mono text-zinc-300">
                        Retention: <span className="text-cyan-400">30 Days Base</span>
                      </div>
                      <div className="rounded-lg border border-white/[0.08] bg-black/50 px-3 py-1.5 font-mono text-zinc-300">
                        Scope: <span className="text-purple-400">Application-Level (All Users)</span>
                      </div>
                    </div>
                    <div className="mt-4 flex gap-2">
                      <a href={data?.langfuse?.dashboard_url || "https://jp.cloud.langfuse.com"} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-500">
                        Open Langfuse Dashboard ↗
                      </a>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-blue-500/30 bg-gradient-to-br from-blue-950/20 to-black p-5">
                    <h3 className="text-sm font-bold text-white">Google Cloud Run & Logging</h3>
                    <p className="text-xs text-zinc-400">Project <b className="text-blue-300">aikrushimitrav1</b></p>
                    <pre className="mt-3 overflow-x-auto rounded-xl border border-white/[0.08] bg-black/60 p-3 font-mono text-xs text-emerald-300">{`resource.type="cloud_run_revision" AND jsonPayload.endpoint="/api/chat"`}</pre>
                    <div className="mt-3 flex gap-2">
                      <a href="https://console.cloud.google.com/logs/query?project=aikrushimitrav1" target="_blank" rel="noreferrer" className="inline-flex rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white">Open GCP Logs ↗</a>
                      <button onClick={() => { navigator.clipboard.writeText(`resource.type="cloud_run_revision" AND jsonPayload.endpoint="/api/chat"`); setCopiedQuery(true); setTimeout(() => setCopiedQuery(false), 2000); }} className="rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-2 text-xs font-semibold text-zinc-200">{copiedQuery ? "Copied ✓" : "Copy Query"}</button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Inspector */}
        {selectedLog && (
          <div role="dialog" aria-modal="true" className="absolute inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-md">
            <div className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#0c140e] shadow-2xl">
              <div className="flex items-center justify-between border-b border-white/[0.08] bg-[#0f1a12] px-5 py-3">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-white">{selectedLog.requestId}</span>
                  {selectedLog.traceId && <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-[10px] text-cyan-300">trace {selectedLog.traceId.slice(0, 10)}</span>}
                  <span className={cn("rounded-full border px-2 py-0.5 text-[10px] font-bold", selectedLog.grounded ? "border-emerald-500/40 text-emerald-400" : selectedLog.grounded === false ? "border-red-500/40 text-red-400" : "border-zinc-500/40 text-zinc-400")}>{selectedLog.grounded ? "grounded" : selectedLog.grounded === false ? "ungrounded" : "unknown"}</span>
                </div>
                <div className="flex items-center gap-2">
                  <button onClick={() => { navigator.clipboard.writeText(JSON.stringify(selectedLog, null, 2)); setCopied("raw"); setTimeout(() => setCopied(null), 1500); }} className="rounded-lg border border-white/[0.08] bg-white/[0.04] px-2.5 py-1 text-xs text-zinc-300">{copied === "raw" ? "Copied ✓" : "Copy JSON"}</button>
                  <button onClick={() => setSelectedLog(null)} className="h-7 w-7 rounded-lg bg-white/[0.06] text-zinc-400 hover:text-white">✕</button>
                </div>
              </div>
              <div className="flex border-b border-white/[0.06] bg-[#0a120c] px-3 text-xs">
                {(["request", "traces", "tools", "safety", "grounding", "raw"] as const).map((t) => (
                  <button key={t} onClick={() => setInspectorTab(t)} className={cn("border-b-2 px-3 py-2 font-semibold uppercase", inspectorTab === t ? "border-emerald-400 text-emerald-300" : "border-transparent text-zinc-400 hover:text-zinc-200")}>{t}</button>
                ))}
              </div>
              <div className="flex-1 overflow-y-auto p-4 custom-scrollbar text-xs">
                {inspectorTab === "request" && (
                  <div className="space-y-3">
                    <div className="rounded-xl border border-white/[0.06] bg-black/40 p-3"><div className="font-bold text-zinc-200">Query</div><div className="mt-1 text-zinc-300">{selectedLog.fullQuery || selectedLog.querySnippet || "—"}</div></div>
                    <div className="rounded-xl border border-white/[0.06] bg-black/40 p-3"><div className="font-bold text-zinc-200">Final Answer</div><div className="mt-1 whitespace-pre-wrap text-zinc-300">{selectedLog.finalAnswer || "—"}</div></div>
                    <div className="grid grid-cols-3 gap-2">
                      <div className="rounded border border-white/[0.06] bg-black/40 p-2"><div className="text-[10px] text-zinc-500">Intent • Crop • Lang</div><div className="font-mono text-white">{selectedLog.intent || "—"} • {selectedLog.crop || "—"} • {selectedLog.language || "—"}</div></div>
                      <div className="rounded border border-white/[0.06] bg-black/40 p-2"><div className="text-[10px] text-zinc-500">Tokens • Cost</div><div className="font-mono text-white">{((selectedLog as any).tokensIn ?? (selectedLog as any).tokens_in ?? 0) + ((selectedLog as any).tokensOut ?? (selectedLog as any).tokens_out ?? 0)} • ${((selectedLog as any).costUsd ?? (selectedLog as any).cost_usd ?? 0).toFixed(5)}</div></div>
                      <div className="rounded border border-white/[0.06] bg-black/40 p-2"><div className="text-[10px] text-zinc-500">Evidence • Citations • Actions</div><div className="font-mono text-white">{selectedLog.evidence_class || "—"} • {selectedLog.citations_count || 0} • {selectedLog.actions_count || 0}</div></div>
                    </div>
                  </div>
                )}
                {inspectorTab === "traces" && (
                  <div className="space-y-3">
                    {selectedLog.traceId && (
                      <div className="flex items-center justify-between rounded-xl border border-cyan-500/30 bg-cyan-950/20 p-3">
                        <div>
                          <span className="text-[11px] text-zinc-400">Langfuse Cloud Trace ID:</span>
                          <span className="ml-2 font-mono text-xs font-bold text-cyan-300">{selectedLog.traceId}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => copy(selectedLog.traceId || "", "traceId")}
                            className="rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1 text-xs text-zinc-300 hover:border-cyan-500/40"
                          >
                            {copied === "traceId" ? "Copied ✓" : "Copy ID"}
                          </button>
                          <a
                            href={data?.langfuse?.dashboard_url || "https://jp.cloud.langfuse.com"}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-lg bg-cyan-600 px-3 py-1 text-xs font-semibold text-white hover:bg-cyan-500"
                          >
                            View in Langfuse ↗
                          </a>
                        </div>
                      </div>
                    )}
                    {(selectedLog.trace_events || []).map((sp, i) => (
                      <div key={i} className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-black/40 px-3 py-2">
                        <span className="font-mono font-bold text-white">{sp.node}</span>
                        <span className="text-zinc-400">{sp.tool || ""}</span>
                        <span className={cn("font-mono font-bold", sp.duration_ms > 500 ? "text-amber-400" : "text-emerald-400")}>{sp.duration_ms}ms</span>
                        <span className="text-[10px] text-zinc-500">{sp.status || ""} {sp.error || ""}</span>
                      </div>
                    ))}
                    {(!selectedLog.trace_events || selectedLog.trace_events.length === 0) && (
                      <p className="text-zinc-500">No local trace_events recorded. Detailed multi-agent graph trace is synced directly to Langfuse Cloud.</p>
                    )}
                  </div>
                )}
                {inspectorTab === "safety" && <div className="space-y-2">{(selectedLog.safety_violations || []).map((v, i) => (<div key={i} className="rounded-lg border border-red-500/20 bg-red-950/20 p-3"><div className="flex justify-between"><span className="font-mono font-bold text-red-300">{v.code}</span><span className="rounded bg-red-500/20 px-2 py-0.5 text-[10px] font-bold text-red-300">{v.severity}</span></div><div className="mt-1 text-zinc-300">{v.description || v.message}</div>{v.chemical && <div className="mt-1 font-mono text-[11px] text-amber-300">Chemical: {v.chemical} Token: {v.flagged_token}</div>}</div>))}{(!selectedLog.safety_violations || selectedLog.safety_violations.length === 0) && <p className="text-emerald-400">No safety violations — passed pre + post firewall (bacterial context aware for तेल्या)</p>}</div>}
                {inspectorTab === "grounding" && <div className="space-y-3"><div className="rounded-xl border border-white/[0.06] bg-black/40 p-3"><div className="font-bold text-zinc-200">Grounding Verification — structured_numeral_allowlist</div><div className="mt-2 grid grid-cols-2 gap-2 text-[11px]"><div className="flex justify-between"><span>Grounded</span><span className={cn("font-bold", selectedLog.grounded ? "text-emerald-400" : "text-red-400")}>{String(selectedLog.grounded)}</span></div><div className="flex justify-between"><span>Numerals supported</span><span className="font-bold">{String(selectedLog.grounding?.numerals_supported)}</span></div><div className="flex justify-between"><span>Sources retrieved</span><span className="font-bold">{String(selectedLog.grounding?.sources_retrieved)}</span></div><div className="flex justify-between"><span>Status</span><span className="font-bold">{selectedLog.grounding?.status || "—"}</span></div></div></div></div>}
                {inspectorTab === "raw" && <pre className="overflow-x-auto rounded-xl border border-white/[0.08] bg-black/60 p-4 font-mono text-[11px] text-emerald-300">{JSON.stringify(selectedLog, null, 2)}</pre>}
                {inspectorTab === "tools" && <pre className="rounded-xl border border-white/[0.08] bg-black/60 p-4 font-mono text-[11px] text-zinc-300">{JSON.stringify({ trace_events: selectedLog.trace_events, citations_count: selectedLog.citations_count, actions_count: selectedLog.actions_count, evidence_class: selectedLog.evidence_class }, null, 2)}</pre>}
              </div>
            </div>
          </div>
        )}

        <footer className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t border-white/[0.08] bg-[#070e08] px-5 py-2.5 text-[11px] text-zinc-500">
          <div className="flex flex-wrap items-center gap-2 font-mono">
            <span>Uptime {Math.floor((sys.uptime_seconds ?? 0) / 60)}m</span>
            <span>•</span>
            <span>Heap {sys.memory_mb?.heapUsed ?? 0}/{sys.memory_mb?.heapTotal ?? 0} MB RSS {sys.memory_mb?.rss ?? 0}</span>
            <span>•</span>
            <span>CPU {sys.cpu_pct ?? "—"}% Lag {fmtMs(sys.eventLoopLagMs)}</span>
            <span>•</span>
            <span>Node {sys.node_env ?? "dev"}</span>
            <span>•</span>
            <span>{costStats.totalTokens} tok ${costStats.totalCost.toFixed(4)}</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-emerald-500/10 px-2 py-0.5 text-emerald-300">Post-Training Ready: JSONL • SFT • DPO • RM</span>
            <span>v6 SUPER-MERGED</span>
          </div>
        </footer>
      </div>
    </div>
  );
}

/* Sub-components */
function Kpi({ label, value, hint, tone = "default" }: { label: string; value: string; hint?: string; tone?: "default" | "emerald" | "cyan" | "amber" | "red" | "orange" | "purple" }) {
  const toneCls = { default: "border-white/[0.08] bg-white/[0.02] text-white", emerald: "border-emerald-500/20 bg-emerald-950/10 text-emerald-400", cyan: "border-cyan-500/20 bg-cyan-950/10 text-cyan-400", amber: "border-amber-500/20 bg-amber-950/10 text-amber-400", red: "border-red-500/20 bg-red-950/10 text-red-400", orange: "border-orange-500/20 bg-orange-950/10 text-orange-400", purple: "border-purple-500/20 bg-purple-950/10 text-purple-400" }[tone];
  return (
    <div className={cn("rounded-xl border p-3", toneCls)}>
      <div className="text-[10px] font-medium uppercase text-zinc-400">{label}</div>
      <div className="mt-1 font-mono text-lg font-extrabold">{value}</div>
      {hint && <div className="mt-0.5 text-[10px] text-zinc-500">{hint}</div>}
    </div>
  );
}
function DistCard({ title, data, mono }: { title: string; data?: Record<string, number>; mono?: boolean }) {
  const entries = Object.entries(data ?? {}).sort(([, a], [, b]) => b - a).slice(0, 8);
  return (
    <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
      <h4 className="text-xs font-bold text-zinc-200">{title}</h4>
      {entries.length ? (
        <div className="mt-2 space-y-1.5">
          {entries.map(([k, v]) => (
            <div key={k} className="flex items-center justify-between text-xs">
              <span className={cn("truncate text-zinc-300", mono && "font-mono")}>{k || "—"}</span>
              <span className="font-mono font-bold text-white">{v}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-2 text-xs text-zinc-500">No data.</p>
      )}
    </div>
  );
}
function Split({ label, v, of, color }: { label: string; v?: number; of?: number; color: string }) {
  return (
    <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3">
      <div className="text-[10px] font-medium text-zinc-400">{label}</div>
      <div className={cn("mt-1 font-mono text-lg font-bold", color)}>{fmtInt(v)}</div>
      <div className="text-[10px] text-zinc-500">{fmtPct(v, of)} of gold</div>
    </div>
  );
}
function Metric({ label, value, tone = "emerald", invert = false }: { label: string; value: string; tone?: "emerald" | "cyan" | "red"; invert?: boolean }) {
  const t = { emerald: "border-emerald-500/20 bg-emerald-950/10 text-emerald-400", cyan: "border-cyan-500/20 bg-cyan-950/10 text-cyan-400", red: "border-red-500/20 bg-red-950/10 text-red-400" }[tone];
  return (
    <div className={cn("rounded-xl border p-3", t)}>
      <div className="text-[10px] font-medium uppercase text-zinc-400">
        {label}
        {invert && <span className="ml-1 text-zinc-500">(↓ better)</span>}
      </div>
      <div className="mt-1 font-mono text-lg font-extrabold">{value}</div>
    </div>
  );
}
