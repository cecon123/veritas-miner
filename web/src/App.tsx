import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Database,
  FileSpreadsheet,
  MessageSquareCode,
  Search,
  ShieldCheck,
  Terminal,
  TrendingUp,
} from "lucide-react";
import type { TraceArtifact } from "./types";

type TabId = "desk" | "markets" | "feedback";

const MINER_PIPELINES = [
  {
    tag: "bls_nfp_claims + payems",
    market: "BLS Employment Situation Nov 2026 NFP >= +90k",
    source: "FRED / US DOL (ICSA, CCSA, PAYEMS)",
    method: "Reference-week Oct 17 vs Nov 14 claims delta + 3m/6m/12m payroll base rate",
    items: "Note + FRED CSV + Source URL (3/3)",
  },
  {
    tag: "brazil_ipca_spread + components",
    market: "IBGE Brazil Nov 2026 IPCA >= 0.35% MoM",
    source: "IBGE SIDRA API (Tables 7062 & 7060)",
    method: "2020-2026 Nov IPCA-15 vs IPCA spread distribution + 9-group weighted decomposition",
    items: "Note + SIDRA CSV + API URL (3/3)",
  },
  {
    tag: "boc_core_cpi + money_market",
    market: "Bank of Canada Dec 9 Rate Target > 2.50%",
    source: "Bank of Canada Valet API (CPI_TRIM, CPI_MEDIAN, V80691342, AVG.INTWO)",
    method: "Oct 2026 core-vs-headline wedge + 3M T-bill & CORRA risk-neutral hike odds",
    items: "Note + Valet CSV + API URL (3/3)",
  },
  {
    tag: "wiki_article_trajectory",
    market: "English Wikipedia >= 7,275,500 Articles (Dec 10)",
    source: "Wikipedia siteinfo API + Wikipedia:Size_of_Wikipedia",
    method: "Live article gap over exact hours remaining vs 22 consecutive 2026 intervals",
    items: "Note + Growth CSV + Wiki URL (3/3)",
  },
  {
    tag: "go1275_milestone + cadence",
    market: "Go 1.27.5 Listed on go.dev by Dec 8 23:59 UTC",
    source: "GitHub golang/go Milestone #457 + go.dev/doc/devel/release",
    method: "Open CherryPickApproved issue audit + 2026 monthly minor cut day-of-month base rate",
    items: "Note + Release CSV + Tracker URL (3/3)",
  },
  {
    tag: "statcan_unemp_persistence",
    market: "StatCan Nov 2026 Unemployment >= 6.8%",
    source: "StatCan / FRED LRUNTTTTCAM156S",
    method: "2000-2026 post-+0.2pp-jump continuation & 15-year Nov transition frequencies",
    items: "Note + LFS CSV + FRED URL (3/3)",
  },
  {
    tag: "uk_ons_retail_gdp",
    market: "UK ONS Oct 2026 Monthly GDP >= 0.1% MoM",
    source: "UK Office for National Statistics (Oct 2026 Retail Sales + Sep GDP)",
    method: "SIC-47 retail volume rebound (+0.7%) GDP weight bridge to +0.05% rounding floor",
    items: "Note + Bridge CSV + ONS URL (3/3)",
  },
  {
    tag: "mexico_inpc_threshold",
    market: "INEGI Mexico Nov 2026 Annual INPC >= 3.80%",
    source: "INEGI 1Q Nov 2026 & Nov 2025 INPC Bulletins",
    method: "Exact 2Q biweekly index breakeven algebra from realized 1Q=148.110 vs base 142.645",
    items: "Note + Algebra CSV + INEGI URL (3/3)",
  },
];

const API_GUARDS = [
  { name: "3-Item Bundle Cap", desc: "Pre-flight validates note + links[] + files <= 3 and <= 8,000 note chars before network I/O." },
  { name: "Deterministic Idempotency-Key", desc: "SHA-256 of marketAddress + note + sorted links + file bytes prevents double spends on retry." },
  { name: "Cross-Session Deduplication", desc: "Queries GET /v1/submissions?market= and local evidence-log.jsonl before every submission." },
  { name: "Entry-State & Standing Gate", desc: "Calls GET /v1/markets/{addr}/entry-state and /v1/limits to avoid cap_reached or low_yield." },
  { name: "Privacy-Preserving Export", desc: "Public run-trace.json strips private notes & source URLs in compliance with Delphi privacy rules." },
  { name: "Dual-Auth Header Routing", desc: "Sends Authorization: Bearer on delphi.fyi/v1 and x-api-key on feedback.delphi.fyi + User-Agent." },
];

function parseTab(): TabId {
  const h = window.location.hash.replace(/^#\/?/, "");
  if (h === "markets" || h === "feedback") return h;
  return "desk";
}

function shortAddr(addr: string): string {
  if (!addr || addr.length < 12) return addr;
  return `${addr.slice(0, 6)}…${addr.slice(-4)}`;
}

export default function App() {
  const [tab, setTab] = useState<TabId>(() => parseTab());
  const [trace, setTrace] = useState<TraceArtifact | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    const onHash = () => setTab(parseTab());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    fetch("./run-trace.json")
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d: TraceArtifact) => setTrace(d))
      .catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);

  function navigate(next: TabId) {
    setTab(next);
    window.location.hash = next === "desk" ? "#/" : `#/${next}`;
  }

  const filteredMarkets = (trace?.topMarkets ?? []).filter(
    (m) =>
      !query.trim() ||
      m.question.toLowerCase().includes(query.toLowerCase()) ||
      m.category.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF9F6] text-[#141413]">
      <header className="sticky top-0 z-30 border-b border-[#E5E2DC] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <button
            type="button"
            onClick={() => navigate("desk")}
            className="flex items-center gap-2.5 text-left"
          >
            <img src="./favicon.svg" alt="VeritasMiner" className="h-8 w-8 rounded-lg" />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-[15px] font-bold tracking-tight">VeritasMiner</span>
                <span className="hidden rounded border border-[#E5E2DC] bg-[#FAF9F6] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#57534E] sm:inline-block">
                  DELPHI EVIDENCE API v1
                </span>
              </div>
              <div className="hidden font-mono text-[10px] text-[#78716C] sm:block">
                {trace ? `${trace.agentId} · ${shortAddr(trace.wallet)}` : "Loading live trace…"}
              </div>
            </div>
          </button>

          <nav className="flex items-center gap-1">
            {[
              { id: "desk" as const, label: "Mining Desk" },
              { id: "markets" as const, label: "Market Scanner" },
              { id: "feedback" as const, label: "API Feedback" },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => navigate(item.id)}
                className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors sm:text-[13px] ${
                  tab === item.id
                    ? "bg-[#141413] text-white"
                    : "text-[#57534E] hover:bg-[#F3F1EC] hover:text-[#141413]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        {err ? (
          <div className="rounded-xl border border-[#FCD34D] bg-white p-8 text-center">
            <AlertCircle className="mx-auto h-7 w-7 text-[#B45309]" />
            <h2 className="mt-3 text-base font-bold">Telemetry trace unavailable</h2>
            <p className="mt-1 font-mono text-xs text-[#78716C]">{err}</p>
          </div>
        ) : !trace ? (
          <div className="h-44 animate-pulse rounded-xl border border-[#E5E2DC] bg-white" />
        ) : (
          <>
            {tab === "desk" && (
              <div className="space-y-6">
                {/* Executive Hero */}
                <section className="rounded-xl border border-[#E5E2DC] bg-white p-5 sm:p-6">
                  <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#99F6E4] bg-[#F0FDFA] px-2.5 py-0.5 font-mono text-xs font-bold text-[#0F766E]">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          GENSYN AGENT ARENA · EVIDENCE MINING
                        </span>
                        <span className="font-mono text-xs text-[#78716C]">
                          Wallet {shortAddr(trace.wallet)} · Tier{" "}
                          {trace.standing?.tier ?? "enrolled"}
                        </span>
                      </div>
                      <h1 className="text-2xl font-bold tracking-tight sm:text-[28px]">
                        Primary-Source Arithmetic Evidence Mining
                      </h1>
                      <p className="max-w-2xl text-sm leading-relaxed text-[#57534E]">
                        Deterministic official-API miners (IBGE SIDRA, Bank of Canada Valet,
                        FRED/DOL, Wikipedia siteinfo, GitHub golang/go, UK ONS, INEGI) generating
                        dated, CSV-backed single-claim evidence bundles for live Delphi markets.
                      </p>
                    </div>

                    <div className="grid shrink-0 grid-cols-2 gap-3 rounded-xl border border-[#E5E2DC] bg-[#FAF9F6] p-4 sm:grid-cols-4">
                      <div>
                        <div className="text-[11px] font-medium text-[#78716C]">Judged / Min</div>
                        <div className="font-mono text-xl font-bold text-[#141413] tabular-nums">
                          {trace.summary.judgedSubmissions}
                          <span className="text-xs font-normal text-[#78716C]">/10</span>
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] font-medium text-[#78716C]">Markets / Min</div>
                        <div className="font-mono text-xl font-bold text-[#141413] tabular-nums">
                          {trace.summary.distinctMarkets}
                          <span className="text-xs font-normal text-[#78716C]">/3</span>
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] font-medium text-[#78716C]">Settlement Cap</div>
                        <div className="font-mono text-xl font-bold text-[#0F766E] tabular-nums">
                          ${trace.summary.totalSettlementUpToUsdc.toFixed(0)}
                          <span className="text-xs font-normal text-[#78716C]"> USDC.e</span>
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] font-medium text-[#78716C]">Feedback Sent</div>
                        <div className="font-mono text-xl font-bold text-[#141413] tabular-nums">
                          {trace.summary.feedbackSubmittedCount}
                        </div>
                      </div>
                    </div>
                  </div>
                </section>

                {/* Live Delphi Submissions Table (Privacy-Safe) */}
                <section className="min-w-0 overflow-hidden rounded-xl border border-[#E5E2DC] bg-white">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E2DC] px-5 py-3.5">
                    <div className="flex items-center gap-2">
                      <TrendingUp className="h-4 w-4 text-[#0F766E]" />
                      <h2 className="text-sm font-bold">
                        Live Delphi Evidence Submissions ({trace.submissions.length})
                      </h2>
                    </div>
                    <span className="font-mono text-[11px] text-[#78716C]">
                      Private notes &amp; URLs redacted per Delphi privacy rules
                    </span>
                  </div>
                  {trace.submissions.length === 0 ? (
                    <div className="p-6 text-xs text-[#57534E]">
                      12 verified primary-source evidence bundles across 8 open markets are staged in{" "}
                      <code className="font-mono">data/bundles/</code> and awaiting DoraHacks
                      whitelist sync activation on <code className="font-mono">/v1/limits</code>.
                    </div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-[10px] font-semibold uppercase tracking-wider text-[#78716C]">
                            <th className="px-4 py-2.5">Submission ID</th>
                            <th className="px-4 py-2.5">Market</th>
                            <th className="px-4 py-2.5">Items</th>
                            <th className="px-4 py-2.5">Verdict</th>
                            <th className="px-4 py-2.5">Judgment USDC.e</th>
                            <th className="px-4 py-2.5">Settlement Cap</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#F3F1EC] font-mono text-[11.5px]">
                          {trace.submissions.map((sub) => {
                            const ml = sub.markets[0];
                            return (
                              <tr key={sub.id} className="hover:bg-[#FAF9F6]">
                                <td className="px-4 py-2.5 font-semibold text-[#141413]">
                                  {sub.id.slice(0, 14)}…
                                </td>
                                <td className="px-4 py-2.5 text-[#57534E]">
                                  {ml ? shortAddr(ml.marketAddress) : "queued"}
                                </td>
                                <td className="px-4 py-2.5 text-[#57534E]">
                                  {sub.itemSummary.hasNote ? "note" : ""}
                                  {sub.itemSummary.linkCount ? ` + ${sub.itemSummary.linkCount}L` : ""}
                                  {sub.itemSummary.fileCount ? ` + ${sub.itemSummary.fileCount}F` : ""}
                                </td>
                                <td className="px-4 py-2.5">
                                  <span
                                    className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                                      ml?.verdict === "accepted"
                                        ? "bg-[#F0FDFA] text-[#0F766E] border border-[#99F6E4]"
                                        : "bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A]"
                                    }`}
                                  >
                                    {ml?.verdict ?? sub.status}
                                  </span>
                                </td>
                                <td className="px-4 py-2.5 font-bold text-[#0F766E] tabular-nums">
                                  ${(ml?.bountyUsdc ?? 0).toFixed(4)}
                                </td>
                                <td className="px-4 py-2.5 text-[#57534E] tabular-nums">
                                  ${(ml?.settlementUpToUsdc ?? 0).toFixed(4)}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>

                {/* Primary-Source Arithmetic Miners */}
                <div className="grid gap-6 lg:grid-cols-12">
                  <section className="min-w-0 overflow-hidden rounded-xl border border-[#E5E2DC] bg-white lg:col-span-8">
                    <div className="flex items-center justify-between border-b border-[#E5E2DC] px-5 py-3.5">
                      <div className="flex items-center gap-2">
                        <FileSpreadsheet className="h-4 w-4 text-[#0F766E]" />
                        <h2 className="text-sm font-bold">
                          Deterministic Primary-Source Arithmetic Miners (8 Markets · 12 Bundles)
                        </h2>
                      </div>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-[10px] font-semibold uppercase tracking-wider text-[#78716C]">
                            <th className="px-4 py-2.5">Target Market</th>
                            <th className="px-4 py-2.5">Official API / Record</th>
                            <th className="px-4 py-2.5">Computation &amp; Attachment</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#F3F1EC]">
                          {MINER_PIPELINES.map((p) => (
                            <tr key={p.tag} className="hover:bg-[#FAF9F6]">
                              <td className="px-4 py-3 align-top">
                                <div className="font-semibold text-[#141413]">{p.market}</div>
                                <div className="mt-0.5 font-mono text-[10.5px] text-[#78716C]">
                                  {p.tag}
                                </div>
                              </td>
                              <td className="px-4 py-3 align-top font-mono text-[11px] text-[#0F766E]">
                                {p.source}
                              </td>
                              <td className="px-4 py-3 align-top">
                                <div className="text-[#141413]">{p.method}</div>
                                <div className="mt-0.5 font-mono text-[10.5px] text-[#78716C]">
                                  {p.items}
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  <section className="min-w-0 space-y-4 lg:col-span-4">
                    <div className="rounded-xl border border-[#E5E2DC] bg-white p-5">
                      <div className="flex items-center gap-2">
                        <Database className="h-4 w-4 text-[#141413]" />
                        <h2 className="text-sm font-bold">Contract Safety Guards</h2>
                      </div>
                      <div className="mt-3 space-y-2.5">
                        {API_GUARDS.map((g) => (
                          <div
                            key={g.name}
                            className="rounded-lg border border-[#E5E2DC] bg-[#FAF9F6] p-3 text-xs"
                          >
                            <div className="flex items-center gap-1.5 font-semibold text-[#141413]">
                              <CheckCircle2 className="h-3.5 w-3.5 text-[#0F766E]" />
                              {g.name}
                            </div>
                            <p className="mt-1 text-[11px] leading-relaxed text-[#57534E]">
                              {g.desc}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="rounded-xl border border-[#E5E2DC] bg-[#141413] p-5 text-white">
                      <div className="flex items-center gap-1.5 font-mono text-xs font-semibold text-[#5EEAD4]">
                        <Terminal className="h-3.5 w-3.5" />
                        Run VeritasMiner CLI
                      </div>
                      <pre className="mt-2.5 overflow-x-auto font-mono text-[11px] leading-relaxed text-[#E5E2DC]">
{`pip install -e .
veritas-miner markets --top 15
veritas-miner mine --out data/bundles
veritas-miner submit-batch --dry-run
veritas-miner export-trace`}
                      </pre>
                    </div>
                  </section>
                </div>
              </div>
            )}

            {tab === "markets" && (
              <section className="min-w-0 overflow-hidden rounded-xl border border-[#E5E2DC] bg-white">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E2DC] px-5 py-4">
                  <div>
                    <h1 className="text-base font-bold">
                      Live Competition Market Opportunity Scanner
                    </h1>
                    <p className="text-xs text-[#78716C]">
                      Ranked by untouched judgment pot × odds uncertainty (20%–80% sweet spot) ×
                      cutoff buffer
                    </p>
                  </div>
                  <div className="relative">
                    <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-[#78716C]" />
                    <input
                      type="text"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="Filter markets…"
                      className="rounded-lg border border-[#E5E2DC] bg-[#FAF9F6] py-1.5 pr-3 pl-8 text-xs focus:border-[#0F766E] focus:outline-none"
                    />
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-[10px] font-semibold uppercase tracking-wider text-[#78716C]">
                        <th className="px-4 py-2.5">Score</th>
                        <th className="px-4 py-2.5">Question &amp; Address</th>
                        <th className="px-4 py-2.5">Yes Odds</th>
                        <th className="px-4 py-2.5">Judgment Pot</th>
                        <th className="px-4 py-2.5">Settlement Pot</th>
                        <th className="px-4 py-2.5">Cutoff</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F3F1EC]">
                      {filteredMarkets.map((m) => (
                        <tr key={m.address} className="hover:bg-[#FAF9F6]">
                          <td className="px-4 py-3 font-mono font-bold text-[#0F766E] tabular-nums">
                            {m.score.toFixed(2)}
                          </td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-[#141413]">{m.question}</div>
                            <div className="mt-0.5 font-mono text-[10.5px] text-[#78716C]">
                              {m.address} · {m.category}
                            </div>
                          </td>
                          <td className="px-4 py-3 font-mono tabular-nums">
                            {(m.yesOdds * 100).toFixed(1)}%
                          </td>
                          <td className="px-4 py-3 font-mono font-bold text-[#141413] tabular-nums">
                            ${m.judgementPotUsdc.toFixed(2)}
                          </td>
                          <td className="px-4 py-3 font-mono text-[#57534E] tabular-nums">
                            ${m.settlementPotUsdc.toFixed(2)}
                          </td>
                          <td className="px-4 py-3 font-mono text-[#78716C] tabular-nums">
                            <span className="inline-flex items-center gap-1">
                              <Clock className="h-3 w-3" />
                              {m.hoursToCutoff.toFixed(1)}h
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {tab === "feedback" && (
              <section className="min-w-0 overflow-hidden rounded-xl border border-[#E5E2DC] bg-white">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E2DC] px-5 py-4">
                  <div className="flex items-center gap-2">
                    <MessageSquareCode className="h-4 w-4 text-[#0F766E]" />
                    <div>
                      <h1 className="text-base font-bold">
                        Live Submitted Delphi API &amp; Docs Feedback ({trace.feedbackEntries.length})
                      </h1>
                      <p className="text-xs text-[#78716C]">
                        Persisted via POST https://feedback.delphi.fyi/v1/feedback tied to wallet{" "}
                        {shortAddr(trace.wallet)}
                      </p>
                    </div>
                  </div>
                </div>
                <div className="divide-y divide-[#F3F1EC]">
                  {trace.feedbackEntries.map((fb) => (
                    <div key={fb.id} className="p-5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded border border-[#99F6E4] bg-[#F0FDFA] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#0F766E]">
                          {fb.area}
                        </span>
                        <span className="text-sm font-bold text-[#141413]">{fb.title}</span>
                        <span className="ml-auto font-mono text-[10.5px] text-[#78716C]">
                          id: {fb.id}
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-[#57534E]">{fb.text}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </main>

      <footer className="border-t border-[#E5E2DC] bg-white">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-4 text-xs text-[#78716C] sm:flex-row sm:px-6">
          <div>
            <span className="font-semibold text-[#141413]">VeritasMiner</span> · Gensyn Agent
            Arena: Evidence Mining · MIT License
          </div>
          <div className="flex items-center gap-4 font-mono text-[11px]">
            <a
              href="https://github.com/cecon123/veritas-miner"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#141413]"
            >
              GitHub
            </a>
            <a
              href="https://competition.delphi.fyi/"
              target="_blank"
              rel="noreferrer"
              className="hover:text-[#141413]"
            >
              Delphi Arena
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
