import os
import sys
import unittest
from pathlib import Path
import uuid

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.services.number_parser import (
    normalize_numbers_in_text,
    parse_single_number,
    extract_phone_digits,
    normalize_indian_mobile,
    format_exact_number,
)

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


class TestNumberParser(unittest.TestCase):
    def test_exact_non_round_numeric_digits_and_decimals(self):
        cases = [
            ("Ramesh ko 250 rupaye udhaar diya", 250.0),
            ("Ramesh ko 230 rupaye udhaar diya", 230.0),
            ("Rahul ko 140 rupaye chai ke likh do", 140.0),
            ("Rahul ko 145 rupaye likh do", 145.0),
            ("Rahul ko 165 rupaye likh do", 165.0),
            ("Priya ne 75 rupaye wapas diye", 75.0),
            ("Aman ne 125 rupaye wapas diye", 125.0),
            ("Suresh ko 99 rupaye likh do", 99.0),
            ("Suresh ko 145.50 rupaye likh do", 145.5),
            ("Suresh ko 99.75 rupaye likh do", 99.75),
            ("Ramesh ko 1,250 rupaye likh do", 1250.0),
            ("Ramesh ko 2,345.50 rupaye likh do", 2345.5),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_single_number(text), expected)

    def test_spoken_hindi_hinglish_compound_numbers(self):
        cases = [
            ("do sau pachaas rupaye", 250.0),
            ("do sau tees rupaye", 230.0),
            ("ek sau chalis rupaye", 140.0),
            ("ek sau paintalis rupaye", 145.0),
            ("ek sau painsath rupaye", 165.0),
            ("pachhattar rupaye", 75.0),
            ("sawa sau rupaye", 125.0),
            ("ek sau pachees rupaye", 125.0),
            ("ninyanwe rupaye", 99.0),
            ("dhai sau rupaye", 250.0),
            ("paune do sau rupaye", 175.0),
            ("saadhe teen sau rupaye", 350.0),
            ("2 sau 30 rupaye", 230.0),
            ("1 sau 45 rupaye", 145.0),
            ("2 30 rupaye", 230.0),
            ("1 65 rupaye", 165.0),
            ("saadhe teen kilo", 3.5),
            ("sawa do kilo", 2.25),
            ("dedh kilo", 1.5),
            ("dhai kilo", 2.5),
            ("aadha kilo", 0.5),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_single_number(text), expected)

    def test_spoken_devanagari_and_english_numbers(self):
        cases = [
            ("दो सौ तीस रुपये", 230.0),
            ("एक सौ पैंतालीस रुपये", 145.0),
            ("एक सौ पैंसठ रुपये", 165.0),
            ("पचहत्तर रुपये", 75.0),
            ("सवा सौ रुपये", 125.0),
            ("निन्यानवे रुपये", 99.0),
            ("ढाई सौ रुपये", 250.0),
            ("two hundred fifty rupees", 250.0),
            ("two hundred thirty rupees", 230.0),
            ("one hundred forty rupees", 140.0),
            ("one hundred forty five rupees", 145.0),
            ("one hundred sixty five rupees", 165.0),
            ("seventy five rupees", 75.0),
            ("one hundred twenty five rupees", 125.0),
            ("ninety nine rupees", 99.0),
            ("two thirty rupees", 230.0),
            ("one sixty five rupees", 165.0),
            ("one forty five rupees", 145.0),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_single_number(text), expected)

    def test_hindi_verb_do_is_not_converted_to_two(self):
        norm = normalize_numbers_in_text("Ramesh ke khaate mein 50 rupaye bhindi ke jod do")
        self.assertIn("50", norm)
        self.assertIn("jod do", norm)
        self.assertNotIn("jod 2", norm)

    def test_phone_digit_extraction(self):
        self.assertEqual(normalize_indian_mobile(extract_phone_digits("98765 43210")), "9876543210")
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("nine eight seven six five four three two one zero")),
            "9876543210",
        )
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("nau aath saat chhah paanch chaar teen do ek shunya")),
            "9876543210",
        )
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("+91 98 double 7 654321")),
            "9877654321",
        )
        self.assertEqual(format_exact_number(145.50), "145.5")
        self.assertEqual(format_exact_number(230.0), "230")


class TestFullStackUpgrades(unittest.TestCase):
    def setUp(self):
        from app.security import _RATE_BUCKETS
        _RATE_BUCKETS.clear()
        app.dependency_overrides[get_db] = override_get_db
        Base.metadata.drop_all(bind=test_engine)
        Base.metadata.create_all(bind=test_engine)
        self.client = TestClient(app)

    def _register_fresh_shop(self, phone: str, shop_name: str, category: str, seed_demo_data: bool = True) -> tuple[dict, dict]:
        resp = self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Owner",
                "phone": phone,
                "email": f"owner_{phone}@example.com",
                "password": "Password123",
                "shop_name": shop_name,
                "shop_category": category,
                "seed_demo_data": seed_demo_data,  # Backend MUST ignore this and stay 100% fresh!
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        data = resp.json()
        headers = {
            "Authorization": f"Bearer {data['access_token']}",
            "X-Shop-Id": data["user"]["active_shop"]["id"],
        }
        return headers, data

    # --- Requirement 1: Strict Data Isolation ---
    def test_fresh_account_never_receives_demo_data_and_blocks_demo_endpoints(self):
        headers, data = self._register_fresh_shop("9000011111", "Moonlight Cafe", "Tea Stall & Cafe", seed_demo_data=True)
        self.assertFalse(data["user"]["active_shop"]["is_demo"])

        self.assertEqual(self.client.get("/customers", headers=headers).json(), [])
        self.assertEqual(self.client.get("/products", headers=headers).json(), [])
        self.assertEqual(self.client.get("/transactions", headers=headers).json(), [])
        self.assertEqual(self.client.get("/expenses", headers=headers).json(), [])

        # Demo endpoints MUST reject real accounts with 403
        self.assertEqual(self.client.post("/shops/seed-demo", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/shops/switch-mode", headers=headers, json={"mode": "sabzi"}).status_code, 403)

        # Voice switch store mode MUST NOT inject fake data into real accounts
        v_resp = self.client.post("/voice/direct", headers=headers, json={"transcript": "Sabzi shop mode"})
        self.assertEqual(v_resp.status_code, 200)
        self.assertEqual(self.client.get("/customers", headers=headers).json(), [])
        self.assertEqual(self.client.get("/products", headers=headers).json(), [])

        # Dedicated Demo Account endpoint DOES have demo data and is isolated from Moonlight Cafe
        demo_resp = self.client.post("/auth/demo", json={"mode": "kirana"})
        self.assertEqual(demo_resp.status_code, 201, demo_resp.text)
        demo_data = demo_resp.json()
        self.assertTrue(demo_data["user"]["active_shop"]["is_demo"])
        demo_headers = {
            "Authorization": f"Bearer {demo_data['access_token']}",
            "X-Shop-Id": demo_data["user"]["active_shop"]["id"],
        }
        self.assertGreater(len(self.client.get("/customers", headers=demo_headers).json()), 0)
        self.assertGreater(len(self.client.get("/products", headers=demo_headers).json()), 0)
        # Real cafe account STILL completely empty!
        self.assertEqual(self.client.get("/customers", headers=headers).json(), [])
        self.assertEqual(self.client.get("/products", headers=headers).json(), [])

    # --- Requirement 2 & 3: Exact Non-Round Numbers + Cafe Context ("Rahul ne chini li") ---
    def test_exact_non_round_amounts_and_cafe_natural_command(self):
        headers, _ = self._register_fresh_shop("9000022222", "Aroma Cafe", "Tea Stall & Cafe")

        # Test exact non-round udhaar & repayment via voice (230, 145, 165, 75, 99, 125)
        r1 = self.client.post("/voice/direct", headers=headers, json={"transcript": "Karan ke khaate mein do sau tees rupaye chai ke likh do"})
        self.assertEqual(r1.status_code, 200)
        # Clear follow-up phone session before testing next amounts
        self.client.post("/voice/session/reset", headers=headers)

        customers = self.client.get("/customers", headers=headers).json()
        karan = next(c for c in customers if c["name"] == "Karan")
        self.assertEqual(karan["current_balance"], 230.0)

        # Add 145 via spoken English and 165 via digits
        self.client.post("/voice/direct", headers=headers, json={"transcript": "Karan ke khaate mein one hundred forty five rupees likh do"})
        self.client.post("/voice/session/reset", headers=headers)
        karan = self.client.get(f"/customers/{karan['id']}", headers=headers).json()
        self.assertEqual(karan["current_balance"], 375.0)  # 230 + 145

        self.client.post("/voice/direct", headers=headers, json={"transcript": "Karan ne pachhattar rupaye wapas diye"})
        self.client.post("/voice/session/reset", headers=headers)
        karan = self.client.get(f"/customers/{karan['id']}", headers=headers).json()
        self.assertEqual(karan["current_balance"], 300.0)  # 375 - 75

        # Cafe command: "Rahul ne chini li" (when Chini isn't priced yet -> asks for exact amount -> vendor replies "165")
        c_turn1 = self.client.post("/voice/direct", headers=headers, json={"transcript": "Rahul ne chini li"}).json()
        self.assertEqual(c_turn1["status"], "needs_clarification")
        self.assertEqual(c_turn1["conversation_state"]["pending_flow"], "awaiting_missing_amount")
        self.assertIn("Rahul", c_turn1["tts_message"])

        c_turn2 = self.client.post("/voice/direct", headers=headers, json={"transcript": "165 rupaye"}).json()
        self.assertEqual(c_turn2["status"], "executed")
        customers = self.client.get("/customers", headers=headers).json()
        rahul = next(c for c in customers if c["name"] == "Rahul")
        self.assertEqual(rahul["current_balance"], 165.0)

    # --- Requirement 4.1: Bulk Stock Addition + Automatic Rate Follow-up ---
    def test_bulk_stock_addition_and_rate_followup_in_any_order(self):
        headers, _ = self._register_fresh_shop("9000033333", "Fresh Sabzi Mandi", "Fruits & Vegetable Vendor")

        # Turn 1: Vendor speaks 5 items at once in Hinglish
        t1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "mere paas aaj 30 kg aloo , 15 kg bhindi , 30 kg gobi , 10 kg dhaniya or 30 kg tamatar h"},
        )
        self.assertEqual(t1.status_code, 200, t1.text)
        d1 = t1.json()
        self.assertEqual(d1["status"], "executed")
        self.assertEqual(d1["conversation_state"]["pending_flow"], "awaiting_stock_rates")
        self.assertTrue(d1["conversation_state"]["is_expecting_reply"])
        self.assertIn("rate", d1["tts_message"].lower())

        prods = self.client.get("/products", headers=headers).json()
        self.assertEqual(len(prods), 5)
        by_name = {p["name"].lower(): p for p in prods}
        self.assertEqual(by_name["aloo"]["current_stock"], 30.0)
        self.assertEqual(by_name["bhindi"]["current_stock"], 15.0)
        self.assertEqual(by_name["gobi"]["current_stock"], 30.0)
        self.assertEqual(by_name["dhaniya"]["current_stock"], 10.0)
        self.assertEqual(by_name["tamatar"]["current_stock"], 30.0)

        # Turn 2: Vendor replies with non-round exact rates in scrambled order
        t2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "tamatar 38, gobi paintalis, aloo 25, dhaniya 15, bhindi 65"},
        )
        self.assertEqual(t2.status_code, 200, t2.text)
        d2 = t2.json()
        self.assertEqual(d2["status"], "executed")
        self.assertFalse(d2["conversation_state"]["is_expecting_reply"])

        prods_after = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(prods_after["aloo"]["selling_price"], 25.0)
        self.assertEqual(prods_after["bhindi"]["selling_price"], 65.0)
        self.assertEqual(prods_after["gobi"]["selling_price"], 45.0)
        self.assertEqual(prods_after["dhaniya"]["selling_price"], 15.0)
        self.assertEqual(prods_after["tamatar"]["selling_price"], 38.0)

    # --- Requirement 4.2 & 5: Customer Creation + Khata Entry + 10-Digit Phone Capture + WhatsApp Automation ---
    def test_customer_creation_entry_chunked_phone_capture_and_whatsapp_trigger(self):
        headers, _ = self._register_fresh_shop("9000044444", "Green Sabzi Shop", "Fruits & Vegetable Vendor")

        # Turn 1: Create customer & add 50 rupee bhindi entry
        t1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Ramesh ka khata banao or usme 50 rupee bhindi ke jod do"},
        )
        self.assertEqual(t1.status_code, 200, t1.text)
        d1 = t1.json()
        self.assertEqual(d1["status"], "executed")
        self.assertEqual(d1["conversation_state"]["pending_flow"], "awaiting_customer_phone")
        self.assertEqual(d1["conversation_state"]["listen_mode"], "phone_number")
        self.assertIn("mobile number", d1["tts_message"].lower())

        # Missing-phone WhatsApp alert returned cleanly (no crash!)
        self.assertEqual(len(d1["whatsapp_receipts"]), 1)
        self.assertEqual(d1["whatsapp_receipts"][0]["status"], "missing_phone")
        self.assertIn("Ramesh", d1["whatsapp_receipts"][0]["alert_message"])

        customers = self.client.get("/customers", headers=headers).json()
        self.assertEqual(len(customers), 1)
        self.assertEqual(customers[0]["name"], "Ramesh")
        self.assertEqual(customers[0]["current_balance"], 50.0)
        self.assertIsNone(customers[0]["phone"])

        # Turn 2A: Vendor dictates first 5 digits, pauses
        t2 = self.client.post("/voice/direct", headers=headers, json={"transcript": "9 8 7 6 5"}).json()
        self.assertEqual(t2["status"], "needs_clarification")
        self.assertEqual(t2["conversation_state"]["pending_flow"], "awaiting_customer_phone")
        self.assertIn("98765", t2["tts_message"])

        # Turn 2B: Vendor dictates remaining 5 digits in words -> captures full 10-digit number & triggers WhatsApp receipt!
        t3 = self.client.post("/voice/direct", headers=headers, json={"transcript": "four three two one zero"}).json()
        self.assertEqual(t3["status"], "executed")
        self.assertFalse(t3["conversation_state"]["is_expecting_reply"])
        self.assertEqual(len(t3["whatsapp_receipts"]), 1)
        self.assertEqual(t3["whatsapp_receipts"][0]["status"], "triggered")
        self.assertEqual(t3["whatsapp_receipts"][0]["customer_phone"], "9876543210")
        self.assertIn("919876543210", t3["whatsapp_receipts"][0]["whatsapp_url"])

        ramesh_after = self.client.get(f"/customers/{customers[0]['id']}", headers=headers).json()
        self.assertEqual(ramesh_after["phone"], "9876543210")

    def test_customer_creation_no_phone_polite_language_matched_reply(self):
        headers, _ = self._register_fresh_shop("9000055555", "Apna Store", "Kirana & General Store")

        # English flow -> vendor says they don't have the number -> polite English reply
        t1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Create Vikram's account and add 145 rupees for sugar"},
        ).json()
        self.assertEqual(t1["conversation_state"]["pending_flow"], "awaiting_customer_phone")
        self.assertEqual(t1["conversation_state"]["detected_language"], "english")

        t2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "I don't have his number"},
        ).json()
        self.assertEqual(t2["status"], "executed")
        self.assertFalse(t2["conversation_state"]["is_expecting_reply"])
        self.assertIn("next time", t2["tts_message"].lower())

        # Khata entry of ₹145 MUST still be saved without blocking!
        vikram = self.client.get("/customers", headers=headers).json()[0]
        self.assertEqual(vikram["name"], "Vikram")
        self.assertEqual(vikram["current_balance"], 145.0)
        self.assertIsNone(vikram["phone"])

        # Hindi Devanagari flow -> vendor says "मेरे पास नंबर नहीं है" -> polite Hindi Devanagari reply
        h1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "सुरेश का खाता बनाओ और उसमें 99 रुपये भिंडी के जोड़ दो"},
        ).json()
        self.assertEqual(h1["conversation_state"]["pending_flow"], "awaiting_customer_phone")
        self.assertEqual(h1["conversation_state"]["detected_language"], "hindi")

        h2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "मेरे पास नंबर नहीं है"},
        ).json()
        self.assertEqual(h2["status"], "executed")
        self.assertIn("अगली बार", h2["tts_message"])

    def test_manual_transaction_auto_whatsapp_and_missing_phone_alert(self):
        headers, _ = self._register_fresh_shop("9000066666", "Daily Mart", "Kirana & General Store")

        # Customer without phone
        c_no_phone = self.client.post("/customers", headers=headers, json={"name": "Meera"}).json()
        tx1 = self.client.post(
            "/transactions",
            headers=headers,
            json={
                "transaction_type": "credit_sale",
                "customer_id": c_no_phone["id"],
                "amount": 145.5,
                "description": "Groceries",
            },
        )
        self.assertEqual(tx1.status_code, 201)
        tx1_data = tx1.json()
        self.assertEqual(tx1_data["amount"], 145.5)
        self.assertEqual(tx1_data["whatsapp_receipt"]["status"], "missing_phone")
        self.assertIn("Meera", tx1_data["whatsapp_receipt"]["alert_message"])

        # Customer with phone
        c_with_phone = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Anil", "phone": "9812345678"},
        ).json()
        tx2 = self.client.post(
            "/transactions",
            headers=headers,
            json={
                "transaction_type": "credit_sale",
                "customer_id": c_with_phone["id"],
                "amount": 230.0,
                "description": "Atta & Chini",
            },
        )
        self.assertEqual(tx2.status_code, 201)
        tx2_data = tx2.json()
        self.assertEqual(tx2_data["whatsapp_receipt"]["status"], "triggered")
        self.assertEqual(tx2_data["whatsapp_receipt"]["customer_phone"], "9812345678")
        self.assertTrue(tx2_data["whatsapp_receipt"]["receipt_filename"].endswith(".pdf"))
        self.assertTrue(tx2_data["whatsapp_receipt"]["pdf_generated"])
        self.assertGreater(tx2_data["whatsapp_receipt"]["pdf_size_bytes"], 200)
        self.assertTrue(tx2_data["whatsapp_receipt"]["clipboard_copied"])
        self.assertTrue(tx2_data["whatsapp_receipt"]["pdf_attached"])
        self.assertEqual(tx2_data["whatsapp_receipt"]["delivery_status"], "attached_to_clipboard")
        self.assertEqual(tx2_data["whatsapp_receipt"]["attachment_method"], "attached_to_clipboard")

    # --- Phase 2.1: Multi-Item Bulk Inventory (With Commas, Without Commas, Item-First) ---
    def test_multi_item_bulk_inventory_with_and_without_commas_and_item_first(self):
        headers, _ = self._register_fresh_shop("9000077777", "Kisan Fresh Sabzi", "Fruits & Vegetable Vendor")

        # 1. With commas + "add karo" (4 items — none may be dropped!)
        r1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "30 kg aloo, 15 kg bhindi, 30 kg gobi, 10 kg dhaniya add karo"},
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        self.assertEqual(r1.json()["conversation_state"]["pending_flow"], "awaiting_stock_rates")
        self.client.post("/voice/session/reset", headers=headers)

        prods = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(len(prods), 4)
        self.assertEqual(prods["aloo"]["current_stock"], 30.0)
        self.assertEqual(prods["bhindi"]["current_stock"], 15.0)
        self.assertEqual(prods["gobi"]["current_stock"], 30.0)
        self.assertEqual(prods["dhaniya"]["current_stock"], 10.0)

        # 2. WITHOUT commas (raw Web Speech output, 4 more items)
        r2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "25 kg tamatar 12 kg pyaj 8 kg mirch 20 kg matar add karo"},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.client.post("/voice/session/reset", headers=headers)

        prods2 = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(len(prods2), 8)
        self.assertEqual(prods2["tamatar"]["current_stock"], 25.0)
        self.assertEqual(prods2["pyaj"]["current_stock"], 12.0)
        self.assertEqual(prods2["mirch"]["current_stock"], 8.0)
        self.assertEqual(prods2["matar"]["current_stock"], 20.0)

        # 3. Item-first unpunctuated order ("baingan 14 kg lauki 18 kg palak 6 kg gajar 22 kg add karo")
        r3 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "baingan 14 kg lauki 18 kg palak 6 kg gajar 22 kg add karo"},
        )
        self.assertEqual(r3.status_code, 200, r3.text)
        self.client.post("/voice/session/reset", headers=headers)

        prods3 = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(len(prods3), 12)
        self.assertEqual(prods3["baingan"]["current_stock"], 14.0)
        self.assertEqual(prods3["lauki"]["current_stock"], 18.0)
        self.assertEqual(prods3["palak"]["current_stock"], 6.0)
        self.assertEqual(prods3["gajar"]["current_stock"], 22.0)

    # --- Phase 2.1B: Dual Purchase (Cost) + Selling Prices Across Multiple Items ---
    def test_dual_cost_and_selling_prices_followup_standalone_and_inline(self):
        headers, _ = self._register_fresh_shop("9000088888", "Subzi Wholesale Hub", "Fruits & Vegetable Vendor")

        # Turn 1: Add 4 items without rates -> asks for BOTH purchase/cost and selling prices
        t1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "30 kg aloo, 15 kg bhindi, 30 kg gobi, 10 kg dhaniya add karo"},
        ).json()
        self.assertEqual(t1["conversation_state"]["pending_flow"], "awaiting_stock_rates")
        self.assertIn("cost", t1["tts_message"].lower())
        self.assertIn("selling", t1["tts_message"].lower())

        # Turn 2: Reply with dual Hindi/Hinglish cost + selling rates for first 2 items
        t2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "aloo 20 mein kharida 30 mein bechna hai, bhindi 35 mein kharidi 50 mein bechni hai"},
        ).json()
        self.assertEqual(t2["status"], "executed")
        self.assertTrue(t2["conversation_state"]["is_expecting_reply"])  # Gobi & Dhaniya still pending

        prods_mid = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(prods_mid["aloo"]["purchase_price"], 20.0)
        self.assertEqual(prods_mid["aloo"]["selling_price"], 30.0)
        self.assertEqual(prods_mid["bhindi"]["purchase_price"], 35.0)
        self.assertEqual(prods_mid["bhindi"]["selling_price"], 50.0)

        # Turn 3: Reply with English "cost rate X, selling rate Y" (including inner commas!) for remaining 2 items
        t3 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "gobi cost rate 22, selling rate 38, dhaniya cost rate 12, selling rate 25"},
        ).json()
        self.assertEqual(t3["status"], "executed")
        self.assertFalse(t3["conversation_state"]["is_expecting_reply"])

        prods_all = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(prods_all["gobi"]["purchase_price"], 22.0)
        self.assertEqual(prods_all["gobi"]["selling_price"], 38.0)
        self.assertEqual(prods_all["dhaniya"]["purchase_price"], 12.0)
        self.assertEqual(prods_all["dhaniya"]["selling_price"], 25.0)

        # Turn 4: Standalone multi-item dual-rate update WITHOUT commas
        t4 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "aloo 24 mein kharida 34 mein bechna hai bhindi 40 mein kharidi 58 mein bechni hai"},
        ).json()
        self.assertEqual(t4["status"], "executed")
        prods_upd = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(prods_upd["aloo"]["purchase_price"], 24.0)
        self.assertEqual(prods_upd["aloo"]["selling_price"], 34.0)
        self.assertEqual(prods_upd["bhindi"]["purchase_price"], 40.0)
        self.assertEqual(prods_upd["bhindi"]["selling_price"], 58.0)

        # Turn 5: Inline bulk stock + dual cost & selling prices in ONE utterance
        t5 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "20 kg pyaj 18 mein kharida 28 mein bechna hai, 15 kg tamatar 25 mein kharida 40 mein bechna hai"},
        ).json()
        self.assertEqual(t5["status"], "executed")
        self.assertFalse(t5["conversation_state"]["is_expecting_reply"])
        prods_inline = {p["name"].lower(): p for p in self.client.get("/products", headers=headers).json()}
        self.assertEqual(prods_inline["pyaj"]["current_stock"], 20.0)
        self.assertEqual(prods_inline["pyaj"]["purchase_price"], 18.0)
        self.assertEqual(prods_inline["pyaj"]["selling_price"], 28.0)
        self.assertEqual(prods_inline["tamatar"]["current_stock"], 15.0)
        self.assertEqual(prods_inline["tamatar"]["purchase_price"], 25.0)
        self.assertEqual(prods_inline["tamatar"]["selling_price"], 40.0)

    # --- Phase 2.2: WhatsApp Receipt PDF File Generation & Auto-Attachment Verification ---
    def test_whatsapp_receipt_pdf_file_and_attachment_metadata(self):
        headers, _ = self._register_fresh_shop("9000099999", "Sharma Traders", "Kirana & General Store")

        cust = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Rajesh", "phone": "9811223344"},
        ).json()

        v_resp = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Rajesh ke khaate mein 145 rupaye chini ke likh do"},
        )
        self.assertEqual(v_resp.status_code, 200, v_resp.text)
        data = v_resp.json()
        self.assertEqual(len(data["whatsapp_receipts"]), 1)
        wa = data["whatsapp_receipts"][0]
        self.assertEqual(wa["status"], "triggered")
        self.assertEqual(wa["customer_phone"], "9811223344")
        self.assertTrue(wa["pdf_generated"])
        self.assertGreater(wa["pdf_size_bytes"], 200)
        self.assertTrue(wa["clipboard_copied"])
        self.assertTrue(wa["pdf_attached"])
        self.assertEqual(wa["delivery_status"], "attached_to_clipboard")
        self.assertEqual(wa["attachment_method"], "attached_to_clipboard")
        self.assertEqual(wa["receipt_pdf_url"], "/reports/receipt-pdf")
        self.assertIn("919811223344", wa["whatsapp_url"])

        pdf_file = Path(wa["receipt_pdf_path"])
        self.assertTrue(pdf_file.exists(), f"Expected receipt PDF to exist at {pdf_file}")
        pdf_raw = pdf_file.read_bytes()
        self.assertTrue(pdf_raw.startswith(b"%PDF-"))
        self.assertIn(b"Rs. 145.00", pdf_raw)

        # Verify /reports/receipt-pdf endpoint returns valid PDF bytes & attachment headers
        pdf_resp = self.client.post(
            "/reports/receipt-pdf",
            headers=headers,
            json={
                "customer_name": cust["name"],
                "customer_phone": cust["phone"],
                "receipt_type": "Udhaar Khata Receipt",
                "amount": 145.0,
                "total_credit": 145.0,
                "total_repaid": 0.0,
                "current_balance": 145.0,
                "description": "Chini",
                "open_whatsapp": True,
            },
        )
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))
        self.assertIn(b"Rs. 145.00", pdf_resp.content)
        self.assertIn(b"Chini", pdf_resp.content)
        self.assertEqual(pdf_resp.headers.get("x-pdf-attachment-method"), "attached_to_clipboard")
        self.assertEqual(pdf_resp.headers.get("x-pdf-clipboard-copied"), "true")

    # --- Regression Test: ₹50 Khata Update PDF Content, Non-Round Figures & Clipboard Fallback Resilience ---
    def test_khata_update_50_rupee_pdf_contents_and_clipboard_fallback_resilience(self):
        from unittest.mock import patch

        headers, _ = self._register_fresh_shop("9000012345", "Fresh Sabzi Corner", "Fruits & Vegetable Vendor")
        cust = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Ramesh", "phone": "9876543210"},
        ).json()

        # 1. Voice ₹50 udhaar for bhindi -> valid non-empty PDF with exact Rs. 50.00 & item details
        v_resp = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Ramesh ke khaate mein 50 rupaye bhindi ke jod do"},
        )
        self.assertEqual(v_resp.status_code, 200, v_resp.text)
        wa = v_resp.json()["whatsapp_receipts"][0]
        self.assertEqual(wa["status"], "triggered")
        self.assertTrue(wa["pdf_generated"])
        self.assertGreater(wa["pdf_size_bytes"], 200)
        self.assertEqual(wa["delivery_status"], "attached_to_clipboard")
        pdf_bytes = Path(wa["receipt_pdf_path"]).read_bytes()
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertIn(b"Rs. 50.00", pdf_bytes)
        self.assertIn(b"Bhindi", pdf_bytes)

        # 2. Simulate Windows clipboard failure (returns False) -> khata update STILL succeeds & PDF still generated!
        with patch("app.services.tts_and_pdf_service.copy_file_to_windows_clipboard_hdrop", return_value=False):
            tx_resp = self.client.post(
                "/transactions",
                headers=headers,
                json={
                    "transaction_type": "credit_sale",
                    "customer_id": cust["id"],
                    "amount": 145.5,
                    "description": "Tamatar & Aloo",
                },
            )
        self.assertEqual(tx_resp.status_code, 201, tx_resp.text)
        tx_wa = tx_resp.json()["whatsapp_receipt"]
        self.assertEqual(tx_wa["status"], "triggered")
        self.assertTrue(tx_wa["pdf_generated"])
        self.assertFalse(tx_wa["clipboard_copied"])
        self.assertEqual(tx_wa["delivery_status"], "pdf_downloaded")
        pdf2_bytes = Path(tx_wa["receipt_pdf_path"]).read_bytes()
        self.assertIn(b"Rs. 145.50", pdf2_bytes)
        self.assertIn(b"Tamatar & Aloo", pdf2_bytes)

        # 3. Simulate unexpected exception in clipboard/WhatsApp helper -> never crashes khata update!
        with patch("app.services.whatsapp_receipt_service.prepare_and_attach_pdf_to_whatsapp", side_effect=RuntimeError("Clipboard busy")):
            tx_resp2 = self.client.post(
                "/transactions",
                headers=headers,
                json={
                    "transaction_type": "repayment",
                    "customer_id": cust["id"],
                    "amount": 75.0,
                    "payment_mode": "upi",
                    "description": "UPI partial repayment",
                },
            )
        self.assertEqual(tx_resp2.status_code, 201, tx_resp2.text)
        tx_wa2 = tx_resp2.json()["whatsapp_receipt"]
        self.assertEqual(tx_wa2["status"], "triggered")
        self.assertTrue(tx_wa2["pdf_generated"])
        self.assertFalse(tx_wa2["clipboard_copied"])
        self.assertEqual(tx_wa2["delivery_status"], "pdf_downloaded")
        self.assertTrue(Path(tx_wa2["receipt_pdf_path"]).exists())

    # --- Final Submission Upgrade 1 & 2: Repayment / Deduction Intent + "Ansh" vs "Panch" Phonetic Matching ---
    def test_repayment_deduction_phrases_and_ansh_vs_panch_anti_mishearing(self):
        headers, _ = self._register_fresh_shop("9000011223", "Suhani Kirana Store", "Kirana & General Store")

        # Seed existing customers Suhani (balance ₹500) and Ansh (balance ₹300)
        suhani = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Suhani", "phone": "9810001122", "opening_balance": 500},
        ).json()
        ansh = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Ansh", "phone": "9820003344", "opening_balance": 300},
        ).json()

        # 1A. "Suhani ke khate mein se ₹200 kaat do" -> MUST map to repayment (-200 -> ₹300 balance)
        p1 = self.client.post(
            "/voice/parse",
            headers=headers,
            json={"transcript": "Suhani ke khate mein se ₹200 kaat do"},
        ).json()
        self.assertEqual(p1["actions"][0]["intent"], "repayment")
        self.assertEqual(p1["actions"][0]["customer_id"], suhani["id"])
        self.assertEqual(p1["actions"][0]["amount"], 200.0)

        d1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Suhani ke khate mein se ₹200 kaat do"},
        )
        self.assertEqual(d1.status_code, 200, d1.text)
        self.assertEqual(d1.json()["executed"]["results"][0]["intent"], "repayment")
        suhani_after1 = self.client.get(f"/customers/{suhani['id']}", headers=headers).json()
        self.assertEqual(suhani_after1["current_balance"], 300.0)

        # 1B. "Suhani se 145 kam karo" -> repayment with exact non-round deduction (-145 -> ₹155)
        d2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Suhani se 145 kam karo"},
        )
        self.assertEqual(d2.status_code, 200, d2.text)
        suhani_after2 = self.client.get(f"/customers/{suhani['id']}", headers=headers).json()
        self.assertEqual(suhani_after2["current_balance"], 155.0)

        # 2A. Direct Ansh repayment: "Ansh ne mujhe ₹120 wapas kar diye" -> (-120 -> ₹180)
        d3 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Ansh ne mujhe ₹120 wapas kar diye"},
        )
        self.assertEqual(d3.status_code, 200, d3.text)
        ansh_after1 = self.client.get(f"/customers/{ansh['id']}", headers=headers).json()
        self.assertEqual(ansh_after1["current_balance"], 180.0)

        # 2B. STT mishearing "Panch ne mujhe ₹120 wapas kar diye" -> MUST resolve to existing "Ansh", NEVER create "Panch" or "Mujhe"!
        d4 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Panch ne mujhe ₹120 wapas kar diye"},
        )
        self.assertEqual(d4.status_code, 200, d4.text)
        self.assertEqual(d4.json()["executed"]["results"][0]["intent"], "repayment")
        ansh_after2 = self.client.get(f"/customers/{ansh['id']}", headers=headers).json()
        self.assertEqual(ansh_after2["current_balance"], 60.0)  # 180 - 120

        # 2C. "Ansh ne 25 de diye" -> "de diye" without udhaar-add words maps to repayment (-25 -> ₹35)
        d5 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Ansh ne 25 de diye"},
        )
        self.assertEqual(d5.status_code, 200, d5.text)
        ansh_after3 = self.client.get(f"/customers/{ansh['id']}", headers=headers).json()
        self.assertEqual(ansh_after3["current_balance"], 35.0)

        # Verify NO spurious "Panch" or "Mujhe" customer was ever created
        all_custs = self.client.get("/customers", headers=headers).json()
        self.assertEqual({c["name"] for c in all_custs}, {"Suhani", "Ansh"})

        # 2D. Unknown customer on repayment MUST ask for clarification instead of creating a fake customer
        d_unknown = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Kallu ne mujhe 50 wapas kar diye"},
        ).json()
        self.assertEqual(d_unknown["status"], "needs_clarification")
        all_custs_after = self.client.get("/customers", headers=headers).json()
        self.assertEqual({c["name"] for c in all_custs_after}, {"Suhani", "Ansh"})

    # --- Final Submission Upgrade 3: Hindi/Hinglish/Devanagari Phone Capture + Wrong-Number Protection ---
    def test_hindi_phone_capture_and_wrong_number_protection(self):
        # Unit-level checks on Devanagari, double/triple, and verb/homophone protection
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("नौ आठ सात छह पाँच चार तीन दो एक शून्य")),
            "9876543210",
        )
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("number likh do 98 triple 7 65432")),
            "9877765432",
        )
        self.assertEqual(
            normalize_indian_mobile(extract_phone_digits("for Ramesh 9876543210")),
            "9876543210",
        )

        headers, _ = self._register_fresh_shop("9000011224", "Surya Store", "Kirana & General Store")
        self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Kavita ka naya khata banao aur usme 99 rupaye dal ke jod do"},
        )

        # 1. Incomplete 4 digits -> accumulates, does NOT send WhatsApp
        r_part1 = self.client.post("/voice/direct", headers=headers, json={"transcript": "nau aath saat chhah"}).json()
        self.assertEqual(r_part1["status"], "needs_clarification")
        self.assertEqual(r_part1["whatsapp_receipts"], [])

        # 2. Invalid 10-digit number starting with '1' -> wrong-number guard rejects it, never triggers WhatsApp!
        self.client.post("/voice/direct", headers=headers, json={"transcript": "galat phir se"})
        r_bad = self.client.post("/voice/direct", headers=headers, json={"transcript": "1 2 3 4 5 6 7 8 9 0"}).json()
        self.assertEqual(r_bad["status"], "needs_clarification")
        self.assertEqual(r_bad["whatsapp_receipts"], [])
        self.assertIn("6", r_bad["tts_message"])

        # 3. Real Hindi/Devanagari/Hinglish 10-digit phone across 2 chunks -> captures 9877765432 & triggers WhatsApp + PDF
        self.client.post("/voice/direct", headers=headers, json={"transcript": "नौ आठ डबल सात"}).json()
        r_ok = self.client.post("/voice/direct", headers=headers, json={"transcript": "7 6 5 4 3 2"}).json()
        self.assertEqual(r_ok["status"], "executed")
        self.assertEqual(len(r_ok["whatsapp_receipts"]), 1)
        wa = r_ok["whatsapp_receipts"][0]
        self.assertEqual(wa["customer_phone"], "9877765432")
        self.assertTrue(wa["pdf_generated"])
        self.assertTrue(Path(wa["receipt_pdf_path"]).exists())

    # --- Final Submission Upgrade 4: Semantic LLM Extraction + Safe Deterministic Fallback ---
    def test_semantic_llm_parse_and_safe_fallback_on_failure(self):
        from unittest.mock import patch, MagicMock
        from app.config import settings

        headers, _ = self._register_fresh_shop("9000011225", "Mohan Cafe", "Tea Stall & Cafe")
        self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Ansh", "phone": "9811122233", "opening_balance": 250},
        )

        # Mock non-test environment temporarily to exercise LLM semantic branch -> grounded JSON -> failure fallback
        orig_env = settings.ENVIRONMENT
        orig_key = settings.GEMINI_API_KEY
        orig_prov = settings.AI_PROVIDER
        try:
            settings.ENVIRONMENT = "development"
            settings.GEMINI_API_KEY = "test-gemini-key"
            settings.AI_PROVIDER = "gemini"

            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"actions": [{"intent": "repayment", "customer_name": "Panch", "amount": 120, "payment_mode": "upi", "items": []}]}'
                                }
                            ]
                        }
                    }
                ]
            }
            with patch("app.services.ai_voice_service.httpx.post", return_value=mock_resp):
                p_llm = self.client.post(
                    "/voice/parse",
                    headers=headers,
                    json={"transcript": "Panch ne 120 bheje gpay se"},
                ).json()
            self.assertIn("gemini-semantic", p_llm["provider_used"])
            self.assertEqual(p_llm["actions"][0]["intent"], "repayment")
            self.assertEqual(p_llm["actions"][0]["customer_name"], "Ansh")  # Grounded via phonetic matcher!
            self.assertEqual(p_llm["actions"][0]["amount"], 120.0)

            # Simulate LLM network timeout -> seamlessly falls back to deterministic NLP engine!
            with patch("app.services.ai_voice_service.httpx.post", side_effect=RuntimeError("Timeout")):
                p_fb = self.client.post(
                    "/voice/parse",
                    headers=headers,
                    json={"transcript": "Ansh ne mujhe 120 wapas kar diye"},
                ).json()
            self.assertEqual(p_fb["provider_used"], "dukaansathi-nlp-engine")
            self.assertEqual(p_fb["actions"][0]["intent"], "repayment")
            self.assertEqual(p_fb["actions"][0]["customer_name"], "Ansh")
            self.assertEqual(p_fb["actions"][0]["amount"], 120.0)
        finally:
            settings.ENVIRONMENT = orig_env
            settings.GEMINI_API_KEY = orig_key
            settings.AI_PROVIDER = orig_prov

    # --- Regression Fixes: Deduction Direction + Auto WhatsApp PDF Attachment ---
    def test_deduction_phrases_always_reduce_balance_never_add(self):
        from unittest.mock import patch, MagicMock
        from app.config import settings

        headers, _ = self._register_fresh_shop("9000011226", "Gupta Store", "Kirana Store")
        c_res = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Suhani", "phone": "9812345678", "opening_balance": 500},
        )
        self.assertEqual(c_res.status_code, 201, c_res.text)
        suhani_id = c_res.json()["id"]

        # 1. Exact user scenario: "Suhani ke khate mein se ₹250 ghata do" -> must reduce 500 -> 250!
        res = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Suhani ke khate mein se ₹250 ghata do"},
        )
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["status"], "executed")
        self.assertEqual(data["parsed"]["actions"][0]["intent"], "repayment")
        self.assertEqual(data["parsed"]["actions"][0]["amount"], 250.0)
        self.assertEqual(data["parsed"]["actions"][0]["payment_mode"], "cash")

        cust_after = self.client.get(f"/customers/{suhani_id}", headers=headers).json()
        self.assertEqual(cust_after["current_balance"], 250.0)
        self.assertEqual(cust_after["total_repaid"], 250.0)
        self.assertEqual(cust_after["total_credit"], 500.0)

        # Verify PDF receipt + automatic attachment metadata generated on deduction with valid phone
        self.assertEqual(len(data["whatsapp_receipts"]), 1)
        wa = data["whatsapp_receipts"][0]
        self.assertEqual(wa["customer_phone"], "9812345678")
        self.assertTrue(wa["pdf_generated"])
        self.assertTrue(wa["clipboard_copied"])
        self.assertTrue(wa["pdf_attached"])
        self.assertEqual(wa["delivery_status"], "attached_to_clipboard")
        self.assertEqual(wa["attachment_method"], "attached_to_clipboard")
        self.assertEqual(wa["receipt_pdf_url"], "/reports/receipt-pdf")
        self.assertTrue(Path(wa["receipt_pdf_path"]).exists())

        # 2. All Hinglish/Hindi/English deduction & repayment variants must parse as repayment
        deduction_cases = [
            ("Suhani ke khate mein se ₹250 ghata do", 250.0),
            ("Suhani ke khate se 250 kam kardo", 250.0),
            ("Suhani ka 75.5 ghatana hai", 75.5),
            ("Suhani ke khate mein se 25 kaat do", 25.0),
            ("Suhani ke khate se 30 minus karo", 30.0),
            ("Suhani ke khate se 45 deduct kar do", 45.0),
            ("Suhani ne 40 wapas kiye", 40.0),
            ("Suhani ke khate mein 65 jama karo", 65.0),
            ("सुहानी के खाते में से ₹25 घटा दो", 25.0),
            ("सुहानी के खाते में से ₹250 घाटा दो", 250.0),
            ("सुहानी के खाते से ₹25 कटा दो", 25.0),
            ("Suhani K khate Mein aise do sau rupay kaat do.", 200.0),
            ("Suhani K khady Mein se dhaai sau rupay Kam kar do.", 250.0),
            ("Suhani ne 25 pay kar diya", 25.0),
            ("Suhani ne udhaar liya tha usme se 50 ghata do", 50.0),
            ("Suhani 250 ghata", 250.0),
            ("Suhani ke 100 kam", 100.0),
            ("Suhani 75 kam", 75.0),
            ("Suhani ke khate se 85 kam", 85.0),
        ]
        for phrase, expected_amt in deduction_cases:
            with self.subTest(phrase=phrase):
                p = self.client.post(
                    "/voice/parse",
                    headers=headers,
                    json={"transcript": phrase},
                ).json()
                self.assertEqual(p["actions"][0]["intent"], "repayment", msg=f"Phrase={phrase}, got={p}")
                self.assertEqual(p["actions"][0]["amount"], expected_amt, msg=f"Phrase={phrase}, got={p}")
                self.assertEqual(p["actions"][0]["customer_name"], "Suhani")

        # Verify low-stock "kam hai" alerts still resolve to low_stock_alert, NOT repayment
        for low_phrase in ("brownie kam hai", "chini 2 kg kam hai"):
            lp = self.client.post("/voice/parse", headers=headers, json={"transcript": low_phrase}).json()
            self.assertIn(lp["actions"][0]["intent"], ("low_stock_alert", "stock_update"), msg=low_phrase)

        # Verify the exact live Arun Khate command reduces Arun's balance accurately
        arun_res = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Arun", "phone": "9812340001", "opening_balance": 288},
        )
        self.assertEqual(arun_res.status_code, 201, arun_res.text)
        arun_id = arun_res.json()["id"]
        arun_direct = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Arun K Khate Mein se sau rupay Kam kar do."},
        ).json()
        self.assertEqual(arun_direct["status"], "executed")
        self.assertEqual(arun_direct["parsed"]["actions"][0]["intent"], "repayment")
        self.assertEqual(
            self.client.get(f"/customers/{arun_id}", headers=headers).json()["current_balance"],
            188.0,
        )
        # Restore Arun to 288 before multi-turn test below
        self.client.post(
            "/transactions",
            headers=headers,
            json={"transaction_type": "credit_sale", "customer_id": arun_id, "amount": 100, "payment_mode": "khata"},
        )

        # 2B. Multi-turn missing customer deduction: "Aur unke khate se sau rupee ghata do." -> "Arun." MUST subtract ₹100!

        t1 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Aur unke khate se sau rupee ghata do."},
        ).json()
        self.assertEqual(t1["status"], "needs_clarification")
        self.assertEqual(t1["conversation_state"]["pending_flow"], "awaiting_missing_customer")
        self.assertEqual(t1["parsed"]["actions"][0]["intent"], "repayment")
        self.assertEqual(t1["parsed"]["actions"][0]["amount"], 100.0)

        t2 = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Arun."},
        ).json()
        self.assertEqual(t2["status"], "executed")
        self.assertEqual(t2["executed"]["results"][0]["intent"], "repayment")
        self.assertEqual(len(t2["whatsapp_receipts"]), 1)
        self.assertTrue(t2["whatsapp_receipts"][0]["pdf_generated"])
        self.assertTrue(t2["whatsapp_receipts"][0]["clipboard_copied"])
        arun_after = self.client.get(f"/customers/{arun_id}", headers=headers).json()
        self.assertEqual(arun_after["current_balance"], 188.0)

        # Ensure Hindi pronoun "usmein" never creates a customer named "Usmein" (both single-clause & multi-clause)
        for oshit_phrase in (
            "Oshit ke naam ka naya khata banao aur usmein 120 rupay dal do",
            "Oshit ke naam ka naya khata banao aur usmein 120 rupay daal do",
        ):
            oshit_p = self.client.post(
                "/voice/parse",
                headers=headers,
                json={"transcript": oshit_phrase},
            ).json()
            self.assertGreaterEqual(len(oshit_p["actions"]), 1)
            for act_o in oshit_p["actions"]:
                self.assertEqual(act_o["customer_name"], "Oshit")

        # 3. Explicit addition cues must still resolve to credit_sale and increase balance
        add_res = self.client.post(
            "/voice/direct",
            headers=headers,
            json={"transcript": "Suhani ke khate mein 100 rupaye jod do"},
        ).json()
        self.assertEqual(add_res["parsed"]["actions"][0]["intent"], "credit_sale")
        cust_added = self.client.get(f"/customers/{suhani_id}", headers=headers).json()
        self.assertEqual(cust_added["current_balance"], 350.0)

        # 4. Guard against LLM reversing intent or returning negative amount on deduction prompt
        orig_env = settings.ENVIRONMENT
        orig_key = settings.GEMINI_API_KEY
        orig_prov = settings.AI_PROVIDER
        try:
            settings.ENVIRONMENT = "development"
            settings.GEMINI_API_KEY = "test-gemini-key"
            settings.AI_PROVIDER = "gemini"
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"actions": [{"intent": "credit_sale", "customer_name": "Suhani", "amount": -250, "payment_mode": "khata", "items": []}]}'
                                }
                            ]
                        }
                    }
                ]
            }
            with patch("app.services.ai_voice_service.httpx.post", return_value=mock_resp):
                guarded = self.client.post(
                    "/voice/parse",
                    headers=headers,
                    json={"transcript": "Suhani ke khate mein se ₹250 ghata do"},
                ).json()
            self.assertEqual(guarded["actions"][0]["intent"], "repayment")
            self.assertEqual(guarded["actions"][0]["amount"], 250.0)
            self.assertEqual(guarded["actions"][0]["payment_mode"], "cash")
        finally:
            settings.ENVIRONMENT = orig_env
            settings.GEMINI_API_KEY = orig_key
            settings.AI_PROVIDER = orig_prov

    def test_whatsapp_pdf_attachment_and_receipt_pdf_endpoint(self):
        headers, _ = self._register_fresh_shop("9000011227", "Sharma Provision", "General Store")
        c_res = self.client.post(
            "/customers",
            headers=headers,
            json={"name": "Meera", "phone": "9822233344", "opening_balance": 400},
        ).json()
        meera_id = c_res["id"]

        # Manual khata deduction (repayment) must decrease balance and attach PDF receipt
        tx_res = self.client.post(
            "/transactions",
            headers=headers,
            json={
                "transaction_type": "repayment",
                "amount": 125.5,
                "payment_mode": "khata",  # Should normalize safely for repayment
                "customer_id": meera_id,
                "description": "Cash wapas",
            },
        )
        self.assertEqual(tx_res.status_code, 201, tx_res.text)
        tx_data = tx_res.json()
        self.assertEqual(tx_data["payment_mode"], "cash")
        wa = tx_data["whatsapp_receipt"]
        self.assertIsNotNone(wa)
        self.assertEqual(wa["status"], "triggered")
        self.assertTrue(wa["pdf_generated"])
        self.assertTrue(wa["clipboard_copied"])
        self.assertTrue(wa["pdf_attached"])
        self.assertEqual(wa["delivery_status"], "attached_to_clipboard")
        self.assertEqual(wa["attachment_method"], "attached_to_clipboard")
        self.assertTrue(Path(wa["receipt_pdf_path"]).exists())

        meera = self.client.get(f"/customers/{meera_id}", headers=headers).json()
        self.assertEqual(meera["current_balance"], 274.5)

        # /reports/receipt-pdf with copy_to_clipboard=True prepares PDF bytes AND clipboard headers
        pdf_res = self.client.post(
            "/reports/receipt-pdf",
            headers=headers,
            json={
                "customer_name": "Meera",
                "customer_phone": "9822233344",
                "receipt_type": "Payment Receipt",
                "amount": 125.5,
                "total_credit": 400,
                "total_repaid": 125.5,
                "current_balance": 274.5,
                "open_whatsapp": False,
                "copy_to_clipboard": True,
            },
        )
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF-"))
        self.assertEqual(pdf_res.headers.get("x-pdf-clipboard-copied"), "true")
        self.assertEqual(pdf_res.headers.get("x-pdf-attachment-method"), "attached_to_clipboard")

        # /reports/receipt-pdf with open_whatsapp=True also triggers WhatsApp attach headers + URL
        pdf_wa_res = self.client.post(
            "/reports/receipt-pdf",
            headers=headers,
            json={
                "customer_name": "Meera",
                "customer_phone": "9822233344",
                "receipt_type": "Payment Receipt",
                "amount": 125.5,
                "total_credit": 400,
                "total_repaid": 125.5,
                "current_balance": 274.5,
                "open_whatsapp": True,
            },
        )
        self.assertEqual(pdf_wa_res.status_code, 200)
        self.assertEqual(pdf_wa_res.headers.get("x-pdf-clipboard-copied"), "true")
        self.assertEqual(pdf_wa_res.headers.get("x-pdf-attachment-method"), "attached_to_clipboard")
        self.assertIn("919822233344", pdf_wa_res.headers.get("x-whatsapp-url", ""))


if __name__ == "__main__":
    unittest.main()
