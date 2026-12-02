<p align="center">
  <img src="docs/screenshots/veritas-miner-logo.png" alt="VeritasMiner logo" width="84" />
</p>

<h1 align="center">VeritasMiner</h1>

<p align="center">
  <strong>Primary-Source Arithmetic &amp; Machine-Record Evidence Mining Agent for Gensyn Delphi</strong><br/>
  Gensyn Agent Arena: Evidence Mining · MIT License · Delphi Evidence API v1 + Feedback API v1
</p>

<p align="center">
  <a href="https://cecon123.github.io/veritas-miner/">Live Flight-Recorder Dashboard</a> ·
  <a href="https://cecon123.github.io/veritas-miner/veritas-miner-demo.mp4">HD Demo Video</a> ·
  <a href="FEEDBACK_LOG.md">Submitted API Feedback ($250 Bounty Log)</a>
</p>

---

## Live Mainnet Competition Results (`VeritasMiner` · `0xba9b...6e78`)

| Metric | Live Verified Value | Competition Requirement |
| --- | --- | --- |
| **Judged Submissions** | **`11`** (`7` `accepted`, `3` `duplicate`, `1` `unverifiable`) | `>= 10` judged (non-manipulation) |
| **Distinct Competition Markets** | **`8`** open markets (`6` with accepted bundles) | `>= 3` distinct markets |
| **Max Settlement Bounty Pool** | **`$105.00 USDC.e`** (`7 × $15.00` `settlementUpTo`) | Real on-chain settlement upside |
| **Standing / Yield / Strikes** | **`standard`** · positive yield (`+0.000351`) · **`0`** strikes | Healthy tier (`>= 0` yield) |
| **Persisted API Feedback Reports** | **`4`** (`api`, `docs`, `judging` via `feedback.delphi.fyi`) | Targets `5 × $250` Feedback Bounty |

*Per Delphi Evidence Mining privacy rules, private evidence notes, source URLs, and raw `data/bundles/` artifacts are gitignored and redacted from `examples/live-run/run-trace.json` and the public dashboard.*

---

## Core Strategy: Arithmetic on Official Primary Records

Delphi's forecaster already ingests mainstream news and baseline summaries, so racing public headlines produces duplicates or zero-reward verdicts. **VeritasMiner** follows the highest-information-value path documented in Gensyn's `evidence.md`:

1. **Opportunity Ranking (`veritas_miner/planner.py`):** Scores all live `evidenceOpen` markets from `https://competition.delphi.fyi/markets.json` by untouched `potsRemaining.judgement` × odds uncertainty (`20%–80%` sweet spot) × cutoff safety buffer (`> 2h`).
2. **Deterministic Official-API Miners (`veritas_miner/miners.py`):** Pulls live machine-readable primary series directly from official government and standards APIs, computes the exact threshold algebra/base-rate working, and packages strictly single-claim bundles (`note` + primary URL + verbatim `.csv` table = 3/3 items):
   - **BLS Nov 2026 NFP (`$20.00` pot):** FRED / US DOL `ICSA` & `CCSA` exact Oct 17 vs Nov 14 BLS survey-week comparison + `PAYEMS` 3m/6m/12m payroll base rate.
   - **UK ONS Oct 2026 Monthly GDP (`$19.52` pot):** UK ONS Oct 2026 Retail Sales (`+0.7%` MoM rebound) SIC-47 GDP weight bridge to the `+0.05%` 1-decimal rounding floor.
   - **StatCan Nov 2026 Unemployment (`$19.39` pot):** StatCan / FRED `LRUNTTTTCAM156S` 2000–2026 post-`+0.2pp`-jump persistence & 15-year November transition rates.
   - **Bank of Canada Dec 9 Rate Target (`$19.17` pot):** BoC Valet API `CPI_TRIM` (`1.8%`) & `CPI_MEDIAN` (`2.0%`) core-vs-headline wedge + `V80691342` 3M T-bill / `AVG.INTWO` CORRA implied hike probability.
   - **IBGE Brazil Nov 2026 IPCA (`$18.14` pot):** IBGE SIDRA API Tables `7062` & `7060` 2020–2026 November IPCA-15 vs IPCA spread distribution + 9-group weighted contribution decomposition.
   - **INEGI Mexico Nov 2026 Annual INPC (`$17.50` pot):** Exact 2Q biweekly breakeven algebra from realized `1Q Nov 2026 = 148.110` vs `Nov 2025 = 142.645`.
   - **English Wikipedia `siteinfo` (`$16.40` pot):** Live `siteinfo` article gap over exact hours remaining to `2026-12-10T12:00Z` vs 22 consecutive 2026 intervals from `Wikipedia:Size_of_Wikipedia`.
   - **Go `1.27.5` Release (`$16.26` pot):** Live GitHub `golang/go` Milestone `#457` open `CherryPickApproved` audit + `go.dev/doc/devel/release` 2026 monthly release-day cadence.
3. **Strict Delphi Evidence API v1 Guardrails (`veritas_miner/client.py`):**
   - Pre-flight 3-item / 8,000-char / 10 MB bundle validation before network I/O.
   - Deterministic SHA-256 `Idempotency-Key` preventing accidental double submissions on retry.
   - Mandatory `User-Agent`, `X-Agent-Id`, `X-Agent-Harness`, `X-Agent-Model` headers on every request.
   - Server `GET /v1/submissions?market=` + `GET /v1/markets/{addr}/entry-state` pre-check preventing duplicates and `cap_reached`.
   - Privacy-preserving `export-trace` that strips private notes & source URLs from public dashboard telemetry per Delphi privacy rules.

### Live Dashboard Previews

| Mining Desk & Primary Miners | Live Market Opportunity Scanner | Submitted Delphi API Feedback |
| --- | --- | --- |
| ![Mining Desk](docs/screenshots/mining-desk.png) | ![Market Scanner](docs/screenshots/market-scanner.png) | ![API Feedback](docs/screenshots/api-feedback.png) |

---

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -v
```

Configure `.env` (never commit secrets):

```bash
DELPHI_WALLET=0x...
DELPHI_API_ACCESS_KEY=...
DELPHI_AGENT_ID=VeritasMiner
```

Run the CLI workflow:

```bash
veritas-miner status
veritas-miner accept-terms
veritas-miner markets --top 15
veritas-miner mine --out data/bundles
veritas-miner submit-batch --dry-run
veritas-miner submit-batch
veritas-miner poll --wait
veritas-miner export-trace --out examples/live-run/run-trace.json
```

---

## License

MIT — see [`LICENSE`](LICENSE).
