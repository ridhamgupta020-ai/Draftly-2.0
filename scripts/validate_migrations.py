#!/usr/bin/env python3
"""Validate Draftly 2.0 SQL migrations for RLS coverage, ordering, and forbidden patterns."""

import pathlib
import re
import sys

MIGRATIONS_DIR = pathlib.Path(__file__).resolve().parent.parent / "supabase" / "migrations"


def strip_sql_comments(sql: str) -> str:
    """Remove SQL line and block comments while preserving quoted text."""
    output = []
    index = 0
    length = len(sql)
    block_depth = 0
    quote = None
    dollar_quote = None

    while index < length:
        if block_depth:
            if sql.startswith("/*", index):
                block_depth += 1
                index += 2
            elif sql.startswith("*/", index):
                block_depth -= 1
                index += 2
            else:
                if sql[index] == "\n":
                    output.append("\n")
                index += 1
            continue

        if dollar_quote:
            if sql.startswith(dollar_quote, index):
                output.append(dollar_quote)
                index += len(dollar_quote)
                dollar_quote = None
            else:
                output.append(sql[index])
                index += 1
            continue

        if quote:
            output.append(sql[index])
            if sql[index] == quote:
                if index + 1 < length and sql[index + 1] == quote:
                    output.append(sql[index + 1])
                    index += 2
                    continue
                quote = None
            elif sql[index] == "\\" and quote == "'" and index + 1 < length:
                output.append(sql[index + 1])
                index += 2
                continue
            index += 1
            continue

        if sql.startswith("--", index):
            newline = sql.find("\n", index)
            if newline == -1:
                break
            output.append("\n")
            index = newline + 1
        elif sql.startswith("/*", index):
            block_depth = 1
            index += 2
        elif sql[index] in ("'", '"'):
            quote = sql[index]
            output.append(sql[index])
            index += 1
        elif sql[index] == "$":
            delimiter = re.match(r"\$[a-zA-Z_0-9]*\$", sql[index:])
            if delimiter:
                dollar_quote = delimiter.group(0)
                output.append(dollar_quote)
                index += len(dollar_quote)
            else:
                output.append(sql[index])
                index += 1
        else:
            output.append(sql[index])
            index += 1

    return "".join(output)


def validate_transaction(path: pathlib.Path, sql: str) -> str | None:
    """Require executable transactions to commit and reject any rollback statement."""
    executable = strip_sql_comments(sql)
    begins = list(re.finditer(r"\bBEGIN(?:\s+TRANSACTION)?\s*;", executable, re.IGNORECASE))
    rollbacks = list(re.finditer(r"\bROLLBACK(?:\s+WORK)?\s*;", executable, re.IGNORECASE))
    commits = list(re.finditer(r"\bCOMMIT(?:\s+WORK)?\s*;", executable, re.IGNORECASE))

    if rollbacks:
        return f"ERROR: {path.name}: executable migration contains ROLLBACK;"
    if begins and not any(commit.start() > begins[0].start() for commit in commits):
        return f"ERROR: {path.name}: executable transaction does not contain COMMIT;"
    return None


def main() -> int:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        print("ERROR: No SQL migration files found.")
        return 1

    created_tables = set()
    rls_enabled_tables = set()

    for path in files:
        if not re.match(r"^\d{14}_[a-z0-9_]+\.sql$", path.name):
            print(f"ERROR: Invalid migration filename format: {path.name}")
            return 1

        sql = path.read_text(encoding="utf-8")
        transaction_error = validate_transaction(path, sql)
        if transaction_error:
            print(transaction_error)
            return 1

        # SQL comments document policy and may mention a forbidden integration.
        # Validate executable SQL only, while preserving quoted SQL strings.
        for line_number, line in enumerate(sql.splitlines(), start=1):
            executable = re.sub(r"--.*$", "", line)
            match = re.search(r"\b(razorpay|firebase)\b", executable, re.IGNORECASE)
            if match:
                rule = "forbidden integration reference (Razorpay/Firebase) in executable SQL"
                print(f"ERROR: {path.name}:{line_number}: matched rule '{rule}' ({match.group(0)})")
                return 1

        for m in re.finditer(r"CREATE TABLE(?:\s+IF NOT EXISTS)?\s+public\.([a-z0-9_]+)", sql, re.IGNORECASE):
            created_tables.add(m.group(1))

        for m in re.finditer(r"ALTER TABLE\s+public\.([a-z0-9_]+)\s+ENABLE ROW LEVEL SECURITY", sql, re.IGNORECASE):
            rls_enabled_tables.add(m.group(1))

    missing_rls = sorted(created_tables - rls_enabled_tables)
    if missing_rls:
        print(f"ERROR: Tables missing ENABLE ROW LEVEL SECURITY: {missing_rls}")
        return 1

    print(f"OK: Validated {len(files)} migration(s); all {len(created_tables)} tables have RLS enabled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
