import calendar
import math
import os
import re
import shutil
import sys

import matplotlib.pyplot as plt
import pandas as pd

try:
    import readline
except ImportError:
    readline = None

# --- Constants & Global State ---

# ANSI escape sequences for terminal text styling
RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
DIM = "\033[2m"

# Matches ANSI color sequences so padding math measures visible characters only
ANSI_ESCAPE = re.compile(r"\033\[[0-9;]*m")

# Maps full month names to calendar order (1-12) for chronological sorting
MONTH_ORDER = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}

# Maps 3-letter abbreviations (e.g., "jan") to full month names for faster input
MONTH_ABBR = {name[:3].lower(): name for name in MONTH_ORDER}

# In-memory expense store structured as: expenses[year][month][date] -> list[dict]
expenses = {}

# Tracks the active date across consecutive "Add New Expense" entries
current_year = None
current_month = None
current_date = None

# Terminal state flags so cleanup only resets modes that were activated
scroll_region_active = False
alt_screen_active = False


# --- Terminal UI Helpers ---

def visible_len(text):
    """Calculate the printable character width of text without ANSI color codes.

    Args:
        text (str): Text that may contain ANSI escape sequences.

    Returns:
        int: Number of visible characters when rendered in a terminal.
    """
    return len(ANSI_ESCAPE.sub("", text))


def clear_screen():
    """Clear the visible terminal screen."""
    os.system("cls" if os.name == "nt" else "clear")


def center_block(lines):
    """Print lines centered both horizontally and vertically in the terminal.

    Args:
        lines (list[str]): Lines to display as a centered block.

    Returns:
        int: Left horizontal padding (in spaces) used to align the block.
    """
    term_width, term_height = shutil.get_terminal_size((80, 24))

    top_padding = max(0, (term_height - len(lines)) // 2)
    print("\n" * top_padding, end="")

    max_width = max(visible_len(line) for line in lines)
    left_padding = max(0, (term_width - max_width) // 2)
    pad = " " * left_padding

    for line in lines:
        print(f"{pad}{line}")

    return left_padding


def configure_input():
    """Disable Up/Down arrow escape-sequence echo and wheel history recall.

    Prevents mouse-wheel scrolling or accidental Up/Down key presses from
    injecting 'A'/'B' characters or prior inputs into input() prompts.
    """
    if readline is None:
        return
    if hasattr(readline, "set_auto_history"):
        readline.set_auto_history(False)
    for seq in (r"\e[A", r"\e[B", r"\eOA", r"\eOB"):
        readline.parse_and_bind(f'"{seq}": ""')


def enter_alt_screen():
    """Switch to the terminal's alternate screen buffer.

    Keeps the user's previous shell output untouched while the TUI runs and
    disables alternate-scroll mode (?1007l) so wheel scrolling does not emit
    arrow escape sequences.
    """
    global alt_screen_active
    if not alt_screen_active and sys.stdout.isatty():
        sys.stdout.write("\033[?1049h\033[?1007l")
        sys.stdout.flush()
        alt_screen_active = True


def setup_fixed_header(name):
    """Pin a 'Welcome, {name}' header at the top and scroll output below it.

    Uses DECSTBM (\\033[3;<height>r) on interactive TTYs so rows 1-2 remain
    fixed while all menus, prompts, and reports scroll beneath row 3.

    Args:
        name (str): User's name displayed in the pinned top header.
    """
    global scroll_region_active
    term_width, term_height = shutil.get_terminal_size((80, 24))

    header_text = f"Welcome, {name}"
    divider = "─" * term_width

    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.write(f"{CYAN}{BOLD}{header_text}{RESET}\n")
        sys.stdout.write(f"{DIM}{divider}{RESET}\n")
        sys.stdout.write(f"\033[3;{term_height}r\033[3;1H")
        sys.stdout.flush()
        scroll_region_active = True
    else:
        print(f"{CYAN}{BOLD}{header_text}{RESET}")
        print(f"{DIM}{divider}{RESET}")


def reset_terminal():
    """Restore full-screen scrolling and return to the main terminal buffer.

    Resets DECSTBM before leaving the alternate screen so the terminal does not
    leave a locked scroll region or overwrite restored shell lines.
    """
    global scroll_region_active, alt_screen_active
    if sys.stdout.isatty():
        if scroll_region_active:
            sys.stdout.write("\033[r")
            scroll_region_active = False
        if alt_screen_active:
            sys.stdout.write("\033[?1007h\033[?1049l")
            alt_screen_active = False
        sys.stdout.flush()


def show_welcome_screen():
    """Display the centered ASCII welcome screen and prompt for the user's name.

    Shows an ANSI Shadow banner for 'FINANCIAL TRACKER', an exit hint, and a
    centered name prompt.

    Returns:
        str: Trimmed user input (a name, 'exit', or empty string if skipped).
    """
    clear_screen()

    ascii_banner = [
        f"{CYAN}{BOLD}███████╗██╗███╗   ██╗ █████╗ ███╗   ██╗ ██████╗██╗ █████╗ ██╗     {RESET}",
        f"{CYAN}{BOLD}██╔════╝██║████╗  ██║██╔══██╗████╗  ██║██╔════╝██║██╔══██╗██║     {RESET}",
        f"{CYAN}{BOLD}█████╗  ██║██╔██╗ ██║███████║██╔██╗ ██║██║     ██║███████║██║     {RESET}",
        f"{CYAN}{BOLD}██╔══╝  ██║██║╚██╗██║██╔══██║██║╚██╗██║██║     ██║██╔══██║██║     {RESET}",
        f"{CYAN}{BOLD}██║     ██║██║ ╚████║██║  ██║██║ ╚████║╚██████╗██║██║  ██║███████╗{RESET}",
        f"{CYAN}{BOLD}╚═╝     ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝╚═╝╚═╝  ╚═╝╚══════╝{RESET}",
        "",
        f"{CYAN}{BOLD}████████╗██████╗  █████╗  ██████╗██╗  ██╗███████╗██████╗ {RESET}",
        f"{CYAN}{BOLD}╚══██╔══╝██╔══██╗██╔══██╗██╔════╝██║ ██╔╝██╔════╝██╔══██╗{RESET}",
        f"{CYAN}{BOLD}   ██║   ██████╔╝███████║██║     █████╔╝ █████╗  ██████╔╝{RESET}",
        f"{CYAN}{BOLD}   ██║   ██╔══██╗██╔══██║██║     ██╔═██╗ ██╔══╝  ██╔══██╗{RESET}",
        f"{CYAN}{BOLD}   ██║   ██║  ██║██║  ██║╚██████╗██║  ██╗███████╗██║  ██║{RESET}",
        f"{CYAN}{BOLD}   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝{RESET}",
    ]

    frame_width = max(visible_len(line) for line in ascii_banner)

    def align_center(text):
        pad = max(0, (frame_width - visible_len(text)) // 2)
        return " " * pad + text

    screen_lines = [
        align_center(f"{BOLD}Welcome{RESET}"),
        align_center(f"{BOLD}to{RESET}"),
        "",
        *[align_center(line) for line in ascii_banner],
        "",
        align_center(f"{DIM}Track, analyze, and visualize your spending{RESET}"),
        "",
        align_center(f"{DIM}Press Enter for 'User' or type '{RED}exit{RESET}{DIM}' to quit{RESET}"),
        "",
    ]

    left_padding = center_block(screen_lines)

    prompt_text = "Enter your name: "
    prompt_offset = left_padding + max(0, (frame_width - len(prompt_text)) // 2)
    return input(" " * prompt_offset + prompt_text).strip()


# --- Input Validation Helpers ---

def get_valid_int(prompt, min_val=None, max_val=None):
    """Prompt repeatedly until the user enters an integer within bounds.

    Args:
        prompt (str): Input prompt shown to the user.
        min_val (int, optional): Minimum allowed integer value (inclusive).
        max_val (int, optional): Maximum allowed integer value (inclusive).

    Returns:
        int: Validated integer entered by the user.
    """
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print(f"{RED}Please enter a valid whole number.{RESET}")
            continue

        if min_val is not None and value < min_val:
            print(f"{RED}Value must be at least {min_val}.{RESET}")
            continue
        if max_val is not None and value > max_val:
            print(f"{RED}Value must be at most {max_val}.{RESET}")
            continue
        return value


def get_valid_amount(prompt):
    """Prompt repeatedly until the user enters a positive finite expense amount.

    Args:
        prompt (str): Input prompt shown to the user.

    Returns:
        int | float: Positive finite amount (stored as int if whole, else rounded
            to 2 decimal places).
    """
    while True:
        raw = input(prompt).strip()
        try:
            value = float(raw)
        except ValueError:
            print(f"{RED}Please enter a valid number for the amount.{RESET}")
            continue

        # Guard against NaN and infinity values which float() accepts
        if not math.isfinite(value) or value <= 0:
            print(f"{RED}Amount must be a finite number greater than 0.{RESET}")
            continue
        return int(value) if value.is_integer() else round(value, 2)


def get_valid_month(prompt):
    """Prompt repeatedly until the user enters a valid month name or 3-letter code.

    Args:
        prompt (str): Input prompt shown to the user.

    Returns:
        str: Canonical capitalized full month name (e.g., "December").
    """
    while True:
        raw = input(prompt).strip()
        canonical = raw.capitalize()
        if canonical in MONTH_ORDER:
            return canonical
        abbr = raw.lower()
        if abbr in MONTH_ABBR:
            return MONTH_ABBR[abbr]
        print(f"{RED}Invalid month. Enter a month name (e.g., December or Dec).{RESET}")


def get_valid_date(year, month, prompt="Enter Date"):
    """Prompt for a valid day of the month for the given year and month.

    Uses calendar.monthrange so invalid dates like Feb 30 or Apr 31 are rejected.

    Args:
        year (int): Four-digit calendar year (1-9999).
        month (str): Canonical full month name present in MONTH_ORDER.
        prompt (str, optional): Label prefix shown before the valid day range.

    Returns:
        int: Validated calendar day for the specified month and year.
    """
    max_day = calendar.monthrange(year, MONTH_ORDER[month])[1]
    return get_valid_int(f"{prompt} (1-{max_day}): ", min_val=1, max_val=max_day)


def get_non_empty_text(prompt):
    """Prompt repeatedly until the user enters non-whitespace text.

    Args:
        prompt (str): Input prompt shown to the user.

    Returns:
        str: Trimmed non-empty string.
    """
    while True:
        raw = input(prompt).strip()
        if raw:
            return raw
        print(f"{RED}Input cannot be empty.{RESET}")


# --- Core Data & Display Functions ---

def add_expenses(year, month, date, item, amount):
    """Store a single expense entry in the nested expenses dictionary and confirm.

    Args:
        year (int): Expense year.
        month (str): Full month name.
        date (int): Day of the month.
        item (str): Expense category name.
        amount (int | float): Expense amount.
    """
    expenses.setdefault(year, {})
    expenses[year].setdefault(month, {})
    expenses[year][month].setdefault(date, [])

    expenses[year][month][date].append({
        "Expense Category": item,
        "Amount": amount,
    })
    print(f"{GREEN}Added {item} ({amount}) on {date} {month}, {year}.{RESET}\n")


def create_dataframe(expenses_data):
    """Flatten the nested expense dictionary into a chronologically sorted table.

    Args:
        expenses_data (dict): Nested dictionary keyed by year, month, and date.

    Returns:
        pd.DataFrame: Sorted DataFrame with columns ['Year', 'Month', 'Date',
            'Category', 'Amount', 'Month Number']. Returns an empty DataFrame
            with the same columns if no expenses are recorded.
    """
    columns = ["Year", "Month", "Date", "Category", "Amount", "Month Number"]
    rows = []

    for year, months in expenses_data.items():
        for month, dates in months.items():
            for date, expense_list in dates.items():
                for expense in expense_list:
                    rows.append({
                        "Year": year,
                        "Month": month,
                        "Date": date,
                        "Category": expense["Expense Category"],
                        "Amount": expense["Amount"],
                    })

    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(rows)
    # Map month names to numbers so sorting follows calendar order, not A-Z
    df["Month Number"] = df["Month"].map(MONTH_ORDER)
    return df.sort_values(by=["Year", "Month Number", "Date"])


def _format_amount(value):
    """Format a numeric amount without trailing '.0' on whole numbers.

    Args:
        value (int | float): Numeric expense amount or total.

    Returns:
        str: Clean string representation (e.g., '250' or '12.5').
    """
    num = float(value)
    return str(int(num)) if num.is_integer() else f"{round(num, 2):.2f}".rstrip("0").rstrip(".")


def _print_expenses_table(df):
    """Print filtered expense rows in Unicode-boxed Year and Month tables.

    Uses one centralized layout across all Display Expenses filter options,
    with dynamic column sizing so long categories or amounts stay aligned.

    Args:
        df (pd.DataFrame): Chronologically sorted expense DataFrame to display.
    """
    if df.empty:
        print(f"\n{YELLOW}No expenses found for the selected filter.{RESET}\n")
        return

    # Compute column widths dynamically so borders stay aligned for any data size
    date_w = 4
    cat_w = max(16, len("Category"), *(len(str(c)) for c in df["Category"]))
    amt_w = max(8, len("Amount"), *(len(_format_amount(a)) for a in df["Amount"]))

    inner_w = date_w + cat_w + amt_w + 8
    max_month_len = max(len(str(m)) for m in df["Month"].unique())
    if max_month_len + 4 > inner_w:
        cat_w += max_month_len + 4 - inner_w
        inner_w = date_w + cat_w + amt_w + 8

    # Year banner is 2 chars wider so its right edge matches the 2-space indented month tables
    banner_inner = inner_w + 2
    row_divider = f"  {DIM}├{'─' * (date_w + 2)}┼{'─' * (cat_w + 2)}┼{'─' * (amt_w + 2)}┤{RESET}"

    print()
    for year in df["Year"].unique():
        year_title = f"  YEAR {year}"
        print(f"{CYAN}{BOLD}╭{'─' * banner_inner}╮{RESET}")
        print(f"{CYAN}{BOLD}│{year_title:<{banner_inner}}│{RESET}")
        print(f"{CYAN}{BOLD}╰{'─' * banner_inner}╯{RESET}")

        year_df = df[df["Year"] == year]
        for month in year_df["Month"].unique():
            top_fill = "─" * (inner_w - len(str(month)) - 3)
            print(f"  {DIM}┌─ {RESET}{BOLD}{month}{RESET} {DIM}{top_fill}┐{RESET}")
            print(
                f"  {DIM}│{RESET} {BOLD}{'Date':>{date_w}}{RESET} "
                f"{DIM}│{RESET} {BOLD}{'Category':<{cat_w}}{RESET} "
                f"{DIM}│{RESET} {BOLD}{'Amount':>{amt_w}}{RESET} {DIM}│{RESET}"
            )
            print(row_divider)

            month_df = year_df[year_df["Month"] == month]
            for date_idx, date in enumerate(month_df["Date"].unique()):
                if date_idx > 0:
                    print(row_divider)
                date_df = month_df[month_df["Date"] == date]
                for row_idx, (_, row) in enumerate(date_df.iterrows()):
                    # Show the day number on the first row of each date group only
                    date_cell = f"{date:>{date_w}}" if row_idx == 0 else " " * date_w
                    cat_cell = f"{row['Category']!s:<{cat_w}}"
                    amt_cell = f"{_format_amount(row['Amount']):>{amt_w}}"
                    print(
                        f"  {DIM}│{RESET} {date_cell} "
                        f"{DIM}│{RESET} {cat_cell} "
                        f"{DIM}│{RESET} {GREEN}{amt_cell}{RESET} {DIM}│{RESET}"
                    )

            print(f"  {DIM}└{'─' * (date_w + 2)}┴{'─' * (cat_w + 2)}┴{'─' * (amt_w + 2)}┘{RESET}")
        print()


def _date_key(year, month_number, date):
    """Encode (year, month, date) as a YYYYMMDD integer for range comparisons.

    Args:
        year (int | pd.Series): Year value(s).
        month_number (int | pd.Series): Calendar month number(s) (1-12).
        date (int | pd.Series): Day of the month value(s) (1-31).

    Returns:
        int | pd.Series: Comparable YYYYMMDD integer representation.
    """
    return year * 10000 + month_number * 100 + date


def _prompt_expense_filter(df, menu_title):
    """Prompt the user to choose a date/period filter and slice the DataFrame.

    Shared by both Display Expenses and Save to CSV so both menus offer the
    exact same filtering options and input validation.

    Args:
        df (pd.DataFrame): Full chronologically sorted expense DataFrame.
        menu_title (str): Heading displayed above the filter options.

    Returns:
        tuple[pd.DataFrame | None, str | None]: Filtered DataFrame and a
            human-readable description of the filter, or (None, None) when the
            user selects 'Back to Main Menu'.
    """
    while True:
        choice = get_valid_int(
            f"\n{CYAN}{BOLD}{menu_title}:{RESET}\n\n"
            "1. All expenses\n"
            "2. Specific Year\n"
            "3. Specific Month\n"
            "4. Specific Date\n"
            "5. Range\n"
            "6. Back to Main Menu\n\n"
            "Choice: ",
            min_val=1,
            max_val=6,
        )

        if choice == 1:
            return df, "all expenses"

        if choice == 2:
            year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
            return df[df["Year"] == year], f"year {year}"

        if choice == 3:
            year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
            month = get_valid_month("Enter Month: ")
            return df[(df["Year"] == year) & (df["Month"] == month)], f"{month} {year}"

        if choice == 4:
            year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
            month = get_valid_month("Enter Month: ")
            date = get_valid_date(year, month)
            return (
                df[(df["Year"] == year) & (df["Month"] == month) & (df["Date"] == date)],
                f"{date} {month} {year}",
            )

        if choice == 5:
            print(f"\n{BOLD}--- Start Date ---{RESET}")
            s_year = get_valid_int("Start Year: ", min_val=1, max_val=9999)
            s_month = get_valid_month("Start Month: ")
            s_date = get_valid_date(s_year, s_month, prompt="Start Date")

            print(f"\n{BOLD}--- End Date ---{RESET}")
            e_year = get_valid_int("End Year: ", min_val=1, max_val=9999)
            e_month = get_valid_month("End Month: ")
            e_date = get_valid_date(e_year, e_month, prompt="End Date")

            start_key = _date_key(s_year, MONTH_ORDER[s_month], s_date)
            end_key = _date_key(e_year, MONTH_ORDER[e_month], e_date)

            if start_key > end_key:
                print(f"\n{RED}Start date cannot be after end date.{RESET}\n")
                continue

            date_keys = _date_key(df["Year"], df["Month Number"], df["Date"])
            label = f"{s_date} {s_month} {s_year} to {e_date} {e_month} {e_year}"
            return df[(date_keys >= start_key) & (date_keys <= end_key)], label

        return None, None


def display_expenses(expenses_data):
    """Open the Display Expenses menu to view all or filtered expense records.

    Presents options for all expenses, specific year, specific month, specific
    date, or an inclusive start-to-end date range, and prints matching tables.

    Args:
        expenses_data (dict): Nested dictionary of recorded expenses.
    """
    df = create_dataframe(expenses_data)
    if df.empty:
        print(f"{YELLOW}No expenses recorded yet.{RESET}\n")
        return

    while True:
        filtered_df, _ = _prompt_expense_filter(df, "Display Expenses")
        if filtered_df is None:
            break
        _print_expenses_table(filtered_df)


def save_to_csv(expenses_data):
    """Export all or filtered expenses in chronological order to 'expenses.csv'.

    Reuses the Display Expenses filter menu so users can export all expenses
    or a specific year, month, date, or date range. Prints a confirmation with
    the exported row count or a notice if no expenses match the chosen filter.

    Args:
        expenses_data (dict): Nested dictionary of recorded expenses.
    """
    df = create_dataframe(expenses_data)
    if df.empty:
        print(f"{YELLOW}No expenses to save.{RESET}\n")
        return

    while True:
        filtered_df, filter_label = _prompt_expense_filter(df, "Save to CSV")
        if filtered_df is None:
            break

        if filtered_df.empty:
            print(f"\n{YELLOW}No expenses found for {filter_label}. Nothing saved.{RESET}\n")
            continue

        export_df = filtered_df.drop(columns=["Month Number"]).rename(
            columns={"Category": "Expense Category"}
        )
        export_df["Amount"] = export_df["Amount"].map(_format_amount)

        try:
            export_df.to_csv("expenses.csv", index=False)
            print(
                f"\n{GREEN}Saved {len(export_df)} expense(s) ({filter_label}) to expenses.csv.{RESET}\n"
            )
        except OSError as exc:
            print(f"\n{RED}Could not save expenses.csv: {exc}{RESET}\n")
        break


def _top_categories(df):
    """Find the category (or tied categories) with the highest total spending.

    Args:
        df (pd.DataFrame): Non-empty expense DataFrame for a year or month.

    Returns:
        str: Formatted summary such as 'food (500)' or 'food, rent (500)'.
    """
    category_totals = df.groupby("Category")["Amount"].sum()
    max_amount = category_totals.max()
    # Select every category matching max_amount so ties are shown instead of dropped
    top_names = ", ".join(category_totals[category_totals == max_amount].index)
    return f"{top_names} ({_format_amount(max_amount)})"


def _print_summary_card(title, rows, inner_w, label_w, rounded=True, indent=""):
    """Render a key-value summary card using aligned Unicode box borders.

    Args:
        title (str): Heading displayed at the top of the card.
        rows (list[tuple[str, str]]): Label/value pairs to display inside.
        inner_w (int): Character width between the left and right box borders.
        label_w (int): Fixed character width used to align row labels.
        rounded (bool, optional): Use rounded corners with a title divider when
            True (for yearly cards); use inline titled top border when False
            (for monthly cards).
        indent (str, optional): Leading indentation applied to every line.
    """
    if rounded:
        print(f"{indent}{CYAN}{BOLD}╭{'─' * inner_w}╮{RESET}")
        print(f"{indent}{CYAN}{BOLD}│{f'  {title}':<{inner_w}}│{RESET}")
        print(f"{indent}{CYAN}{BOLD}├{'─' * inner_w}┤{RESET}")
    else:
        top_fill = "─" * (inner_w - len(title) - 3)
        print(f"{indent}{DIM}┌─ {RESET}{BOLD}{title}{RESET} {DIM}{top_fill}┐{RESET}")

    border_color = CYAN + BOLD if rounded else DIM
    for label, value in rows:
        raw_line = f"  {label:<{label_w}} : {value}"
        right_pad = " " * (inner_w - len(raw_line))
        print(
            f"{indent}{border_color}│{RESET}  {label:<{label_w}} : "
            f"{GREEN}{value}{RESET}{right_pad}{border_color}│{RESET}"
        )

    bottom_left, bottom_right = ("╰", "╯") if rounded else ("└", "┘")
    print(f"{indent}{border_color}{bottom_left}{'─' * inner_w}{bottom_right}{RESET}")


def display_financial_summary(expenses_data):
    """Print yearly and monthly financial summaries inside aligned Unicode cards.

    For each year, outputs Total Spending, Monthly Average (across active
    months), Average per Expense, and Top Category, followed by per-month cards
    showing Total Spending, Average per Expense, and Top Category.

    Args:
        expenses_data (dict): Nested dictionary of recorded expenses.
    """
    df = create_dataframe(expenses_data)
    if df.empty:
        print(f"{YELLOW}No expenses recorded yet.{RESET}\n")
        return

    label_w = 24
    print()
    for year in df["Year"].unique():
        year_df = df[df["Year"] == year]
        total_year = year_df["Amount"].sum()
        active_months = year_df["Month"].nunique()

        year_title = f"FINANCIAL SUMMARY - {year}"
        year_rows = [
            ("Total Spending", _format_amount(total_year)),
            (f"Monthly Average ({active_months} mo)", f"{total_year / active_months:.2f}"),
            ("Average per Expense", f"{year_df['Amount'].mean():.2f}"),
            ("Top Category", _top_categories(year_df)),
        ]

        month_cards = []
        for month in year_df["Month"].unique():
            month_df = year_df[year_df["Month"] == month]
            month_rows = [
                ("Total Spending", _format_amount(month_df["Amount"].sum())),
                ("Average per Expense", f"{month_df['Amount'].mean():.2f}"),
                ("Top Category", _top_categories(month_df)),
            ]
            month_cards.append((str(month), month_rows))

        # Size the year card so its right border aligns with all 2-space indented month cards
        all_row_lengths = [len(f"  {lbl:<{label_w}} : {val}") for lbl, val in year_rows]
        month_row_lengths = [
            len(f"  {lbl:<{label_w}} : {val}")
            for _, m_rows in month_cards
            for lbl, val in m_rows
        ]
        max_title_len = max(len(year_title) + 4, *(len(m_title) + 6 for m_title, _ in month_cards))
        year_inner = max(54, max_title_len, *(l + 2 for l in all_row_lengths), *(l + 4 for l in month_row_lengths))

        _print_summary_card(year_title, year_rows, year_inner, label_w, rounded=True)
        for month_title, month_rows in month_cards:
            _print_summary_card(month_title, month_rows, year_inner - 2, label_w, rounded=False, indent="  ")
        print()


def save_expense_graph(expenses_data):
    """Generate and save a yearly or monthly expense line chart as a PNG image.

    Saves either 'yearly_expenses.png' or 'monthly_expenses_<year>.png' in the
    current working directory and prints the saved filename.

    Args:
        expenses_data (dict): Nested dictionary of recorded expenses.
    """
    df = create_dataframe(expenses_data)
    if df.empty:
        print(f"{YELLOW}No expenses recorded yet to plot.{RESET}\n")
        return

    graph_choice = get_valid_int(
        "\nGraph type:\n\n"
        "1. Year-wise expenses\n"
        "2. Month-wise expenses for a year\n"
        "3. Back to Main Menu\n\n"
        "Choice: ",
        min_val=1,
        max_val=3,
    )

    if graph_choice == 3:
        return

    if graph_choice == 1:
        totals = df.groupby("Year")["Amount"].sum().sort_index()
        x_values = totals.index
        y_values = totals.values
        file_name = "yearly_expenses.png"
        title = "Total Expenses by Year"
        x_label = "Year"

    else:
        selected_year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
        year_df = df[df["Year"] == selected_year]

        if year_df.empty:
            print(f"{YELLOW}No expenses found for {selected_year}.{RESET}\n")
            return

        totals = year_df.groupby("Month Number")["Amount"].sum().sort_index()
        month_names = list(MONTH_ORDER.keys())
        x_values = [month_names[month_number - 1] for month_number in totals.index]
        y_values = totals.values
        file_name = f"monthly_expenses_{selected_year}.png"
        title = f"Monthly Expenses for {selected_year}"
        x_label = "Month"

    plt.figure(figsize=(10, 6))
    plt.plot(x_values, y_values, marker="o", linestyle="-")
    plt.title(title)
    plt.xlabel(x_label)
    plt.ylabel("Total Expenses")

    if graph_choice == 1:
        # Force integer tick marks so matplotlib does not show fractional years
        plt.xticks(x_values)

    plt.grid(True)
    plt.tight_layout()
    try:
        plt.savefig(file_name)
        print(f"{GREEN}Graph saved as {file_name}{RESET}\n")
    except OSError as exc:
        print(f"{RED}Could not save graph {file_name}: {exc}{RESET}\n")
    finally:
        # Always free the matplotlib figure from memory
        plt.close()


def add_new_expense():
    """Collect date, category, and amount from the user and store the expense.

    On the first expense, prompts directly for year, month, and date. On later
    entries, offers shortcuts to reuse or update parts of the active date.
    """
    global current_year, current_month, current_date

    if current_year is None:
        current_year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
        current_month = get_valid_month("Enter Month: ")
        current_date = get_valid_date(current_year, current_month)
    else:
        expense_action = get_valid_int(
            f"\nCurrent selection -> {CYAN}{BOLD}{current_date} {current_month}, {current_year}{RESET}\n\n"
            "Add New Expense:\n\n"
            "1. Same date\n"
            "2. New date, Same Month\n"
            "3. New month, Same Year\n"
            "4. New year\n"
            "5. Back to Main Menu\n\n"
            "Choice: ",
            min_val=1,
            max_val=5,
        )

        if expense_action == 5:
            return
        if expense_action == 2:
            current_date = get_valid_date(current_year, current_month)
        elif expense_action == 3:
            current_month = get_valid_month("Enter Month: ")
            current_date = get_valid_date(current_year, current_month)
        elif expense_action == 4:
            current_year = get_valid_int("Enter Year: ", min_val=1, max_val=9999)
            current_month = get_valid_month("Enter Month: ")
            current_date = get_valid_date(current_year, current_month)

    print(f"\nCurrent date -> {current_date}-{current_month},{current_year}")
    item = get_non_empty_text("Enter Expense Category: ").lower()
    amount = get_valid_amount(f"Enter {item} Amount: ")

    add_expenses(current_year, current_month, current_date, item, amount)


# --- Program Entry Point ---

def main():
    """Run the Expense Tracker welcome screen, pinned header, and main menu loop."""
    configure_input()
    enter_alt_screen()
    try:
        user_input = show_welcome_screen()
        if user_input.lower() == "exit":
            reset_terminal()
            print(f"{CYAN}{BOLD}Goodbye! Thanks for using Financial Tracker.{RESET}")
            return
        user_name = user_input or "User"

        setup_fixed_header(user_name)

        while True:
            run_input = get_valid_int(
                "\nNext action:\n\n"
                "1. Add New Expense\n"
                "2. Display Expenses\n"
                "3. Save to CSV\n"
                "4. Display Financial Summary\n"
                "5. Save Expense Graph\n"
                "6. Exit\n\n"
                "Choice: ",
                min_val=1,
                max_val=6,
            )

            if run_input == 1:
                add_new_expense()
            elif run_input == 2:
                display_expenses(expenses)
            elif run_input == 3:
                save_to_csv(expenses)
            elif run_input == 4:
                display_financial_summary(expenses)
            elif run_input == 5:
                save_expense_graph(expenses)
            elif run_input == 6:
                reset_terminal()
                print(f"{CYAN}{BOLD}Thanks for using this, {user_name}. Visit Again!!!{RESET}")
                break
    except (KeyboardInterrupt, EOFError):
        reset_terminal()
        print(f"\n{CYAN}{BOLD}Program exited cleanly.{RESET}")
    finally:
        reset_terminal()


if __name__ == "__main__":
    main()
