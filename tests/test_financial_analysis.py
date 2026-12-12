import io
import os
import sys
import tempfile
import unittest
from typing import ClassVar
from unittest.mock import patch

# Allow importing financial_analysis from the project root when running tests directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import financial_analysis as fa


class TestWelcomeScreen(unittest.TestCase):
    """Tests for the welcome screen and startup exit/interrupt handling."""

    def test_empty_input_defaults_to_user(self):
        """Pressing Enter with no name should log in as 'User'."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["", "6"]),
            patch("financial_analysis.clear_screen"),
            patch("financial_analysis.setup_fixed_header") as mock_header,
            patch("sys.stdout", stdout),
        ):
            fa.main()

        mock_header.assert_called_once_with("User")
        self.assertIn("Thanks for using this, User. Visit Again!!!", stdout.getvalue())

    def test_custom_name_is_passed_to_header(self):
        """Entering a custom name should pass that trimmed name to the header."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["  NKC  ", "6"]),
            patch("financial_analysis.clear_screen"),
            patch("financial_analysis.setup_fixed_header") as mock_header,
            patch("sys.stdout", stdout),
        ):
            fa.main()

        mock_header.assert_called_once_with("NKC")
        self.assertIn("Thanks for using this, NKC. Visit Again!!!", stdout.getvalue())

    def test_exit_command_quits_before_main_menu(self):
        """Typing 'exit' (case-insensitive) should quit without opening the menu."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["ExIt"]),
            patch("financial_analysis.clear_screen"),
            patch("financial_analysis.setup_fixed_header") as mock_header,
            patch("sys.stdout", stdout),
        ):
            fa.main()

        mock_header.assert_not_called()
        self.assertIn("Goodbye! Thanks for using Financial Tracker.", stdout.getvalue())

    def test_keyboard_interrupt_exits_cleanly(self):
        """Pressing Ctrl+C on the welcome screen should restore the terminal cleanly."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=KeyboardInterrupt),
            patch("financial_analysis.clear_screen"),
            patch("financial_analysis.reset_terminal") as mock_reset,
            patch("sys.stdout", stdout),
        ):
            fa.main()

        self.assertGreaterEqual(mock_reset.call_count, 1)
        self.assertIn("Program exited cleanly.", stdout.getvalue())

    def test_eof_error_exits_cleanly(self):
        """Pressing Ctrl+D (EOF) on the welcome screen should restore the terminal cleanly."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=EOFError),
            patch("financial_analysis.clear_screen"),
            patch("financial_analysis.reset_terminal") as mock_reset,
            patch("sys.stdout", stdout),
        ):
            fa.main()

        self.assertGreaterEqual(mock_reset.call_count, 1)
        self.assertIn("Program exited cleanly.", stdout.getvalue())


class TestInputValidation(unittest.TestCase):
    """Tests for numeric, month, calendar-date, and text input validators."""

    def test_get_valid_int_rejects_invalid_and_out_of_bounds(self):
        """Should reject non-integers and out-of-range values before accepting valid input."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["abc", "0", "7", "6"]),
            patch("sys.stdout", stdout),
        ):
            result = fa.get_valid_int("Choice: ", min_val=1, max_val=6)

        self.assertEqual(result, 6)
        output = stdout.getvalue()
        self.assertIn("Please enter a valid whole number.", output)
        self.assertIn("Value must be at least 1.", output)
        self.assertIn("Value must be at most 6.", output)

    def test_get_valid_amount_rejects_bad_values_and_formats_valid(self):
        """Should reject non-numeric, <= 0, NaN, and Inf amounts; return int for whole."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["abc", "0", "-25", "nan", "inf", "250.0"]),
            patch("sys.stdout", stdout),
        ):
            whole_result = fa.get_valid_amount("Amount: ")

        self.assertEqual(whole_result, 250)
        self.assertIsInstance(whole_result, int)
        output = stdout.getvalue()
        self.assertIn("Please enter a valid number for the amount.", output)
        self.assertIn("Amount must be a finite number greater than 0.", output)

        with patch("builtins.input", side_effect=["12.567"]):
            decimal_result = fa.get_valid_amount("Amount: ")
        self.assertEqual(decimal_result, 12.57)

    def test_get_valid_month_supports_full_and_abbreviated_names(self):
        """Should accept full/3-letter months case-insensitively and reject invalid ones."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["ju", "13", "", "jun"]),
            patch("sys.stdout", stdout),
        ):
            result = fa.get_valid_month("Month: ")

        self.assertEqual(result, "June")
        self.assertIn("Invalid month.", stdout.getvalue())

        with patch("builtins.input", side_effect=["dEcEmBeR"]):
            self.assertEqual(fa.get_valid_month("Month: "), "December")

    def test_get_valid_date_enforces_calendar_days_and_leap_years(self):
        """Should reject Feb 29 in non-leap years and Apr 31, but allow Feb 29 in leap years."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["29", "28"]),
            patch("sys.stdout", stdout),
        ):
            non_leap = fa.get_valid_date(2025, "February")
        self.assertEqual(non_leap, 28)
        self.assertIn("Value must be at most 28.", stdout.getvalue())

        with patch("builtins.input", side_effect=["29"]):
            leap = fa.get_valid_date(2024, "February")
        self.assertEqual(leap, 29)

        stdout_apr = io.StringIO()
        with (
            patch("builtins.input", side_effect=["31", "30"]),
            patch("sys.stdout", stdout_apr),
        ):
            apr_day = fa.get_valid_date(2026, "April")
        self.assertEqual(apr_day, 30)
        self.assertIn("Value must be at most 30.", stdout_apr.getvalue())

    def test_get_non_empty_text_rejects_blank_and_trims(self):
        """Should re-prompt on empty/whitespace input and return trimmed text."""
        stdout = io.StringIO()
        with (
            patch("builtins.input", side_effect=["", "   ", "  food  "]),
            patch("sys.stdout", stdout),
        ):
            result = fa.get_non_empty_text("Category: ")

        self.assertEqual(result, "food")
        self.assertIn("Input cannot be empty.", stdout.getvalue())


class TestDataAndOutput(unittest.TestCase):
    """Tests for DataFrame sorting, date-key encoding, formatting, and summaries."""

    def test_create_dataframe_empty_returns_expected_columns(self):
        """Empty expenses should return an empty DataFrame with all required columns."""
        df = fa.create_dataframe({})
        self.assertTrue(df.empty)
        self.assertEqual(
            list(df.columns),
            ["Year", "Month", "Date", "Category", "Amount", "Month Number"],
        )

    def test_create_dataframe_sorts_chronologically(self):
        """Expenses added out of order should sort by Year, Month Number, then Date."""
        sample = {
            2026: {
                "December": {12: [{"Expense Category": "food", "Amount": 250}]},
                "January": {15: [{"Expense Category": "rent", "Amount": 8000}]},
            },
            2025: {
                "March": {5: [{"Expense Category": "travel", "Amount": 12.5}]},
            },
        }
        df = fa.create_dataframe(sample)
        ordered = list(zip(df["Year"], df["Month"], df["Date"]))
        self.assertEqual(
            ordered,
            [
                (2025, "March", 5),
                (2026, "January", 15),
                (2026, "December", 12),
            ],
        )

    def test_format_amount_strips_trailing_zero_decimals(self):
        """Whole floats should format without '.0'; decimals should trim trailing zeros."""
        self.assertEqual(fa._format_amount(200.0), "200")
        self.assertEqual(fa._format_amount(12.50), "12.5")
        self.assertEqual(fa._format_amount(12.345), "12.35")

    def test_date_key_orders_dates_chronologically(self):
        """Encoded YYYYMMDD keys should preserve chronological order across months/years."""
        self.assertLess(fa._date_key(2026, 2, 5), fa._date_key(2026, 12, 1))
        self.assertLess(fa._date_key(2025, 12, 31), fa._date_key(2026, 1, 1))

    def test_top_categories_handles_single_and_tied_winners(self):
        """Should display a single top category or all tied top categories."""
        single_df = fa.create_dataframe({
            2026: {"January": {1: [
                {"Expense Category": "food", "Amount": 300},
                {"Expense Category": "rent", "Amount": 800},
            ]}}
        })
        self.assertEqual(fa._top_categories(single_df), "rent (800)")

        tied_df = fa.create_dataframe({
            2026: {"December": {12: [
                {"Expense Category": "food", "Amount": 500},
                {"Expense Category": "rent", "Amount": 500},
                {"Expense Category": "coffee", "Amount": 50},
            ]}}
        })
        self.assertEqual(fa._top_categories(tied_df), "food, rent (500)")

    def test_display_financial_summary_empty_and_populated(self):
        """Should handle empty data and compute accurate yearly/monthly stats."""
        empty_out = io.StringIO()
        with patch("sys.stdout", empty_out):
            fa.display_financial_summary({})
        self.assertIn("No expenses recorded yet.", empty_out.getvalue())

        sample = {
            2026: {
                "January": {10: [{"Expense Category": "rent", "Amount": 1000}]},
                "February": {
                    5: [
                        {"Expense Category": "food", "Amount": 300},
                        {"Expense Category": "coffee", "Amount": 100},
                    ]
                },
            }
        }
        out = io.StringIO()
        with patch("sys.stdout", out):
            fa.display_financial_summary(sample)
        text = out.getvalue()

        # Yearly: 1400 total across 2 active months = 700.00/mo, 3 expenses = 466.67 avg
        self.assertIn("FINANCIAL SUMMARY - 2026", text)
        self.assertIn("1400", text)
        self.assertIn("Monthly Average (2 mo)", text)
        self.assertIn("700.00", text)
        self.assertIn("466.67", text)
        self.assertIn("rent (1000)", text)
        # February: 400 total, 200.00 avg, food (300)
        self.assertIn("200.00", text)
        self.assertIn("food (300)", text)


class TestExportsAndGraphs(unittest.TestCase):
    """Integration tests for CSV export and PNG graph generation in temp directories."""

    SAMPLE_DATA: ClassVar[dict] = {
        2025: {
            "December": {5: [{"Expense Category": "rent", "Amount": 8000}]},
        },
        2026: {
            "December": {
                12: [
                    {"Expense Category": "food", "Amount": 250},
                    {"Expense Category": "coffee", "Amount": 50},
                ],
                15: [{"Expense Category": "travel", "Amount": 12.5}],
            },
        },
    }

    def test_save_to_csv_empty_does_not_create_file(self):
        """Empty expenses should print a notice and not create expenses.csv."""
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            try:
                stdout = io.StringIO()
                with patch("sys.stdout", stdout):
                    fa.save_to_csv({})
                self.assertIn("No expenses to save.", stdout.getvalue())
                self.assertFalse(os.path.exists("expenses.csv"))
            finally:
                os.chdir(orig_cwd)

    def test_save_to_csv_range_filter_writes_expected_rows(self):
        """Range filter should export only matching rows with clean formatting."""
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            try:
                stdout = io.StringIO()
                # Choose 5 (Range): 2026 Dec 1 to 2026 Dec 12
                inputs = ["5", "2026", "Dec", "1", "2026", "Dec", "12"]
                with (
                    patch("builtins.input", side_effect=inputs),
                    patch("sys.stdout", stdout),
                ):
                    fa.save_to_csv(self.SAMPLE_DATA)

                self.assertIn("Saved 2 expense(s)", stdout.getvalue())
                self.assertTrue(os.path.exists("expenses.csv"))
                with open("expenses.csv", encoding="utf-8") as csv_file:
                    content = csv_file.read().strip().splitlines()

                self.assertEqual(
                    content,
                    [
                        "Year,Month,Date,Expense Category,Amount",
                        "2026,December,12,food,250",
                        "2026,December,12,coffee,50",
                    ],
                )
            finally:
                os.chdir(orig_cwd)

    def test_save_to_csv_empty_filter_does_not_write_file(self):
        """A filter with zero matches should warn and not create expenses.csv."""
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            try:
                stdout = io.StringIO()
                # Choose 2 (Specific Year) -> 2099 (no matches), then 6 (Back)
                with (
                    patch("builtins.input", side_effect=["2", "2099", "6"]),
                    patch("sys.stdout", stdout),
                ):
                    fa.save_to_csv(self.SAMPLE_DATA)

                self.assertIn("No expenses found for year 2099. Nothing saved.", stdout.getvalue())
                self.assertFalse(os.path.exists("expenses.csv"))
            finally:
                os.chdir(orig_cwd)

    def test_save_expense_graph_empty_and_missing_year(self):
        """Empty data or a year without expenses should not generate PNG files."""
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            try:
                empty_out = io.StringIO()
                with patch("sys.stdout", empty_out):
                    fa.save_expense_graph({})
                self.assertIn("No expenses recorded yet to plot.", empty_out.getvalue())

                missing_out = io.StringIO()
                with (
                    patch("builtins.input", side_effect=["2", "2099"]),
                    patch("sys.stdout", missing_out),
                ):
                    fa.save_expense_graph(self.SAMPLE_DATA)
                self.assertIn("No expenses found for 2099.", missing_out.getvalue())
                self.assertFalse(os.path.exists("monthly_expenses_2099.png"))
            finally:
                os.chdir(orig_cwd)

    def test_save_expense_graph_creates_yearly_and_monthly_pngs(self):
        """Yearly and monthly graph options should write non-empty PNG files."""
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            try:
                yearly_out = io.StringIO()
                with (
                    patch("builtins.input", side_effect=["1"]),
                    patch("sys.stdout", yearly_out),
                ):
                    fa.save_expense_graph(self.SAMPLE_DATA)
                self.assertIn("Graph saved as yearly_expenses.png", yearly_out.getvalue())
                self.assertTrue(os.path.getsize("yearly_expenses.png") > 0)

                monthly_out = io.StringIO()
                with (
                    patch("builtins.input", side_effect=["2", "2026"]),
                    patch("sys.stdout", monthly_out),
                ):
                    fa.save_expense_graph(self.SAMPLE_DATA)
                self.assertIn("Graph saved as monthly_expenses_2026.png", monthly_out.getvalue())
                self.assertTrue(os.path.getsize("monthly_expenses_2026.png") > 0)
            finally:
                os.chdir(orig_cwd)


if __name__ == "__main__":
    unittest.main()
