import secrets
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    User,
    Shop,
    ShopMember,
    Customer,
    Product,
    Transaction,
    TransactionItem,
    Repayment,
    Expense,
    StockMovement,
)
from app.schemas import (
    RegisterRequest,
    LoginRequest,
    AuthTokenResponse,
    UserResponse,
    ShopResponse,
    ShopCreateRequest,
    ShopUpdateRequest,
    ProductCreateRequest,
    TransactionCreateRequest,
    rupees_to_paise,
)
from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    get_current_shop,
    security_scheme,
    REVOKED_TOKENS,
    check_rate_limit,
)
from app.services.inventory_service import create_product
from app.services.transaction_service import create_transaction

router = APIRouter(tags=["Authentication & Shops"])


def _build_user_response(db: Session, user: User, active_shop_id: str | None = None) -> UserResponse:
    shops = (
        db.query(Shop)
        .join(ShopMember, ShopMember.shop_id == Shop.id)
        .filter(ShopMember.user_id == user.id)
        .order_by(Shop.created_at.asc())
        .all()
    )
    shop_resps = [
        ShopResponse(
            id=s.id,
            name=s.name,
            category=s.category,
            owner_user_id=s.owner_user_id,
            phone=s.phone,
            address=s.address,
            gst_number=s.gst_number,
            currency=s.currency,
            allow_overpayment=s.allow_overpayment,
            is_demo=s.is_demo,
            created_at=s.created_at,
        )
        for s in shops
    ]
    active = next((s for s in shop_resps if s.id == active_shop_id), None) or (shop_resps[0] if shop_resps else None)
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        preferred_language=user.preferred_language,
        shops=shop_resps,
        active_shop=active,
    )


def seed_hackathon_demo_data(db: Session, shop: Shop, user_id: str) -> None:
    """
    Seed clean demo data ONLY when explicitly requested in demo mode.
    Sets up Ramesh, Aman, Suresh and essential kirana inventory (Chini, Toor Dal, Pyaj, Milk, Atta).
    """
    existing_cust = db.query(Customer).filter(Customer.shop_id == shop.id).first()
    if existing_cust:
        return

    ramesh = Customer(
        shop_id=shop.id,
        name="Ramesh",
        phone="9876543210",
        address="Gali No. 4, Shanti Nagar",
        notes="Regular monthly kirana customer",
        current_balance_paise=rupees_to_paise(400),
        total_credit_paise=rupees_to_paise(600),
        total_repaid_paise=rupees_to_paise(200),
        credit_limit_paise=rupees_to_paise(5000),
    )
    aman = Customer(
        shop_id=shop.id,
        name="Aman",
        phone="9812345678",
        address="Flat 12B, Krishna Apartments",
        notes="Pays via UPI weekly",
        current_balance_paise=rupees_to_paise(350),
        total_credit_paise=rupees_to_paise(550),
        total_repaid_paise=rupees_to_paise(200),
        credit_limit_paise=rupees_to_paise(3000),
    )
    sunita = Customer(
        shop_id=shop.id,
        name="Sunita Devi",
        phone="9898989898",
        address="Near Hanuman Mandir",
        notes="Dairy & daily essentials",
        current_balance_paise=rupees_to_paise(180),
        total_credit_paise=rupees_to_paise(180),
        total_repaid_paise=0,
        credit_limit_paise=rupees_to_paise(2500),
    )
    db.add_all([ramesh, aman, sunita])
    db.flush()

    demo_products = [
        ProductCreateRequest(
            name="Chini (Sugar)",
            aliases="chini,sugar,shakkar,cheeni,चीनी",
            category="Grocery",
            unit="kg",
            current_stock=28,
            min_stock_threshold=10,
            purchase_price=39,
            selling_price=44,
        ),
        ProductCreateRequest(
            name="Toor Dal",
            aliases="dal,daal,toor dal,arhar dal,दाल",
            category="Pulses",
            unit="kg",
            current_stock=18,
            min_stock_threshold=8,
            purchase_price=135,
            selling_price=155,
        ),
        ProductCreateRequest(
            name="Pyaj (Onion)",
            aliases="pyaj,pyaaz,onion,kanda,प्याज",
            category="Vegetables",
            unit="kg",
            current_stock=12,
            min_stock_threshold=10,
            purchase_price=28,
            selling_price=36,
        ),
        ProductCreateRequest(
            name="Amul Milk",
            aliases="milk,doodh,dudh,amul milk,दूध",
            category="Dairy",
            unit="packet",
            current_stock=24,
            min_stock_threshold=10,
            purchase_price=26,
            selling_price=28,
        ),
        ProductCreateRequest(
            name="Aashirvaad Atta",
            aliases="atta,aata,wheat flour,आटा",
            category="Grocery",
            unit="kg",
            current_stock=45,
            min_stock_threshold=15,
            purchase_price=40,
            selling_price=46,
        ),
    ]
    for p_req in demo_products:
        create_product(db, shop.id, user_id, p_req)

    # Record one initial cash sale for today so dashboard starts with realistic activity
    create_transaction(
        db=db,
        shop=shop,
        user_id=user_id,
        req=TransactionCreateRequest(
            transaction_type="cash_sale",
            amount=180,
            payment_mode="upi",
            description="Morning counter cash/UPI sale",
            source="manual",
        ),
    )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(req: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request, bucket="auth", max_requests=30, window_sec=60)
    clean_phone = req.phone.strip()
    clean_email = req.email.strip().lower() if req.email and req.email.strip() else None

    if db.query(User).filter(User.phone == clean_phone).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this phone number is already registered.",
        )
    if clean_email and db.query(User).filter(User.email == clean_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email is already registered.",
        )

    user = User(
        full_name=req.full_name.strip(),
        phone=clean_phone,
        email=clean_email,
        password_hash=hash_password(req.password),
        preferred_language=req.preferred_language,
    )
    db.add(user)
    db.flush()

    # Strict Data Isolation: newly registered accounts ALWAYS start completely fresh & empty.
    # Demo data is ONLY permitted inside the dedicated Demo Account (/auth/demo).
    shop = Shop(
        name=req.shop_name.strip(),
        category=req.shop_category.strip(),
        owner_user_id=user.id,
        phone=clean_phone,
        is_demo=False,
    )
    db.add(shop)
    db.flush()

    membership = ShopMember(
        shop_id=shop.id,
        user_id=user.id,
        role="owner",
    )
    db.add(membership)
    db.commit()
    db.refresh(user)
    db.refresh(shop)

    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, shop)
    except Exception:
        pass

    token = create_access_token(user_id=user.id, shop_id=shop.id)
    return AuthTokenResponse(
        access_token=token,
        user=_build_user_response(db, user, active_shop_id=shop.id),
    )


@router.post("/auth/demo", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def launch_demo_account(
    request: Request,
    payload: Optional[dict] = None,
    db: Session = Depends(get_db),
):
    """
    Dedicated Demo Account launcher.
    Creates an isolated demo user & shop (is_demo=True) with sample demo data.
    Real user registrations (/auth/register) never use this path and always start empty.
    """
    check_rate_limit(request, bucket="auth", max_requests=30, window_sec=60)
    mode = str((payload or {}).get("mode", "kirana")).strip().lower()
    if mode not in ("kirana", "sabzi", "cafe"):
        mode = "kirana"

    # Generate unique 10-digit demo mobile number
    demo_phone = ""
    for _ in range(10):
        candidate = f"98{secrets.randbelow(90000000) + 10000000}"
        if not db.query(User).filter(User.phone == candidate).first():
            demo_phone = candidate
            break
    if not demo_phone:
        demo_phone = f"99{secrets.randbelow(90000000) + 10000000}"

    user = User(
        full_name="Rajesh Kumar (Demo Shopkeeper)",
        phone=demo_phone,
        email=None,
        password_hash=hash_password("DemoPassword123"),
        preferred_language="hinglish",
    )
    db.add(user)
    db.flush()

    shop = Shop(
        name="Laxmi Kirana & General Store",
        category="Kirana Store",
        owner_user_id=user.id,
        phone=demo_phone,
        is_demo=True,
    )
    db.add(shop)
    db.flush()

    db.add(ShopMember(shop_id=shop.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(user)
    db.refresh(shop)

    _seed_store_mode_dataset(db, shop, user.id, mode)
    db.refresh(shop)

    token = create_access_token(user_id=user.id, shop_id=shop.id)
    return AuthTokenResponse(
        access_token=token,
        user=_build_user_response(db, user, active_shop_id=shop.id),
    )


@router.post("/auth/login", response_model=AuthTokenResponse)
def login_user(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request, bucket="auth", max_requests=40, window_sec=60)
    identifier = req.phone_or_email.strip()
    user = (
        db.query(User)
        .filter((User.phone == identifier) | (User.email == identifier.lower()))
        .first()
    )
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone/email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    user_resp = _build_user_response(db, user)
    active_shop_id = user_resp.active_shop.id if user_resp.active_shop else None
    token = create_access_token(user_id=user.id, shop_id=active_shop_id)
    return AuthTokenResponse(access_token=token, user=user_resp)


@router.post("/auth/logout")
def logout_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    current_user: User = Depends(get_current_user),
):
    if credentials and credentials.credentials:
        REVOKED_TOKENS.add(credentials.credentials)
    return {"message": "Successfully logged out."}


@router.get("/auth/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    x_shop_id: Optional[str] = Header(default=None, alias="X-Shop-Id"),
    db: Session = Depends(get_db),
):
    return _build_user_response(db, current_user, active_shop_id=x_shop_id)


@router.post("/shops", response_model=ShopResponse, status_code=status.HTTP_201_CREATED)
def create_new_shop(
    req: ShopCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    shop = Shop(
        name=req.name.strip(),
        category=req.category.strip(),
        owner_user_id=current_user.id,
        phone=req.phone,
        address=req.address,
        gst_number=req.gst_number,
        allow_overpayment=req.allow_overpayment,
    )
    db.add(shop)
    db.flush()
    db.add(ShopMember(shop_id=shop.id, user_id=current_user.id, role="owner"))
    db.commit()
    db.refresh(shop)
    return ShopResponse(
        id=shop.id,
        name=shop.name,
        category=shop.category,
        owner_user_id=shop.owner_user_id,
        phone=shop.phone,
        address=shop.address,
        gst_number=shop.gst_number,
        currency=shop.currency,
        allow_overpayment=shop.allow_overpayment,
        is_demo=shop.is_demo,
        created_at=shop.created_at,
    )


@router.patch("/shops/current", response_model=ShopResponse)
def update_current_shop(
    req: ShopUpdateRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    if req.name is not None:
        current_shop.name = req.name.strip()
    if req.category is not None:
        current_shop.category = req.category.strip()
    if req.phone is not None:
        current_shop.phone = req.phone.strip()
    if req.address is not None:
        current_shop.address = req.address.strip()
    if req.gst_number is not None:
        current_shop.gst_number = req.gst_number.strip()
    if req.allow_overpayment is not None:
        current_shop.allow_overpayment = req.allow_overpayment

    db.commit()
    db.refresh(current_shop)
    return ShopResponse(
        id=current_shop.id,
        name=current_shop.name,
        category=current_shop.category,
        owner_user_id=current_shop.owner_user_id,
        phone=current_shop.phone,
        address=current_shop.address,
        gst_number=current_shop.gst_number,
        currency=current_shop.currency,
        allow_overpayment=current_shop.allow_overpayment,
        is_demo=current_shop.is_demo,
        created_at=current_shop.created_at,
    )


@router.post("/shops/seed-demo")
def trigger_demo_seed(
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    if not current_shop.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo dataset seeding is only allowed inside the dedicated Demo Account.",
        )
    seed_hackathon_demo_data(db, current_shop, current_user.id)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return {"message": "Hackathon demo dataset (Ramesh, Aman, Chini, Dal, Pyaj) ready."}


def _seed_store_mode_dataset(db: Session, shop: Shop, user_id: str, mode: str) -> None:
    """
    Reset and seed realistic Indian store dataset for the selected store mode:
    'kirana' (Kirana Store) | 'sabzi' (Sabzi Shop) | 'cafe' (Small Cafe)
    """
    # Clear existing shop records cleanly
    db.query(TransactionItem).filter(TransactionItem.shop_id == shop.id).delete()
    db.query(Repayment).filter(Repayment.shop_id == shop.id).delete()
    db.query(StockMovement).filter(StockMovement.shop_id == shop.id).delete()
    db.query(Transaction).filter(Transaction.shop_id == shop.id).delete()
    db.query(Expense).filter(Expense.shop_id == shop.id).delete()
    db.query(Customer).filter(Customer.shop_id == shop.id).delete()
    db.query(Product).filter(Product.shop_id == shop.id).delete()
    db.commit()

    norm_mode = mode.strip().lower()
    if norm_mode == "sabzi":
        shop.name = "Taaza Sabzi & Fruit Bhandar"
        shop.category = "Sabzi Shop"
        customers = [
            Customer(
                shop_id=shop.id,
                name="Raju Bhai",
                phone="9811122233",
                address="Subhash Market Corner",
                notes="Daily morning sabzi buyer",
                current_balance_paise=rupees_to_paise(120),
                total_credit_paise=rupees_to_paise(220),
                total_repaid_paise=rupees_to_paise(100),
                credit_limit_paise=rupees_to_paise(1500),
            ),
            Customer(
                shop_id=shop.id,
                name="Meena Didi",
                phone="9822233344",
                address="House 14, Gandhi Colony",
                notes="Weekly vegetable hisaab",
                current_balance_paise=rupees_to_paise(85),
                total_credit_paise=rupees_to_paise(185),
                total_repaid_paise=rupees_to_paise(100),
                credit_limit_paise=rupees_to_paise(1000),
            ),
            Customer(
                shop_id=shop.id,
                name="Kanta Prasad",
                phone="9833344455",
                address="Tiffin Center Wali Gali",
                notes="Bulk onion & potato buyer",
                current_balance_paise=rupees_to_paise(210),
                total_credit_paise=rupees_to_paise(310),
                total_repaid_paise=rupees_to_paise(100),
                credit_limit_paise=rupees_to_paise(3000),
            ),
        ]
        db.add_all(customers)
        db.flush()
        products = [
            ProductCreateRequest(name="Tamatar (Tomato)", aliases="tamatar,tomato,टमाटर", category="Vegetables", unit="kg", current_stock=22, min_stock_threshold=8, purchase_price=30, selling_price=40),
            ProductCreateRequest(name="Pyaj (Onion)", aliases="pyaj,pyaaz,onion,प्याज", category="Vegetables", unit="kg", current_stock=6, min_stock_threshold=10, purchase_price=28, selling_price=36),
            ProductCreateRequest(name="Aloo (Potato)", aliases="aloo,alu,potato,आलू", category="Vegetables", unit="kg", current_stock=35, min_stock_threshold=12, purchase_price=20, selling_price=28),
            ProductCreateRequest(name="Hari Mirch (Chilli)", aliases="mirch,hari mirch,chilli,मिर्च", category="Vegetables", unit="kg", current_stock=4, min_stock_threshold=5, purchase_price=60, selling_price=80),
            ProductCreateRequest(name="Hara Dhaniya", aliases="dhaniya,coriander,धनिया", category="Vegetables", unit="packet", current_stock=15, min_stock_threshold=5, purchase_price=8, selling_price=15),
        ]
        for p in products:
            create_product(db, shop.id, user_id, p)
        create_transaction(
            db, shop, user_id,
            TransactionCreateRequest(
                transaction_type="credit_sale",
                customer_id=customers[0].id,
                amount=80,
                payment_mode="khata",
                description="2 kg Tamatar udhaar",
                source="voice",
            ),
        )
    elif norm_mode == "cafe":
        shop.name = "Chai Sutta & Snacks Corner"
        shop.category = "Small Cafe"
        customers = [
            Customer(
                shop_id=shop.id,
                name="Rahul",
                phone="9844455566",
                address="Hostel Block B",
                notes="Evening chai & maggi regular",
                current_balance_paise=rupees_to_paise(160),
                total_credit_paise=rupees_to_paise(260),
                total_repaid_paise=rupees_to_paise(100),
                credit_limit_paise=rupees_to_paise(1200),
            ),
            Customer(
                shop_id=shop.id,
                name="Priya",
                phone="9855566677",
                address="Tech Park Office 3rd Floor",
                notes="Cold coffee & snacks",
                current_balance_paise=rupees_to_paise(90),
                total_credit_paise=rupees_to_paise(190),
                total_repaid_paise=rupees_to_paise(100),
                credit_limit_paise=rupees_to_paise(1500),
            ),
            Customer(
                shop_id=shop.id,
                name="Vikash",
                phone="9866677788",
                address="Coaching Institute",
                notes="Group tea orders",
                current_balance_paise=rupees_to_paise(240),
                total_credit_paise=rupees_to_paise(240),
                total_repaid_paise=0,
                credit_limit_paise=rupees_to_paise(2000),
            ),
        ]
        db.add_all(customers)
        db.flush()
        products = [
            ProductCreateRequest(name="Masala Chai", aliases="chai,tea,masala chai,चाय", category="Beverages", unit="piece", current_stock=80, min_stock_threshold=20, purchase_price=8, selling_price=15),
            ProductCreateRequest(name="Cold Coffee", aliases="coffee,cold coffee,कॉफी", category="Beverages", unit="piece", current_stock=25, min_stock_threshold=10, purchase_price=35, selling_price=60),
            ProductCreateRequest(name="Maggi Noodles", aliases="maggi,noodles,मैगी", category="Snacks", unit="packet", current_stock=6, min_stock_threshold=10, purchase_price=12, selling_price=40),
            ProductCreateRequest(name="Samosa", aliases="samosa,samose,समोसा", category="Snacks", unit="piece", current_stock=30, min_stock_threshold=12, purchase_price=10, selling_price=20),
            ProductCreateRequest(name="Cold Drink", aliases="cold drink,coke,pepsi,कोल्ड ड्रिंक", category="Beverages", unit="piece", current_stock=18, min_stock_threshold=10, purchase_price=32, selling_price=40),
        ]
        for p in products:
            create_product(db, shop.id, user_id, p)
        create_transaction(
            db, shop, user_id,
            TransactionCreateRequest(
                transaction_type="cash_sale",
                amount=120,
                payment_mode="upi",
                description="4 Masala Chai + 3 Samosa counter sale",
                source="manual",
            ),
        )
    else:
        shop.name = "Laxmi Kirana & General Store"
        shop.category = "Kirana Store"
        db.commit()
        seed_hackathon_demo_data(db, shop, user_id)

    db.commit()
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, shop)
    except Exception:
        pass


@router.post("/shops/switch-mode")
def switch_store_demo_mode(
    payload: dict,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    if not current_shop.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo store mode switching is only allowed inside the dedicated Demo Account.",
        )
    mode = str(payload.get("mode", "kirana")).strip().lower()
    if mode not in ("kirana", "sabzi", "cafe"):
        mode = "kirana"
    _seed_store_mode_dataset(db, current_shop, current_user.id, mode)
    return {
        "mode": mode,
        "shop_name": current_shop.name,
        "shop_category": current_shop.category,
        "message": f"Switched to {current_shop.category} ({current_shop.name}) with pre-loaded demo data & synced Excel file.",
    }

