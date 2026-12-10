"""Static verification of generated n8n workflow JSON."""

from __future__ import annotations

import json
from pathlib import Path

WORKFLOW_DIR = Path(__file__).resolve().parents[1] / "n8n"


def _load(name: str) -> dict:
    return json.loads((WORKFLOW_DIR / name).read_text(encoding="utf-8"))


def _load_intake_workflow() -> dict:
    for path in WORKFLOW_DIR.glob("*.json"):
        workflow = json.loads(path.read_text(encoding="utf-8"))
        node_names = {node.get("name") for node in workflow.get("nodes", [])}
        if {
            "Client Project Inquiry Form",
            "Register Client (HTTP Request)",
        }.issubset(node_names):
            return workflow
    raise AssertionError("No intake workflow export with the client form and registration node found")


def test_intake_workflow_structure():
    workflow = _load_intake_workflow()
    names = {node["name"] for node in workflow["nodes"]}
    assert "Client Project Inquiry Form" in names
    assert "Register Client (HTTP Request)" in names
    assert "Registration OK?" in names
    assert "Duplicate Registration?" in names
    assert "Duplicate Registration Response" in names
    assert "Trigger Phase 7 Proposal" in names
    assert "Notify Intake Failure" in names

    http_node = next(
        node for node in workflow["nodes"] if node["name"] == "Register Client (HTTP Request)"
    )
    assert http_node["retryOnFail"] is True
    assert http_node["parameters"]["options"]["timeout"] == 30000
    assert http_node["parameters"]["jsonBody"] == "={{ $json.request_body }}"
    assert http_node["parameters"]["authentication"] == "genericCredentialType"
    assert http_node["parameters"]["genericAuthType"] == "httpHeaderAuth"
    assert http_node["parameters"]["options"]["response"]["response"]["neverError"] is True
    assert "sendCredentialsOnCrossOriginRedirect" not in http_node["parameters"]["options"]

    connections = workflow["connections"]
    assert connections["Registration OK?"]["main"][0][0]["node"] == "Duplicate Registration?"
    assert connections["Registration OK?"]["main"][1][0]["node"] == "Notify Intake Failure"
    assert (
        connections["Duplicate Registration?"]["main"][0][0]["node"]
        == "Duplicate Registration Response"
    )
    assert (
        connections["Duplicate Registration?"]["main"][1][0]["node"]
        == "Prepare Phase 7 Input"
    )

    normalize_node = next(
        node for node in workflow["nodes"] if node["name"] == "Normalize & Build Request"
    )
    assert "out.request_body = {" in normalize_node["parameters"]["jsCode"]
    assert "JSON.stringify" not in normalize_node["parameters"]["jsCode"]

    trigger = next(
        node for node in workflow["nodes"] if node["name"] == "Trigger Phase 7 Proposal"
    )
    assert trigger["parameters"]["options"]["waitForSubWorkflow"] is False


def test_phase7_workflow_replaced_trigger_and_callbacks():
    workflow = _load("phase7_modified_workflow.json")
    names = {node["name"] for node in workflow["nodes"]}
    types = {node["type"] for node in workflow["nodes"]}

    assert "googleSheetsTrigger" not in types
    assert "n8n-nodes-base.executeWorkflowTrigger" in types
    assert "When Executed by Another Workflow" in names
    assert "Map Input Fields" in names
    assert {
        "Callback: Proposal Started",
        "Callback: Proposal Generated",
        "Callback: Proposal Sent",
        "Callback: Proposal Failed",
        "Callback: Email Failed",
    }.issubset(names)

    blob = json.dumps(workflow)
    assert "$('Google Sheets Trigger')" not in blob
    assert "$('Picking Each Client Requests')" in blob

    callback_nodes = [
        node for node in workflow["nodes"] if node["name"].startswith("Callback:")
    ]
    assert len(callback_nodes) == 5
    for node in callback_nodes:
        assert node["retryOnFail"] is True
        assert node["maxTries"] == 3
        assert node["parameters"]["authentication"] == "genericCredentialType"
        assert node["parameters"]["genericAuthType"] == "httpHeaderAuth"
        body = node["parameters"]["jsonBody"]
        assert body.lstrip().startswith("=")
        assert "JSON.stringify({" in body
        assert "occurred_at: $now.toISO()" in body
        assert "{{ $now.toISO() }}" not in body


def test_workflow_exports_require_deployment_configuration():
    intake = _load_intake_workflow()
    phase7 = _load("phase7_modified_workflow.json")
    exports = (json.dumps(intake), json.dumps(phase7))

    for blob in exports:
        assert "https://YOUR_PUBLIC_BACKEND_URL" in blob
        assert "ngrok-free.dev" not in blob
        assert "trycloudflare.com" not in blob
        assert "instanceId" not in blob
        assert "credentials" not in blob
        assert "N8N_API_SECRET" not in blob
        assert "n8n_webhook_secret" not in blob
        assert "REPLACE_WITH_N8N_API_SECRET" not in blob
        assert "REPLACE_WITH_N8N_WEBHOOK_SECRET" not in blob
        assert "X-N8N-Api-Secret" not in blob
        assert "X-Webhook-Secret" not in blob
        assert "Ritik Mishra" not in blob
        assert "ExeLance IT" not in blob
        assert "app-na2.hubspot.com/invite-user" not in blob
        assert "TuR50uMZGVjbshDI" not in blob
        assert "K0x2sl5hPtrghDbj" not in blob

    assert "REPLACE_WITH_IMPORTED_PROPOSAL_WORKFLOW_ID" in exports[0]
    assert "REPLACE_WITH_SLACK_CHANNEL_ID" in exports[0]
    assert "REPLACE_WITH_SLACK_CHANNEL_ID" in exports[1]
    assert "REPLACE_WITH_GOOGLE_DOC_TEMPLATE_ID" in exports[1]


def test_workflow_connections_reference_existing_nodes():
    for path in WORKFLOW_DIR.glob("*.json"):
        workflow = json.loads(path.read_text(encoding="utf-8"))
        node_names = [node["name"] for node in workflow["nodes"]]
        assert len(node_names) == len(set(node_names)), path.name
        known_nodes = set(node_names)

        for source, outputs in workflow["connections"].items():
            assert source in known_nodes, f"{path.name}: unknown source node {source}"
            for lanes in outputs.values():
                for lane in lanes:
                    for connection in lane:
                        assert connection["node"] in known_nodes, (
                            f"{path.name}: unknown target node {connection['node']}"
                        )
