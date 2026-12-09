# -*- coding: utf-8 -*-
"""口令散列与 JWT（不依赖 passlib / python-jose，用标准库实现 HS256）"""
import base64
import hashlib
import hmac
import json
import os
import time

from .config import JWT_SECRET, PBKDF2_ITER, TOKEN_TTL_HOURS


# ---------------------------------------------------------------- 口令

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITER)
    return "pbkdf2_sha256$%d$%s$%s" % (PBKDF2_ITER, salt.hex(), dk.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, hash_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


# ---------------------------------------------------------------- JWT

def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_dec(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(user_id: int, roles: list[str], ttl_hours: int = TOKEN_TTL_HOURS) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {"sub": str(user_id), "roles": roles, "iat": now, "exp": now + ttl_hours * 3600}
    seg = _b64u(json.dumps(header, separators=(",", ":")).encode()) + "." + \
          _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(JWT_SECRET.encode(), seg.encode(), hashlib.sha256).digest()
    return seg + "." + _b64u(sig)


def decode_token(token: str) -> dict | None:
    """校验签名与过期；失败返回 None"""
    try:
        seg, sig_b64 = token.rsplit(".", 1)
        expect = hmac.new(JWT_SECRET.encode(), seg.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expect, _b64u_dec(sig_b64)):
            return None
        payload = json.loads(_b64u_dec(seg.split(".")[1]))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None
