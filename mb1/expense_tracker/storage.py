"""Atomic JSON persistence, CSV export, and sample seed data."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from .core import (
    SCHEMA_VERSION,
    ValidationError,
    add_expense,
    amount_to_str,
    empty_store,
    normalize_category,
    normalize_note,
    set_budget,
    validate_amount,
    validate_date,
    validate_expense_id,
    validate_month,
)

DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "data.json"
DEFAULT_EXPORT_DIR = Path(__file__).resolve().parent
CSV_HEADERS = ["id", "date", "amount", "category", "note"]


class StorageError(RuntimeError):
    """Raised when reading, validating, or writing storage files fails."""


def _validate_loaded_store(data: Any, path: Path) -> dict[str, Any]:
    """Validate the structure and field values of a decoded JSON store."""
    if not isinstance(data, dict):
        raise StorageError(f"Corrupt data file '{path}': top-level JSON must be an object.")

    version = data.get("version")
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise StorageError(
            f"Corrupt data file '{path}': unsupported version '{version}' (expected {SCHEMA_VERSION})."
        )

    next_id = data.get("next_id")
    if isinstance(next_id, bool) or not isinstance(next_id, int) or next_id < 1:
        raise StorageError(f"Corrupt data file '{path}': 'next_id' must be a positive integer.")

    try:
        raw_default = data.get("default_budget")
        default_budget = None if raw_default is None else amount_to_str(validate_amount(raw_default))

        raw_monthly = data.get("monthly_budgets", {})
        if not isinstance(raw_monthly, dict):
            raise StorageError(
                f"Corrupt data file '{path}': 'monthly_budgets' must be an object."
            )
        monthly_budgets: dict[str, str] = {}
        for month_key, budget_val in raw_monthly.items():
            clean_month = validate_month(month_key)
            monthly_budgets[clean_month] = amount_to_str(validate_amount(budget_val))

        raw_expenses = data.get("expenses")
        if not isinstance(raw_expenses, list):
            raise StorageError(f"Corrupt data file '{path}': 'expenses' must be a list.")

        seen_ids: set[int] = set()
        expenses: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_expenses):
            if not isinstance(item, dict):
                raise StorageError(
                    f"Corrupt data file '{path}': expense entry #{idx + 1} must be an object."
                )
            exp_id = validate_expense_id(item.get("id"))
            if exp_id in seen_ids:
                raise StorageError(f"Corrupt data file '{path}': duplicate expense ID {exp_id}.")
            if exp_id >= next_id:
                raise StorageError(
                    f"Corrupt data file '{path}': expense ID {exp_id} is not less than next_id {next_id}."
                )
            seen_ids.add(exp_id)
            expenses.append(
                {
                    "id": exp_id,
                    "date": validate_date(item.get("date")),
                    "amount": amount_to_str(validate_amount(item.get("amount"))),
                    "category": normalize_category(item.get("category")),
                    "note": normalize_note(item.get("note", "")),
                }
            )
    except ValidationError as exc:
        raise StorageError(f"Corrupt data file '{path}': {exc}") from exc

    return {
        "version": SCHEMA_VERSION,
        "next_id": next_id,
        "default_budget": default_budget,
        "monthly_budgets": monthly_budgets,
        "expenses": expenses,
    }


def load_store(path: Path | str = DEFAULT_DATA_PATH) -> dict[str, Any]:
    """Load the expense store from JSON; return an empty store if missing."""
    target = Path(path)
    if not target.exists():
        return empty_store()
    if target.is_dir():
        raise StorageError(f"Cannot read data file '{target}': path is a directory.")

    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise StorageError(f"Could not read data file '{target}': {exc}") from exc

    try:
        decoded = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise StorageError(f"Corrupt data file '{target}': invalid JSON ({exc}).") from exc

    return _validate_loaded_store(decoded, target)


def save_store(store: dict[str, Any], path: Path | str = DEFAULT_DATA_PATH) -> None:
    """Persist the store atomically using a temporary file and os.replace."""
    target = Path(path)
    if target.exists() and target.is_dir():
        raise StorageError(f"Cannot write data file '{target}': path is a directory.")

    payload = json.dumps(store, indent=2, ensure_ascii=False) + "\n"
    temp_name: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
        )
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(payload)
        os.replace(temp_name, target)
    except OSError as exc:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
        raise StorageError(f"Could not save data file '{target}': {exc}") from exc


def default_export_path(month: str | None = None) -> Path:
    """Return the default CSV export file path."""
    if month:
        return DEFAULT_EXPORT_DIR / f"export_{month}.csv"
    return DEFAULT_EXPORT_DIR / "export.csv"


def export_csv(expenses: list[dict[str, Any]], out_path: Path | str) -> Path:
    """Write expenses to a UTF-8 CSV file with plain 2-decimal amounts."""
    target = Path(out_path)
    if target.exists() and target.is_dir():
        raise StorageError(f"Cannot export CSV to '{target}': path is a directory.")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(CSV_HEADERS)
            for exp in expenses:
                writer.writerow(
                    [
                        exp["id"],
                        exp["date"],
                        exp["amount"],
                        exp["category"],
                        exp["note"],
                    ]
                )
    except OSError as exc:
        raise StorageError(f"Could not export CSV to '{target}': {exc}") from exc

    return target


def build_sample_store() -> dict[str, Any]:
    """Return deterministic made-up INR sample data across two consecutive months.

    Default budget is ₹10,000.00 so 2026-11 is under budget and 2026-12 is over budget.
    """
    store = empty_store()
    store = set_budget(store, "10000.00")
    entries = [
        ("2026-11-03", "1850.00", "Groceries", "Monthly pantry staples"),
        ("2026-11-07", "420.50", "Food", "Dinner with friends"),
        ("2026-11-11", "650.00", "Transport", "Metro card recharge"),
        ("2026-11-16", "1499.00", "Utilities", "Broadband bill"),
        ("2026-11-22", "799.00", "Entertainment", "Movie tickets"),
        ("2026-11-28", "1200.00", "Groceries", "Fresh produce and milk"),
        ("2026-12-02", "2450.00", "Groceries", "Supermarket run"),
        ("2026-12-05", "850.00", "Transport", "Airport cab"),
        ("2026-12-10", "2100.00", "Utilities", "Electricity bill"),
        ("2026-12-15", "1650.50", "Food", "Team lunch"),
        ("2026-12-19", "1950.00", "Entertainment", "Concert pass"),
        ("2026-12-24", "1750.00", "Food", "Family dinner"),
    ]
    for date_str, amount_str, category, note in entries:
        store, _ = add_expense(store, date_str, amount_str, category, note)
    return store
