"""Automated unit and CLI tests for the Expense Tracker."""

from __future__ import annotations

import csv
from decimal import Decimal
import io
import json
from pathlib import Path

import pytest

from expenses import cli, core, storage


# ---------------------------------------------------------------------------
# Validation (R3, R4, R5, R6, R11, E1-E6, E9, E10)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_date", ["2026-02-29", "2026-02-30", "2026-13-01", "2026-04-31", "2026-00-10", "15-12-2026", "2026/12/15", "2026-1-5", "not-a-date", ""])
def test_invalid_dates_rejected(bad_date: str) -> None:
    with pytest.raises(core.ValidationError):
        core.validate_date(bad_date)


@pytest.mark.parametrize("good_date", ["2024-02-29", "2026-12-30", "2030-01-01"])
def test_valid_dates_accepted(good_date: str) -> None:
    assert core.validate_date(good_date) == good_date


@pytest.mark.parametrize(
    "bad_amount",
    ["0", "0.00", "-1", "-0.01", "abc", "", "   ", "NaN", "inf", "-inf", "₹100", "12.345", "12,000", "1e5", True, False, None],
)
def test_invalid_amounts_rejected(bad_amount: object) -> None:
    with pytest.raises(core.ValidationError):
        core.validate_amount(bad_amount)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0.01", Decimal("0.01")),
        ("10", Decimal("10.00")),
        ("250.5", Decimal("250.50")),
        ("999.99", Decimal("999.99")),
        (" 42.10 ", Decimal("42.10")),
    ],
)
def test_valid_amounts_accepted(raw: str, expected: Decimal) -> None:
    assert core.validate_amount(raw) == expected


@pytest.mark.parametrize("bad_month", ["2026-13", "2026-00", "26-12", "december", "2026-1", ""])
def test_invalid_months_rejected(bad_month: str) -> None:
    with pytest.raises(core.ValidationError):
        core.validate_month(bad_month)


def test_category_and_note_normalization() -> None:
    assert core.normalize_category("  food  ") == "Food"
    assert core.normalize_category("EATING   out") == "Eating Out"
    assert core.normalize_note(None) == ""
    assert core.normalize_note("  coffee  ") == "coffee"
    with pytest.raises(core.ValidationError):
        core.normalize_category("   ")


def test_money_precision_and_inr_formatting() -> None:
    store = core.empty_store()
    for amt in ("0.10", "0.20", "0.30"):
        store, _ = core.add_expense(store, "2026-12-01", amt, "Food")
    summary = core.monthly_summary(store, "2026-12")
    assert summary["grand_total"] == Decimal("0.60")
    assert core.format_inr(summary["grand_total"]) == "₹0.60"
    assert core.format_inr(Decimal("12500.50")) == "₹12,500.50"


# ---------------------------------------------------------------------------
# Record Schema, Sequential IDs, Ordering & Delete (R1, R2, R9, R10, E18, E19)
# ---------------------------------------------------------------------------


def test_record_schema_and_sequential_never_reused_ids(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    store = core.empty_store()
    store, e1 = core.add_expense(store, "2026-12-10", "100", "food", "  Tea ")
    store, e2 = core.add_expense(store, "2026-12-11", "200.5", "Travel")
    assert e1 == {"id": 1, "date": "2026-12-10", "amount": "100.00", "category": "Food", "note": "Tea"}
    assert e2["id"] == 2 and e2["note"] == ""

    store, deleted = core.delete_expense(store, 2)
    assert deleted is not None and deleted["id"] == 2
    store, _ = core.delete_expense(store, 1)
    store, e3 = core.add_expense(store, "2026-12-12", "50", "Food")
    assert e3["id"] == 3
    assert store["next_id"] == 4

    storage.save_store(store, path)
    reloaded = storage.load_store(path)
    assert reloaded == store


def test_list_orders_newest_first_with_id_tiebreak() -> None:
    store = core.empty_store()
    store, _ = core.add_expense(store, "2026-12-10", "10", "Food", "Old")
    store, _ = core.add_expense(store, "2026-12-15", "20", "Food", "First on 15th")
    store, _ = core.add_expense(store, "2026-12-15", "30", "Food", "Second on 15th")
    store, _ = core.add_expense(store, "2026-11-30", "40", "Food", "Prev month")

    listed = core.list_expenses(store)
    assert [e["id"] for e in listed] == [3, 2, 1, 4]
    filtered = core.list_expenses(store, month="2026-12")
    assert [e["id"] for e in filtered] == [3, 2, 1]


# ---------------------------------------------------------------------------
# Summary & Budgets (R12, R13, R14, R15, E11)
# ---------------------------------------------------------------------------


def test_monthly_summary_grouping_and_budget_precedence() -> None:
    store = core.empty_store()
    store, _ = core.add_expense(store, "2026-12-01", "500", "food")
    store, _ = core.add_expense(store, "2026-12-02", "250.50", "FOOD")
    store, _ = core.add_expense(store, "2026-12-03", "1000", "Rent")
    store, _ = core.add_expense(store, "2026-11-15", "300", "Food")

    # Case-insensitive grouping, sorted descending by total
    s_none = core.monthly_summary(store, "2026-12")
    assert s_none["category_totals"] == [("Rent", Decimal("1000.00")), ("Food", Decimal("750.50"))]
    assert s_none["grand_total"] == Decimal("1750.50")
    assert s_none["budget"] is None and s_none["overage"] is None

    # Default vs override precedence
    store = core.set_budget(store, "1500.00")
    store = core.set_budget(store, "2000.00", month="2026-12")
    assert core.get_effective_budget(store, "2026-11") == (Decimal("1500.00"), "default")
    assert core.get_effective_budget(store, "2026-12") == (Decimal("2000.00"), "override")

    # Clear override falls back to default (now strictly over budget by 250.50)
    store, changed = core.clear_budget(store, month="2026-12")
    assert changed is True
    s_over = core.monthly_summary(store, "2026-12")
    assert s_over["budget"] == Decimal("1500.00")
    assert s_over["overage"] == Decimal("250.50")

    # Exact boundary: no warning, remaining 0.00
    store = core.set_budget(store, "1750.50", month="2026-12")
    s_exact = core.monthly_summary(store, "2026-12")
    assert s_exact["overage"] is None
    assert s_exact["remaining"] == Decimal("0.00")


# ---------------------------------------------------------------------------
# Persistence, Corrupt Data & CSV Export (R16, R17, R18, E12-E17)
# ---------------------------------------------------------------------------


def test_atomic_persistence_and_no_stray_tmp_files(tmp_path: Path) -> None:
    data_path = tmp_path / "data.json"
    assert storage.load_store(data_path) == core.empty_store()

    store = storage.build_sample_store()
    storage.save_store(store, data_path)
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert tmp_files == []

    reloaded = storage.load_store(data_path)
    assert reloaded == store
    assert core.monthly_summary(reloaded, "2026-11")["overage"] is None
    assert core.monthly_summary(reloaded, "2026-12")["overage"] is not None


@pytest.mark.parametrize(
    "payload",
    [
        "{bad json",
        "[]",
        json.dumps({"version": 99, "next_id": 1, "default_budget": None, "monthly_budgets": {}, "expenses": []}),
        json.dumps({"version": 1, "next_id": -1, "default_budget": None, "monthly_budgets": {}, "expenses": []}),
        json.dumps(
            {
                "version": 1,
                "next_id": 2,
                "default_budget": None,
                "monthly_budgets": {},
                "expenses": [{"id": 1, "date": "2026-02-30", "amount": "10.00", "category": "Food", "note": ""}],
            }
        ),
    ],
)
def test_corrupt_json_raises_without_overwriting(tmp_path: Path, payload: str) -> None:
    data_path = tmp_path / "data.json"
    data_path.write_text(payload, encoding="utf-8")
    with pytest.raises(storage.StorageError):
        storage.load_store(data_path)
    assert data_path.read_text(encoding="utf-8") == payload


def test_csv_export_round_trip_with_special_chars(tmp_path: Path) -> None:
    store = core.empty_store()
    store, _ = core.add_expense(store, "2026-12-10", "1250.50", "Food", 'Dinner, "team"\nsecond line')
    store, _ = core.add_expense(store, "2026-12-15", "99.00", "Travel", "Auto")
    out_csv = tmp_path / "exports" / "dec.csv"

    storage.export_csv(core.list_expenses(store), out_csv)

    with out_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0].keys()) == ["id", "date", "amount", "category", "note"]
    assert [r["id"] for r in rows] == ["2", "1"]
    assert rows[1]["amount"] == "1250.50"
    assert rows[1]["note"] == 'Dinner, "team"\nsecond line'


# ---------------------------------------------------------------------------
# CLI Integration & Edge Cases (R8, R10, R15, R17, R19, R20, R21, E7, E8, E12, E14, E15, E20)
# ---------------------------------------------------------------------------


def test_cli_full_lifecycle_and_validation(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    data_path = tmp_path / "data.json"
    d = ["--data", str(data_path)]

    # Missing file -> friendly empty states
    assert cli.main([*d, "list"]) == 0
    assert "No expenses" in capsys.readouterr().out
    assert cli.main([*d, "budget", "show"]) == 0
    assert "Not set" in capsys.readouterr().out

    # Invalid inputs save nothing and return exit code 1
    assert cli.main([*d, "add", "--date", "2026-12-15", "--amount", "0", "--category", "Food"]) == 1
    assert not data_path.exists()
    capsys.readouterr()

    assert cli.main([*d, "add", "--date", "2026-02-30", "--amount", "10", "--category", "Food"]) == 1
    assert not data_path.exists()
    capsys.readouterr()

    # Negative amount rejected
    assert cli.main([*d, "add", "--date", "2026-12-15", "--amount", "-10", "--category", "Food"]) == 1
    capsys.readouterr()

    # Budget + add triggering warning
    assert cli.main([*d, "budget", "set", "1000"]) == 0
    capsys.readouterr()
    assert cli.main([*d, "budget", "set", "0"]) == 1
    capsys.readouterr()

    assert cli.main([*d, "add", "--date", "2026-12-15", "--amount", "1250.50", "--category", "food", "--note", "Lunch"]) == 0
    out = capsys.readouterr().out
    assert "#1" in out
    assert "WARNING: Over budget for 2026-12 by" in out
    assert "250.50" in out

    # Summary defaults to current month when omitted
    monkeypatch.setattr(cli, "current_month", lambda: "2026-12")
    assert cli.main([*d, "summary"]) == 0
    assert "WARNING: Over budget" in capsys.readouterr().out

    # Unknown ID and invalid ID on delete
    assert cli.main([*d, "delete", "999"]) == 1
    assert "not found" in capsys.readouterr().err
    assert cli.main([*d, "delete", "0"]) == 1
    capsys.readouterr()

    # Cancel delete keeps expense
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert cli.main([*d, "delete", "1"]) == 0
    assert "Cancelled." in capsys.readouterr().out

    # EOF cancels delete
    def raise_eof(_: str) -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    assert cli.main([*d, "delete", "1"]) == 0
    assert "Cancelled." in capsys.readouterr().out

    # Confirmed delete removes expense
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert cli.main([*d, "delete", "1"]) == 0
    assert "Deleted expense #1." in capsys.readouterr().out

    # --yes skips prompt
    assert cli.main([*d, "add", "--date", "2026-12-16", "--amount", "10", "--category", "Tea"]) == 0
    capsys.readouterr()
    assert cli.main([*d, "delete", "2", "--yes"]) == 0
    assert "Deleted expense #2." in capsys.readouterr().out

    # Invalid CLI flag returns exit code 2
    with pytest.raises(SystemExit) as exc_info:
        cli.main([*d, "--unknown-flag"])
    assert exc_info.value.code == 2


def test_cli_seed_and_export_and_io_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data_path = tmp_path / "data.json"
    out_csv = tmp_path / "out.csv"
    d = ["--data", str(data_path)]

    assert cli.main([*d, "seed"]) == 0
    capsys.readouterr()
    assert cli.main([*d, "seed"]) == 1
    assert "--force" in capsys.readouterr().err
    assert cli.main([*d, "seed", "--force"]) == 0
    capsys.readouterr()

    assert cli.main([*d, "export", "--month", "2026-12", "--out", str(out_csv)]) == 0
    capsys.readouterr()
    with out_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 6
    assert all(r["date"].startswith("2026-12") for r in rows)

    # Directory path instead of file returns exit 1 cleanly
    dir_path = tmp_path / "a_dir"
    dir_path.mkdir()
    assert cli.main(["--data", str(dir_path), "list"]) == 1
    assert "directory" in capsys.readouterr().err
    assert cli.main([*d, "export", "--out", str(dir_path)]) == 1
    assert "directory" in capsys.readouterr().err


def test_cli_interactive_menu_handles_invalid_choice_and_quits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    data_path = tmp_path / "data.json"
    answers = iter(["2", "", "99", "8"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    assert cli.main(["--data", str(data_path)]) == 0
    out = capsys.readouterr().out
    assert "Expense Tracker" in out
    assert "No expenses recorded yet." in out
    assert "Invalid option" in out
    assert "Goodbye!" in out


def test_configure_console_falls_back_on_cp1252() -> None:
    class FixedCp1252Stream(io.StringIO):
        encoding = "cp1252"

    symbol = cli.configure_console(FixedCp1252Stream())
    assert symbol == "Rs. "
    assert "Rs. 250.50" == core.format_inr(Decimal("250.50"), symbol)
