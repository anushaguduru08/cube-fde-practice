# Expense Tracker — Requirements (`requirements.md`)

> **Repository context:** This repo currently holds Lesson P2 (`names/`), Lesson S02 ([stock.py](file:///c:/Code/cube-fde-practice/stock.py), [test_stock.py](file:///c:/Code/cube-fde-practice/tests/test_stock.py), [pytest.ini](file:///c:/Code/cube-fde-practice/pytest.ini), [requirements.txt](file:///c:/Code/cube-fde-practice/requirements.txt)), and the Snake Game (`mb1/snake_game/`, [Design/snake_game/requirements.md](file:///c:/Code/cube-fde-practice/Design/snake_game/requirements.md), [Design/snake_game/design.md](file:///c:/Code/cube-fde-practice/Design/snake_game/design.md), [test_snake_game.py](file:///c:/Code/cube-fde-practice/tests/test_snake_game.py)). All Expense Tracker code lives in `mb1/expense_tracker/` so existing files stay untouched. No new third-party dependencies are required (Python standard library only at runtime; existing `pytest` for tests).

---

## 1. Goal

Build a command-line **Expense Tracker** in **Python** using made-up data (INR `₹`), with:
- Full create / list / delete lifecycle with persistent sequential IDs and strict input validation (invalid amounts or nonexistent dates show a clear error and save nothing).
- Monthly summaries showing category totals and the grand total, plus a default monthly budget with optional per-month overrides that warns with the exact overage amount when exceeded.
- Reliable local persistence across restarts via atomic JSON storage (matching the pattern in [mb1/snake_game/storage.py](file:///c:/Code/cube-fde-practice/mb1/snake_game/storage.py)).
- **CSV export** for sharing or inspecting data in spreadsheets.
- Dual CLI UX: **subcommands** for direct scripting/one-liners (`python -m mb1.expense_tracker add ...`) and an optional **interactive menu** when launched with no arguments (`python -m mb1.expense_tracker`).
- Clean separation between pure domain/validation rules (`core.py`), JSON/CSV I/O (`storage.py`), and CLI presentation (`cli.py`) so all business rules can be tested automatically with `pytest`.

### Proposed Folder Structure

```text
cube-fde-practice/
├── stock.py                        # Untouched (Lesson S02)
├── Design/
│   ├── snake_game/                 # Snake Game docs
│   └── expense_tracker/
│       ├── requirements.md         # This file
│       └── design.md               # Beginner-friendly design doc
├── tests/
│   ├── test_stock.py               # Untouched (Lesson S02)
│   ├── test_snake_game.py          # Untouched (Snake Game)
│   └── test_expenses.py            # Automated unit & CLI tests for Expense Tracker
└── mb1/
    ├── snake_game/                 # Untouched (Snake Game)
    └── expense_tracker/
        ├── __init__.py
        ├── __main__.py             # Allows `python -m mb1.expense_tracker`
        ├── core.py                 # Pure validation, Decimal money, IDs, summary, budget rules
        ├── storage.py              # Atomic JSON load/save, sample seed data, CSV export
        ├── cli.py                  # argparse subcommands + optional interactive menu loop
        └── data.json               # Created at runtime (add to .gitignore)
```

> **`.gitignore` note:** Add `mb1/expense_tracker/data.json` to [.gitignore](file:///c:/Code/cube-fde-practice/.gitignore) so personal/runtime test data is not committed, matching `mb1/snake_game/high_score.json`.

### Out of Scope (v1)
- Search / keyword filtering and text bar charts (listed as optional future ideas, not selected for v1).
- Editing existing expenses in place (delete and re-add instead).
- Multi-currency conversion, accounts/login, cloud sync, or GUI.

---

## 2. Features

1. **Add Expense (`add`)**
   - Adds a new expense with `date`, `amount`, `category`, and optional `note`.
   - Assigns the next unique sequential integer ID and persists immediately.
   - Displays a confirmation with the assigned ID and warns immediately if that expense's month is now strictly over budget.
2. **List Expenses (`list`)**
   - Lists saved expenses **newest first** (date descending, then ID descending).
   - Displays `ID`, `Date`, `Amount` (in `₹`), `Category`, and `Note`.
   - Supports optional `--month YYYY-MM` filtering `[Default]`.
3. **Delete Expense (`delete`)**
   - Deletes an expense by its integer `ID` after showing the matching entry and asking for confirmation (`y/N`).
   - Supports a `--yes` / `-y` flag to skip the interactive prompt for scripted use `[Default]`.
   - Reports clearly when an ID is not found and makes no changes.
4. **Monthly Summary (`summary`)**
   - Displays spending for a given month (`--month YYYY-MM`, defaulting to the current month).
   - Shows the total per category, the grand total, the active budget (if configured), remaining amount, and an over-budget warning with the exact overage amount when spending exceeds the budget.
5. **Monthly Budget (`budget`)**
   - Set or view a **default monthly budget** applied to every month without an override.
   - Set, view, or clear **per-month overrides** for specific `YYYY-MM` months.
   - Budget warnings trigger strictly when `spent > budget`.
6. **CSV Export (`export`)**
   - Exports expenses (all, or filtered by `--month YYYY-MM` `[Default]`) to a UTF-8 CSV file with headers: `id,date,amount,category,note`.
   - Ordered newest first to match `list`.
7. **Made-Up Sample Data Seed (`seed`)**
   - Populates `mb1/expense_tracker/data.json` with realistic made-up INR expenses (spanning at least two months and multiple categories, plus a default monthly budget) so the user can test listing, summaries, budget warnings, and CSV export immediately.
   - Never runs silently on top of real data; refuses to overwrite an existing non-empty data file unless `--force` is passed.
8. **Optional Interactive Menu (`python -m mb1.expense_tracker`)**
   - Running with no subcommand opens a simple numbered menu loop (`Add`, `List`, `Delete`, `Monthly summary`, `Manage budget`, `Export CSV`, `Load sample data`, `Quit`) backed by the exact same core and storage functions.
9. **Persistence Across Restarts**
   - All expenses, the ID counter, and budget settings are stored in `mb1/expense_tracker/data.json` using atomic temp-file writes (`os.replace`) and survive closing and reopening the CLI.

### Command Overview `[Default]`

| Command | Example | Purpose |
|---|---|---|
| Interactive menu | `python -m mb1.expense_tracker` | Launch numbered menu loop |
| Add | `python -m mb1.expense_tracker add --date 2026-12-15 --amount 250.50 --category Food --note "Lunch"` | Save a new expense |
| List | `python -m mb1.expense_tracker list` *(or `--month 2026-12`)* | Show expenses newest first |
| Delete | `python -m mb1.expense_tracker delete 3` *(or `--yes`)* | Confirm and delete expense by ID |
| Summary | `python -m mb1.expense_tracker summary --month 2026-12` | Category totals, grand total, budget status |
| Budget (view) | `python -m mb1.expense_tracker budget show` *(or `--month 2026-12`)* | View default and monthly budget |
| Budget (set default) | `python -m mb1.expense_tracker budget set 15000` | Set default monthly budget |
| Budget (override) | `python -m mb1.expense_tracker budget set 20000 --month 2026-12` | Set budget override for one month |
| Budget (clear override) | `python -m mb1.expense_tracker budget clear --month 2026-12` *(or `--default`)* | Remove override or default budget |
| Export CSV | `python -m mb1.expense_tracker export --out expenses_dec.csv` *(or `--month 2026-12`)* | Export expenses to CSV |
| Seed sample data | `python -m mb1.expense_tracker seed` *(or `--force`)* | Write made-up sample data |

*(Global optional flag: `--data <path>` overrides the default `mb1/expense_tracker/data.json` location for easy testing and isolation `[Default]`.)*

### Data Flow

```mermaid
flowchart LR
    CLI["cli.py (subcommands / menu)"] --> Core["core.py (validation, rules, summary)"]
    CLI --> Storage["storage.py (atomic JSON & CSV)"]
    Core --> Storage
    Storage --> DataFile["mb1/expense_tracker/data.json"]
    Storage --> CSVFile["exported .csv file"]
```

---

## 3. Rules

Items marked **`[Default]`** are concrete proposed choices for details not explicitly specified; adjust any of them before implementation if desired.

### IDs & Record Schema
- **R1 — Expense record fields:** Each saved expense contains:
  - `id`: positive integer (`int`)
  - `date`: ISO calendar date string (`"YYYY-MM-DD"`)
  - `amount`: positive monetary value stored accurately as a 2-decimal string in JSON (e.g., `"250.50"`) and handled as `decimal.Decimal` in memory
  - `category`: non-empty normalized category string
  - `note`: string (empty `""` when omitted)
- **R2 — Sequential, never-reused IDs:** The store tracks `next_id`, initialized to `1`. Each new expense receives `next_id`, and `next_id` increments by `1`. Deleting an expense (including the highest ID) **never** decrements `next_id` and **never** reuses an ID.

### Input Validation
- **R3 — Date validation:** `date` must strictly match `YYYY-MM-DD` (4-digit year, 2-digit month, 2-digit day) and represent a real calendar date via `datetime.date`. Leap day `YYYY-02-29` is valid only in leap years. Future dates are allowed. Invalid or nonexistent dates fail with an error, and **nothing is saved**.
- **R4 — Amount validation:** `amount` is parsed with `Decimal` and must be:
  - finite (rejects `NaN`, `Infinity`, `-Infinity`),
  - strictly greater than `0` (rejects `0`, `0.00`, and negative numbers),
  - valid numeric text (rejects letters, currency symbols like `"₹100"` unless explicitly stripped — strict numeric input rejected `[Default]`, blanks, booleans),
  - at most **2 decimal places** (e.g., `12.345` is rejected rather than silently rounded) `[Default]`.
  If validation fails, show an error and save **nothing**.
- **R5 — Category validation & normalization:** `category` is stripped of leading/trailing whitespace and must be non-empty. Matching/grouping is case-insensitive (`"food"`, `"Food"`, `"FOOD"` group into the same category in summaries). Display uses a consistent canonical form: Title Case (`"food"` → `"Food"`, `"eating out"` → `"Eating Out"`) `[Default]`.
- **R6 — Note validation:** `note` is optional. When omitted or `None`, it is stored as `""`. Surrounding whitespace is stripped.

### Money Formatting
- **R7 — Rupee (`₹`) display formatting:** All CLI monetary output uses the Indian Rupee symbol `₹` with **exact 2 decimal places** and `Decimal` arithmetic (e.g., `₹0.00`, `₹250.50`, `₹12500.00` or comma-grouped `₹12,500.00` `[Default: standard thousands grouping ₹12,500.00]`). Zero floating-point drift (e.g., `0.10 + 0.20 == 0.30`).

### Adding, Listing & Deleting
- **R8 — Add behavior:** On valid input, the expense is appended, `next_id` increments, and the file is written atomically to disk. The CLI prints the saved expense ID and details. If the expense's month (`YYYY-MM`) has an active budget and total spending in that month is now strictly greater than the budget, print a budget warning including the overage amount (R15).
- **R9 — Newest-first listing:** `list` sorts expenses by `date` descending, and ties on the same date by `id` descending (most recently added first). When no expenses exist (or match `--month`), print a friendly empty-state message (exit code `0`).
- **R10 — Delete lookup & confirmation:** `delete <id>` requires a positive integer ID. If the ID does not exist, print a clear `"not found"` error (exit code `1`) and leave data untouched. If found:
  - Display the matching expense (ID, date, amount, category, note).
  - Prompt `Delete expense #<id>? [y/N]: `. Only `y` or `yes` (case-insensitive, stripped) confirms deletion.
  - Any other response (including empty Enter or `n`) cancels deletion with no changes saved (exit code `0`).
  - If `--yes` / `-y` is supplied, skip the prompt and delete immediately.

### Monthly Summary & Budget
- **R11 — Month format:** `--month` must strictly match `YYYY-MM` with `01 <= MM <= 12`. When omitted in `summary`, it defaults to the current local calendar month `[Default]`.
- **R12 — Monthly summary calculation:** For the target month `YYYY-MM`, include all expenses whose `date` starts with `YYYY-MM`. Group by normalized category, sum using `Decimal`, and compute:
  - each category total (sorted by total descending, then category name ascending `[Default]`),
  - grand total (exact sum of category totals; `₹0.00` if no expenses exist for that month).
- **R13 — Budget model & precedence:** Store:
  - `default_budget`: `Decimal | None` (applies to every month without an override),
  - `monthly_budgets`: `dict[str, Decimal]` mapping `YYYY-MM` → budget amount.
  Effective budget for month `M` is `monthly_budgets.get(M, default_budget)`.
- **R14 — Budget validation:** Any budget value set by the user follows the same strict amount rules as R4 (finite `Decimal`, `> 0`, at most 2 decimal places). Invalid values show an error and leave stored budgets untouched.
- **R15 — Over-budget warning rule:** Let `overage = grand_total - effective_budget`.
  - If `effective_budget is None`: no budget warning (summary shows `"Budget: Not set"`).
  - If `grand_total < effective_budget`: no warning (summary shows remaining amount `effective_budget - grand_total`).
  - If `grand_total == effective_budget`: **no warning** (strictly over only; remaining is `₹0.00`).
  - If `grand_total > effective_budget`: print a prominent warning containing the month, spent total, budget, and exact overage amount (e.g., `WARNING: Over budget for 2026-12 by ₹250.50 (spent ₹10,250.50 of ₹10,000.00 budget).`).

### Persistence, Seed & CSV Export
- **R16 — Atomic JSON persistence:** Data is persisted to `mb1/expense_tracker/data.json` with UTF-8 encoding using this schema:
  ```json
  {
    "version": 1,
    "next_id": 1,
    "default_budget": null,
    "monthly_budgets": {},
    "expenses": []
  }
  ```
  Writes go to a temporary file in the same directory and replace the target atomically via `os.replace`, preventing half-written files on crash. Data survives restarts.
- **R17 — Sample data seeding (`seed`):** `seed` writes a deterministic set of made-up INR expenses (e.g., 10–12 entries across 2 consecutive months and categories like `Food`, `Transport`, `Utilities`, `Entertainment`, `Groceries`) plus a sample default budget where one month is under budget and one month is over budget so warnings are immediately visible `[Default]`. Refuses to run if the data file already contains expenses or budgets unless `--force` is passed.
- **R18 — CSV export (`export`):** Writes UTF-8 CSV using Python's `csv` module (with `newline=""` so Excel/Windows handle line endings cleanly). Columns in exact order:
  ```text
  id,date,amount,category,note
  ```
  - Rows are sorted newest first (matching R9).
  - `amount` is written as a plain 2-decimal number (e.g., `250.50`, no `₹` symbol or thousands commas) so spreadsheets parse it directly as a number `[Default]`.
  - Quotes/commas/newlines in `note` or `category` are properly escaped by `csv.writer`.
  - Supports optional `--month YYYY-MM` filter; creates parent directories if needed `[Default]`.
  - If `--out` is omitted, defaults to `mb1/expense_tracker/export.csv` (or `mb1/expense_tracker/export_<YYYY-MM>.csv` when filtered) `[Default]`.

### Exit Codes & Interactive Mode
- **R19 — Exit codes `[Default]`:**
  - `0` on success (including empty list/summary and user-cancelled delete).
  - `1` on validation errors, unknown ID, corrupt storage, or file I/O errors (with a concise error message written to `stderr`).
  - `2` on invalid CLI arguments/flags (standard `argparse` behavior).
- **R20 — Interactive mode:** Running `python -m mb1.expense_tracker` with no arguments loops over a numbered menu until the user selects `Quit` (or presses `Ctrl+C` / `EOF`). Errors on one menu action display a message and return to the menu without crashing or losing saved data.
- **R21 — Reconfiguration of console encoding:** On Windows consoles whose default encoding cannot encode `₹` (e.g., `cp1252`), stdout/stderr gracefully avoids crashing with `UnicodeEncodeError` (prefer UTF-8 reconfiguration when available; otherwise fall back cleanly to `"Rs. "` or document `PYTHONUTF8=1`) `[Default]`.

---

## 4. Error Cases & Edge Cases

| ID | Case | Trigger | Expected Behavior |
|---|---|---|---|
| **E1** | Zero amount | `--amount 0` or `0.00` | Reject with clear error (`amount must be greater than 0`); nothing saved; exit code `1`. |
| **E2** | Negative amount | `--amount -50` or `-0.01` | Reject with clear error; nothing saved; exit code `1`. |
| **E3** | Non-numeric / malformed amount | `--amount abc`, `""`, `"NaN"`, `"inf"`, `"-inf"`, `"₹50"`, `"12.345"` | Reject with clear error; nothing saved; exit code `1`. |
| **E4** | Nonexistent calendar date | `--date 2026-02-30`, `2026-02-29` (non-leap year), `2026-13-01`, `2026-04-31`, `2026-00-10` | Reject with clear error (`invalid date`); nothing saved; exit code `1`. |
| **E5** | Wrong date format | `--date 15-12-2026`, `2026/12/15`, `2026-1-5`, `not-a-date` | Reject with clear error requiring `YYYY-MM-DD`; nothing saved; exit code `1`. |
| **E6** | Blank category | `--category ""` or `"   "` | Reject with clear error (`category cannot be empty`); nothing saved; exit code `1`. |
| **E7** | Unknown or invalid delete ID | `delete 999`, `delete 0`, `delete -1`, `delete abc` | Unknown positive ID prints `"Expense ID 999 not found."` (exit code `1`). Non-positive/non-integer prints validation error. Nothing changed. |
| **E8** | Delete cancelled or EOF | User enters `n`, `no`, empty Enter, or hits `Ctrl+D`/`Ctrl+Z` at confirmation prompt | Print `"Cancelled."`; expense remains saved; exit code `0`. |
| **E9** | Invalid month format | `--month 2026-13`, `2026-00`, `26-12`, `december` | Reject with clear error requiring `YYYY-MM`; exit code `1`. |
| **E10** | Invalid budget value | `budget set 0`, `-100`, `abc`, `10.999` | Reject with clear error; previous budget remains unchanged; exit code `1`. |
| **E11** | Exact budget boundary | `spent == budget` (e.g., `₹5,000.00` spent of `₹5,000.00` budget) | **No** over-budget warning printed; remaining reported as `₹0.00`. |
| **E12** | First run / missing data file | `mb1/expense_tracker/data.json` does not exist yet | `list` shows empty state; `summary` shows `₹0.00`; `budget show` shows not set; `add` creates the file cleanly on save. |
| **E13** | Corrupted or invalid JSON file | `data.json` contains malformed JSON, wrong top-level type, negative `next_id`, or invalid expense entry | Do **not** silently overwrite user data; show clear error pointing to file path and stop (exit code `1`). |
| **E14** | Unwritable data or CSV path | Permission error / directory given instead of file / read-only location | Show clear error message to `stderr` without traceback; keep existing data file intact; exit code `1`. |
| **E15** | `seed` when data already exists | Running `python -m mb1.expense_tracker seed` when `data.json` already has expenses or budgets | Refuse to overwrite, tell user to pass `--force`, leave existing data untouched (exit code `1`). |
| **E16** | Floating-point precision edge case | Adding `0.10`, `0.20`, and `0.30` in the same month | Summary grand total is exact `₹0.60` (no `0.6000000000000001`). |
| **E17** | Special characters in CSV export | Expense note contains commas, double quotes, or newlines (e.g., `Dinner, "team"`) | Exported CSV stays valid RFC 4180 when read back with `csv.DictReader`; fields round-trip identically. |
| **E18** | Same-date tie ordering | Two expenses added on `2026-12-15` with IDs `1` and `2` | `list` shows ID `2` before ID `1`. |
| **E19** | Deleting highest ID then adding | Add ID `1` and `2`, delete `2`, add a new expense | New expense receives ID `3` (never reuses `2`). |
| **E20** | Windows non-UTF-8 console | Terminal using `cp1252` prints `₹250.50` | Prints cleanly without crashing (`UnicodeEncodeError`). |

---

## 5. How I Will Check Each Rule

### Verification Strategy
- **Automated unit & CLI tests (`tests/test_expenses.py`):** Exercise `mb1/expense_tracker/core.py`, `mb1/expense_tracker/storage.py`, and `mb1/expense_tracker/cli.py` using `pytest` with `tmp_path` fixtures (never touching real `mb1/expense_tracker/data.json`), `monkeypatch` for input prompts/current date, and `capsys` for stdout/stderr checks.
- **Run command:** `python -m pytest -q` (runs existing Lesson S02 tests, Snake tests, and all new Expense Tracker tests).
- **Manual CLI smoke test:** Run `python -m mb1.expense_tracker` commands in PowerShell, verify `₹` rendering, restart behavior, interactive menu, and open the exported CSV to confirm formatting.

### Rule-by-Rule Verification Matrix

| ID | Method | How to Verify |
|---|---|---|
| **R1** | Automated | Add an expense and inspect persisted JSON dict: keys `id`, `date`, `amount`, `category`, `note` match exact types and values. |
| **R2** | Automated | Add 2 expenses (IDs `1`, `2`), delete `2`, delete `1`, add another → new ID is `3` (also covers **E19**). |
| **R3** | Automated | Parametrized valid dates (`2024-02-29` leap year, `2026-12-30`, future `2030-01-01`) pass; invalid dates (`2026-02-29`, `2026-02-30`, `2026-13-01`, `15-12-2026`) raise validation error and do not modify the file (covers **E4**, **E5**). |
| **R4** | Automated | Parametrized invalid amounts (`0`, `0.00`, `-1`, `-0.01`, `abc`, `""`, `NaN`, `inf`, `-inf`, `₹100`, `12.345`) raise validation error and save nothing; valid (`0.01`, `10`, `250.5`, `999.99`) pass (covers **E1**, **E2**, **E3**). |
| **R5** | Automated | Add `"  food  "`, `"Food"`, `"FOOD"` → all stored/grouped as `"Food"`; blank/whitespace-only raises error (covers **E6**). |
| **R6** | Automated | Add expense with no note (`""`) and with `"  coffee  "` (`"coffee"`). |
| **R7** | Automated | Assert formatted output contains `₹`, 2 decimals, thousands grouping; sum `0.10 + 0.20 + 0.30` equals exact `Decimal("0.60")` (covers **E16**). |
| **R8** | Both | **Auto:** Add expense via CLI, check exit code `0`, printed ID, persisted JSON, and warning when over budget. **Manual:** Add expense in PowerShell and inspect output. |
| **R9** | Automated | Insert out-of-order dates plus two entries on the same date; assert `list` orders by `(date desc, id desc)`; test empty store output (covers **E18**). |
| **R10** | Both | **Auto:** Test unknown ID (exit `1`, `"not found"`), confirmed `y`/`yes` (deletes), declined `n`/empty/EOF (keeps, exit `0`), and `--yes` flag (covers **E7**, **E8**). **Manual:** Run `delete` interactively and verify prompt. |
| **R11** | Automated | Parametrized invalid months (`2026-13`, `2026-00`, `26-12`, `bad`) fail with exit `1`; omitted month uses mocked `today()` month (covers **E9**). |
| **R12** | Automated | Add expenses across 2 months and multiple categories (including case variants); assert target month summary excludes other months, matches per-category sums and grand total, and empty month shows `₹0.00`. |
| **R13** | Automated | Set default budget `10000` and override `2026-12` to `15000`; assert `2026-11` uses `10000`, `2026-12` uses `15000`; clear `2026-12` override → falls back to `10000`. |
| **R14** | Automated | Parametrized invalid budgets (`0`, `-500`, `abc`, `1.234`) fail without changing stored budgets (covers **E10**). |
| **R15** | Automated | Test 4 states: budget unset (no warning), under budget (remaining shown, no warning), exactly equal (remaining `₹0.00`, **no warning**), over budget by `₹250.50` (warning explicitly shows `₹250.50`) (covers **E11**). |
| **R16** | Both | **Auto:** Write via one store instance, reload via a brand-new instance reading from disk, assert all expenses, `next_id`, and budgets match; verify temp-file replacement leaves no stray `.tmp` files. **Manual:** Add data, close terminal, open a new terminal, run `list` and `summary`. |
| **R17** | Both | **Auto:** `seed` creates sample data on empty path; second `seed` without `--force` fails with exit `1` and preserves data; `--force` replaces cleanly (covers **E15**). **Manual:** Run `seed`, then `list` and `summary`. |
| **R18** | Both | **Auto:** Export all and filtered `--month`; parse output with `csv.DictReader`; verify headers, newest-first order, plain numeric `amount`, and round-trip of commas/quotes/newlines in `note` (covers **E17**). **Manual:** Open exported CSV to inspect columns. |
| **R19** | Automated | Assert exit codes `0` (success/cancel/empty), `1` (validation/not-found/IO/corrupt JSON), and `2` (unknown CLI flag). |
| **R20** | Both | **Auto:** Feed scripted stdin (`list`, invalid input, `quit`) to interactive menu and assert clean loop exit `0` with no crash. **Manual:** Run `python -m mb1.expense_tracker` and step through options. |
| **R21** | Both | **Auto:** Invoke formatter/CLI with a stream encoding set to `cp1252` and assert no `UnicodeEncodeError` (covers **E20**). **Manual:** Verify `₹` or fallback renders cleanly in PowerShell. |
| **E12** | Automated | Point `--data` at non-existent `tmp_path / "data.json"`; run `list`, `summary`, `budget show`, then `add`. |
| **E13** | Automated | Parametrized corrupt JSON payloads (`"{bad"`, `[]`, `{"version": 99}`, `{"next_id": -1}`, bad expense row) → exit code `1`, clear error message, file contents unchanged. |
| **E14** | Automated | Mock `OSError` / pass directory path as `--data` or `--out` → exit code `1`, stderr message, no traceback. |

### Manual CLI Checklist
- [ ] `python -m mb1.expense_tracker seed` populates made-up INR data without errors.
- [ ] `python -m mb1.expense_tracker list` displays expenses newest first with `₹` amounts.
- [ ] `python -m mb1.expense_tracker add` with `0`, `-10`, `abc`, and `2026-02-30` shows errors and leaves `list` unchanged.
- [ ] `python -m mb1.expense_tracker add` with valid values assigns the next sequential ID and warns if the month goes over budget.
- [ ] `python -m mb1.expense_tracker delete <unknown_id>` prints `"not found"`.
- [ ] `python -m mb1.expense_tracker delete <valid_id>` asks for confirmation; `n` keeps it, `y` deletes it.
- [ ] `python -m mb1.expense_tracker summary --month <YYYY-MM>` displays category totals, grand total, and budget warning with exact overage amount when over budget.
- [ ] Closing and reopening the terminal keeps all expenses, ID counter, and budget settings intact.
- [ ] `python -m mb1.expense_tracker export --out sample.csv` produces a clean CSV file readable by Excel/LibreOffice.
- [ ] `python -m mb1.expense_tracker` (no args) opens the interactive menu and quits cleanly.
- [ ] Existing repo tests still pass (`python -m pytest -q`).

---

## 6. Small Defaults to Confirm Before Coding

If you want any of these `[Default]` choices adjusted before I build the app, let me know:
1. **Amount precision & input:** Reject >2 decimal places (instead of rounding) and reject currency symbols inside `--amount` (pass plain numbers like `250.50`).
2. **Rupee formatting:** Thousands grouping (`₹12,500.00`) in terminal output, plain numeric (`12500.00`) in CSV export.
3. **Category casing:** Normalize display to Title Case (e.g., `"food"` → `"Food"`).
4. **Delete `--yes` flag & `--month` filters:** Support `--yes`/`-y` on `delete`, and `--month YYYY-MM` on `list` and `export` in addition to `summary` and `budget`.
5. **CLI exit/fallback on Windows consoles:** Use UTF-8 reconfiguration for `₹` output, falling back to `Rs. ` only if the terminal refuses UTF-8.
6. **Sample seed contents:** Seed ~10–12 made-up INR entries across 2 consecutive months with a default budget so one month is under budget and the other triggers an over-budget warning.
