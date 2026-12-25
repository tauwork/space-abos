from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def admin_token(username="admin"):
    res = client.post("/api/admin/v1/auth/login", json={"username": username, "password": "ChangeMe123"})
    assert res.status_code == 200, res.text
    return res.json()["data"]["access_token"]


def mp_token(code="dev:tester"):
    res = client.post("/api/mp/v1/auth/wechat-login", json={"code": code, "nickname": "测试客户"})
    assert res.status_code == 200, res.text
    return res.json()["data"]["access_token"]


def test_health():
    assert client.get("/api/health").json()["data"]["status"] == "up"


def test_booking_uses_selected_resource_and_blocks_overlap():
    token = mp_token("dev:booker")
    headers = {"Authorization": f"Bearer {token}"}
    resources = client.get("/api/mp/v1/booking/resources", params={"resource_type": "meeting"}).json()["data"]
    target = next(item for item in resources if item["name"] == "观澜厅")
    slot = next(item for item in target["slots"] if item["status"] == "free")
    created = client.post("/api/mp/v1/booking/orders", headers=headers, json={
        "resource_id": target["id"], "start_at": slot["start_at"], "end_at": slot["end_at"], "contact_name": "测试客户",
    })
    assert created.status_code == 200, created.text
    order = created.json()["data"]
    assert order["name"] == "观澜厅"
    again = client.post("/api/mp/v1/booking/orders", headers=headers, json={
        "resource_id": target["id"], "start_at": slot["start_at"], "end_at": slot["end_at"],
    })
    assert again.status_code == 409

    admin = {"Authorization": f"Bearer {admin_token('supervisor')}"}
    confirmed = client.post(f"/api/admin/v1/booking/orders/{order['id']}/confirm", headers=admin)
    assert confirmed.status_code == 200, confirmed.text
    code = confirmed.json()["data"]["verify_code"]
    detail = client.get(f"/api/mp/v1/booking/orders/{order['id']}", headers=headers).json()["data"]
    assert detail["verify_code"] == code


def test_ai_routes_by_intent_and_draft_needs_confirm():
    token = mp_token("dev:asker")
    headers = {"Authorization": f"Bearer {token}"}
    session_id = client.post("/api/mp/v1/ai/sessions", headers=headers).json()["data"]["id"]
    meeting = client.post(f"/api/mp/v1/ai/sessions/{session_id}/messages", headers=headers, json={"content": "订明天上午的会议室"}).json()["data"]
    assert meeting["intent"] == "booking_meeting"
    assert meeting["cards"]
    desk = client.post(f"/api/mp/v1/ai/sessions/{session_id}/messages", headers=headers, json={"content": "帮我看一个工位"}).json()["data"]
    assert desk["intent"] == "booking_desk"
    repair = client.post(f"/api/mp/v1/ai/sessions/{session_id}/messages", headers=headers, json={"content": "空调坏了要报修"}).json()["data"]
    assert repair["draft_id"]
    before = client.get("/api/mp/v1/work-orders", headers=headers).json()["data"]
    confirmed = client.post(f"/api/mp/v1/ai/drafts/{repair['draft_id']}/confirm", headers=headers, json={})
    assert confirmed.status_code == 200, confirmed.text
    after = client.get("/api/mp/v1/work-orders", headers=headers).json()["data"]
    assert len(after) == len(before) + 1


def test_finance_cannot_approve_contract_and_receipt_updates_bill():
    leasing = {"Authorization": f"Bearer {admin_token('leasing')}"}
    finance = {"Authorization": f"Bearer {admin_token('finance')}"}
    supervisor = {"Authorization": f"Bearer {admin_token('supervisor')}"}
    admin = {"Authorization": f"Bearer {admin_token('admin')}"}
    customers = client.get("/api/admin/v1/customers", headers=admin).json()["data"]
    spaces = client.get("/api/admin/v1/spaces", headers=admin).json()["data"]
    vacant = next(item for item in spaces if item["status"] == "vacant")
    created = client.post("/api/admin/v1/contracts", headers=admin, json={
        "customer_id": customers[0]["id"],
        "space_id": vacant["id"],
        "start_date": "2026-12-01",
        "end_date": "2027-11-30",
        "rent_unit_price": "4.50",
        "monthly_rent": "1440.00",
        "deposit_amount": "2880.00",
    })
    assert created.status_code == 200, created.text
    contract_id = created.json()["data"]["id"]
    assert client.post(f"/api/admin/v1/contracts/{contract_id}/submit", headers=admin).status_code == 200
    denied = client.post(f"/api/admin/v1/contracts/{contract_id}/approve", headers=finance, params={"decision": "approved"})
    assert denied.status_code == 403
    approved = client.post(f"/api/admin/v1/contracts/{contract_id}/approve", headers=supervisor, params={"decision": "approved"})
    assert approved.status_code == 200, approved.text
    activated = client.post(f"/api/admin/v1/contracts/{contract_id}/activate", headers=admin)
    assert activated.status_code == 200, activated.text
    bills = client.get("/api/admin/v1/bills", headers=finance).json()["data"]
    bill = bills[0]
    paid = client.post("/api/admin/v1/receipts", headers=finance, json={
        "bill_id": bill["id"], "amount": bill["amount_due"], "received_at": "2026-12-02", "method": "bank",
    })
    assert paid.status_code == 200, paid.text
    assert paid.json()["data"]["bill_status"] == "paid"
    assert leasing  # leasing token was issued; lead permission is separate from this flow
