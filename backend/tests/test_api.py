import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.database import Base, get_db
from app.main import app

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


@pytest.fixture
def client():
    return TestClient(app)


def register_and_headers(client: TestClient, phone: str = "9876500001", shop_name: str = "Sharma Kirana") -> dict:
    resp = client.post(
        "/auth/register",
        json={
            "full_name": "Rajesh Sharma",
            "phone": phone,
            "email": f"user_{phone}@example.com",
            "password": "SecurePassword123",
            "shop_name": shop_name,
            "shop_category": "Kirana & General Store",
            "seed_demo_data": False,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    token = data["access_token"]
    shop_id = data["user"]["active_shop"]["id"]
    return {
        "Authorization": f"Bearer {token}",
        "X-Shop-Id": shop_id,
    }


def test_health_and_authentication(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    # Register
    headers = register_and_headers(client, phone="9900112233")

    # Get Me
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["phone"] == "9900112233"

    # Login
    login = client.post(
        "/auth/login",
        json={"phone_or_email": "9900112233", "password": "SecurePassword123"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()

    # Invalid password
    bad_login = client.post(
        "/auth/login",
        json={"phone_or_email": "9900112233", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401


def test_customer_crud_and_ledger_balance_calculations(client: TestClient):
    headers = register_and_headers(client)

    # Create Ramesh with 0 opening balance and 1000 credit limit
    c_resp = client.post(
        "/customers",
        headers=headers,
        json={
            "name": "Ramesh",
            "phone": "9811111111",
            "notes": "trusted neighbor",
            "credit_limit": 1000,
            "opening_balance": 0,
        },
    )
    assert c_resp.status_code == 201
    ramesh = c_resp.json()
    ramesh_id = ramesh["id"]
    assert ramesh["current_balance"] == 0.0

    # Credit sale of ₹250
    tx1 = client.post(
        "/transactions",
        headers=headers,
        json={
            "transaction_type": "credit_sale",
            "customer_id": ramesh_id,
            "amount": 250.0,
            "description": "Chini aur Dal",
            "idempotency_key": "idem-credit-1",
        },
    )
    assert tx1.status_code == 201
    assert tx1.json()["customer_balance_after"] == 250.0

    # Duplicate idempotency key must not double-charge Ramesh
    tx1_dup = client.post(
        "/transactions",
        headers=headers,
        json={
            "transaction_type": "credit_sale",
            "customer_id": ramesh_id,
            "amount": 250.0,
            "description": "Chini aur Dal",
            "idempotency_key": "idem-credit-1",
        },
    )
    assert tx1_dup.status_code == 201
    assert tx1_dup.json()["id"] == tx1.json()["id"]

    # Partial repayment of ₹100
    tx2 = client.post(
        "/transactions",
        headers=headers,
        json={
            "transaction_type": "repayment",
            "customer_id": ramesh_id,
            "amount": 100.0,
            "payment_mode": "cash",
            "description": "Partial repayment",
        },
    )
    assert tx2.status_code == 201
    assert tx2.json()["customer_balance_after"] == 150.0

    # Repayment exceeding outstanding balance (₹200 > ₹150) must fail
    bad_repay = client.post(
        "/transactions",
        headers=headers,
        json={
            "transaction_type": "repayment",
            "customer_id": ramesh_id,
            "amount": 200.0,
            "payment_mode": "cash",
        },
    )
    assert bad_repay.status_code == 400
    assert "exceeds" in bad_repay.json()["detail"].lower()

    # Reverse the ₹100 repayment -> balance restores to ₹250 and historical record is preserved
    rev = client.post(
        f"/transactions/{tx2.json()['id']}/reverse",
        headers=headers,
        json={"reason": "Entered wrong amount"},
    )
    assert rev.status_code == 200
    assert rev.json()["transaction_type"] == "reversal"
    assert rev.json()["customer_balance_after"] == 250.0

    ledger = client.get(f"/customers/{ramesh_id}/ledger", headers=headers).json()
    assert ledger["customer"]["current_balance"] == 250.0
    assert len(ledger["transactions"]) == 3  # original credit + reversed repayment + reversal record


def test_inventory_unit_validation_and_low_stock(client: TestClient):
    headers = register_and_headers(client)

    p_resp = client.post(
        "/products",
        headers=headers,
        json={
            "name": "Pyaj (Onion)",
            "category": "Vegetables",
            "unit": "kg",
            "current_stock": 10.0,
            "min_stock_threshold": 5.0,
            "purchase_price": 25.0,
            "selling_price": 35.0,
        },
    )
    assert p_resp.status_code == 201
    pyaj = p_resp.json()
    pyaj_id = pyaj["id"]
    assert pyaj["is_low_stock"] is False

    # Incompatible unit adjustment (litre on kg product) must be rejected
    bad_unit = client.post(
        f"/products/{pyaj_id}/stock-adjustment",
        headers=headers,
        json={"operation": "subtract", "quantity": 2, "unit": "litre"},
    )
    assert bad_unit.status_code == 400

    # Compatible unit sale: 500 gram sold -> 9.5 kg remaining
    sale_tx = client.post(
        "/transactions",
        headers=headers,
        json={
            "transaction_type": "cash_sale",
            "amount": 18.0,
            "items": [{"product_id": pyaj_id, "name": "Pyaj", "quantity": 500, "unit": "gram"}],
        },
    )
    assert sale_tx.status_code == 201
    products = client.get("/products", headers=headers).json()
    assert products[0]["current_stock"] == 9.5


def test_shop_isolation_authorization(client: TestClient):
    headers_shop_a = register_and_headers(client, phone="9111111111", shop_name="Shop A")
    headers_shop_b = register_and_headers(client, phone="9222222222", shop_name="Shop B")

    cust_a = client.post(
        "/customers",
        headers=headers_shop_a,
        json={"name": "Private Customer A", "phone": "9000000001"},
    ).json()

    # Shop B cannot view Shop A's customer
    get_from_b = client.get(f"/customers/{cust_a['id']}", headers=headers_shop_b)
    assert get_from_b.status_code == 404

    # Shop B user trying to spoof X-Shop-Id of Shop A must get 403 Forbidden
    spoof_headers = {
        "Authorization": headers_shop_b["Authorization"],
        "X-Shop-Id": headers_shop_a["X-Shop-Id"],
    }
    forbidden_resp = client.get("/customers", headers=spoof_headers)
    assert forbidden_resp.status_code == 403


def test_end_to_end_multi_action_voice_command_workflow(client: TestClient):
    """
    Verifies Definition of Done (Section 24):
    1. User registers and logs in.
    2. Creates a shop.
    3. Adds Ramesh and Aman as customers.
    4. Adds Chini, Dal, and Pyaj to inventory.
    5. Speaks: "Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai."
    6. AI extracts all 3 independent actions without inventing quantities.
    7. User confirms once with idempotency key.
    8. Ledger, inventory low-stock flag, and daily summary update deterministically.
    """
    headers = register_and_headers(client, phone="9555555555", shop_name="Apna DukaanSathi Store")

    # Add Ramesh (opening balance ₹100) and Aman (opening balance ₹300)
    ramesh = client.post(
        "/customers",
        headers=headers,
        json={"name": "Ramesh", "phone": "9800000001", "opening_balance": 100},
    ).json()
    aman = client.post(
        "/customers",
        headers=headers,
        json={"name": "Aman", "phone": "9800000002", "opening_balance": 300},
    ).json()

    # Add Chini, Dal, and Pyaj to inventory
    chini = client.post(
        "/products",
        headers=headers,
        json={"name": "Chini", "unit": "kg", "current_stock": 20, "min_stock_threshold": 5, "selling_price": 44},
    ).json()
    dal = client.post(
        "/products",
        headers=headers,
        json={"name": "Dal", "unit": "kg", "current_stock": 15, "min_stock_threshold": 5, "selling_price": 140},
    ).json()
    pyaj = client.post(
        "/products",
        headers=headers,
        json={"name": "Pyaj", "unit": "kg", "current_stock": 12, "min_stock_threshold": 5, "selling_price": 35},
    ).json()

    command_text = (
        "Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, "
        "Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai."
    )

    parse_resp = client.post(
        "/voice/parse",
        headers=headers,
        json={"transcript": command_text, "language_hint": "hinglish"},
    )
    assert parse_resp.status_code == 200, parse_resp.text
    parsed = parse_resp.json()
    actions = parsed["actions"]
    assert len(actions) == 3

    # Action 1: credit_sale for Ramesh, ₹250, items chini & dal with quantity=None (not invented!)
    act1 = actions[0]
    assert act1["intent"] == "credit_sale"
    assert act1["customer_id"] == ramesh["id"]
    assert act1["amount"] == 250.0
    assert act1["requires_confirmation"] is True
    item_names = {i["name"].lower() for i in act1["items"]}
    assert "chini" in item_names and "dal" in item_names
    for item in act1["items"]:
        assert item["quantity"] is None

    # Action 2: repayment for Aman, ₹100
    act2 = actions[1]
    assert act2["intent"] == "repayment"
    assert act2["customer_id"] == aman["id"]
    assert act2["amount"] == 100.0
    assert act2["requires_confirmation"] is True

    # Action 3: low_stock_alert for Pyaj
    act3 = actions[2]
    assert act3["intent"] == "low_stock_alert"
    assert act3["product_id"] == pyaj["id"]
    assert act3["requires_confirmation"] is False

    # Execute confirmed actions
    idem_key = f"voice-exec-{uuid.uuid4()}"
    exec_resp = client.post(
        "/voice/execute",
        headers=headers,
        json={
            "voice_command_id": parsed["voice_command_id"],
            "idempotency_key": idem_key,
            "actions": actions,
        },
    )
    assert exec_resp.status_code == 200, exec_resp.text
    exec_data = exec_resp.json()
    assert exec_data["executed_count"] == 3

    # Duplicate execution with same idempotency_key must be rejected with 409 Conflict
    dup_exec = client.post(
        "/voice/execute",
        headers=headers,
        json={
            "voice_command_id": parsed["voice_command_id"],
            "idempotency_key": idem_key,
            "actions": actions,
        },
    )
    assert dup_exec.status_code == 409

    # Verify customer balances: Ramesh = 100 + 250 = 350; Aman = 300 - 100 = 200
    ramesh_after = client.get(f"/customers/{ramesh['id']}", headers=headers).json()
    aman_after = client.get(f"/customers/{aman['id']}", headers=headers).json()
    assert ramesh_after["current_balance"] == 350.0
    assert aman_after["current_balance"] == 200.0

    # Verify inventory: Chini and Dal stock counts unchanged (no quantity was stated), Pyaj flagged low stock
    low_stock_list = client.get("/inventory/low-stock", headers=headers).json()
    assert len(low_stock_list) == 1
    assert low_stock_list[0]["id"] == pyaj["id"]
    assert low_stock_list[0]["manual_low_stock_flag"] is True
    assert low_stock_list[0]["current_stock"] == 12.0

    # Verify daily summary
    daily = client.get("/reports/daily", headers=headers).json()
    assert daily["metrics"]["payments_collected"] == 100.0
    assert daily["metrics"]["total_outstanding_udhaar"] == 550.0
    assert daily["metrics"]["low_stock_count"] == 1

    # Verify Excel file persistence, status, and .xlsx download
    excel_status = client.get("/reports/excel-status", headers=headers)
    assert excel_status.status_code == 200
    es_data = excel_status.json()
    assert es_data["auto_sync_enabled"] is True
    assert es_data["exists"] is True
    assert "Customers_Khata" in es_data["sheets"]
    assert "Transactions_Ledger" in es_data["sheets"]
    assert "Inventory_Stock" in es_data["sheets"]

    excel_dl = client.get("/reports/export-excel", headers=headers)
    assert excel_dl.status_code == 200
    assert "spreadsheetml.sheet" in excel_dl.headers["content-type"]
    assert len(excel_dl.content) > 2000

