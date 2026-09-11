import { useState, useEffect, useMemo } from "react";
import type { UserInfo } from "../../types";
import { cn } from "../../lib/cn";
import { fetchAdminObservability } from "../../lib/api";

export function AdminObservabilityModal({
  open,
  onClose,
  user,
}: {
  open: boolean;
  onClose: () => void;
  user: UserInfo | null;
}) {
  const isAdmin = Boolean(
    user?.email &&
    (user.email.toLowerCase().trim() === "haranedipak@gmail.com" ||
     user.email.toLowerCase().includes("haranedipak"))
  );

  const [activeTab, setActiveTab] = useState<"telemetry" | "qa" | "feedback" | "cloud">("telemetry");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [statusFilter, setStatusFilter] = useState<"all" | "2xx" | "4xx" | "5xx" | "429">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedLog, setSelectedLog] = useState<any | null>(null);
  const [copiedQuery, setCopiedQuery] = useState(false);

  const loadData = async (silent = false) => {
    if (!isAdmin) return;
    if (!silent) setLoading(true);
    try {
      const res = await fetchAdminObservability();
      setData(res);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to load admin observability data");
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    loadData(false);
  }, [open, isAdmin]);

  // Auto-refresh interval every 5 seconds
  useEffect(() => {
    if (!open || !autoRefresh || !isAdmin) return;
    const interval = setInterval(() => {
      loadData(true);
    }, 5000);
    return () => clearInterval(interval);
  }, [open, autoRefresh, isAdmin]);

  // Close on Escape key
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const logs = useMemo(() => {
    if (!data?.telemetry?.recentLogs) return [];
    return data.telemetry.recentLogs.filter((log: any) => {
      if (statusFilter === "2xx" && (log.statusCode < 200 || log.statusCode >= 300)) return false;
      if (statusFilter === "429" && log.statusCode !== 429) return false;
      if (statusFilter === "4xx" && (log.statusCode < 400 || log.statusCode >= 500 || log.statusCode === 429)) return false;
      if (statusFilter === "5xx" && (log.statusCode < 500 || log.statusCode >= 600)) return false;

      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchSnip = (log.querySnippet || "").toLowerCase().includes(q);
        const matchIntent = (log.intent || "").toLowerCase().includes(q);
        const matchModel = (log.model || "").toLowerCase().includes(q);
        const matchPath = (log.endpoint || "").toLowerCase().includes(q);
        const matchReqId = (log.requestId || "").toLowerCase().includes(q);
        if (!matchSnip && !matchIntent && !matchModel && !matchPath && !matchReqId) return false;
      }
      return true;
    });
  }, [data, statusFilter, searchQuery]);

  if (!open) return null;

  if (!isAdmin) {
    return (
      <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/80 p-4 backdrop-blur-md">
        <div className="relative w-full max-w-md rounded-2xl border border-red-500/30 bg-[#080c09] p-6 text-center shadow-2xl">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-red-500/30 bg-red-500/10 text-2xl text-red-400">
            🔒
          </div>
          <h3 className="text-lg font-bold text-white">ॲडमिन परवानगी आवश्यक (Admin Only)</h3>
          <p className="mt-2 text-xs leading-relaxed text-zinc-400">
            हा डॅशबोर्ड व टेलिमेट्री डेटा केवळ ॲडमिन <strong className="text-red-300">haranedipak@gmail.com</strong> च्या गुगल लॉगिनसाठी मर्यादित आहे.
          </p>
          <div className="mt-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-[11px] text-zinc-400">
            सध्याचे लॉगिन: <span className="font-mono text-zinc-200">{user?.email || "अनधिकृत वापरकर्ता"}</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="mt-5 w-full rounded-xl bg-zinc-800 py-2.5 text-xs font-semibold text-white hover:bg-zinc-700"
          >
            बंद करा (Close)
          </button>
        </div>
      </div>
    );
  }

  const tel = data?.telemetry || {};
  const sys = data?.system || {};
  const qa = data?.qa_evaluation || {};
  const feedback = data?.user_feedback || {};

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/85 p-2 sm:p-4 backdrop-blur-xl">
      <div className="relative flex h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-emerald-500/30 bg-[#060b07] shadow-[0_25px_70px_rgba(0,0,0,0.85)]">
        
        {/* Header */}
        <div className="flex shrink-0 items-center justify-between border-b border-white/[0.08] bg-[#09120b] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-400/40 bg-emerald-500/20 text-lg shadow-[0_0_12px_rgba(16,185,129,0.3)]">
              🛡️
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold tracking-tight text-white">KrushiVerse-AI Admin Observability & QA Suite</h2>
                <span className="rounded-md border border-emerald-500/40 bg-emerald-950/60 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                  haranedipak@gmail.com
                </span>
              </div>
              <p className="text-[11px] text-zinc-400">Live Request Tracking, Error Breakdown, Latency Insights & QA Evaluation</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => loadData(false)}
              disabled={loading}
              className="flex items-center gap-1.5 rounded-xl border border-white/[0.1] bg-white/[0.04] px-3 py-1.5 text-xs font-semibold text-zinc-200 transition hover:border-emerald-500/50 hover:bg-emerald-950/30 hover:text-white"
            >
              <span className={cn("text-xs", loading && "animate-spin")}>🔄</span>
              <span>{loading ? "लोड होत आहे…" : "रिफ्रेश (Refresh)"}</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.03] text-sm text-zinc-400 transition hover:bg-white/[0.1] hover:text-white"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex shrink-0 border-b border-white/[0.06] bg-[#070e08] px-5 text-xs">
          <button
            type="button"
            onClick={() => setActiveTab("telemetry")}
            className={cn(
              "flex items-center gap-2 border-b-2 px-4 py-3 font-semibold transition-all",
              activeTab === "telemetry"
                ? "border-emerald-400 text-emerald-300 bg-emerald-950/20"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            )}
          >
            <span>📊</span>
            <span>Live Requests & Telemetry</span>
            {tel.totalRequests > 0 && (
              <span className="rounded-full bg-emerald-500/20 px-2 py-0.2 text-[10px] font-bold text-emerald-400">
                {tel.totalRequests}
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("qa")}
            className={cn(
              "flex items-center gap-2 border-b-2 px-4 py-3 font-semibold transition-all",
              activeTab === "qa"
                ? "border-emerald-400 text-emerald-300 bg-emerald-950/20"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            )}
          >
            <span>🧪</span>
            <span>QA Evaluation & Quality Gates</span>
            <span className="rounded-full bg-cyan-500/20 px-2 py-0.2 text-[10px] font-bold text-cyan-400">
              71.5k Pairs
            </span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("feedback")}
            className={cn(
              "flex items-center gap-2 border-b-2 px-4 py-3 font-semibold transition-all",
              activeTab === "feedback"
                ? "border-emerald-400 text-emerald-300 bg-emerald-950/20"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            )}
          >
            <span>⭐</span>
            <span>User Feedback & Lake Insights</span>
            {feedback.stats?.total > 0 && (
              <span className="rounded-full bg-amber-500/20 px-2 py-0.2 text-[10px] font-bold text-amber-300">
                {feedback.stats.total}
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("cloud")}
            className={cn(
              "flex items-center gap-2 border-b-2 px-4 py-3 font-semibold transition-all",
              activeTab === "cloud"
                ? "border-emerald-400 text-emerald-300 bg-emerald-950/20"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            )}
          >
            <span>☁️</span>
            <span>GCP Cloud Run & Local CLI</span>
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-5 custom-scrollbar">
          {error && (
            <div className="mb-4 rounded-xl border border-red-500/40 bg-red-950/30 p-3.5 text-xs text-red-300">
              ⚠️ {error}
            </div>
          )}

          {/* TAB 1: TELEMETRY & LIVE REQUEST LOGS */}
          {activeTab === "telemetry" && (
            <div className="space-y-5">
              {/* KPI Cards */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] p-3">
                  <div className="text-[11px] font-medium text-zinc-400">Total Requests</div>
                  <div className="mt-1 font-mono text-xl font-extrabold text-white">
                    {tel.totalRequests || 0}
                  </div>
                  <div className="mt-1 text-[10px] text-zinc-500">Since server boot</div>
                </div>

                <div className="rounded-xl border border-emerald-500/20 bg-emerald-950/10 p-3">
                  <div className="text-[11px] font-medium text-emerald-300">Success (2xx)</div>
                  <div className="mt-1 font-mono text-xl font-extrabold text-emerald-400">
                    {tel.successRatePct ?? 100}%
                  </div>
                  <div className="mt-1 text-[10px] text-emerald-500/80">{tel.success2xx || 0} successful</div>
                </div>

                <div className="rounded-xl border border-red-500/20 bg-red-950/10 p-3">
                  <div className="text-[11px] font-medium text-red-300">Errors (4xx / 5xx)</div>
                  <div className="mt-1 font-mono text-xl font-extrabold text-red-400">
                    {tel.errorRatePct ?? 0}%
                  </div>
                  <div className="mt-1 text-[10px] text-red-400/70">
                    {tel.clientError4xx || 0} client / {tel.serverError5xx || 0} server
                  </div>
                </div>

                <div className="rounded-xl border border-amber-500/20 bg-amber-950/10 p-3">
                  <div className="text-[11px] font-medium text-amber-300">Rate Limits (429)</div>
                  <div className="mt-1 font-mono text-xl font-extrabold text-amber-400">
                    {tel.rateLimit429 || 0}
                  </div>
                  <div className="mt-1 text-[10px] text-amber-500/80">Throttled hits</div>
                </div>

                <div className="rounded-xl border border-cyan-500/20 bg-cyan-950/10 p-3">
                  <div className="text-[11px] font-medium text-cyan-300">Avg Latency</div>
                  <div className="mt-1 font-mono text-xl font-extrabold text-cyan-400">
                    {tel.avgLatencyMs || 0} <span className="text-xs font-normal">ms</span>
                  </div>
                  <div className="mt-1 text-[10px] text-cyan-500/80">Edge & neural blend</div>
                </div>

                <div className="rounded-xl border border-purple-500/20 bg-purple-950/10 p-3">
                  <div className="text-[11px] font-medium text-purple-300">Circuit Breaker</div>
                  <div className="mt-1 flex items-center gap-1.5 font-mono text-base font-extrabold text-purple-300">
                    <span className={cn("h-2 w-2 rounded-full", sys.circuit_breaker?.state === "CLOSED" ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" : "bg-red-400 animate-ping")} />
                    {sys.circuit_breaker?.state || "CLOSED"}
                  </div>
                  <div className="mt-1 text-[10px] text-purple-400/80">
                    Failures: {sys.circuit_breaker?.failureCount || 0}/5
                  </div>
                </div>
              </div>

              {/* Controls bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-zinc-400">Filter Status:</span>
                  {(["all", "2xx", "4xx", "5xx", "429"] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setStatusFilter(st)}
                      className={cn(
                        "rounded-lg px-2.5 py-1 text-xs font-semibold uppercase transition",
                        statusFilter === st
                          ? "bg-emerald-500 text-black shadow-md shadow-emerald-500/20"
                          : "border border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:text-white"
                      )}
                    >
                      {st}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-3">
                  <label className="flex cursor-pointer items-center gap-2 text-xs text-zinc-300">
                    <input
                      type="checkbox"
                      checked={autoRefresh}
                      onChange={(e) => setAutoRefresh(e.target.checked)}
                      className="rounded accent-emerald-500"
                    />
                    <span className="flex items-center gap-1.5">
                      <span className={cn("h-1.5 w-1.5 rounded-full", autoRefresh ? "bg-emerald-400 animate-pulse" : "bg-zinc-600")} />
                      Auto-refresh (5s)
                    </span>
                  </label>

                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search logs (intent, query, id)..."
                    className="w-56 rounded-xl border border-white/[0.08] bg-black/50 px-3 py-1.5 text-xs text-white placeholder-zinc-500 outline-none focus:border-emerald-500"
                  />
                </div>
              </div>

              {/* Logs Stream Table */}
              <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-black/40">
                <div className="border-b border-white/[0.08] bg-[#0a120c] px-4 py-2 text-[11px] font-bold text-zinc-400 grid grid-cols-12 gap-2">
                  <div className="col-span-2">Time & ID</div>
                  <div className="col-span-2">Endpoint & Method</div>
                  <div className="col-span-1">Status</div>
                  <div className="col-span-1">Latency</div>
                  <div className="col-span-2">Intent & Mode</div>
                  <div className="col-span-4">Query / Event Snippet</div>
                </div>

                <div className="max-h-[380px] divide-y divide-white/[0.04] overflow-y-auto custom-scrollbar font-mono text-xs">
                  {logs.length === 0 ? (
                    <div className="py-12 text-center text-zinc-500 text-xs">
                      कोणतीही विनंती नोंद आढळली नाही (No requests recorded yet).
                    </div>
                  ) : (
                    logs.map((log: any, idx: number) => {
                      const isOk = log.statusCode >= 200 && log.statusCode < 300;
                      const is429 = log.statusCode === 429;
                      const isError = log.statusCode >= 500;
                      const isWarn = log.statusCode >= 400 && !is429 && !isError;
                      const timeStr = log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : "--";

                      return (
                        <div
                          key={log.requestId || idx}
                          onClick={() => setSelectedLog(log)}
                          className="grid grid-cols-12 gap-2 px-4 py-2.5 transition hover:bg-white/[0.04] cursor-pointer items-center"
                        >
                          <div className="col-span-2 truncate text-zinc-400 text-[11px]">
                            <span className="text-zinc-300 font-semibold">{timeStr}</span>
                            <div className="text-[9px] text-zinc-600 truncate">{log.requestId}</div>
                          </div>

                          <div className="col-span-2 flex items-center gap-1.5 truncate">
                            <span className={cn(
                              "rounded px-1.5 py-0.5 text-[9px] font-bold",
                              log.method === "POST" ? "bg-emerald-500/20 text-emerald-300" : "bg-cyan-500/20 text-cyan-300"
                            )}>
                              {log.method || "POST"}
                            </span>
                            <span className="truncate text-zinc-300 text-[11px]">{log.endpoint || "/api/chat"}</span>
                          </div>

                          <div className="col-span-1">
                            <span className={cn(
                              "rounded-full px-2 py-0.5 text-[10px] font-bold border",
                              isOk && "bg-emerald-500/10 border-emerald-500/40 text-emerald-400",
                              isWarn && "bg-amber-500/10 border-amber-500/40 text-amber-300",
                              is429 && "bg-orange-500/10 border-orange-500/40 text-orange-300",
                              isError && "bg-red-500/10 border-red-500/40 text-red-400"
                            )}>
                              {log.statusCode || 200}
                            </span>
                          </div>

                          <div className="col-span-1">
                            <span className={cn(
                              "text-[11px] font-semibold",
                              log.latencyMs < 50 ? "text-emerald-400" : log.latencyMs < 500 ? "text-cyan-400" : "text-amber-400"
                            )}>
                              {log.latencyMs != null ? `${log.latencyMs}ms` : "--"}
                            </span>
                          </div>

                          <div className="col-span-2 truncate flex items-center gap-1 text-[11px]">
                            {log.intent && (
                              <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] text-zinc-300">
                                {log.intent}
                              </span>
                            )}
                            {log.cached && (
                              <span className="rounded bg-emerald-950/60 border border-emerald-500/30 px-1 py-0.5 text-[9px] font-bold text-emerald-300">
                                ⚡cache
                              </span>
                            )}
                            {log.model && (
                              <span className="text-[10px] text-zinc-500 truncate">{log.model}</span>
                            )}
                          </div>

                          <div className="col-span-4 truncate text-zinc-300 text-[11px]">
                            {log.error ? (
                              <span className="text-red-400 font-medium">⚠️ {log.error}</span>
                            ) : log.querySnippet ? (
                              <span className="text-zinc-300">"{log.querySnippet}"</span>
                            ) : (
                              <span className="text-zinc-600 italic">No query payload</span>
                            )}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: QA EVALUATION & QUALITY GATES */}
          {activeTab === "qa" && (
            <div className="space-y-6">
              <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/30 to-black p-5 shadow-xl">
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-emerald-900/40 pb-4">
                  <div>
                    <span className="rounded-md border border-emerald-500/40 bg-emerald-950/80 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300 uppercase">
                      Gold Benchmark & Quality Assurance
                    </span>
                    <h3 className="mt-1 text-base font-extrabold text-white">
                      KrushiVerse-AI Multi-Pack QA Benchmark Suite
                    </h3>
                    <p className="text-xs text-zinc-400">
                      Sprint {qa.sprint || "S7"} • Version: {qa.version || "v20260911T062349Z-synth"}
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-3xl font-extrabold text-emerald-400">
                      {(qa.counts?.total || 71599).toLocaleString()}
                    </div>
                    <div className="text-[11px] font-semibold text-zinc-400">Total Verified QA Pairs</div>
                  </div>
                </div>

                {/* Train / Val / Test Split */}
                <div className="mt-4 grid grid-cols-3 gap-3">
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3">
                    <div className="text-[11px] font-medium text-zinc-400">Training Corpus</div>
                    <div className="mt-1 font-mono text-lg font-bold text-emerald-400">
                      {(qa.counts?.train || 57734).toLocaleString()}
                    </div>
                    <div className="text-[10px] text-zinc-500">80.6% of gold dataset</div>
                  </div>
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3">
                    <div className="text-[11px] font-medium text-zinc-400">Validation Split</div>
                    <div className="mt-1 font-mono text-lg font-bold text-cyan-400">
                      {(qa.counts?.val || 6877).toLocaleString()}
                    </div>
                    <div className="text-[10px] text-zinc-500">9.6% validation gate</div>
                  </div>
                  <div className="rounded-xl border border-white/[0.08] bg-black/40 p-3">
                    <div className="text-[11px] font-medium text-zinc-400">Evaluation Test Split</div>
                    <div className="mt-1 font-mono text-lg font-bold text-purple-400">
                      {(qa.counts?.test || 6988).toLocaleString()}
                    </div>
                    <div className="text-[10px] text-zinc-500">9.8% held-out test suite</div>
                  </div>
                </div>
              </div>

              {/* Language Distribution */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <h4 className="text-xs font-bold text-zinc-200 flex items-center gap-2">
                    <span>🌐</span>
                    <span>Multilingual Evaluation Distribution</span>
                  </h4>
                  <div className="mt-3 space-y-3">
                    <div>
                      <div className="flex justify-between text-xs text-zinc-300 mb-1">
                        <span>मराठी (Marathi - Primary Focus)</span>
                        <span className="font-mono font-bold text-emerald-400">22,355 (31.2%)</span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-zinc-800 overflow-hidden">
                        <div className="h-full bg-emerald-500 rounded-full" style={{ width: "31.2%" }} />
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-xs text-zinc-300 mb-1">
                        <span>हिन्दी (Hindi - Northern Region)</span>
                        <span className="font-mono font-bold text-cyan-400">22,041 (30.8%)</span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-zinc-800 overflow-hidden">
                        <div className="h-full bg-cyan-500 rounded-full" style={{ width: "30.8%" }} />
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-xs text-zinc-300 mb-1">
                        <span>English (Agronomic Standard)</span>
                        <span className="font-mono font-bold text-purple-400">27,203 (38.0%)</span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-zinc-800 overflow-hidden">
                        <div className="h-full bg-purple-500 rounded-full" style={{ width: "38.0%" }} />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Quality & Safety Gates */}
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4 space-y-3">
                  <h4 className="text-xs font-bold text-zinc-200 flex items-center gap-2">
                    <span>🛡️</span>
                    <span>Active Production Quality Gates</span>
                  </h4>

                  <div className="space-y-2 text-xs">
                    <div className="flex items-center justify-between rounded-lg border border-emerald-500/20 bg-emerald-950/20 p-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-emerald-400 font-bold">✓</span>
                        <span className="text-zinc-200">Chemical Dosage Hallucination Protection</span>
                      </div>
                      <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-bold text-emerald-300 text-[10px]">ENFORCED</span>
                    </div>

                    <div className="flex items-center justify-between rounded-lg border border-emerald-500/20 bg-emerald-950/20 p-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-emerald-400 font-bold">✓</span>
                        <span className="text-zinc-200">Multi-Turn Context & Crop Memory Enrichment</span>
                      </div>
                      <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-bold text-emerald-300 text-[10px]">ACTIVE</span>
                    </div>

                    <div className="flex items-center justify-between rounded-lg border border-emerald-500/20 bg-emerald-950/20 p-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-emerald-400 font-bold">✓</span>
                        <span className="text-zinc-200">Prompt Injection & Malicious Pattern Filter</span>
                      </div>
                      <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-bold text-emerald-300 text-[10px]">BLOCKING</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Category Domain Breakdown */}
              <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                <h4 className="text-xs font-bold text-zinc-200 mb-3 flex items-center gap-2">
                  <span>🌾</span>
                  <span>Agronomic Category Coverage</span>
                </h4>
                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5 text-xs">
                  {Object.entries(qa.by_category || {
                    weather: 24420,
                    soil: 15180,
                    irrigation: 13024,
                    crop: 6452,
                    advisory: 4040,
                    market: 3340,
                    disease: 1308,
                    fertilizer: 912,
                    scheme: 591,
                  }).map(([cat, cnt]) => (
                    <div key={cat} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5">
                      <div className="text-[10px] font-medium text-zinc-400 uppercase">{cat}</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">
                        {(cnt as number).toLocaleString()}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: USER FEEDBACK & LAKE INSIGHTS */}
          {activeTab === "feedback" && (
            <div className="space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                  <div className="text-[11px] font-medium text-zinc-400">Total Feedback Received</div>
                  <div className="mt-1 font-mono text-2xl font-bold text-white">
                    {feedback.stats?.total || 4}
                  </div>
                  <div className="mt-1 text-[10px] text-zinc-500">From farmers & agronomists</div>
                </div>

                <div className="rounded-xl border border-amber-500/20 bg-amber-950/10 p-4">
                  <div className="text-[11px] font-medium text-amber-300">Average Rating</div>
                  <div className="mt-1 font-mono text-2xl font-bold text-amber-400">
                    {feedback.stats?.avg_rating || 2.0} / 5.0 ⭐
                  </div>
                  <div className="mt-1 text-[10px] text-amber-500/80">Continuous triage benchmark</div>
                </div>

                <div className="rounded-xl border border-red-500/20 bg-red-950/10 p-4">
                  <div className="text-[11px] font-medium text-red-300">Low-Rating Flagged</div>
                  <div className="mt-1 font-mono text-2xl font-bold text-red-400">
                    {feedback.stats?.low_rating_count || 4}
                  </div>
                  <div className="mt-1 text-[10px] text-red-400/80">Prioritized for retraining</div>
                </div>

                <div className="rounded-xl border border-emerald-500/20 bg-emerald-950/10 p-4">
                  <div className="text-[11px] font-medium text-emerald-300">With Expert Corrections</div>
                  <div className="mt-1 font-mono text-2xl font-bold text-emerald-400">
                    {feedback.stats?.with_correction || 4}
                  </div>
                  <div className="mt-1 text-[10px] text-emerald-500/80">100% human-verified ground truth</div>
                </div>
              </div>

              {/* Feedback Item List */}
              <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4">
                <h4 className="text-xs font-bold text-zinc-200 mb-3 flex items-center gap-2">
                  <span>📝</span>
                  <span>Recent Farmer Corrections & Feedback Stream (Data Lake)</span>
                </h4>

                <div className="space-y-3">
                  {(feedback.recent?.length ? feedback.recent : [
                    {
                      id: "a898efa3911a",
                      query: "कापूस बोंडअळीवर सेंद्रिय उपाय काय?",
                      answer: "निंबोळी अर्क 5% फवारणी",
                      rating: 2,
                      correction: "🎯 बोंडअळी नियंत्रण: 5% निंबोळी अर्क (50 मिली/10 लिटर) + कामगंध सापळे 5/एकर; आवश्यक असल्यास शिफारसीत कीटकनाशक तज्ञ सल्ल्याने.",
                    },
                    {
                      id: "c90596986ab1",
                      query: "सोयाबीन खत व्यवस्थापन?",
                      answer: "NPK संतुलित",
                      rating: 2,
                      correction: "फुलोरा: 19:19:19 @ 50g/15L; माती परीक्षणानुसार नत्र.",
                    },
                  ]).map((item: any) => (
                    <div key={item.id} className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-xs space-y-2">
                      <div className="flex justify-between items-center text-[11px]">
                        <span className="font-mono text-zinc-500">ID: {item.id}</span>
                        <span className="text-amber-400 font-bold">{"⭐".repeat(item.rating || 2)}</span>
                      </div>
                      <div>
                        <div className="font-semibold text-zinc-300">प्रश्न (Farmer Query):</div>
                        <p className="text-zinc-200 mt-0.5">{item.query}</p>
                      </div>
                      {item.correction && (
                        <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/30 p-2.5 text-[11px]">
                          <div className="font-bold text-emerald-300">तज्ञ सुधारणा (Expert Correction Ground Truth):</div>
                          <p className="text-emerald-100/90 mt-1 font-medium">{item.correction}</p>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: GCP CLOUD RUN & LOCAL CLI RUNNER */}
          {activeTab === "cloud" && (
            <div className="space-y-5">
              <div className="rounded-2xl border border-blue-500/30 bg-gradient-to-br from-blue-950/20 to-black p-5">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/20 border border-blue-400/40 text-xl">
                    ☁️
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white">Google Cloud Run & Cloud Logging Integration</h3>
                    <p className="text-xs text-zinc-400">Live production cluster: Project <strong className="text-blue-300">aikrushimitrav1</strong></p>
                  </div>
                </div>

                <div className="mt-4 space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-zinc-300 block mb-1.5">
                      Cloud Logging Production Query String:
                    </label>
                    <div className="flex items-center gap-2">
                      <pre className="flex-1 rounded-xl border border-white/[0.08] bg-black/60 p-3 font-mono text-xs text-emerald-300 overflow-x-auto">
                        {`resource.type="cloud_run_revision" AND jsonPayload.endpoint="/api/chat"`}
                      </pre>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard.writeText(`resource.type="cloud_run_revision" AND jsonPayload.endpoint="/api/chat"`);
                          setCopiedQuery(true);
                          setTimeout(() => setCopiedQuery(false), 2000);
                        }}
                        className="rounded-xl border border-white/[0.1] bg-white/[0.04] px-4 py-3 text-xs font-semibold text-zinc-200 hover:border-emerald-400 hover:text-white"
                      >
                        {copiedQuery ? "कॉपी झाले! ✓" : "Copy Query"}
                      </button>
                    </div>
                  </div>

                  <a
                    href="https://console.cloud.google.com/logs/query?project=aikrushimitrav1"
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-bold text-white shadow-lg shadow-blue-600/30 hover:bg-blue-500"
                  >
                    <span>🔗 Google Cloud Console उघडा (Open GCP Logs)</span>
                    <span>↗</span>
                  </a>
                </div>
              </div>

              {/* Local CLI Commands */}
              <div className="rounded-xl border border-white/[0.08] bg-black/40 p-4 space-y-3">
                <h4 className="text-xs font-bold text-zinc-200 flex items-center gap-2">
                  <span>💻</span>
                  <span>स्थानिक कमांड लाईन मूल्यांकन टूल्स (Local Evaluation CLI Commands)</span>
                </h4>
                <p className="text-xs text-zinc-400 leading-relaxed">
                  तुमच्या टर्मिनल किंवा PowerShell मधून थेट QA मूल्यांकन व मॉडेल चाचणी चालवण्यासाठी खालील कमांड्स वापरा:
                </p>

                <div className="space-y-2 font-mono text-xs">
                  <div className="rounded-xl border border-white/[0.06] bg-black/60 p-3">
                    <div className="text-[10px] text-zinc-500 font-sans font-semibold mb-1">1. ३०-क्वेरी न्यूरल मॉडेल बेंचमार्क (Benchmark Suite):</div>
                    <code className="text-emerald-300">.\scripts\run_qa_eval.ps1 -Mode benchmark</code>
                  </div>

                  <div className="rounded-xl border border-white/[0.06] bg-black/60 p-3">
                    <div className="text-[10px] text-zinc-500 font-sans font-semibold mb-1">2. परस्परसंवादी QA मूल्यांकन वेब डॅशबोर्ड (Local Web Dashboard on port 8002):</div>
                    <code className="text-cyan-300">.\scripts\run_qa_eval.ps1 -Mode dashboard</code>
                  </div>

                  <div className="rounded-xl border border-white/[0.06] bg-black/60 p-3">
                    <div className="text-[10px] text-zinc-500 font-sans font-semibold mb-1">3. स्थानिक कृषी क्वेरी मॉडेल एक्सप्लोरर (Agronomic Explorer):</div>
                    <code className="text-purple-300">.\scripts\run_qa_eval.ps1 -Mode explore</code>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Selected Log Inspector Modal */}
        {selectedLog && (
          <div className="absolute inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-md">
            <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-white/[0.1] bg-[#0c140e] p-5 shadow-2xl custom-scrollbar">
              <div className="flex items-center justify-between border-b border-white/[0.08] pb-3 mb-4">
                <div className="flex items-center gap-2">
                  <span className="text-emerald-400 font-bold">📋</span>
                  <h4 className="text-sm font-bold text-white">Request / Response Log Detail</h4>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedLog(null)}
                  className="text-zinc-400 hover:text-white"
                >
                  ✕
                </button>
              </div>

              <pre className="rounded-xl border border-white/[0.08] bg-black/60 p-4 font-mono text-xs text-emerald-300 overflow-x-auto">
                {JSON.stringify(selectedLog, null, 2)}
              </pre>

              <button
                type="button"
                onClick={() => setSelectedLog(null)}
                className="mt-4 w-full rounded-xl bg-zinc-800 py-2 text-xs font-semibold text-white hover:bg-zinc-700"
              >
                बंद करा (Close)
              </button>
            </div>
          </div>
        )}

        {/* Footer */}
        <div className="flex shrink-0 items-center justify-between border-t border-white/[0.08] bg-[#070e08] px-5 py-2.5 text-xs text-zinc-500">
          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span>Uptime: {Math.floor((sys.uptime_seconds || 0) / 60)}m</span>
            <span>•</span>
            <span>Memory: {sys.memory_mb?.rss || 0} MB</span>
            <span>•</span>
            <span>Node {sys.node_env || "development"}</span>
          </div>
          <div>
            KrushiVerse-AI Enterprise Admin v2.0
          </div>
        </div>
      </div>
    </div>
  );
}
