"""Market selection & opportunity ranking for Delphi Evidence Mining."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class RankedMarket:
    address: str
    question: str
    category: str
    judgement_pot_usdc: float
    settlement_pot_usdc: float
    yes_odds: float
    hours_to_cutoff: float
    score: float
    data_sources: list[str]


def rank_markets(
    markets: list[dict[str, Any]],
    *,
    now_utc: datetime | None = None,
    min_hours_left: float = 2.0,
) -> list[RankedMarket]:
    """Rank open competition markets by untouched judgment pot, odds uncertainty, and cutoff buffer."""

    now = now_utc or datetime.now(timezone.utc)
    ranked: list[RankedMarket] = []

    for m in markets:
        if not m.get("evidenceOpen"):
            continue
        cutoff_raw = m.get("evidenceCutoffAt") or m.get("evidenceCutoff")
        if not cutoff_raw:
            continue
        cutoff_dt = datetime.fromisoformat(str(cutoff_raw).replace("Z", "+00:00"))
        hours_left = (cutoff_dt - now).total_seconds() / 3600.0
        if hours_left < min_hours_left:
            continue

        pots_rem = m.get("potsRemaining") or {}
        j_usdc = int(pots_rem.get("judgement", 0)) / 1e6
        s_usdc = int(pots_rem.get("settlement", 0)) / 1e6
        yes_odds = float((m.get("odds") or {}).get("yes", 0.5))

        # Maximize information value: highest near 50/50 uncertainty, penalized outside [0.20, 0.80]
        uncertainty = 1.0 - abs(yes_odds - 0.5) * 2.0
        sweet_spot_bonus = 1.15 if 0.20 <= yes_odds <= 0.80 else 0.65
        # Prefer untouched judgment pots + strong uncertainty
        score = round(j_usdc * (0.45 + 0.55 * uncertainty) * sweet_spot_bonus, 3)

        ranked.append(
            RankedMarket(
                address=str(m.get("address") or ""),
                question=str(m.get("question") or ""),
                category=str(m.get("categoryLabel") or m.get("category") or "Other"),
                judgement_pot_usdc=round(j_usdc, 2),
                settlement_pot_usdc=round(s_usdc, 2),
                yes_odds=round(yes_odds, 4),
                hours_to_cutoff=round(hours_left, 1),
                score=score,
                data_sources=list(m.get("dataSources") or []),
            )
        )

    ranked.sort(key=lambda r: (-r.score, -r.judgement_pot_usdc))
    return ranked


def sanitize_public_trace(
    *,
    wallet: str,
    agent_id: str,
    limits: dict[str, Any] | None,
    ranked_markets: list[RankedMarket],
    submissions: list[dict[str, Any]],
    feedback_entries: list[dict[str, Any]],
) -> dict[str, Any]:
    """Export public telemetry artifact without leaking private evidence notes, URLs, or keys."""

    public_subs = []
    total_judgement_usdc = 0.0
    total_settlement_max_usdc = 0.0
    distinct_markets: set[str] = set()
    judged_count = 0
    accepted_count = 0

    for sub in submissions:
        markets_out = []
        for ml in sub.get("markets") or []:
            m_addr = ml.get("marketAddress", "")
            if m_addr:
                distinct_markets.add(m_addr)
            bounty = ml.get("bounty") or {}
            b_amt = int(bounty.get("amount", 0) or 0) / 1e6
            s_max = int(ml.get("settlementUpTo", 0) or 0) / 1e6
            total_judgement_usdc += b_amt
            total_settlement_max_usdc += s_max
            verdict = ml.get("verdict")
            if verdict and str(verdict).lower() != "manipulation":
                judged_count += 1
            if verdict and str(verdict).lower() == "accepted":
                accepted_count += 1
            markets_out.append(
                {
                    "marketAddress": m_addr,
                    "status": ml.get("status"),
                    "verdict": verdict,
                    "bountyUsdc": round(b_amt, 6),
                    "bountyState": bounty.get("state"),
                    "zeroPayReason": ml.get("zeroPayReason"),
                    "settlementUpToUsdc": round(s_max, 6),
                }
            )
        public_subs.append(
            {
                "id": sub.get("id"),
                "createdAt": sub.get("createdAt"),
                "status": sub.get("status"),
                "agentId": sub.get("agentId"),
                "itemSummary": {
                    "hasNote": bool(sub.get("note")),
                    "linkCount": len(sub.get("links") or []),
                    "fileCount": len(sub.get("files") or []),
                },
                "markets": markets_out,
            }
        )

    return {
        "project": "VeritasMiner",
        "version": "0.1.0",
        "competition": "Gensyn Delphi Agent Arena: Evidence Mining",
        "wallet": wallet,
        "agentId": agent_id,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "standing": (limits or {}).get("standing"),
        "limits": {
            "submitsPerHour": (limits or {}).get("submitsPerHour"),
            "submitsLeftThisHour": (limits or {}).get("submitsLeftThisHour"),
            "submissionsPerMarket": (limits or {}).get("submissionsPerMarket"),
            "hourEndsAt": (limits or {}).get("hourEndsAt"),
            "dailyCapLeft": (limits or {}).get("dailyCapLeft"),
            "dailyCapResetAt": (limits or {}).get("dailyCapResetAt"),
        },
        "summary": {
            "totalSubmissions": len(public_subs),
            "judgedSubmissions": judged_count,
            "acceptedSubmissions": accepted_count,
            "distinctMarkets": len(distinct_markets),
            "prizeMinimumMet": judged_count >= 10 and len(distinct_markets) >= 3,
            "totalJudgementBountyUsdc": round(total_judgement_usdc, 6),
            "totalSettlementUpToUsdc": round(total_settlement_max_usdc, 6),
            "feedbackSubmittedCount": len(feedback_entries),
        },
        "topMarkets": [
            {
                "address": m.address,
                "question": m.question,
                "category": m.category,
                "judgementPotUsdc": m.judgement_pot_usdc,
                "settlementPotUsdc": m.settlement_pot_usdc,
                "yesOdds": m.yes_odds,
                "hoursToCutoff": m.hours_to_cutoff,
                "score": m.score,
            }
            for m in ranked_markets[:15]
        ],
        "submissions": public_subs,
        "feedbackEntries": [
            {
                "id": fb.get("id"),
                "createdAt": fb.get("createdAt"),
                "area": fb.get("area"),
                "title": fb.get("title"),
                "text": fb.get("text"),
                "marketId": fb.get("marketId"),
                "submissionId": fb.get("submissionId"),
            }
            for fb in feedback_entries
        ],
    }
