"""Typed Delphi Evidence API v1 & Feedback API v1 client with strict contract guards."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

EVIDENCE_BASE_URL = "https://delphi.fyi/v1"
FEEDBACK_BASE_URL = "https://feedback.delphi.fyi/v1"
MARKETS_URL = "https://competition.delphi.fyi/markets.json"
MAX_ITEMS_PER_SUBMISSION = 3
MAX_NOTE_CHARS = 8000
MAX_TOTAL_FILE_BYTES = 10 * 1024 * 1024


class EvidenceValidationError(ValueError):
    """Raised before network I/O when a submission violates Delphi Evidence API limits."""


class DelphiApiError(RuntimeError):
    """Structured error returned by Delphi Evidence or Feedback APIs."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        request_id: str | None = None,
        retryable: bool = False,
        retry_after: int | None = None,
        raw_body: str = "",
    ) -> None:
        super().__init__(f"HTTP {status_code} [{code}] {message} (requestId={request_id})")
        self.status_code = status_code
        self.code = code
        self.message = message
        self.request_id = request_id
        self.retryable = retryable
        self.retry_after = retry_after
        self.raw_body = raw_body


@dataclass(frozen=True)
class ApiMeta:
    status_code: int
    request_id: str | None
    contract_version: str | None
    rate_limit_remaining: str | None
    rate_limit_reset: str | None
    warnings: str | None
    retry_after: int | None
    location: str | None
    elapsed_ms: int


def validate_submission_bundle(
    market_address: str,
    *,
    note: str | None = None,
    links: list[str] | None = None,
    files: list[Path] | None = None,
) -> None:
    """Validate Delphi Evidence API v1 submission limits before consuming quota."""

    addr = market_address.strip()
    if not (addr.startswith("0x") and len(addr) == 42):
        raise EvidenceValidationError(f"Invalid marketAddress (expected 0x + 40 hex chars): {addr!r}")

    clean_links = [u.strip() for u in (links or []) if u.strip()]
    clean_files = [Path(f) for f in (files or [])]
    has_note = bool(note and note.strip())

    item_count = (1 if has_note else 0) + len(clean_links) + len(clean_files)
    if item_count == 0:
        raise EvidenceValidationError("Submission must contain at least one of note, links, or files.")
    if item_count > MAX_ITEMS_PER_SUBMISSION:
        raise EvidenceValidationError(
            f"Submission has {item_count} items (max {MAX_ITEMS_PER_SUBMISSION}: note + links + files)."
        )
    if note and len(note) > MAX_NOTE_CHARS:
        raise EvidenceValidationError(f"Note length {len(note)} exceeds {MAX_NOTE_CHARS} characters.")
    for u in clean_links:
        if " " in u or not (u.startswith("https://") or u.startswith("http://")):
            raise EvidenceValidationError(f"Invalid source URL: {u!r}")

    total_bytes = 0
    for fpath in clean_files:
        if not fpath.is_file():
            raise EvidenceValidationError(f"Attachment not found: {fpath}")
        total_bytes += fpath.stat().st_size
    if total_bytes > MAX_TOTAL_FILE_BYTES:
        raise EvidenceValidationError(f"Attachments total {total_bytes} bytes (max {MAX_TOTAL_FILE_BYTES}).")


def compute_idempotency_key(
    market_address: str,
    note: str | None,
    links: list[str],
    files: list[Path],
) -> str:
    """Stable idempotency key so network retries never create duplicate submissions."""

    h = hashlib.sha256()
    h.update(market_address.lower().encode("utf-8"))
    h.update(b"\x00")
    h.update((note or "").strip().encode("utf-8"))
    for link in sorted(u.strip() for u in links):
        h.update(b"\x00")
        h.update(link.encode("utf-8"))
    for fp in files:
        h.update(b"\x00")
        h.update(fp.name.encode("utf-8"))
        h.update(fp.read_bytes())
    return f"vm-{h.hexdigest()[:32]}"


class DelphiEvidenceClient:
    """Thin, transparent client for Delphi Evidence API v1 and Feedback API v1."""

    def __init__(
        self,
        api_key: str,
        *,
        wallet: str = "",
        agent_id: str = "VeritasMiner",
        agent_harness: str = "veritas-miner-cli",
        agent_model: str = "gpt-4.1-mini",
        log_path: Path | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.wallet = wallet.strip()
        self.agent_id = agent_id[:64]
        self.agent_harness = agent_harness[:64]
        self.agent_model = agent_model[:64]
        self.log_path = log_path
        self._http = httpx.Client(
            timeout=timeout_seconds,
            headers={
                "User-Agent": "VeritasMiner/0.1.0 (+https://github.com/cecon123/veritas-miner)",
                "X-Agent-Id": self.agent_id,
                "X-Agent-Harness": self.agent_harness,
                "X-Agent-Model": self.agent_model,
            },
            follow_redirects=True,
        )

    @classmethod
    def from_env(cls, *, log_path: Path | None = None) -> "DelphiEvidenceClient":
        key = (os.getenv("DELPHI_API_ACCESS_KEY") or os.getenv("DELPHI_API_KEY") or "").strip()
        if not key:
            raise RuntimeError("Missing DELPHI_API_ACCESS_KEY / DELPHI_API_KEY in environment.")
        return cls(
            api_key=key,
            wallet=os.getenv("DELPHI_WALLET", ""),
            agent_id=os.getenv("DELPHI_AGENT_ID", "VeritasMiner"),
            agent_harness=os.getenv("DELPHI_AGENT_HARNESS", "veritas-miner-cli"),
            agent_model=os.getenv("DELPHI_AGENT_MODEL", "gpt-4.1-mini"),
            log_path=log_path,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "DelphiEvidenceClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _bearer_headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        hdrs = {"Authorization": f"Bearer {self.api_key}"}
        if extra:
            hdrs.update(extra)
        return hdrs

    def _log_event(self, event: dict[str, Any]) -> None:
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ts": datetime.now(timezone.utc).isoformat(), **event}
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def _parse_response(self, resp: httpx.Response, elapsed_ms: int) -> tuple[dict[str, Any], ApiMeta]:
        retry_after_raw = resp.headers.get("retry-after")
        retry_after = int(retry_after_raw) if retry_after_raw and retry_after_raw.isdigit() else None
        meta = ApiMeta(
            status_code=resp.status_code,
            request_id=resp.headers.get("x-request-id"),
            contract_version=resp.headers.get("x-contract-version"),
            rate_limit_remaining=resp.headers.get("ratelimit-remaining"),
            rate_limit_reset=resp.headers.get("ratelimit-reset"),
            warnings=resp.headers.get("x-delphi-warnings"),
            retry_after=retry_after,
            location=resp.headers.get("location"),
            elapsed_ms=elapsed_ms,
        )
        ctype = resp.headers.get("content-type", "")
        if "application/json" not in ctype.lower():
            if resp.status_code >= 400:
                raise DelphiApiError(
                    resp.status_code,
                    "waf_or_non_json",
                    "Non-JSON error response (possible Cloudflare WAF rule on attachment)",
                    request_id=meta.request_id,
                    raw_body=resp.text[:400],
                )
            return {"raw": resp.text}, meta

        body = resp.json()
        if resp.status_code >= 400:
            err = body.get("error") if isinstance(body, dict) else {}
            if not isinstance(err, dict):
                err = {"code": "http_error", "message": str(body)}
            raise DelphiApiError(
                resp.status_code,
                str(err.get("code", "http_error")),
                str(err.get("message", resp.text[:250])),
                request_id=body.get("requestId") if isinstance(body, dict) else meta.request_id,
                retryable=bool(err.get("retryable", False)),
                retry_after=err.get("retryAfterSeconds") or retry_after,
                raw_body=resp.text[:400],
            )
        return body, meta

    def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: list[tuple[str, str]] | None = None,
        files: list[tuple[str, tuple[str, bytes, str]]] | None = None,
    ) -> tuple[dict[str, Any], ApiMeta]:
        t0 = time.perf_counter()
        resp = self._http.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json_body,
            data=data,
            files=files,
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return self._parse_response(resp, elapsed_ms)

    def fetch_markets(self) -> list[dict[str, Any]]:
        resp = self._http.get(MARKETS_URL)
        resp.raise_for_status()
        payload = resp.json()
        return payload if isinstance(payload, list) else payload.get("markets", [])

    def get_limits(self) -> tuple[dict[str, Any], ApiMeta]:
        return self._request("GET", f"{EVIDENCE_BASE_URL}/limits", headers=self._bearer_headers())

    def get_terms(self) -> tuple[dict[str, Any], ApiMeta]:
        return self._request("GET", f"{EVIDENCE_BASE_URL}/terms", headers=self._bearer_headers())

    def accept_terms(self, terms_version: str) -> tuple[dict[str, Any], ApiMeta]:
        data, meta = self._request(
            "POST",
            f"{EVIDENCE_BASE_URL}/terms/acceptance",
            headers=self._bearer_headers({"Content-Type": "application/json"}),
            json_body={"termsVersion": terms_version},
        )
        self._log_event({"kind": "terms_accepted", "termsVersion": terms_version, "requestId": meta.request_id})
        return data, meta

    def get_entry_state(self, market_address: str) -> tuple[dict[str, Any], ApiMeta]:
        return self._request(
            "GET",
            f"{EVIDENCE_BASE_URL}/markets/{market_address}/entry-state",
            headers=self._bearer_headers(),
        )

    def list_submissions(
        self,
        *,
        market: str | None = None,
        agent_id: str | None = None,
        limit: int = 50,
    ) -> tuple[dict[str, Any], ApiMeta]:
        params: dict[str, Any] = {"limit": limit}
        if market:
            params["market"] = market
        if agent_id:
            params["agentId"] = agent_id
        return self._request(
            "GET",
            f"{EVIDENCE_BASE_URL}/submissions",
            headers=self._bearer_headers(),
            params=params,
        )

    def get_submission(self, submission_id: str) -> tuple[dict[str, Any], ApiMeta]:
        return self._request(
            "GET",
            f"{EVIDENCE_BASE_URL}/submissions/{submission_id}",
            headers=self._bearer_headers(),
        )

    def submit_evidence(
        self,
        *,
        market_address: str,
        note: str | None = None,
        links: list[str] | None = None,
        files: list[Path] | None = None,
        idempotency_key: str | None = None,
        claim_tag: str = "",
    ) -> tuple[dict[str, Any], ApiMeta]:
        clean_links = [u.strip() for u in (links or []) if u.strip()]
        clean_files = [Path(f) for f in (files or [])]
        validate_submission_bundle(market_address, note=note, links=clean_links, files=clean_files)

        idem = idempotency_key or compute_idempotency_key(market_address, note, clean_links, clean_files)
        multipart: list[tuple[str, tuple[str | None, bytes | str, str] | tuple[None, str]]] = [
            ("marketAddress", (None, market_address.strip())),
        ]
        if note and note.strip():
            multipart.append(("note", (None, note.strip())))
        for link in clean_links:
            multipart.append(("links[]", (None, link)))
        for fp in clean_files:
            mime, _ = mimetypes.guess_type(fp.name)
            multipart.append(("files", (fp.name, fp.read_bytes(), mime or "text/plain")))

        t0 = time.perf_counter()
        resp = self._http.post(
            f"{EVIDENCE_BASE_URL}/submissions",
            headers=self._bearer_headers({"Idempotency-Key": idem}),
            files=multipart,
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        body, meta = self._parse_response(resp, elapsed_ms)

        self._log_event(
            {
                "kind": "submission",
                "id": body.get("id"),
                "status": body.get("status"),
                "marketAddress": market_address,
                "claimTag": claim_tag,
                "itemCount": (1 if (note and note.strip()) else 0) + len(clean_links) + len(clean_files),
                "noteChars": len(note.strip()) if note else 0,
                "linkCount": len(clean_links),
                "fileNames": [fp.name for fp in clean_files],
                "idempotencyKey": idem,
                "requestId": meta.request_id,
                "httpStatus": meta.status_code,
                "elapsedMs": meta.elapsed_ms,
                "warnings": meta.warnings,
            }
        )
        return body, meta

    def send_feedback(
        self,
        *,
        area: str,
        title: str,
        text: str,
        market_id: str | None = None,
        submission_id: str | None = None,
        wallet: str | None = None,
    ) -> tuple[dict[str, Any], ApiMeta]:
        use_wallet = (wallet or self.wallet).strip()
        if not (use_wallet.startswith("0x") and len(use_wallet) == 42):
            raise EvidenceValidationError(f"Valid Delphi wallet required for feedback: {use_wallet!r}")
        payload: dict[str, Any] = {
            "wallet": use_wallet,
            "area": area,
            "title": title[:120],
            "text": text[:4000],
            "topic": "agent-competition-evidence-mining",
        }
        if market_id:
            payload["marketId"] = market_id
        if submission_id:
            payload["submissionId"] = submission_id

        data, meta = self._request(
            "POST",
            f"{FEEDBACK_BASE_URL}/feedback",
            headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
            json_body=payload,
        )
        self._log_event(
            {
                "kind": "feedback",
                "id": data.get("id"),
                "area": area,
                "title": title[:120],
                "marketId": market_id,
                "submissionId": submission_id,
                "elapsedMs": meta.elapsed_ms,
            }
        )
        return data, meta

    def list_my_feedback(self) -> tuple[dict[str, Any], ApiMeta]:
        return self._request(
            "GET",
            f"{FEEDBACK_BASE_URL}/feedback",
            headers={"x-api-key": self.api_key},
            params={"mine": "1"},
        )
