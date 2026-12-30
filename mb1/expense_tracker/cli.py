"""Command-line interface and optional interactive menu for Expense Tracker."""

from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any, Sequence

from .core import (
    ValidationError,
    add_expense,
    clear_budget,
    current_month,
    delete_expense,
    find_expense,
    format_inr,
    get_effective_budget,
    has_any_data,
    list_expenses,
    monthly_summary,
    set_budget,
    validate_expense_id,
    validate_month,
)
from .storage import (
    DEFAULT_DATA_PATH,
    StorageError,
    build_sample_store,
    default_export_path,
    export_csv,
    load_store,
    save_store,
)


def configure_console(stream: Any = None) -> str:
    """Ensure stdout can print currency safely and return '₹' or 'Rs. '."""
    target = sys.stdout if stream is None else stream
    encoding = getattr(target, "encoding", None) or ""
    if encoding.lower() not in {"utf-8", "utf8"}:
        reconfigure = getattr(target, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except Exception:
                pass
        encoding = getattr(target, "encoding", None) or encoding

    if not encoding:
        return "₹"
    try:
        "₹".encode(encoding)
        return "₹"
    except (LookupError, UnicodeEncodeError):
        return "Rs. "


def _print_budget_warning(summary: dict[str, Any], symbol: str) -> None:
    overage = summary["overage"]
    if overage is not None:
        print(
            f"WARNING: Over budget for {summary['month']} by {format_inr(overage, symbol)} "
            f"(spent {format_inr(summary['grand_total'], symbol)} of "
            f"{format_inr(summary['budget'], symbol)} budget)."
        )


def _format_expense_line(expense: dict[str, Any], symbol: str) -> str:
    amount_text = format_inr(Decimal(expense["amount"]), symbol)
    note_part = f" | {expense['note']}" if expense["note"] else ""
    return (
        f"#{expense['id']}  {expense['date']}  {amount_text:>12}  "
        f"{expense['category']}{note_part}"
    )


def _print_expenses(expenses: list[dict[str, Any]], symbol: str, month: str | None = None) -> None:
    if not expenses:
        if month:
            print(f"No expenses found for {month}.")
        else:
            print("No expenses recorded yet.")
        return

    print(f"{'ID':>4}  {'Date':<10}  {'Amount':>12}  {'Category':<16}  Note")
    print("-" * 64)
    for exp in expenses:
        amt = format_inr(Decimal(exp["amount"]), symbol)
        print(f"{exp['id']:>4}  {exp['date']:<10}  {amt:>12}  {exp['category']:<16}  {exp['note']}")


def _print_summary(summary: dict[str, Any], symbol: str) -> None:
    print(f"Summary for {summary['month']} ({summary['count']} expense(s))")
    print("-" * 44)
    if not summary["category_totals"]:
        print("No expenses for this month.")
    else:
        for category, total in summary["category_totals"]:
            print(f"  {category:<20} {format_inr(total, symbol):>14}")
    print("-" * 44)
    print(f"  {'Grand total':<20} {format_inr(summary['grand_total'], symbol):>14}")

    budget = summary["budget"]
    if budget is None:
        print("  Budget:              Not set")
        return

    source_label = "override" if summary["budget_source"] == "override" else "default"
    print(f"  Budget ({source_label}):{' ' * (11 - len(source_label))}{format_inr(budget, symbol):>14}")
    if summary["overage"] is None:
        print(f"  {'Remaining':<20} {format_inr(summary['remaining'], symbol):>14}")
    else:
        _print_budget_warning(summary, symbol)


def _cmd_add(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    store = load_store(data_path)
    updated, expense = add_expense(store, args.date, args.amount, args.category, args.note)
    save_store(updated, data_path)
    print(f"Saved expense: {_format_expense_line(expense, symbol)}")
    summary = monthly_summary(updated, expense["date"][:7])
    _print_budget_warning(summary, symbol)
    return 0


def _cmd_list(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    store = load_store(data_path)
    month = validate_month(args.month) if args.month is not None else None
    expenses = list_expenses(store, month=month)
    _print_expenses(expenses, symbol, month=month)
    return 0


def _confirm_delete(expense: dict[str, Any], symbol: str) -> bool:
    print("About to delete:")
    print(f"  {_format_expense_line(expense, symbol)}")
    try:
        answer = input(f"Delete expense #{expense['id']}? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer.strip().lower() in {"y", "yes"}


def _cmd_delete(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    expense_id = validate_expense_id(args.id)
    store = load_store(data_path)
    target = find_expense(store, expense_id)
    if target is None:
        print(f"Error: Expense ID {expense_id} not found.", file=sys.stderr)
        return 1

    if not args.yes and not _confirm_delete(target, symbol):
        print("Cancelled.")
        return 0

    updated, _ = delete_expense(store, expense_id)
    save_store(updated, data_path)
    print(f"Deleted expense #{expense_id}.")
    return 0


def _cmd_summary(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    store = load_store(data_path)
    month = validate_month(args.month) if args.month is not None else current_month()
    summary = monthly_summary(store, month)
    _print_summary(summary, symbol)
    return 0


def _print_budget_status(store: dict[str, Any], symbol: str, month: str | None = None) -> None:
    if store["default_budget"] is None:
        print("Default monthly budget: Not set")
    else:
        print(f"Default monthly budget: {format_inr(Decimal(store['default_budget']), symbol)}")

    if month is not None:
        budget, source = get_effective_budget(store, month)
        if budget is None:
            print(f"Budget for {month}: Not set")
        else:
            print(f"Budget for {month}: {format_inr(budget, symbol)} ({source})")
        return

    if store["monthly_budgets"]:
        print("Monthly overrides:")
        for m_key in sorted(store["monthly_budgets"]):
            print(f"  {m_key}: {format_inr(Decimal(store['monthly_budgets'][m_key]), symbol)}")


def _cmd_budget(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    store = load_store(data_path)
    action = args.budget_command

    if action == "show":
        month = validate_month(args.month) if args.month is not None else None
        _print_budget_status(store, symbol, month=month)
        return 0

    if action == "set":
        month = validate_month(args.month) if args.month is not None else None
        updated = set_budget(store, args.amount, month=month)
        save_store(updated, data_path)
        if month is None:
            print(
                f"Default monthly budget set to "
                f"{format_inr(Decimal(updated['default_budget']), symbol)}."
            )
        else:
            print(
                f"Budget override for {month} set to "
                f"{format_inr(Decimal(updated['monthly_budgets'][month]), symbol)}."
            )
        return 0

    if action == "clear":
        if args.default and args.month is not None:
            raise ValidationError("Use either --default or --month, not both.")
        if not args.default and args.month is None:
            raise ValidationError("Specify --default or --month YYYY-MM to clear.")
        month = None if args.default else validate_month(args.month)
        updated, changed = clear_budget(store, month=month)
        save_store(updated, data_path)
        if month is None:
            print("Default monthly budget cleared." if changed else "No default budget was set.")
        else:
            print(
                f"Budget override for {month} cleared."
                if changed
                else f"No budget override was set for {month}."
            )
        return 0

    raise ValidationError(f"Unknown budget command: {action}")


def _cmd_export(args: argparse.Namespace, data_path: Path) -> int:
    store = load_store(data_path)
    month = validate_month(args.month) if args.month is not None else None
    expenses = list_expenses(store, month=month)
    out_path = Path(args.out) if args.out else default_export_path(month)
    saved = export_csv(expenses, out_path)
    print(f"Exported {len(expenses)} expense(s) to {saved}")
    return 0


def _cmd_seed(args: argparse.Namespace, data_path: Path, symbol: str) -> int:
    if not args.force:
        existing = load_store(data_path)
        if has_any_data(existing):
            print(
                f"Error: '{data_path}' already contains data. Re-run with --force to overwrite.",
                file=sys.stderr,
            )
            return 1

    sample = build_sample_store()
    save_store(sample, data_path)
    print(
        f"Loaded {len(sample['expenses'])} sample expenses with default budget "
        f"{format_inr(Decimal(sample['default_budget']), symbol)} into {data_path}."
    )
    return 0


def _prompt_line(label: str) -> str:
    return input(label).strip()


def _menu_manage_budget(data_path: Path, symbol: str) -> None:
    store = load_store(data_path)
    _print_budget_status(store, symbol)
    print("\nBudget options:")
    print("  1. Set default budget")
    print("  2. Set monthly override")
    print("  3. Clear default budget")
    print("  4. Clear monthly override")
    print("  5. Back")
    choice = _prompt_line("Choose an option: ")
    if choice == "1":
        amt = _prompt_line("Default monthly budget amount: ")
        updated = set_budget(store, amt)
        save_store(updated, data_path)
        print(f"Default monthly budget set to {format_inr(Decimal(updated['default_budget']), symbol)}.")
    elif choice == "2":
        month = _prompt_line("Month (YYYY-MM): ")
        amt = _prompt_line("Budget amount: ")
        updated = set_budget(store, amt, month=month)
        save_store(updated, data_path)
        clean_month = validate_month(month)
        print(f"Budget override for {clean_month} set to {format_inr(Decimal(updated['monthly_budgets'][clean_month]), symbol)}.")
    elif choice == "3":
        updated, changed = clear_budget(store)
        save_store(updated, data_path)
        print("Default monthly budget cleared." if changed else "No default budget was set.")
    elif choice == "4":
        month = _prompt_line("Month to clear (YYYY-MM): ")
        clean_month = validate_month(month)
        updated, changed = clear_budget(store, month=clean_month)
        save_store(updated, data_path)
        print(f"Budget override for {clean_month} cleared." if changed else f"No budget override was set for {clean_month}.")


def run_menu(data_path: Path, symbol: str) -> int:
    """Interactive menu loop backed by the same core and storage functions."""
    while True:
        print("\n=== Expense Tracker ===")
        print("1. Add expense")
        print("2. List expenses")
        print("3. Delete expense")
        print("4. Monthly summary")
        print("5. Manage budget")
        print("6. Export CSV")
        print("7. Load sample data")
        print("8. Quit")
        try:
            choice = _prompt_line("Select an option (1-8): ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return 0

        try:
            if choice == "1":
                date_val = _prompt_line("Date (YYYY-MM-DD): ")
                amount_val = _prompt_line("Amount: ")
                category_val = _prompt_line("Category: ")
                note_val = _prompt_line("Note (optional): ")
                ns = argparse.Namespace(
                    date=date_val, amount=amount_val, category=category_val, note=note_val
                )
                _cmd_add(ns, data_path, symbol)
            elif choice == "2":
                month_val = _prompt_line("Month filter YYYY-MM (Enter for all): ")
                ns = argparse.Namespace(month=month_val or None)
                _cmd_list(ns, data_path, symbol)
            elif choice == "3":
                id_val = _prompt_line("Expense ID to delete: ")
                ns = argparse.Namespace(id=id_val, yes=False)
                _cmd_delete(ns, data_path, symbol)
            elif choice == "4":
                month_val = _prompt_line(f"Month YYYY-MM (Enter for {current_month()}): ")
                ns = argparse.Namespace(month=month_val or None)
                _cmd_summary(ns, data_path, symbol)
            elif choice == "5":
                _menu_manage_budget(data_path, symbol)
            elif choice == "6":
                month_val = _prompt_line("Month filter YYYY-MM (Enter for all): ")
                out_val = _prompt_line("Output CSV path (Enter for default): ")
                ns = argparse.Namespace(month=month_val or None, out=out_val or None)
                _cmd_export(ns, data_path)
            elif choice == "7":
                confirm = _prompt_line("Overwrite existing data if present? [y/N]: ")
                force = confirm.strip().lower() in {"y", "yes"}
                _cmd_seed(argparse.Namespace(force=force), data_path, symbol)
            elif choice in {"8", "q", "quit", "exit"}:
                print("Goodbye!")
                return 0
            else:
                print("Invalid option. Please enter a number from 1 to 8.")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return 0
        except (ValidationError, StorageError) as exc:
            print(f"Error: {exc}", file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser for the Expense Tracker CLI."""
    parser = argparse.ArgumentParser(
        prog="python -m expenses",
        description="Command-line Expense Tracker with INR formatting, budgets, and CSV export.",
    )
    parser.add_argument(
        "--data",
        default=str(DEFAULT_DATA_PATH),
        help="Path to the JSON data file (default: expenses/data.json).",
    )
    subparsers = parser.add_subparsers(dest="command")

    add_p = subparsers.add_parser("add", help="Add a new expense.")
    add_p.add_argument("--date", required=True, help="Expense date in YYYY-MM-DD format.")
    add_p.add_argument("--amount", required=True, help="Positive amount (up to 2 decimals).")
    add_p.add_argument("--category", required=True, help="Expense category (e.g. Food).")
    add_p.add_argument("--note", default="", help="Optional note.")

    list_p = subparsers.add_parser("list", help="List expenses newest first.")
    list_p.add_argument("--month", default=None, help="Filter by month (YYYY-MM).")

    del_p = subparsers.add_parser("delete", help="Delete an expense by ID.")
    del_p.add_argument("id", help="Positive integer expense ID.")
    del_p.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt.")

    sum_p = subparsers.add_parser("summary", help="Show monthly category totals and budget status.")
    sum_p.add_argument("--month", default=None, help="Month in YYYY-MM format (default: current month).")

    budget_p = subparsers.add_parser("budget", help="View, set, or clear monthly budgets.")
    budget_sub = budget_p.add_subparsers(dest="budget_command", required=True)

    b_show = budget_sub.add_parser("show", help="Show default and monthly budgets.")
    b_show.add_argument("--month", default=None, help="Show effective budget for YYYY-MM.")

    b_set = budget_sub.add_parser("set", help="Set default budget or a monthly override.")
    b_set.add_argument("amount", help="Positive budget amount (up to 2 decimals).")
    b_set.add_argument("--month", default=None, help="Override budget for YYYY-MM only.")

    b_clear = budget_sub.add_parser("clear", help="Clear default budget or a monthly override.")
    b_clear.add_argument("--month", default=None, help="Clear override for YYYY-MM.")
    b_clear.add_argument("--default", action="store_true", help="Clear the default budget.")

    export_p = subparsers.add_parser("export", help="Export expenses to CSV.")
    export_p.add_argument("--out", default=None, help="Output CSV path.")
    export_p.add_argument("--month", default=None, help="Filter by month (YYYY-MM).")

    seed_p = subparsers.add_parser("seed", help="Populate made-up INR sample data.")
    seed_p.add_argument("--force", action="store_true", help="Overwrite existing data.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning exit code 0 (ok), 1 (error), or 2 (bad args)."""
    symbol = configure_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    data_path = Path(args.data)

    try:
        if args.command is None:
            return run_menu(data_path, symbol)
        if args.command == "add":
            return _cmd_add(args, data_path, symbol)
        if args.command == "list":
            return _cmd_list(args, data_path, symbol)
        if args.command == "delete":
            return _cmd_delete(args, data_path, symbol)
        if args.command == "summary":
            return _cmd_summary(args, data_path, symbol)
        if args.command == "budget":
            return _cmd_budget(args, data_path, symbol)
        if args.command == "export":
            return _cmd_export(args, data_path)
        if args.command == "seed":
            return _cmd_seed(args, data_path, symbol)
    except (ValidationError, StorageError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Error: Unknown command '{args.command}'.", file=sys.stderr)
    return 2
