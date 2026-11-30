import json
import hmac
import hashlib
import requests
import uuid

URL = "http://127.0.0.1:8000/api/webhooks/ingest/"
SECRET = b"supersecret_hmac_key_2026"

payload = {
    "source": "Razorpay",
    "event_type": "payment.captured",
    "data": {
        "id": "pay_998877",
        "amount": 15000,
        "email": "Shivansh.Pandey@Example.com"
    }
}

raw_body = json.dumps(payload).encode("utf-8")
signature = "sha256=" + hmac.new(SECRET, raw_body, hashlib.sha256).hexdigest()

headers = {
    "Content-Type": "application/json",
    "X-Hub-Signature-256": signature,
    "X-Idempotency-Key": f"txn-{uuid.uuid4()}"
}

r1 = requests.post(URL, data=raw_body, headers=headers)
print("1st Request Status:", r1.status_code, r1.json())

r2 = requests.post(URL, data=raw_body, headers=headers)
print("Duplicate Request Status:", r2.status_code, r2.json())
