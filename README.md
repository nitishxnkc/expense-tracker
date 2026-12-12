# Expense Tracker

**Expense Tracker** is an interactive command-line (TUI) Python application for recording, filtering, summarizing, exporting, and visualizing personal expenses.

It pairs a clean terminal interface with `pandas` for chronological data processing and `matplotlib` for line-chart generation, while validating every user input so invalid dates, amounts, or menu entries never crash the program.

---

## Features

- **Centered ASCII Welcome Screen**: Displays an ANSI Shadow `FINANCIAL TRACKER` banner, lets you enter a custom name, press **Enter** to continue as `User`, or type `exit` to quit immediately.
- **Pinned Header & Alternate Screen**: Runs inside the terminal's alternate screen buffer with a fixed `Welcome, <name>` header pinned at the top, restoring your prior terminal screen on exit or `Ctrl+C` / `Ctrl+D`.
- **Smart Date & Input Validation**:
  - Supports both full month names (`December`) and 3-letter abbreviations (`dec`, `jun`).
  - Validates calendar day limits per month and year using `calendar.monthrange` (e.g., rejects `Feb 29` in `2025`, allows `Feb 29` in leap year `2024`, rejects `Apr 31`).
  - Rejects non-numeric, zero, negative, `NaN`, and `Inf` expense amounts.
- **Quick Consecutive Entry**: Remembers your active `Date / Month / Year` across entries so you can add multiple expenses on the same date, month, or year in seconds.
- **Unified Filtering for Display & CSV Export**:
  - View or export **All expenses**, a **Specific Year**, **Specific Month**, **Specific Date**, or an inclusive **Range** (`Start Date` to `End Date`).
  - Prevents overwriting `expenses.csv` when a filter matches zero entries.
- **Styled Unicode Tables & Summary Cards**:
  - Groups itemized expenses inside aligned Unicode box-drawn Year and Month tables.
  - Summarizes each year and month with **Total Spending**, **Monthly Average** (across active months), **Average per Expense**, and **Top Category** (displaying all tied winners).
- **Automated Line Graphs**: Generates and saves `yearly_expenses.png` and `monthly_expenses_<year>.png` charts.

---

## How It Works

### Program Flow

```mermaid
flowchart TD
    A["Start: enter_alt_screen() + configure_input()"] --> B["show_welcome_screen()"]
    B -->|"'exit'"| Z["reset_terminal() & Goodbye"]
    B -->|"Enter (blank) -> 'User' or Custom Name"| C["setup_fixed_header(user_name)"]
    C --> D{"Main Menu (1-6)"}
    D -->|"1. Add New Expense"| E["add_new_expense() -> add_expenses()"]
    D -->|"2. Display Expenses"| F["_prompt_expense_filter() -> _print_expenses_table()"]
    D -->|"3. Save to CSV"| G["_prompt_expense_filter() -> expenses.csv"]
    D -->|"4. Display Financial Summary"| H["display_financial_summary() -> _print_summary_card()"]
    D -->|"5. Save Expense Graph"| I["save_expense_graph() -> .png chart"]
    D -->|"6. Exit / Ctrl+C / Ctrl+D"| Z
    E --> D
    F --> D
    G --> D
    H --> D
    I --> D
```

### Architecture & Internals

1. **Terminal UI Layer (`enter_alt_screen`, `setup_fixed_header`, `reset_terminal`, `configure_input`)**
   - Switches to the terminal's alternate screen buffer (`\033[?1049h`) and disables alternate-scroll arrow injection (`\033[?1007l`), while configuring `readline` so accidental Up/Down presses do not echo raw escape codes.
   - Uses a `DECSTBM` scroll region (`\033[3;<height>r`) to pin `Welcome, <name>` and a divider line on rows 1–2 while all menus and tables scroll beneath row 3.
   - Always runs `reset_terminal()` inside `finally:` so exiting normally or pressing `Ctrl+C` / `Ctrl+D` restores your terminal cleanly.

2. **In-Memory Data Store & Chronological Sorting (`add_expenses`, `create_dataframe`)**
   - Expenses are stored in a nested dictionary keyed by `expenses[year][month][date]`, where each date holds a list of `{"Expense Category": item, "Amount": amount}` entries.
   - `create_dataframe()` flattens this nested structure into a `pandas.DataFrame`, maps month names via `MONTH_ORDER` (`"January": 1` ... `"December": 12`), and sorts chronologically by `["Year", "Month Number", "Date"]`.
   - When no expenses exist yet, `create_dataframe()` returns an empty `DataFrame` with the expected columns so downstream features report a clean message instead of raising `KeyError`.

3. **Validation Layer (`get_valid_int`, `get_valid_amount`, `get_valid_month`, `get_valid_date`, `get_non_empty_text`)**
   - Every `input()` call passes through a loop validator that rejects out-of-range numbers (`1–9999` for years), invalid calendar days (`calendar.monthrange`), ambiguous month inputs (e.g., `"ju"`), blank categories, and invalid amounts (`<= 0`, `NaN`, `Inf`).

4. **Shared Date Filtering (`_prompt_expense_filter`, `_date_key`)**
   - Both **Display Expenses** and **Save to CSV** share `_prompt_expense_filter()` so filtering behaves identically in both menus.
   - Date ranges encode `(Year, Month Number, Date)` as an integer `YYYYMMDD` key via `_date_key()`, guaranteeing `start_key <= end_key` and fast vectorized filtering in `pandas`.

5. **Output Formatting, Summaries & Charts**
   - **`_format_amount()`**: Removes trailing `.0` when `pandas` upcasts integer amounts alongside decimals in the same column (`200.0` renders as `200`; `12.50` renders as `12.5`).
   - **`_print_expenses_table()` & `_print_summary_card()`**: Dynamically calculate column and card widths from the data so borders align cleanly for any category length or amount size.
   - **`display_financial_summary()`**: Computes `Total Spending`, `Monthly Average` (`total / active_months`), `Average per Expense` (`mean()`), and `Top Category` via `_top_categories()`, which preserves and joins all tied highest-spending categories.
   - **`save_expense_graph()`**: Aggregates totals by `Year` (`yearly_expenses.png`) or `Month Number` (`monthly_expenses_<year>.png`) using `matplotlib`, writes the chart inside a `try/except OSError` block, and always closes the figure (`plt.close()`) in `finally:`.

---

## File Structure

```text
Expense Tracker/
├── .github/
│   └── workflows/
│       └── ci.yml                  # GitHub Actions CI (syntax, Ruff lint, tests)
├── tests/
│   └── test_financial_analysis.py  # Unit and integration test suite (21 tests)
├── financial_analysis.py           # Main TUI application, validation, summaries & graphs
├── requirements.txt                # Pinned Python dependencies
├── README.md                       # Project documentation
├── LICENSE                         # MIT License
└── .gitignore                      # Git ignore rules (.venv, cache, CSV/PNG outputs)
```

---

## How to Run

### Prerequisites
- Python **3.10+** installed (tested on **3.14**) — check with `python3 --version` on macOS/Linux or `python --version` on Windows

### 1. Clone the repository and open the folder

```bash
git clone <your-repo-url>
cd "Expense Tracker"
```

### 2. Create and activate a virtual environment

Choose the commands for your operating system and shell:

#### Linux & macOS

- **Bash / Zsh**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```
- **Fish**:
  ```fish
  python3 -m venv .venv
  source .venv/bin/activate.fish
  ```
- **Csh / Tcsh**:
  ```csh
  python3 -m venv .venv
  source .venv/bin/activate.csh
  ```

#### Windows

- **PowerShell**:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
  *(If PowerShell blocks script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once.)*
- **Command Prompt (CMD)**:
  ```cmd
  python -m venv .venv
  .venv\Scripts\activate.bat
  ```
- **Git Bash**:
  ```bash
  python -m venv .venv
  source .venv/Scripts/activate
  ```

### 3. Install dependencies

With your virtual environment active:

```bash
pip install -r requirements.txt
```

### 4. Start the application

```bash
python financial_analysis.py
```

*(If running outside a virtual environment on Linux/macOS, use `python3 financial_analysis.py`.)*

---

## How to Run Tests

The project includes a 21-test suite in [tests/test_financial_analysis.py](tests/test_financial_analysis.py) built with Python's standard `unittest` module (no extra test packages required):

- **`TestWelcomeScreen` (5 tests)**: Default `User` on Enter, custom trimmed name, `exit` shortcut, `KeyboardInterrupt`, and `EOFError` cleanup.
- **`TestInputValidation` (5 tests)**: Integer bounds, finite positive amounts, full & 3-letter month parsing, calendar/leap-year day validation, and non-empty text trimming.
- **`TestDataAndOutput` (6 tests)**: Empty and sorted DataFrames, amount formatting, `YYYYMMDD` date keys, single/tied top categories, and financial summary math.
- **`TestExportsAndGraphs` (5 tests)**: Temp-directory integration tests for filtered CSV export, zero-match protection, and yearly/monthly PNG chart creation.

Run all tests with verbose output from the project root (with your `.venv` activated):

```bash
python -m unittest -v tests/test_financial_analysis.py
```

Or discover all tests automatically:

```bash
python -m unittest discover -s tests -v
```

*(On Linux/macOS without an activated shell, you can run `.venv/bin/python -m unittest -v tests/test_financial_analysis.py`; on Windows, `.venv\Scripts\python.exe -m unittest -v tests/test_financial_analysis.py`.)*

### Continuous Integration (CI)

Pushes and pull requests to `main` automatically run [.github/workflows/ci.yml](.github/workflows/ci.yml), which checks Python syntax (`py_compile`), lints with `ruff check .`, and runs the full `unittest` suite.

---

## License

This project is licensed under the [MIT License](LICENSE).

<div align="center">

## Thank You

Made by **NKC**.

</div>
