from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
SUBS_FILE = ROOT_DIR / "subscriptions.json"
THIRTY_DAYS_SEC = 30 * 24 * 3600

PLAN_PRICES_INR = {
    "Premium": {"regular": 499, "byok": 30, "standard": 50, "prefix": "CF-PREM"},
    "Diamond": {"regular": 999, "byok": 70, "standard": 100, "prefix": "CF-DIAM"},
    "Legendary": {"regular": 1499, "byok": 130, "standard": 150, "prefix": "CF-LEGD"},
}

def load_subscriptions() -> dict:
    if SUBS_FILE.exists():
        try:
            return json.loads(SUBS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"licenses": {}, "processed_payments": []}

def save_subscriptions(data: dict) -> None:
    SUBS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def lookup_active_license(code: str) -> str | None:
    rec = load_subscriptions().get("licenses", {}).get(code.strip())
    if not rec or time.time() > float(rec.get("expires_at", 0)):
        return None
    return rec.get("tier")

def issue_license(tier: str, payment_id: str = "manual") -> str:
    data = load_subscriptions()
    prefix = PLAN_PRICES_INR.get(tier, {}).get("prefix", "CF-PLAN")
    code = f"{prefix}-{secrets.token_hex(4).upper()}"
    now = time.time()
    data.setdefault("licenses", {})[code] = {
        "tier": tier, "payment_id": payment_id, "created_at": now, "expires_at": now + THIRTY_DAYS_SEC
    }
    if payment_id and payment_id not in data.setdefault("processed_payments", []):
        data["processed_payments"].append(payment_id)
    save_subscriptions(data)
    return code

def verify_gumroad_license(license_key: str) -> str | None:
    key = license_key.strip()
    if len(key) < 8:
        return None
    cached = lookup_active_license(key)
    if cached:
        return cached
    pmap = {
        "Premium": os.environ.get("GUMROAD_PERMALINK_PREMIUM", "").strip(),
        "Diamond": os.environ.get("GUMROAD_PERMALINK_DIAMOND", "").strip(),
        "Legendary": os.environ.get("GUMROAD_PERMALINK_LEGENDARY", "").strip(),
    }
    for tier, perm in ((t, p) for t, p in pmap.items() if p):
        body_bytes = urllib.parse.urlencode({"product_permalink": perm, "license_key": key, "increment_uses_count": "false"}).encode("utf-8")
        req = urllib.request.Request("https://api.gumroad.com/v2/licenses/verify", data=body_bytes, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                purch = res.get("purchase") or {}
                if res.get("success") and not purch.get("refunded") and not purch.get("chargebacked"):
                    subs = load_subscriptions()
                    now = time.time()
                    subs.setdefault("licenses", {})[key] = {
                        "tier": tier, "payment_id": f"gumroad_{purch.get('id', key[:8])}", "created_at": now, "expires_at": now + THIRTY_DAYS_SEC
                    }
                    save_subscriptions(subs)
                    return tier
        except Exception:
            continue
    return None

def create_razorpay_payment_link(tier: str, has_byok: bool, callback_url: str) -> dict:
    kid, ksec = os.environ.get("RAZORPAY_KEY_ID", "").strip(), os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    if not kid or not ksec:
        return {"ok": False, "error": "Razorpay keys not configured yet."}
    cfg = PLAN_PRICES_INR[tier]
    amt = cfg["byok"] if has_byok else cfg["standard"]
    payload = {
        "amount": amt * 100, "currency": "INR", "accept_partial": False,
        "reference_id": f"cf_{tier.lower()}_{int(time.time())}_{secrets.token_hex(2)}",
        "description": f"ClipForge AI - {tier} Plan (30 Days)",
        "callback_url": callback_url, "callback_method": "get",
    }
    tok = base64.b64encode(f"{kid}:{ksec}".encode()).decode()
    req = urllib.request.Request("https://api.razorpay.com/v1/payment_links", data=json.dumps(payload).encode(), headers={"Authorization": f"Basic {tok}", "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            b = json.loads(resp.read().decode())
            return {"ok": True, "short_url": b.get("short_url", ""), "amount_inr": amt}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

def verify_and_fulfill_callback(params: dict) -> dict | None:
    pid, ref, st_val, pay_id, sig = (str(params.get(k, "")).strip() for k in ("razorpay_payment_link_id", "razorpay_payment_link_reference_id", "razorpay_payment_link_status", "razorpay_payment_id", "razorpay_signature"))
    if not (pid and ref and st_val and pay_id and sig):
        return None
    if st_val != "paid":
        return {"ok": False, "error": f"Payment status: {st_val}"}
    ksec = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    exp = hmac.new(ksec.encode(), f"{pid}|{ref}|{st_val}|{pay_id}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(exp, sig):
        return {"ok": False, "error": "Invalid signature."}
    tier = "Legendary" if "legendary" in ref.lower() else ("Diamond" if "diamond" in ref.lower() else "Premium")
    for c, r in load_subscriptions().get("licenses", {}).items():
        if r.get("payment_id") == pay_id:
            return {"ok": True, "tier": r["tier"], "code": c}
    return {"ok": True, "tier": tier, "code": issue_license(tier=tier, payment_id=pay_id)}