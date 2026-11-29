import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import jwt
from fastapi import Depends, HTTPException, Header, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, Shop, ShopMember

security_scheme = HTTPBearer(auto_error=False)

# In-memory token blacklist for logout support
REVOKED_TOKENS: set[str] = set()

# Simple sliding-window rate limiter per client IP + bucket
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def check_rate_limit(request: Request, bucket: str = "general", max_requests: int = 120, window_sec: int = 60) -> None:
    client_ip = request.client.host if request.client else "local"
    key = f"{client_ip}:{bucket}"
    now = time.time()
    timestamps = [t for t in _RATE_BUCKETS[key] if now - t < window_sec]
    if len(timestamps) >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
        )
    timestamps.append(now)
    _RATE_BUCKETS[key] = timestamps


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256$200000${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        algo, iterations_str, salt, expected_hex = stored_hash.split("$")
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def create_access_token(user_id: str, shop_id: Optional[str] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "shop_id": shop_id,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    if token in REVOKED_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been logged out. Please sign in again.",
        )
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
        )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def get_current_shop(
    current_user: User = Depends(get_current_user),
    x_shop_id: Optional[str] = Header(default=None, alias="X-Shop-Id"),
    db: Session = Depends(get_db),
) -> Shop:
    """Resolve and strictly authorize the active shop for the authenticated user."""
    query = (
        db.query(Shop)
        .join(ShopMember, ShopMember.shop_id == Shop.id)
        .filter(ShopMember.user_id == current_user.id)
    )
    if x_shop_id:
        shop = query.filter(Shop.id == x_shop_id).first()
        if not shop:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to access this shop.",
            )
        return shop

    shop = query.order_by(Shop.created_at.asc()).first()
    if not shop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No shop found for this user. Please create a shop first.",
        )
    return shop


def get_user_and_shop(
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
) -> Tuple[User, Shop]:
    return current_user, current_shop
