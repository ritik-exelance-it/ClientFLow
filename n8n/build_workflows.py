"""Generate the ClientFlow n8n workflow exports.

Produces:
  * n8n/client_intake_workflow.json       - the new intake workflow
  * n8n/phase7_modified_workflow.json     - Phase 7 with the Google Sheets
                                            trigger replaced by an Execute
                                            Sub-workflow Trigger, a field
                                            mapping node, and status callbacks

The ORIGINAL Phase 7 export (in the workspace root) is never modified.

Run::
    python n8n/build_workflows.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORIG_PHASE7 = None
for _p in ROOT.iterdir():
    if _p.is_file() and _p.suffix == ".json" and "PHASE-7" in _p.name:
        ORIG_PHASE7 = _p
        break
OUT_DIR = Path(__file__).resolve().parent

GENERIC_HEADERS = {"Content-Type": "application/json"}


def _conn(target: str, index: int = 0, type_: str = "main") -> dict:
    return {"node": target, "type": type_, "index": index}


def _http_callback_node(name: str, *, event: str, status: str, message: str,
                         proposal_url: str | None, error_details: str | None) -> dict:
    """An HTTP Request node that POSTs a Phase 7 status callback to FastAPI."""
    url_value = "={{ $('Callback Config').item.json.backend_webhook_url + '/api/v1/webhooks/n8n/proposal-status' }}"
    secret_value = "={{ $('Callback Config').item.json.n8n_webhook_secret }}"

    proposal_url_json = "null" if proposal_url is None else f'"{proposal_url}"'
    error_json = "null" if error_details is None else f'"{error_details}"'

    body = (
        "{\n"
        f'  "client_id": "{{{{ $(\'Map Input Fields\').item.json.client_id }}}}",\n'
        f'  "airtable_record_id": "{{{{ $(\'Map Input Fields\').item.json.airtable_record_id }}}}",\n'
        f'  "execution_id": "{{{{ $execution.id }}}}",\n'
        f'  "event_id": "evt-{{{{ $execution.id }}}}-{event}",\n'
        f'  "event": "{event}",\n'
        f'  "status": "{status}",\n'
        f'  "proposal_url": {proposal_url_json},\n'
        f'  "message": "{message}",\n'
        f'  "error_details": {error_json},\n'
        f'  "occurred_at": "{{{{ $now.toISO() }}}}"\n'
        "}"
    )

    return {
        "parameters": {
            "method": "POST",
            "url": url_value,
            "sendHeaders": True,
            "headerParameters": {
                "parameters": [
                    {"name": "Content-Type", "value": "application/json"},
                    {"name": "X-Webhook-Secret", "value": secret_value},
                ]
            },
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body,
            "options": {"timeout": 20000, "response": {"response": {"fullResponse": False}}},
        },
        "name": name,
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [2200, 600],
        "continueOnFail": True,
        "onError": "continueRegularOutput",
    }


# --------------------------------------------------------------------------- #
# 1) Client Intake workflow
# --------------------------------------------------------------------------- #
def build_intake() -> dict:
    form_trigger = {
        "parameters": {
            "formTitle": "Client Project Inquiry",
            "formDescription": (
                "Tell us about your project, requirements, and budget. "
                "Our team will review your information and prepare a customized project proposal."
            ),
            "formFields": {
                "values": [
                    {"fieldLabel": "Client Name", "elementName": "client_name", "fieldType": "text", "requiredField": True},
                    {"fieldLabel": "Company Name", "elementName": "company_name", "fieldType": "text", "requiredField": True},
                    {"fieldLabel": "Email Address", "elementName": "email", "fieldType": "email", "requiredField": True},
                    {"fieldLabel": "Project Goals", "elementName": "project_goals", "fieldType": "textarea", "requiredField": True},
                    {"fieldLabel": "Estimated Budget (INR)", "elementName": "budget", "fieldType": "number", "requiredField": True},
                ]
            },
            "options": {"buttonLabel": "Submit Inquiry"},
        },
        "name": "Client Project Inquiry Form",
        "type": "n8n-nodes-base.formTrigger",
        "typeVersion": 2.2,
        "position": [0, 0],
        "webhookId": "",
    }

    config_code = (
        "// Edit these two values for your deployment, then save.\n"
        "const item = $input.first().json;\n"
        "return [{ json: { ...item,\n"
        "  BACKEND_BASE_URL: 'http://127.0.0.1:8000',\n"
        "  N8N_API_SECRET: 'replace_me',\n"
        "} }];\n"
    )
    config_node = {
        "parameters": {"jsCode": config_code},
        "name": "Config (Backend)",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [240, 0],
    }

    normalize_code = (
        "const j = $input.first().json;\n"
        "const out = {\n"
        "  client_name: (j.client_name || '').toString().trim(),\n"
        "  company_name: (j.company_name || '').toString().trim(),\n"
        "  email: (j.email || '').toString().trim().toLowerCase(),\n"
        "  project_goals: (j.project_goals || '').toString().trim(),\n"
        "  budget: Number(j.budget),\n"
        "  idempotency_key: `icf-${Date.now().toString(36)}-${Math.random().toString(36).slice(2,10)}`,\n"
        "};\n"
        "out.request_body = JSON.stringify({\n"
        "  client_name: out.client_name, company_name: out.company_name,\n"
        "  email: out.email, project_goals: out.project_goals, budget: out.budget,\n"
        "});\n"
        "return [{ json: out }];\n"
    )
    normalize_node = {
        "parameters": {"jsCode": normalize_code},
        "name": "Normalize & Build Request",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [460, 0],
    }

    http_node = {
        "parameters": {
            "method": "POST",
            "url": "={{ $('Config (Backend)').item.json.BACKEND_BASE_URL + '/api/v1/clients' }}",
            "sendHeaders": True,
            "headerParameters": {
                "parameters": [
                    {"name": "Content-Type", "value": "application/json"},
                    {"name": "X-N8N-Api-Secret", "value": "={{ $('Config (Backend)').item.json.N8N_API_SECRET }}"},
                    {"name": "Idempotency-Key", "value": "={{ $json.idempotency_key }}"},
                ]
            },
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": "={{ $json.request_body }}",
            "options": {"timeout": 30000, "response": {"response": {"fullResponse": False}}},
        },
        "name": "Register Client (HTTP Request)",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [680, 0],
        "retryOnFail": True,
        "maxTries": 3,
        "waitBetweenTries": 1000,
    }

    if_node = {
        "parameters": {
            "conditions": {
                "options": {"caseSensitive": False, "typeValidation": "strict"},
                "conditions": [
                    {"leftValue": "={{ $json.success }}", "rightValue": True,
                     "operator": {"type": "boolean", "operation": "true", "singleValue": True}},
                    {"leftValue": "={{ $json.client_id }}", "rightValue": "",
                     "operator": {"type": "string", "operation": "notEmpty"}},
                    {"leftValue": "={{ $json.submission_status }}", "rightValue": "duplicate",
                     "operator": {"type": "string", "operation": "notEquals"}},
                ],
                "combinator": "and",
            },
            "options": {},
        },
        "name": "Registration OK?",
        "type": "n8n-nodes-base.if",
        "typeVersion": 2.2,
        "position": [900, 0],
    }

    prepare_code = (
        "const form = $('Normalize & Build Request').item.json;\n"
        "const resp = $input.first().json; // FastAPI response\n"
        "return [{ json: {\n"
        "  client_id: resp.client_id,\n"
        "  airtable_record_id: resp.airtable_record_id,\n"
        "  client_name: form.client_name,\n"
        "  company_name: form.company_name,\n"
        "  email: form.email,\n"
        "  project_goals: form.project_goals,\n"
        "  budget: form.budget,\n"
        "} }];\n"
    )
    prepare_node = {
        "parameters": {"jsCode": prepare_code},
        "name": "Prepare Phase 7 Input",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [1140, -120],
    }

    execute_node = {
        "parameters": {
            "workflowId": {"__rl": True, "mode": "id", "value": "REPLACE_WITH_PHASE7_WORKFLOW_ID"},
            "options": {"mode": "each", "waitForSubWorkflow": False},
        },
        "name": "Trigger Phase 7 Proposal",
        "type": "n8n-nodes-base.executeWorkflow",
        "typeVersion": 1.1,
        "position": [1380, -120],
    }

    slack_fail_node = {
        "parameters": {
            "select": "channel",
            "channelId": {"__rl": True, "mode": "list", "value": "REPLACE_WITH_SLACK_CHANNEL_ID", "cachedResultName": ""},
            "text": "=Client intake FAILED.\nClient: {{ $json.client_name || 'unknown' }}\nBackend response: {{ JSON.stringify($json) }}\nCheck n8n execution manually.",
            "otherOptions": {},
        },
        "name": "Notify Intake Failure",
        "type": "n8n-nodes-base.slack",
        "typeVersion": 2.7,
        "position": [1140, 160],
        "continueOnFail": True,
        "credentials": {"slackApi": {"id": "REPLACE_WITH_SLACK_CREDENTIAL_ID", "name": "ClientFlow Slack"}},
    }

    nodes = [form_trigger, config_node, normalize_node, http_node, if_node, prepare_node, execute_node, slack_fail_node]

    connections = {
        "Client Project Inquiry Form": {"main": [[_conn("Config (Backend)")]]},
        "Config (Backend)": {"main": [[_conn("Normalize & Build Request")]]},
        "Normalize & Build Request": {"main": [[_conn("Register Client (HTTP Request)")]]},
        "Register Client (HTTP Request)": {"main": [[_conn("Registration OK?")]]},
        "Registration OK?": {"main": [[_conn("Prepare Phase 7 Input")], [_conn("Notify Intake Failure")]]},
        "Prepare Phase 7 Input": {"main": [[_conn("Trigger Phase 7 Proposal")]]},
    }

    return {
        "name": "CF | 01 Client Intake & Backend Processing",
        "nodes": nodes,
        "connections": connections,
        "active": False,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "meta": {"templateCredsSetupCompleted": False},
        "tags": [],
    }


# --------------------------------------------------------------------------- #
# 2) Modified Phase 7 workflow
# --------------------------------------------------------------------------- #
DOC_URL_EXPR = "{{ 'https://docs.google.com/document/d/' + $('PlaceHolders updated').item.json.documentId + '/edit' }}"


def build_phase7() -> dict:
    if ORIG_PHASE7 is None:
        raise SystemExit("Could not find the original Phase 7 workflow JSON next to the clientflow folder.")
    data = json.loads(ORIG_PHASE7.read_text(encoding="utf-8"))

    # 1. Remove the old Google Sheets trigger (node, connections, pinData).
    data["nodes"] = [n for n in data["nodes"] if n.get("name") != "Google Sheets Trigger"]
    data.get("connections", {}).pop("Google Sheets Trigger", None)
    data.get("pinData", {}).pop("Google Sheets Trigger", None)

    # 2. Remap every expression that referenced the old trigger to the loop node
    #    (which now carries the mapped legacy field names).
    blob = json.dumps(data, ensure_ascii=False)
    blob = blob.replace("$('Google Sheets Trigger')", "$('Picking Each Client Requests')")
    data = json.loads(blob)

    # 3. New trigger + mapping + callback config nodes.
    trigger = {
        "parameters": {"inputSource": "passthrough"},
        "name": "When Executed by Another Workflow",
        "type": "n8n-nodes-base.executeWorkflowTrigger",
        "typeVersion": 1.1,
        "position": [-224, -16],
    }

    map_code = (
        "// Map the sub-workflow input (snake_case) onto the legacy field names\n"
        "// that the existing proposal-generation nodes expect.\n"
        "const j = $input.first().json;\n"
        "return [{ json: {\n"
        "  client_id: j.client_id,\n"
        "  airtable_record_id: j.airtable_record_id,\n"
        "  'Client Name': j.client_name,\n"
        "  'Company Name': j.company_name,\n"
        "  'Email': j.email,\n"
        "  'Project Goals': j.project_goals,\n"
        "  'Budget': Number(j.budget),\n"
        "} }];\n"
    )
    map_node = {
        "parameters": {"jsCode": map_code},
        "name": "Map Input Fields",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [-16, -16],
    }

    callback_config_code = (
        "// Edit these two values, then save.\n"
        "return [{ json: {\n"
        "  backend_webhook_url: 'http://127.0.0.1:8000',\n"
        "  n8n_webhook_secret: 'replace_me',\n"
        "} }];\n"
    )
    callback_config = {
        "parameters": {"jsCode": callback_config_code},
        "name": "Callback Config",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [-224, 320],
    }

    cb_started = _http_callback_node("Callback: Proposal Started", event="proposal_started",
                                     status="success", message="Proposal generation started",
                                     proposal_url=None, error_details=None)
    cb_started["position"] = [240, 320]

    cb_generated = _http_callback_node("Callback: Proposal Generated", event="proposal_generated",
                                       status="success", message="Proposal generated",
                                       proposal_url=DOC_URL_EXPR, error_details=None)
    cb_generated["position"] = [1504, 320]

    cb_sent = _http_callback_node("Callback: Proposal Sent", event="proposal_sent",
                                   status="success", message="Proposal emailed to client",
                                   proposal_url=DOC_URL_EXPR, error_details=None)
    cb_sent["position"] = [1900, 320]

    cb_failed = _http_callback_node("Callback: Proposal Failed", event="proposal_failed",
                                    status="failed", message="Proposal workflow failed",
                                    proposal_url=None, error_details="Proposal workflow failed; check n8n execution")
    cb_failed["position"] = [1000, 600]

    cb_email_failed = _http_callback_node("Callback: Email Failed", event="email_failed",
                                           status="failed", message="Gmail delivery failed",
                                           proposal_url=DOC_URL_EXPR, error_details="Gmail send failed; check n8n execution")
    cb_email_failed["position"] = [1900, 560]

    for n in (trigger, map_node, callback_config, cb_started, cb_generated, cb_sent, cb_failed, cb_email_failed):
        data["nodes"].append(n)

    conns = data.setdefault("connections", {})

    # Trigger -> Map Input Fields -> Picking Each Client Requests (was Google Sheets -> Picking).
    conns["When Executed by Another Workflow"] = {"main": [[_conn("Map Input Fields"), _conn("Callback Config")]]}
    conns["Map Input Fields"] = {"main": [[_conn("Picking Each Client Requests"), _conn("Callback: Proposal Started")]]}

    # Proposal generated callback: branched from PlaceHolders updated.
    existing = conns.get("PlaceHolders updated", {"main": [[_conn("Attachment Download")]]})
    targets = existing["main"][0]
    if _conn("Callback: Proposal Generated") not in targets:
        targets.append(_conn("Callback: Proposal Generated"))
    conns["PlaceHolders updated"] = existing

    # Proposal sent + email failed: from Gmail ("Proposal to Client").
    # Enable Gmail's error output so email failures can be reported without breaking the run.
    for n in data["nodes"]:
        if n.get("name") == "Proposal to Client":
            n["onError"] = "continueErrorOutput"
    gmail_conns = conns.get("Proposal to Client", {"main": [[_conn("Picking Each Client Requests")]]})
    main_targets = gmail_conns["main"][0]
    if _conn("Callback: Proposal Sent") not in main_targets:
        main_targets.append(_conn("Callback: Proposal Sent"))
    if len(gmail_conns["main"]) < 2:
        gmail_conns["main"].append([_conn("Callback: Email Failed")])
    else:
        gmail_conns["main"][1] = [_conn("Callback: Email Failed")]
    conns["Proposal to Client"] = gmail_conns

    # Proposal failed callback: branched from the existing Slack error node.
    err_conns = conns.get("Error Message Sent for Client", {"main": [[_conn("Picking Each Client Requests")]]})
    err_targets = err_conns["main"][0]
    if _conn("Callback: Proposal Failed") not in err_targets:
        err_targets.append(_conn("Callback: Proposal Failed"))
    conns["Error Message Sent for Client"] = err_conns

    data["name"] = (data.get("name", "Phase 7") or "Phase 7").replace("[PHASE-7]", "[PHASE-7][ClientFlow]")
    if "ClientFlow" not in data["name"]:
        data["name"] = data["name"] + " (ClientFlow: Sub-workflow trigger)"
    data["active"] = False
    data["pinData"] = {}
    return data


def main() -> None:
    intake = build_intake()
    (OUT_DIR / "client_intake_workflow.json").write_text(
        json.dumps(intake, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    phase7 = build_phase7()
    (OUT_DIR / "phase7_modified_workflow.json").write_text(
        json.dumps(phase7, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("Wrote client_intake_workflow.json")
    print("Wrote phase7_modified_workflow.json")
    print(f"Original Phase 7 source: {ORIG_PHASE7}")
    print(f"Phase 7 nodes: {len(phase7['nodes'])}, intake nodes: {len(intake['nodes'])}")


if __name__ == "__main__":
    main()
