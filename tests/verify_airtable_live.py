"""Live Airtable integration verification (REAL API, not mocked).

This is intentionally NOT a pytest test (file name has no ``test_`` prefix) so the
default ``pytest`` run never touches a real Airtable base. Run it explicitly::

    python tests/verify_airtable_live.py --live

It loads credentials from your .env (workspace root or clientflow/), creates two
TEMPORARY verification records, exercises the full integration against your real
"Clients" table, and then DELETES the temporary records so your base is left clean.

Safety:
- The Airtable token is never printed.
- Requires an explicit opt-in (``--live`` or ``AIRTABLE_LIVE=1``).
- Cleans up its own temporary records.

What it verifies (real API):
1. Create a client record.
2. Retrieve a client by Client ID.
3. Retrieve all records with pagination (page_size=1, follow offset).
4. Update proposal status.
5. Update proposal URL + execution details (execution id, last event, error details).
6. Handle missing records (404 on get; None on find; ClientNotFoundError on get-by-id).
7. Handle rate limits (mock-tested) + timeouts (demonstrated live with a tiny timeout).
8. This script itself is the live verification.
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

# Make `app` importable when run as `python tests/verify_airtable_live.py` from clientflow/.
SCRIPT_DIR = Path(__file__).resolve().parent
CLIENTFLOW_DIR = SCRIPT_DIR.parent
WORKSPACE_ROOT = CLIENTFLOW_DIR.parent
sys.path.insert(0, str(CLIENTFLOW_DIR))

from dotenv import load_dotenv  # noqa: E402

# Load the user's .env (prefer workspace root, fall back to clientflow/).
for _candidate in (WORKSPACE_ROOT / ".env", CLIENTFLOW_DIR / ".env"):
    if _candidate.exists():
        load_dotenv(_candidate)
        break

from app.config import get_settings  # noqa: E402
from app.exceptions import AirtableError, ClientNotFoundError  # noqa: E402
from app.integrations.airtable import AirtableClient  # noqa: E402
from app.services.airtable_service import AirtableService  # noqa: E402
from app.utils.client_id import generate_client_id  # noqa: E402


def _now_tag() -> str:
    return datetime.now(UTC).strftime("%Y%m%d%H%M%S")


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def add(self, label: str, ok: bool, detail: str = "") -> None:
        self.rows.append((label, ok, detail))
        tag = "[PASS]" if ok else "[FAIL]"
        print(f"{tag} {label}" + (f" — {detail}" if detail else ""))

    def summary(self) -> int:
        passed = sum(1 for _, ok, _ in self.rows if ok)
        print("\n" + "=" * 60)
        print(f"Live verification: {passed}/{len(self.rows)} checks passed")
        return 0 if passed == len(self.rows) else 1


def make_client() -> tuple[AirtableClient, AirtableService]:
    s = get_settings()
    client = AirtableClient(
        s.airtable_token, s.airtable_base_id, s.airtable_table_name,
        timeout=s.airtable_request_timeout, max_retries=s.airtable_max_retries,
    )
    return client, AirtableService(client)


async def main(live: bool) -> int:
    report = Report()

    # Opt-in guard.
    if not live and os.environ.get("AIRTABLE_LIVE") != "1":
        print("Refusing to run: pass --live (or set AIRTABLE_LIVE=1) to hit the real Airtable API.")
        return 2

    s = get_settings()
    if not s.airtable_configured:
        print("Airtable credentials not found in .env (AIRTABLE_API_TOKEN / AIRTABLE_BASE_ID).")
        return 3

    # Print only non-secret identifiers.
    print(f"Base: {s.airtable_base_id} | Table: {s.airtable_table_name} | token: <redacted>")

    client, svc = make_client()
    tag = _now_tag()
    created_ids: list[str] = []

    try:
        # 1. Create a client record (two, so pagination has >= 2 records).
        recs: list[dict] = []
        for suffix in ("A", "B"):
            client_id = generate_client_id()
            fields = AirtableService.build_create_fields(
                # Minimal request-like object via a dict -> we call build_create_fields directly.
                _DummyReq(f"ClientFlow Verify {suffix}", f"Verify Co {suffix}",
                          f"verify{suffix}+{tag}@clientflow.test",
                          "Automated live verification record. Do not keep.", 11111),
                client_id, f"icf-verify-{tag}-{suffix}",
            )
            rec = await client.create_record(fields)
            created_ids.append(rec["id"])
            recs.append(rec)
        report.add("1. Create client record", bool(recs), f"created {len(recs)} records, ids {', '.join(r['id'][:8] for r in recs)}")

        # 2. Retrieve by Client ID.
        target_cid = recs[0]["fields"]["Client ID"]
        found = await svc.find_by_client_id(target_cid)
        ok = bool(found) and found["id"] == recs[0]["id"]
        report.add("2. Retrieve by Client ID", ok, f"client_id={target_cid}")

        # 3. Retrieve all with pagination (page_size=1, follow offset up to 3 pages).
        total, pages, offset = 0, 0, None
        while pages < 3:
            records, offset = await client.list_records(page_size=1, offset=offset,
                                                          sort_field="Created At", sort_direction="desc")
            total += len(records)
            pages += 1
            if not offset:
                break
        paginated = pages > 1 or offset is not None
        report.add("3. List with pagination", paginated and total >= 1,
                   f"{total} records across {pages} page(s); further offset={'yes' if offset else 'no'}")

        # 4. Update proposal status.
        rid = recs[0]["id"]
        await svc.update_proposal_status(rid, proposal_status="Processing", last_event="proposal_started")
        after = await client.get_record(rid)
        ok = after["fields"].get("Proposal Status") == "Processing"
        report.add("4. Update proposal status", ok, f"Proposal Status={after['fields'].get('Proposal Status')}")

        # 5. Update proposal URL + execution details.
        await svc.update_proposal_status(
            rid, proposal_status="Sent",
            proposal_url="https://docs.google.com/document/d/VERIFY/edit",
            execution_id="99999", last_event="proposal_sent", error_details=None,
        )
        after = await client.get_record(rid)
        f = after["fields"]
        ok = (f.get("Proposal Status") == "Sent"
              and f.get("Proposal URL") == "https://docs.google.com/document/d/VERIFY/edit"
              and f.get("Execution ID") == "99999"
              and f.get("Last Event") == "proposal_sent")
        report.add("5. Update proposal URL + execution details", ok,
                   f"status={f.get('Proposal Status')} url_set={bool(f.get('Proposal URL'))} exec={f.get('Execution ID')} last={f.get('Last Event')}")

        # 6. Missing records.
        missing_ok = True
        try:
            await client.get_record("recDoesNotExist00000")
            missing_ok = False
            report.add("6a. get_record(missing) -> 404", False, "expected AirtableError(404)")
        except AirtableError as e:
            missing_ok = missing_ok and e.airtable_status == 404
            report.add("6a. get_record(missing) -> 404", e.airtable_status == 404, f"airtable_status={e.airtable_status}")

        none_found = await svc.find_by_client_id("CL-NOPE-NOPE-NOPE")
        report.add("6b. find_by_client_id(missing) -> None", none_found is None, f"got={none_found!r}")

        try:
            await svc.get_by_client_id("CL-NOPE-NOPE-NOPE")
            report.add("6c. get_by_client_id(missing) -> ClientNotFoundError", False, "expected ClientNotFoundError")
        except ClientNotFoundError:
            report.add("6c. get_by_client_id(missing) -> ClientNotFoundError", True, "raised ClientNotFoundError")
            missing_ok = False if False else missing_ok  # noqa
        _ = missing_ok  # individual sub-checks already reported

        # 7. Rate limits (mock-tested) + timeouts (demonstrated live).
        print("\n   Note: Airtable 429 rate-limit RETRY logic is verified by mocked unit tests")
        print("         (tests/test_airtable.py::test_rate_limit_retried_then_succeeds). It is")
        print("         not triggered live to avoid abusing your account's quota.")
        # Live timeout demonstration: a tiny-timeout client should raise AirtableError (504).
        timeout_demo_ok = False
        try:
            tiny = AirtableClient(s.airtable_token, s.airtable_base_id, s.airtable_table_name, timeout=0.005, max_retries=0)
            await tiny.list_records(page_size=1)
            report.add("7. Timeout handling (live)", False, "expected a timeout, request completed instantly")
        except AirtableError as e:
            timeout_demo_ok = e.status_code == 504
            report.add("7. Timeout handling (live)", timeout_demo_ok, f"raised AirtableError(status={e.status_code})")

    finally:
        # 8. Cleanup: delete the temporary verification records.
        cleaned = 0
        for rid in created_ids:
            try:
                await client.delete_record(rid)
                cleaned += 1
            except Exception as exc:  # noqa: BLE001
                print(f"   cleanup: could not delete {rid[:8]}: {exc}")
        print(f"\n   Cleanup: deleted {cleaned}/{len(created_ids)} temporary verification records.")

    return report.summary()


class _DummyReq:
    """Minimal stand-in for ClientCreateRequest used only to build create fields."""

    def __init__(self, client_name: str, company_name: str, email: str, project_goals: str, budget: float) -> None:
        self.client_name = client_name
        self.company_name = company_name
        self.email = email
        self.project_goals = project_goals
        self.budget = budget


if __name__ == "__main__":
    live_flag = "--live" in sys.argv
    try:
        rc = asyncio.run(main(live_flag))
    except AirtableError as exc:
        print(f"\n[FAIL] Airtable error during live verification: {exc}")
        rc = 1
    sys.exit(rc)
