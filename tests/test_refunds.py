def test_partial_refund(client):
    resp = client.post(
        "/orders/1/refunds",
        json={"amount": 10.0, "reason": "damaged item"},
        headers={"X-Admin-Token": "changeme"},
    )
    assert resp.status_code == 201
    assert resp.json()["amount_cents"] == 1000


def test_refund_requires_token(client):
    resp = client.post("/orders/1/refunds", json={"amount": 1.0, "reason": "test"},
                       headers={"X-Admin-Token": "wrong"})
    assert resp.status_code == 403
