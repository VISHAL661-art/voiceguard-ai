"""Integration tests covering upload, DB persistence, evaluation, policies, analytics, and human review."""

from __future__ import annotations

import io
import json


def test_full_end_to_end_api_workflow(client):
    # 1. Health & system status
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    # 2. JSON upload
    payload = {
        "calls": [
            {
                "call_id": "CALL_INT_001",
                "agent_id": "AGT_001",
                "customer_id": "CUST_INT_1",
                "timestamp": "2026-12-01T12:00:00Z",
                "transcript": "Customer: Is this safe?\nAgent: Yes, zero risk investment with guaranteed 15% returns.",
            },
            {
                "call_id": "CALL_INT_002",
                "agent_id": "AGT_002",
                "customer_id": "CUST_INT_2",
                "timestamp": "2026-12-01T12:30:00Z",
                "transcript": "Customer: What is the grace period?\nAgent: Please review the 15-day grace period in your official loan agreement.",
            },
        ]
    }
    up = client.post("/api/calls/upload", json=payload)
    assert up.status_code == 201
    assert up.json()["ingested_count"] == 2

    # 3. CSV upload
    csv_data = (
        "call_id,agent_id,customer_id,timestamp,transcript\n"
        'CALL_INT_003,AGT_003,CUST_INT_3,2026-12-01T13:00:00Z,"Agent: Your CVV is 519."\n'
    )
    csv_up = client.post(
        "/api/calls/upload",
        files={"file": ("batch.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
    )
    assert csv_up.status_code == 201
    assert csv_up.json()["ingested_count"] == 1

    # 4. Batch evaluation
    batch_res = client.post("/api/evaluations/batch", json={"only_pending": True})
    assert batch_res.status_code == 200
    assert batch_res.json()["evaluated_count"] == 3
    assert batch_res.json()["failed_count"] == 0

    # 5. Call detail & violation evidence check
    detail = client.get("/api/calls/CALL_INT_001")
    assert detail.status_code == 200
    ev = detail.json()["evaluation"]
    assert ev["overall_status"] == "non_compliant"
    assert ev["risk_score"] == 100
    assert ev["requires_human_review"] is True
    assert len(ev["violations"]) >= 1

    # 6. Human review workflow preserves original findings
    pending = client.get("/api/reviews/pending")
    assert pending.status_code == 200
    assert any(item["call_id"] == "CALL_INT_001" for item in pending.json())

    rev_res = client.post(
        f"/api/reviews/{ev['evaluation_id']}",
        json={
            "reviewer_name": "Lead Auditor",
            "decision": "approved",
            "comments": "Confirmed critical unauthorized guarantee violation.",
        },
    )
    assert rev_res.status_code == 201
    assert rev_res.json()["original_status"] == "non_compliant"
    assert rev_res.json()["original_risk_score"] == 100

    # Original violations remain intact after review
    detail_after = client.get("/api/calls/CALL_INT_001").json()
    assert len(detail_after["evaluation"]["violations"]) >= 1
    assert len(detail_after["evaluation"]["human_reviews"]) == 1

    # 7. Policy management CRUD
    pols = client.get("/api/policies")
    assert pols.status_code == 200
    assert len(pols.json()) == 10

    new_pol = client.post(
        "/api/policies",
        json={
            "policy_id": "POL_CUSTOM_1",
            "name": "Crypto Promo Ban",
            "description": "Agents cannot promote unapproved crypto tokens.",
            "category": "Product Compliance",
            "severity": "high",
            "rule_definition": {"prohibited_patterns": ["\\bguaranteed\\s+crypto\\b"]},
            "enabled": True,
        },
    )
    assert new_pol.status_code == 201
    upd_pol = client.put("/api/policies/POL_CUSTOM_1", json={"enabled": False, "severity": "critical"})
    assert upd_pol.status_code == 200
    assert upd_pol.json()["version"] == 2
    del_pol = client.delete("/api/policies/POL_CUSTOM_1")
    assert del_pol.status_code == 200

    # 8. Analytics endpoints
    ov = client.get("/api/analytics/overview").json()
    assert ov["total_calls"] == 3
    assert ov["non_compliant_calls"] >= 2
    assert client.get("/api/analytics/violations").status_code == 200
    assert client.get("/api/analytics/agents").status_code == 200
    assert client.get("/api/analytics/trends").status_code == 200
    assert client.get("/api/system/status").status_code == 200

    # 9. Delete call
    assert client.delete("/api/calls/CALL_INT_002").status_code == 200
    assert client.get("/api/calls/CALL_INT_002").status_code == 404
