#!/usr/bin/env python3
"""Validate Draftly 2.0 SQL migrations for RLS coverage, ordering, and forbidden patterns."""

import pathlib
import re
import sys

MIGRATIONS_DIR = pathlib.Path(__file__).resolve().parent.parent / "supabase" / "migrations"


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
