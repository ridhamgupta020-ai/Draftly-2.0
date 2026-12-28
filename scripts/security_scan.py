#!/usr/bin/env python3
"""Repository security scan: detects secret leaks, Razorpay/Firebase references, and unsafe patterns."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache"}
SKIP_SELF = {"security_scan.py", "validate_migrations.py"}

SECRET_PATTERNS = [
    ("Supabase secret key", re.compile(r"sb_secret_[A-Za-z0-9_\-]{12,}")),
    ("Private key PEM", re.compile(r"-----BEGIN (?:EC |RSA |OPENSSH )?PRIVATE KEY-----")),
    ("OpenAI/Stripe live key", re.compile(r"\b(?:sk-live|sk_live|rk_live|sk-proj)-[A-Za-z0-9]{12,}\b")),
]

FORBIDDEN_TERMS = re.compile(r"\b(razorpay|firebase)\b", re.IGNORECASE)


def main() -> int:
    issues = []
    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.name in SKIP_SELF:
            continue
        if path.suffix in {".png", ".jpg", ".jpeg", ".webp", ".woff2", ".ico"}:
            continue
        # Docs/README/SECURITY/tests/CI may mention forbidden terms in policy rules
        is_doc_or_policy = path.suffix == ".md" or "tests" in path.parts or ".github" in path.parts or path.name == "lint.mjs"
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for label, pat in SECRET_PATTERNS:
            if pat.search(text):
                issues.append(f"{path.relative_to(ROOT)}: potential {label}")

        if not is_doc_or_policy and FORBIDDEN_TERMS.search(text):
            issues.append(f"{path.relative_to(ROOT)}: forbidden Razorpay/Firebase reference")

    if issues:
        for item in issues:
            print(f"SECURITY FAIL: {item}")
        return 1

    print("OK: Security scan passed with 0 secret leaks and 0 forbidden integrations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
