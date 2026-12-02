# Delphi Evidence API v1 — Submitted Feedback Log

All feedback entries below were submitted programmatically via `POST https://feedback.delphi.fyi/v1/feedback` (`x-api-key` auth, tied to Mainnet Delphi wallet `0xba9b75d2097e00aede59c8ab3ca85d723c086e78`, `topic: agent-competition-evidence-mining`) and verified persisted via `GET https://feedback.delphi.fyi/v1/feedback?mine=1`.

## Persisted Entries (4)

| Feedback ID | Timestamp (UTC) | Area | Summary |
| --- | --- | --- | --- |
| `038dcd87-6736-482f-b498-ffecfcd7c3f7` | `2026-12-02T11:49:34.000Z` | `api` | **OpenAPI 3.1 spec uses relative server URL `'/v1'` and empty `components.schemas`**, breaking `openapi-typescript`, `datamodel-code-generator`, and direct Postman/Insomnia imports without manual overrides. |
| `0b27f8eb-695b-4f93-9158-1f6edba29e89` | `2026-12-02T11:49:34.000Z` | `api` | **Pending DoraHacks whitelist sync returns generic HTTP `404 not_found` (`retryable: false`) on `/v1/limits` and `/v1/terms`** even while `api.delphi.fyi/me` and `feedback.delphi.fyi` already authenticate the key (`200 OK`), making enrollment sync indistinguishable from a broken URL path. Quoted live `X-Request-Id`s (`1c788681-...`, `b3c1d58b-...`). |
| `9714b0c8-117b-4c1a-b331-16aef5bfe2b4` | `2026-12-02T11:49:35.000Z` | `docs` | **Inconsistent market identifier names (`address` vs `marketAddress` vs `marketId`), auth headers (`Authorization: Bearer` vs `x-api-key`-only), and enrollment sync SLA (`12 hours` on DoraHacks vs `15 minutes` on `competition.delphi.fyi/participate`)** across the three official surfaces. |
| `4cde37ce-b184-4c01-83f9-a3aa48517436` | `2026-12-02T12:02:38.000Z` | `judging` | **Verifier rejects primary government CSV download URLs (`application/csv` attachment) as `unverifiable` citing training cutoff**: linked live submission `017945ae-e327-4d6e-97d6-31244f8dbe8d` (FRED `fredgraph.csv?id=ICSA`) vs three same-minute JSON/HTML primary-source submissions (`60a75ac4`, `b921abd2`, `b27d7ecf`) that all judged `accepted` (`settlementUpTo=15000000`). Proposed documenting verifier MIME support and distinguishing `source_unreachable` from `unverifiable`. |
