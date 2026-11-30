# File: pages/big_loan_entry_page.py

import tkinter as tk
from pages.loan_entry_page import LoanEntryPage

class BigLoanEntryPage(tk.Frame):
    """
    A container page for the Big Loan entry functionality.
    It uses the generic LoanEntryPage but points it to the
    'BigLoanGold' and 'BigLoanSilver' tables and uses a
    separate configuration key and custom form number prefixes.
    """
    def __init__(self, parent):
        super().__init__(parent)

        # Create an instance of the reusable LoanEntryPage
        # and provide the specific details for big loans, including
        # the custom prefixes "BG" for gold and "BS" for silver.
        loan_page = LoanEntryPage(
            self,
            config_key="big_loan",          # Use a separate key in config.json
            gold_table="BigLoanGold",
            silver_table="BigLoanSilver",
            gold_csv_folder="big_loan_gold",
            silver_csv_folder="big_loan_silver",
            gold_prefix="BG",               # New: Custom prefix for Big Gold Loans
            silver_prefix="BS"              # New: Custom prefix for Big Silver Loans
        )
        
        # Make the loan entry page fill this container
        loan_page.pack(fill="both", expand=True)