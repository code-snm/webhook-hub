import hmac
import hashlib
from django.conf import settings

def generate_hmac_signature(raw_body: bytes, secret: str = None) -> str:
    secret_key = (secret or settings.WEBHOOK_SECRET).encode('utf-8')
    digest = hmac.new(secret_key, raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"

def verify_hmac_signature(raw_body: bytes, received_signature: str) -> bool:
    if not received_signature:
        return False
    expected_signature = generate_hmac_signature(raw_body)
    return hmac.compare_digest(expected_signature, received_signature)
