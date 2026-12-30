# Expense Tracker: Design

Based on `Design/expense_tracker/requirements.md`. Rule numbers (R1, E1 and so on) refer to that file.

## 1. Language and libraries

| What | Used for |
|---|---|
| Python 3 | The whole app (no third-party runtime packages) |
| `pytest` | Automated tests |
| `argparse`, `sys` (built in) | CLI commands, exit codes, and safe `₹` console output |
| `decimal`, `datetime`, `re` (built in) | Exact money math, calendar date checks, format checks |
| `json`, `csv`, `os`, `tempfile`, `pathlib` (built in) | Atomic JSON saving, CSV export, file paths |

**The main idea:** `core.py` holds the rules, `storage.py` reads and writes files, and `cli.py` handles what the user types and sees. `core.py` never touches disk or prints anything, so the rules are easy to test.

## 2. Folder structure

```text
mb1/expense_tracker/
├── __init__.py          # marks the folder as a Python package
├── __main__.py          # lets you run `python -m mb1.expense_tracker`
├── core.py              # validation, Decimal math, IDs, summary, budgets
├── storage.py           # atomic JSON load/save, CSV export, sample data
├── cli.py               # argparse commands + optional interactive menu
└── data.json            # created at runtime (add to .gitignore)

tests/
└── test_expenses.py     # automated tests (uses root pytest.ini & requirements.txt)
```

Run these from the repository root:

```bash
python -m mb1.expense_tracker            # interactive menu
python -m mb1.expense_tracker seed       # load made-up INR sample data
python -m mb1.expense_tracker list       # list expenses newest first
python -m mb1.expense_tracker summary    # current month totals & budget status
python -m pytest -q                      # run all automated tests
```

This replaces the earlier `expenses/` layout. The folder uses an underscore (`expense_tracker`) instead of a hyphen so Python can import it directly as `mb1.expense_tracker`.

## 3. Files and functions

### `core.py`

Pure helper functions that take and return plain Python dicts (`version`, `next_id`, `default_budget`, `monthly_budgets`, `expenses`):

| Function | What it does | Rules |
|---|---|---|
| `empty_store()` | Creates an empty store with `next_id = 1` | R2, R16 |
| `validate_date(raw)` / `validate_month(raw)` | Checks strict `YYYY-MM-DD` real dates and `YYYY-MM` months | R3, R11, E4, E5, E9 |
| `validate_amount(raw)` | Parses positive `Decimal` with at most 2 decimal places | R4, R14, E1–E3, E10 |
| `normalize_category(raw)` / `normalize_note(raw)` | Cleans whitespace, rejects blank categories, Title Cases names | R5, R6, E6 |
| `validate_expense_id(raw)` | Ensures ID is a positive integer | R10, E7 |
| `amount_to_str(amount)` / `format_inr(amount, symbol)` | Plain `"250.50"` for JSON/CSV, `"₹12,500.00"` for screen | R1, R7, R18, R21 |
| `add_expense(store, date, amount, category, note)` | Validates, adds a record, increments `next_id` | R1–R8 |
| `list_expenses(store, month)` | Filters by month (optional) and sorts newest first | R9, E18 |
| `find_expense(store, expense_id)` / `delete_expense(store, expense_id)` | Finds or removes an expense without reusing its ID | R2, R10, E19 |
| `get_effective_budget(store, month)` | Picks monthly override if set, else default, else `None` | R13 |
| `set_budget(store, amount, month)` / `clear_budget(store, month)` | Updates or clears default or per-month budget | R13, R14 |
| `monthly_summary(store, month)` | Groups by category, sums with `Decimal`, computes remaining/overage | R12, R15, E11, E16 |

### `storage.py`

| Function | What it does | Rules |
|---|---|---|
| `load_store(path)` | Reads JSON (or returns empty store if missing); rejects corrupt data without overwriting | R16, E12, E13 |
| `save_store(store, path)` | Writes to a temp file, then swaps atomically with `os.replace` | R16, E14 |
| `export_csv(expenses, out_path)` | Writes UTF-8 CSV (`id,date,amount,category,note`) with plain amounts | R18, E14, E17 |
| `default_export_path(month)` | Picks `export.csv` or `export_<YYYY-MM>.csv` | R18 |
| `build_sample_store()` | Builds 12 made-up INR entries across 2 months (one under, one over budget) | R17 |

### `cli.py` and `__main__.py`

| Function | What it does | Rules |
|---|---|---|
| `configure_console(stream)` | Uses UTF-8 for `₹` when possible; falls back to `Rs. ` on `cp1252` | R21, E20 |
| `build_parser()` | Sets up `add`, `list`, `delete`, `summary`, `budget`, `export`, `seed`, and `--data` | R19 |
| `_cmd_*` handlers | Load store → call `core.py` → save via `storage.py` → print result or warning | R8–R18 |
| `run_menu(data_path, symbol)` | Numbered interactive menu loop when no subcommand is passed | R20 |
| `main(argv)` | Entry point returning exit code `0` (ok), `1` (error), or `2` (bad flag) | R19 |

`__main__.py` simply calls `main()` and exits with its return code.

## 4. Flow diagram

How one command (or menu choice) runs from start to finish:

```mermaid
flowchart TD
    A["Start: python -m mb1.expense_tracker"] --> B{Subcommand given?}
    B -- No --> C[Show numbered menu]
    B -- Yes --> D[Parse command and flags]
    C --> E[Load data.json via storage.py]
    D --> E
    E --> F[Validate and run rule in core.py]
    F --> G{Valid?}
    G -- No --> H[Print error to stderr; save nothing]
    G -- Yes --> I{Changes data or exports?}
    I -- Save --> J[Write temp file and os.replace]
    I -- Export --> K[Write UTF-8 CSV file]
    I -- Read only --> L[Print list, summary, or budget]
    J --> L
    K --> L
```

## 5. Test plan

### Automated tests (`tests/test_expenses.py`)

| Test group | Checks | Rules |
|---|---|---|
| Validation | Good/bad dates (incl. leap year), amounts (`0`, negatives, `>2` decimals, text), months, categories, notes | R3–R6, R11, E1–E6, E9, E10 |
| Money math | `0.10 + 0.20 + 0.30 == 0.60`, `₹` formatting with commas and 2 decimals | R7, E16 |
| IDs & ordering | Schema fields, sequential never-reused IDs after delete, newest-first with ID tie-break | R1, R2, R9, E18, E19 |
| Summary & budget | Case-insensitive grouping, override vs default, exact boundary (no warning), overage amount | R12–R15, E11 |
| Persistence | Missing file, atomic save (no leftover `.tmp`), corrupt JSON untouched, I/O errors | R16, E12–E14 |
| Seed & CSV export | Refuse overwriting without `--force`, CSV headers, plain amounts, commas/quotes/newlines round-trip | R17, R18, E15, E17 |
| CLI & menu | Add/list/delete prompts (`n`, EOF, `yes`, `--yes`), exit codes `0`/`1`/`2`, menu loop, `cp1252` fallback | R8, R10, R19–R21, E7, E8, E20 |

Storage and CLI tests use pytest's `tmp_path`, so your real `data.json` is never touched.

### Manual CLI checklist

- [ ] `python -m mb1.expense_tracker seed` loads made-up INR data without errors.
- [ ] `python -m mb1.expense_tracker list` shows expenses newest first with `₹` amounts.
- [ ] `add` with `0`, `-10`, `abc`, or `2026-02-30` shows a clear error and saves nothing.
- [ ] `delete` asks for confirmation (`n` keeps it, `y` removes it) and warns on unknown IDs.
- [ ] `summary --month <YYYY-MM>` shows category totals, grand total, and over-budget warning with exact overage.
- [ ] Closing and reopening the terminal keeps all expenses, IDs, and budgets.
- [ ] `export --out sample.csv` opens cleanly in Excel or LibreOffice.
- [ ] `python -m mb1.expense_tracker` opens the interactive menu and quits cleanly.

## 6. Key defaults to keep in mind

1. **Amount input:** plain numbers only, max 2 decimal places (rejects `₹` prefix and `12.345` instead of rounding).
2. **Formatting:** `₹12,500.00` in terminal output (`Rs. ` only if the console refuses UTF-8); plain `12500.00` in CSV.
3. **Categories:** displayed in Title Case (e.g., `"food"` → `"Food"`).
4. **Budget warnings:** trigger strictly when `spent > budget` (being equal shows remaining `₹0.00`, no warning).
5. **Sample seed:** 12 entries across `2026-11` (under ₹10,000 budget) and `2026-12` (over ₹10,000 budget).
