"""Deterministic unit tests for VeritasMiner contract guards, market scoring, and trace privacy."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from veritas_miner.client import (
    EvidenceValidationError,
    compute_idempotency_key,
    validate_submission_bundle,
)
from veritas_miner.planner import rank_markets, sanitize_public_trace


def test_submission_bundle_enforces_three_item_cap_and_address(tmp_path: Path) -> None:
    addr = "0x" + "a1" * 20
    csv_file = tmp_path / "calc.csv"
    csv_file.write_text("date,value\n2026-12-01,7270000\n", encoding="utf-8")

    # 1 note + 1 link + 1 file = 3 items -> valid
    validate_submission_bundle(addr, note="Dated official reading.", links=["https://example.org/data"], files=[csv_file])

    # 1 note + 2 links + 1 file = 4 items -> refused before API call
    with pytest.raises(EvidenceValidationError, match="4 items"):
        validate_submission_bundle(
            addr,
            note="Dated official reading.",
            links=["https://example.org/a", "https://example.org/b"],
            files=[csv_file],
        )

    # Bad address
    with pytest.raises(EvidenceValidationError, match="Invalid marketAddress"):
        validate_submission_bundle("0x1234", note="hi")


def test_idempotency_key_is_deterministic_across_link_ordering(tmp_path: Path) -> None:
    addr = "0x" + "b2" * 20
    f = tmp_path / "series.csv"
    f.write_text("x,y\n1,2\n", encoding="utf-8")
    k1 = compute_idempotency_key(addr, "Fact A", ["https://a.test", "https://b.test"], [f])
    k2 = compute_idempotency_key(addr, "Fact A", ["https://b.test", "https://a.test"], [f])
    assert k1 == k2
    assert k1.startswith("vm-")


def test_rank_markets_prioritizes_untouched_sweet_spot_pots() -> None:
    now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    markets = [
        {
            "address": "0x" + "11" * 20,
            "question": "Untouched 50/50 market",
            "evidenceOpen": True,
            "evidenceCutoffAt": "2026-12-04T12:00:00Z",
            "potsRemaining": {"judgement": "20000000", "settlement": "30000000"},
            "odds": {"yes": 0.52, "no": 0.48},
        },
        {
            "address": "0x" + "22" * 20,
            "question": "Almost settled 95/5 market",
            "evidenceOpen": True,
            "evidenceCutoffAt": "2026-12-04T12:00:00Z",
            "potsRemaining": {"judgement": "20000000", "settlement": "30000000"},
            "odds": {"yes": 0.95, "no": 0.05},
        },
        {
            "address": "0x" + "33" * 20,
            "question": "Closing in 30 minutes",
            "evidenceOpen": True,
            "evidenceCutoffAt": "2026-12-02T12:30:00Z",
            "potsRemaining": {"judgement": "20000000", "settlement": "30000000"},
            "odds": {"yes": 0.50, "no": 0.50},
        },
    ]
    ranked = rank_markets(markets, now_utc=now, min_hours_left=2.0)
    assert len(ranked) == 2
    assert ranked[0].address == "0x" + "11" * 20


def test_sanitize_public_trace_strips_private_notes_and_links() -> None:
    artifact = sanitize_public_trace(
        wallet="0xba9b75d2097e00aede59c8ab3ca85d723c086e78",
        agent_id="VeritasMiner",
        limits={"standing": {"tier": "standard", "submissionsPerMarket": 3}},
        ranked_markets=[],
        submissions=[
            {
                "id": "sub_1",
                "createdAt": "2026-12-02T12:00:00Z",
                "status": "judged",
                "agentId": "VeritasMiner",
                "note": "SECRET PRIVATE EVIDENCE TEXT",
                "links": ["https://private-research.example/source"],
                "files": ["calc.csv"],
                "markets": [
                    {
                        "marketAddress": "0x" + "aa" * 20,
                        "status": "accepted",
                        "verdict": "accepted",
                        "reason": "New dated data moved forecast.",
                        "bounty": {"amount": "4500000", "state": "held"},
                        "settlementUpTo": "9000000",
                    }
                ],
            }
        ],
        feedback_entries=[],
    )
    serialized = str(artifact)
    assert "SECRET PRIVATE EVIDENCE TEXT" not in serialized
    assert "private-research.example" not in serialized
    assert artifact["summary"]["totalJudgementBountyUsdc"] == 4.5
    assert artifact["summary"]["judgedSubmissions"] == 1
