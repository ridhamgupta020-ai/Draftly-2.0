"""Regression tests for Supabase SQL migration validation."""

import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "validate_migrations.py"
SPEC = importlib.util.spec_from_file_location("validate_migrations", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(validator)


def _run_validator(tmp_path, monkeypatch, migration_text, capsys):
    migration_dir = tmp_path / "migrations"
    migration_dir.mkdir()
    (migration_dir / "20261228083135_test.sql").write_text(migration_text, encoding="utf-8")
    monkeypatch.setattr(validator, "MIGRATIONS_DIR", migration_dir)
    result = validator.main()
    return result, capsys.readouterr().out


def test_forbidden_terms_in_policy_comments_are_allowed(tmp_path, monkeypatch, capsys):
    result, output = _run_validator(
        tmp_path,
        monkeypatch,
        "-- Provider independent; no Razorpay or Firebase integration.\n",
        capsys,
    )

    assert result == 0
    assert "Validated 1 migration(s)" in output


def test_executable_forbidden_reference_reports_file_line_and_rule(tmp_path, monkeypatch, capsys):
    result, output = _run_validator(
        tmp_path,
        monkeypatch,
        "SELECT 1;\nCREATE EXTENSION firebase;\n",
        capsys,
    )

    assert result == 1
    assert "20261228083135_test.sql:2" in output
    assert "forbidden integration reference" in output
    assert "firebase" in output.lower()


def test_executable_migrations_end_with_commit_not_rollback():
    migrations_dir = SCRIPT.parent.parent / "supabase" / "migrations"
    for path in sorted(migrations_dir.glob("*.sql")):
        sql = path.read_text(encoding="utf-8")
        executable = "\n".join(
            line for line in sql.splitlines() if not line.lstrip().startswith("--")
        ).rstrip()
        if executable.upper().startswith("BEGIN;"):
            assert executable.upper().endswith("COMMIT;"), (
                f"{path.name} must commit its executable transaction"
            )
            assert not executable.upper().endswith("ROLLBACK;"), (
                f"{path.name} must not roll back its executable transaction"
            )

