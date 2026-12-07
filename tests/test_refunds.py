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

def test_refund_is_exact_to_the_cent(client):
    assert client.post("/orders/41/refunds", json = {"amount":19.99, "reason": "damaged item"}, headers = {"X-Admin-Token": "changeme"}).json()["amount_cents"] == 1999

def test_refund_total_cannot_exceed_paid(client):
    assert[client.post("/orders/45/refunds", json = {"amount": 80, "reason": "damaged item"},header = {"X-ADMIN-TOKEN" : "changeme"}).status_code for _ in range(2) == [201, 422]
