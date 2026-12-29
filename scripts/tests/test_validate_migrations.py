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
        assert validator.validate_transaction(path, sql) is None


def test_leading_whitespace_does_not_hide_rollback(tmp_path, monkeypatch, capsys):
    result, output = _run_validator(
        tmp_path,
        monkeypatch,
        " \n\tBEGIN;\nROLLBACK;\n",
        capsys,
    )

    assert result == 1
    assert "executable migration contains ROLLBACK" in output


def test_trailing_verification_query_does_not_hide_rollback(tmp_path, monkeypatch, capsys):
    result, output = _run_validator(
        tmp_path,
        monkeypatch,
        "BEGIN;\nROLLBACK;\nSELECT 1;\n",
        capsys,
    )

    assert result == 1
    assert "executable migration contains ROLLBACK" in output


def test_committed_migration_allows_trailing_verification_query(tmp_path, monkeypatch, capsys):
    result, output = _run_validator(
        tmp_path,
        monkeypatch,
        "BEGIN;\nCREATE TABLE public.example (id integer);\n"
        "ALTER TABLE public.example ENABLE ROW LEVEL SECURITY;\nCOMMIT;\nSELECT 1;\n",
        capsys,
    )

    assert result == 0
    assert "Validated 1 migration(s)" in output

