# File: pages/box_loan_page.py

import tkinter as tk
from pages.loan_entry_page import LoanEntryPage

class BoxLoanPage(tk.Frame):
    """
    A container page for the Box Loan entry functionality.
    It reuses the generic LoanEntryPage but points it to the
    'BoxLoanGold' and 'BoxLoanSilver' tables with custom prefixes.
    """
    def __init__(self, parent):
        super().__init__(parent)

        # Instantiate the reusable LoanEntryPage with the specific
        # details for box loans.
        loan_page = LoanEntryPage(
            self,
            config_key="box_loan",             # A separate key in config.json for numbering
            gold_table="BoxLoanGold",          # The new Gold table name
            silver_table="BoxLoanSilver",      # The new Silver table name
            gold_csv_folder="box_loan_gold",   # A separate folder for CSV backups
            silver_csv_folder="box_loan_silver",
            gold_prefix="BXG",                 # Custom prefix for Box Gold Loans
            silver_prefix="BXS"                # Custom prefix for Box Silver Loans
        )
        
        # Make the loan entry page fill this container
        loan_page.pack(fill="both", expand=True)