"""Staging readiness & safe external-integration probe (never exposes secret values).

Usage:
    python scripts/verify_staging.py --api-url http://127.0.0.1:8000
"""

import argparse
import json
import urllib.error
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify FrameTest AI staging readiness")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.api_url.rstrip("/")

    for path in ["/api/v1/health", "/api/v1/health/ready"]:
        url = f"{base}{path}"
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                print(f"OK {resp.status} {path}: {json.dumps(body)}")
        except urllib.error.HTTPError as exc:
            print(f"HTTP_ERROR {exc.code} {path}")
            return 1
        except Exception as exc:
            print(f"UNREACHABLE {path}: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
