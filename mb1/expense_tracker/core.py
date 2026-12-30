"""Pure domain rules for validation, money math, summaries, and budgets.

This module does not read/write files or print anything, so it is easy to test.
"""

from __future__ import annotations

from datetime import date as Date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any

SCHEMA_VERSION = 1
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_AMOUNT_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_TWO_PLACES = Decimal("0.01")


class ValidationError(ValueError):
    """Raised when user input or stored field values fail validation."""


def empty_store() -> dict[str, Any]:
    """Return a brand-new empty expense store dictionary."""
    return {
        "version": SCHEMA_VERSION,
        "next_id": 1,
        "default_budget": None,
        "monthly_budgets": {},
        "expenses": [],
    }


def validate_date(raw: Any) -> str:
    """Validate a strict YYYY-MM-DD real calendar date and return it."""
    if not isinstance(raw, str):
        raise ValidationError("Invalid date: expected YYYY-MM-DD.")
    text = raw.strip()
    if not _DATE_RE.fullmatch(text):
        raise ValidationError(f"Invalid date '{raw}': use YYYY-MM-DD format.")
    year, month, day = (int(part) for part in text.split("-"))
    try:
        Date(year, month, day)
    except ValueError as exc:
        raise ValidationError(f"Invalid date '{text}': not a real calendar date.") from exc
    return text


def validate_month(raw: Any) -> str:
    """Validate a strict YYYY-MM month string with month 01..12."""
    if not isinstance(raw, str):
        raise ValidationError("Invalid month: expected YYYY-MM.")
    text = raw.strip()
    if not _MONTH_RE.fullmatch(text):
        raise ValidationError(f"Invalid month '{raw}': use YYYY-MM format.")
    month_num = int(text.split("-")[1])
    if not 1 <= month_num <= 12:
        raise ValidationError(f"Invalid month '{text}': month must be between 01 and 12.")
    return text


def current_month() -> str:
    """Return the current local calendar month as YYYY-MM."""
    return Date.today().strftime("%Y-%m")


def validate_amount(raw: Any) -> Decimal:
    """Parse and validate a positive monetary amount with at most 2 decimals."""
    if isinstance(raw, bool) or raw is None:
        raise ValidationError("Invalid amount: enter a positive number like 250.50.")
    if isinstance(raw, float):
        text = str(raw)
    elif isinstance(raw, Decimal):
        if not raw.is_finite():
            raise ValidationError(f"Invalid amount '{raw}': must be a finite number.")
        text = format(raw, "f")
    elif isinstance(raw, int):
        text = str(raw)
    elif isinstance(raw, str):
        text = raw.strip()
    else:
        raise ValidationError(f"Invalid amount '{raw}': enter a positive number.")

    if not text:
        raise ValidationError("Invalid amount: cannot be empty.")

    if not _AMOUNT_RE.fullmatch(text):
        raise ValidationError(
            f"Invalid amount '{raw}': enter a plain positive number without symbols (e.g. 250.50)."
        )

    if "." in text and len(text.split(".")[1]) > 2:
        raise ValidationError(
            f"Invalid amount '{raw}': at most 2 decimal places are allowed."
        )

    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValidationError(f"Invalid amount '{raw}': not a valid number.") from exc

    if not value.is_finite():
        raise ValidationError(f"Invalid amount '{raw}': must be a finite number.")
    if value <= 0:
        raise ValidationError(f"Invalid amount '{raw}': amount must be greater than 0.")

    return value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def amount_to_str(amount: Decimal) -> str:
    """Format a Decimal as a plain 2-decimal string (no symbol or commas)."""
    return f"{amount.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP):.2f}"


def format_inr(amount: Decimal, symbol: str = "₹") -> str:
    """Format a Decimal amount with rupee symbol, commas, and 2 decimals."""
    quantized = amount.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
    if quantized < 0:
        return f"-{symbol}{abs(quantized):,.2f}"
    return f"{symbol}{quantized:,.2f}"


def normalize_category(raw: Any) -> str:
    """Strip whitespace, reject blanks, and return canonical Title Case."""
    if not isinstance(raw, str):
        raise ValidationError("Category must be text.")
    cleaned = " ".join(raw.strip().split())
    if not cleaned:
        raise ValidationError("Category cannot be empty.")
    return cleaned.title()


def normalize_note(raw: Any) -> str:
    """Normalize an optional note to a stripped string ('' when omitted)."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValidationError("Note must be text.")
    return raw.strip()


def validate_expense_id(raw: Any) -> int:
    """Validate a positive integer expense ID."""
    if isinstance(raw, bool):
        raise ValidationError(f"Invalid expense ID '{raw}': must be a positive integer.")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if not text.isdigit():
            raise ValidationError(f"Invalid expense ID '{raw}': must be a positive integer.")
        value = int(text)
    else:
        raise ValidationError(f"Invalid expense ID '{raw}': must be a positive integer.")

    if value <= 0:
        raise ValidationError(f"Invalid expense ID '{raw}': must be a positive integer.")
    return value


def add_expense(
    store: dict[str, Any],
    date: Any,
    amount: Any,
    category: Any,
    note: Any = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate inputs, append a new expense, and increment next_id."""
    clean_date = validate_date(date)
    clean_amount = validate_amount(amount)
    clean_category = normalize_category(category)
    clean_note = normalize_note(note)

    expense_id = int(store["next_id"])
    expense = {
        "id": expense_id,
        "date": clean_date,
        "amount": amount_to_str(clean_amount),
        "category": clean_category,
        "note": clean_note,
    }
    updated_store = {
        "version": store["version"],
        "next_id": expense_id + 1,
        "default_budget": store["default_budget"],
        "monthly_budgets": dict(store["monthly_budgets"]),
        "expenses": [*store["expenses"], expense],
    }
    return updated_store, expense


def list_expenses(store: dict[str, Any], month: str | None = None) -> list[dict[str, Any]]:
    """Return expenses sorted newest first (date desc, then id desc)."""
    items = list(store["expenses"])
    if month is not None:
        clean_month = validate_month(month)
        items = [exp for exp in items if exp["date"].startswith(clean_month)]
    items.sort(key=lambda exp: (exp["date"], exp["id"]), reverse=True)
    return items


def find_expense(store: dict[str, Any], expense_id: int) -> dict[str, Any] | None:
    """Find an expense dict by positive integer ID, or return None."""
    target_id = validate_expense_id(expense_id)
    for expense in store["expenses"]:
        if expense["id"] == target_id:
            return expense
    return None


def delete_expense(store: dict[str, Any], expense_id: int) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Delete an expense by ID without decrementing next_id."""
    target_id = validate_expense_id(expense_id)
    target = find_expense(store, target_id)
    if target is None:
        return store, None

    remaining = [exp for exp in store["expenses"] if exp["id"] != target_id]
    updated_store = {
        "version": store["version"],
        "next_id": store["next_id"],
        "default_budget": store["default_budget"],
        "monthly_budgets": dict(store["monthly_budgets"]),
        "expenses": remaining,
    }
    return updated_store, target


def get_effective_budget(store: dict[str, Any], month: str) -> tuple[Decimal | None, str]:
    """Return (budget_amount, source) where source is 'override', 'default', or 'none'."""
    clean_month = validate_month(month)
    overrides = store["monthly_budgets"]
    if clean_month in overrides:
        return Decimal(overrides[clean_month]), "override"
    if store["default_budget"] is not None:
        return Decimal(store["default_budget"]), "default"
    return None, "none"


def set_budget(store: dict[str, Any], amount: Any, month: str | None = None) -> dict[str, Any]:
    """Set the default monthly budget, or an override for a specific YYYY-MM month."""
    clean_amount = validate_amount(amount)
    amount_str = amount_to_str(clean_amount)
    updated_store = {
        "version": store["version"],
        "next_id": store["next_id"],
        "default_budget": store["default_budget"],
        "monthly_budgets": dict(store["monthly_budgets"]),
        "expenses": list(store["expenses"]),
    }
    if month is None:
        updated_store["default_budget"] = amount_str
    else:
        clean_month = validate_month(month)
        updated_store["monthly_budgets"][clean_month] = amount_str
    return updated_store


def clear_budget(store: dict[str, Any], month: str | None = None) -> tuple[dict[str, Any], bool]:
    """Clear a per-month override or the default budget. Returns (store, changed)."""
    updated_store = {
        "version": store["version"],
        "next_id": store["next_id"],
        "default_budget": store["default_budget"],
        "monthly_budgets": dict(store["monthly_budgets"]),
        "expenses": list(store["expenses"]),
    }
    if month is None:
        changed = updated_store["default_budget"] is not None
        updated_store["default_budget"] = None
        return updated_store, changed

    clean_month = validate_month(month)
    changed = updated_store["monthly_budgets"].pop(clean_month, None) is not None
    return updated_store, changed


def has_any_data(store: dict[str, Any]) -> bool:
    """Return True if the store contains any expenses or configured budgets."""
    return bool(
        store["expenses"]
        or store["default_budget"] is not None
        or store["monthly_budgets"]
    )


def monthly_summary(store: dict[str, Any], month: str) -> dict[str, Any]:
    """Compute category totals, grand total, and budget status for a YYYY-MM month."""
    clean_month = validate_month(month)
    matching = [exp for exp in store["expenses"] if exp["date"].startswith(clean_month)]

    totals_by_key: dict[str, tuple[str, Decimal]] = {}
    grand_total = Decimal("0.00")

    for exp in matching:
        label = normalize_category(exp["category"])
        key = label.lower()
        amt = Decimal(exp["amount"])
        if key in totals_by_key:
            totals_by_key[key] = (totals_by_key[key][0], totals_by_key[key][1] + amt)
        else:
            totals_by_key[key] = (label, amt)
        grand_total += amt

    category_totals = sorted(
        totals_by_key.values(),
        key=lambda item: (-item[1], item[0]),
    )

    budget, budget_source = get_effective_budget(store, clean_month)
    remaining: Decimal | None = None
    overage: Decimal | None = None
    if budget is not None:
        if grand_total > budget:
            overage = grand_total - budget
            remaining = Decimal("0.00")
        else:
            remaining = budget - grand_total

    return {
        "month": clean_month,
        "count": len(matching),
        "category_totals": category_totals,
        "grand_total": grand_total,
        "budget": budget,
        "budget_source": budget_source,
        "remaining": remaining,
        "overage": overage,
    }
