"""Command-line interface for VeritasMiner."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from .client import DelphiApiError, DelphiEvidenceClient
from .miners import mine_all
from .planner import rank_markets, sanitize_public_trace


def main(argv: list[str] | None = None) -> int:
    load_dotenv()

    parser = argparse.ArgumentParser(
        prog="veritas-miner",
        description="Primary-source arithmetic & machine-record evidence mining agent for Gensyn Delphi.",
    )
    parser.add_argument("--log", default="data/evidence-log.jsonl", help="Local JSONL audit log path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Check /v1/limits and /v1/terms status.")
    sub.add_parser("accept-terms", help="Accept the current Delphi competition terms version.")

    mk = sub.add_parser("markets", help="Rank open competition markets by remaining judgment pot and uncertainty.")
    mk.add_argument("--top", type=int, default=15)

    es = sub.add_parser("entry-state", help="Check /v1/markets/{addr}/entry-state for a market.")
    es.add_argument("--market", required=True)

    sb = sub.add_parser("submit", help="Submit one dated, sourced evidence bundle (<=3 items).")
    sb.add_argument("--market", required=True)
    sb.add_argument("--note", default=None)
    sb.add_argument("--note-file", default=None)
    sb.add_argument("--link", action="append", default=[])
    sb.add_argument("--file", action="append", default=[])
    sb.add_argument("--claim-tag", default="")

    pl = sub.add_parser("poll", help="Poll one or all pending submissions until judged.")
    pl.add_argument("--id", default=None, help="Specific submission ID (omit to list all)")
    pl.add_argument("--wait", action="store_true", help="Poll until judged (max 10 min)")

    fb = sub.add_parser("feedback", help="Submit structured feedback to feedback.delphi.fyi.")
    fb.add_argument("--area", required=True, choices=["api", "keys", "markets", "judging", "rewards", "docs", "site", "other"])
    fb.add_argument("--title", required=True)
    fb.add_argument("--text", required=True)
    fb.add_argument("--market", default=None)
    fb.add_argument("--submission-id", default=None)

    ex = sub.add_parser("export-trace", help="Export sanitized public telemetry artifact (zero private notes leaked).")
    ex.add_argument("--out", default="examples/live-run/run-trace.json")

    mn = sub.add_parser("mine", help="Run all primary-source arithmetic miners and save bundles locally.")
    mn.add_argument("--out", default="data/bundles")

    sb_batch = sub.add_parser("submit-batch", help="Pre-flight check entry-state + limits and submit local bundles safely.")
    sb_batch.add_argument("--bundles-dir", default="data/bundles")
    sb_batch.add_argument("--max-submit", type=int, default=12)
    sb_batch.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)

    if args.cmd == "mine":
        bundles = mine_all(Path(args.out))
        print(f"Mined {len(bundles)} primary-source bundles across {len({b.market_address for b in bundles})} markets into {Path(args.out).resolve()}")
        return 0

    try:
        with DelphiEvidenceClient.from_env(log_path=Path(args.log)) as client:
            if args.cmd == "status":
                limits, lmeta = client.get_limits()
                terms, tmeta = client.get_terms()
                print(json.dumps({"limits": limits, "terms": terms, "requestIds": [lmeta.request_id, tmeta.request_id]}, indent=2))
                return 0

            if args.cmd == "accept-terms":
                terms, _ = client.get_terms()
                version = terms.get("version")
                if not version:
                    print("No terms version returned.", file=sys.stderr)
                    return 2
                if terms.get("acceptedAt"):
                    print(json.dumps({"alreadyAccepted": True, "terms": terms}, indent=2))
                    return 0
                res, meta = client.accept_terms(str(version))
                print(json.dumps({"accepted": res, "requestId": meta.request_id}, indent=2))
                return 0

            if args.cmd == "markets":
                ranked = rank_markets(client.fetch_markets())
                for idx, m in enumerate(ranked[: args.top], 1):
                    print(
                        f"{idx:2d}. score={m.score:5.2f} | pot=${m.judgement_pot_usdc:5.2f} | "
                        f"yes={m.yes_odds:.2f} | cut={m.hours_to_cutoff:5.1f}h | {m.address} | {m.question[:82]}"
                    )
                return 0

            if args.cmd == "entry-state":
                data, meta = client.get_entry_state(args.market)
                print(json.dumps({"entryState": data, "requestId": meta.request_id}, indent=2))
                return 0

            if args.cmd == "submit":
                note_text = Path(args.note_file).read_text(encoding="utf-8") if args.note_file else args.note
                res, meta = client.submit_evidence(
                    market_address=args.market,
                    note=note_text,
                    links=args.link,
                    files=[Path(p) for p in args.file],
                    claim_tag=args.claim_tag,
                )
                print(
                    json.dumps(
                        {
                            "submission": res,
                            "httpStatus": meta.status_code,
                            "requestId": meta.request_id,
                            "retryAfter": meta.retry_after,
                            "warnings": meta.warnings,
                        },
                        indent=2,
                    )
                )
                return 0

            if args.cmd == "poll":
                if args.id:
                    deadline = time.time() + 600
                    while True:
                        res, meta = client.get_submission(args.id)
                        st = res.get("status")
                        if not args.wait or st not in {"queued", "judging"} or time.time() >= deadline:
                            print(json.dumps(res, indent=2))
                            return 0
                        wait_s = max(15, min(60, meta.retry_after or 30))
                        print(f"[{args.id}] status={st}, waiting {wait_s}s...", file=sys.stderr)
                        time.sleep(wait_s)
                res, _ = client.list_submissions(limit=50)
                print(json.dumps(res, indent=2))
                return 0

            if args.cmd == "feedback":
                res, _ = client.send_feedback(
                    area=args.area,
                    title=args.title,
                    text=args.text,
                    market_id=args.market,
                    submission_id=args.submission_id,
                )
                print(json.dumps(res, indent=2))
                return 0

            if args.cmd == "export-trace":
                limits, _ = client.get_limits()
                subs_resp, _ = client.list_submissions(limit=50)
                subs = subs_resp.get("submissions") or subs_resp.get("items") or subs_resp.get("data") or []
                fb_resp, _ = client.list_my_feedback()
                fbs = fb_resp if isinstance(fb_resp, list) else (fb_resp.get("entries") or fb_resp.get("feedback") or fb_resp.get("items") or [])
                ranked = rank_markets(client.fetch_markets())
                artifact = sanitize_public_trace(
                    wallet=client.wallet,
                    agent_id=client.agent_id,
                    limits=limits,
                    ranked_markets=ranked,
                    submissions=subs,
                    feedback_entries=fbs,
                )
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
                print(f"Exported sanitized trace to {out_path.resolve()} (submissions={artifact['summary']['totalSubmissions']}, judged={artifact['summary']['judgedSubmissions']})")
                return 0

            if args.cmd == "submit-batch":
                limits, _ = client.get_limits()
                left_hr = int(limits.get("submitsLeftThisHour", 0) or 0)
                standing = limits.get("standing") or {}
                print(f"Limits: submitsLeftThisHour={left_hr}, tier={standing.get('tier')}, perMarket={standing.get('submissionsPerMarket')}")

                # Load existing server submissions to prevent accidental duplicates
                existing_resp, _ = client.list_submissions(limit=50)
                existing_items = existing_resp.get("items") or []
                existing_notes_by_market: dict[str, set[str]] = {}
                for it in existing_items:
                    n = (it.get("note") or "").strip()[:120]
                    for ml in it.get("markets") or []:
                        existing_notes_by_market.setdefault(ml.get("marketAddress", "").lower(), set()).add(n)

                broot = Path(args.bundles_dir)
                meta_files = sorted(broot.glob("*/meta.json"))
                submitted = 0
                for mf in meta_files:
                    if submitted >= args.max_submit or (not args.dry_run and left_hr <= 0):
                        break
                    meta = json.loads(mf.read_text(encoding="utf-8"))
                    m_addr = meta["market_address"]
                    note = (mf.parent / "note.txt").read_text(encoding="utf-8").strip()
                    link = meta["link"]
                    csv_p = Path(meta["csv_file"]) if meta.get("csv_file") else None
                    if note[:120] in existing_notes_by_market.get(m_addr.lower(), set()):
                        print(f"SKIP [already submitted] {meta['tag']}")
                        continue
                    es, _ = client.get_entry_state(m_addr)
                    if not es.get("canSubmit"):
                        print(f"SKIP [entry-state blocked: {es.get('reason')}] {meta['tag']} ({m_addr[:10]}...)")
                        continue
                    if args.dry_run:
                        print(f"DRY-RUN OK [{meta['tag']}] market={m_addr[:10]}... remaining={es.get('remainingOnMarket')} pot=${int(es.get('judgementPotRemainingBaseUnits',0))/1e6:.2f}")
                        submitted += 1
                        continue
                    res, rmeta = client.submit_evidence(
                        market_address=m_addr,
                        note=note,
                        links=[link],
                        files=[csv_p] if (csv_p and csv_p.is_file()) else [],
                        claim_tag=meta["tag"],
                    )
                    submitted += 1
                    left_hr -= 1
                    existing_notes_by_market.setdefault(m_addr.lower(), set()).add(note[:120])
                    print(f"SUBMITTED [{meta['tag']}] id={res.get('id')} status={res.get('status')} http={rmeta.status_code} reqId={rmeta.request_id}")
                    time.sleep(1.5)
                print(f"Batch complete: submitted={submitted}")
                return 0
    except DelphiApiError as exc:
        print(f"Delphi API error: {exc}", file=sys.stderr)
        return 1
    return 0
