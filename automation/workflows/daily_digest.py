"""Daily close & low-stock operational digest script for SmartServe AI POS.

Usage:
    python daily_digest.py --base-url http://localhost:8000 --email owner@example.com --password secret --restaurant-id <uuid>
"""

import argparse
import json
import sys
import urllib.error
import urllib.request


def _request(url: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> dict:
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch SmartServe AI daily sales & low-stock digest")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--restaurant-id", required=True)
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    tokens = _request(
        f"{base}/api/v1/auth/login",
        method="POST",
        payload={"email": args.email, "password": args.password},
    )
    auth_headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Restaurant-ID": args.restaurant_id,
    }

    summary = _request(f"{base}/api/v1/billing/summary", headers=auth_headers)
    alerts = _request(f"{base}/api/v1/inventory/alerts", headers=auth_headers)

    digest = {
        "billing_summary": summary,
        "low_stock_alerts": alerts,
    }
    print(json.dumps(digest, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        print(f"HTTP error {exc.code}: {exc.read().decode('utf-8')}", file=sys.stderr)
        raise SystemExit(1)
