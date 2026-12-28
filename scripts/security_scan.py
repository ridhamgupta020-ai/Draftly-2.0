#!/usr/bin/env python3
"""Repository security scan: detects secret leaks, Razorpay/Firebase references, and unsafe patterns."""

import pathlib
import re
import sys
import os

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", ".temp"
}
SKIP_SELF = {"security_scan.py", "validate_migrations.py"}

SECRET_PATTERNS = [
    ("Supabase secret key", re.compile(r"sb_secret_[A-Za-z0-9_\-]{12,}")),
    ("Private key PEM", re.compile(r"-----BEGIN (?:EC |RSA |OPENSSH )?PRIVATE KEY-----")),
    ("OpenAI/Stripe live key", re.compile(r"\b(?:sk-live|sk_live|rk_live|sk-proj)-[A-Za-z0-9]{12,}\b")),
]

FORBIDDEN_TERMS = re.compile(r"\b(razorpay|firebase)\b", re.IGNORECASE)


def strip_jsonc_comments(text: str) -> str:
    """Remove // and /* */ comments without stripping comment-like text in strings."""
    output = []
    in_string = False
    escaped = False
    in_line_comment = False
    in_block_comment = False
    index = 0
    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if in_line_comment:
            if char == "\n":
                output.append(char)
                in_line_comment = False
            index += 1
            continue
        if in_block_comment:
            if char == "*" and next_char == "/":
                in_block_comment = False
                index += 2
            else:
                if char == "\n":
                    output.append(char)
                index += 1
            continue
        if in_string:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            output.append(char)
            index += 1
        elif char == "/" and next_char == "/":
            in_line_comment = True
            index += 2
        elif char == "/" and next_char == "*":
            in_block_comment = True
            index += 2
        else:
            output.append(char)
            index += 1
    return "".join(output)


def main() -> int:
    issues = []
    for directory, dirs, filenames in os.walk(ROOT, followlinks=False):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        for filename in filenames:
            path = pathlib.Path(directory) / filename
            if (
                path.is_symlink()
                or path.name in SKIP_SELF
                or path.suffix in {".png", ".jpg", ".jpeg", ".webp", ".woff2", ".ico"}
            ):
                continue
            # Docs/README/SECURITY/tests/CI may mention forbidden terms in policy rules
            is_doc_or_policy = path.suffix == ".md" or "tests" in path.parts or ".github" in path.parts or path.name == "lint.mjs"
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue

            for label, pat in SECRET_PATTERNS:
                match = pat.search(text)
                if match:
                    line_number = text.count("\n", 0, match.start()) + 1
                    issues.append(f"{path.relative_to(ROOT)}:{line_number}: matched rule '{label}'")

            if not is_doc_or_policy:
                # Ignore comments in SQL and JSONC config: policy prose is not an integration.
                filtered_text = text
                if path.suffix == ".sql" or path.name.endswith(".jsonc"):
                    filtered_text = re.sub(r"(?m)--.*$", "", text)
                    if path.name.endswith(".jsonc"):
                        filtered_text = strip_jsonc_comments(filtered_text)
                match = FORBIDDEN_TERMS.search(filtered_text)
                if match:
                    line_number = text.count("\n", 0, match.start()) + 1
                    issues.append(
                        f"{path.relative_to(ROOT)}:{line_number}: matched rule "
                        "'forbidden integration reference (Razorpay/Firebase)'"
                    )

    if issues:
        for item in issues:
            print(f"SECURITY FAIL: {item}")
        return 1

    print("OK: Security scan passed with 0 secret leaks and 0 forbidden integrations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
