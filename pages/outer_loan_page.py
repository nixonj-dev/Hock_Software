# File: pages/outer_loan_page.py
# MODIFIED:
# 1. Fixed _handle_transfer_loan to use the original outer transaction date for the new record.
# 2. Added a DateEntry widget to filter the "Released Loans" list by a selected date.
# 3. Renamed _load_todays_released_loans to _load_released_loans_for_date and updated its logic.
# 4. Fixed _update_daily_summary_counts to query 'outer_loan_closing_date' for the released count.

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles
import tempfile
import webbrowser
import os
import sys
import re
import math
from calendar import monthrange
import json


class OuterLoanPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)

        # --- Variables ---
        self.places_data = {}
        self.place_names = []
        self.place_name_var = tk.StringVar()
        self.loan_search_var = tk.StringVar(value="")
        self.loan_search_status_var = tk.StringVar()
        self.outer_amount_var = tk.DoubleVar(value=0.0)
        self.interest_var = tk.DoubleVar(value=0.0)
        self.doc_charge_var = tk.DoubleVar(value=0.0)
        self.transaction_type_var = tk.StringVar(value="Outer Loan")
        self.added_loans = []
        self.current_searched_loan = None
        self.current_loan_details = None
        
        self.destination_loan_search_var = tk.StringVar(value="")
        self.current_destination_loan = None
        
        self.outer_loan_no_var = tk.StringVar(value="")
        self.action_button_text_var = tk.StringVar(value="ADD TRANSACTION")

        self.original_outer_data = None

        self.from_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.to_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.filter_type_var = tk.StringVar(value="All")
        
        self.filter_place_var = tk.StringVar(value="All")
        
        self.outer_search_var = tk.StringVar()

        self._after_id = None

        self.loans_given_today_count = tk.StringVar(value="Outer Loans Given Today: 0")
        self.loans_released_today_count = tk.StringVar(value="Outer Loans Released Today: 0")
        
        self.transaction_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        
        # --- REMOVED: self.released_date_var is no longer needed ---
        
        self.affect_capital_var = tk.BooleanVar(value=True)

        self.bind_all("<Up>", self._scroll_up)
        self.bind_all("<Down>", self._scroll_down)
        self.bind_all("<Control-Z>", self._handle_shortcut_submit)

        self._create_styles()
        self._create_widgets()
        self._load_place_names()
        self._load_transactions() # Initial load
        
        # --- MODIFIED: Call renamed function ---
        self._load_todays_released_loans()
        
        self._update_daily_summary_counts()
        self._update_ui_for_transaction_type()

        # # --- ADD THIS LINE ---
        # self._load_rates_from_config()
        # # --- END ADDED ---

        self._bind_mousewheel_to_children(self)

    

    # --- ADDED: Month calculation logic (copied from loan_close_page.py) ---
    def _calculate_months(self, loan_date_str):
        try:
            loan_date = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
            # Use the transaction date from the UI as the closing date
            today = datetime.datetime.strptime(self.transaction_date_var.get(), "%d/%m/%Y").date()

            if today < loan_date:
                return 0.0

            months = (today.year - loan_date.year) * 12 + (today.month - loan_date.month)
            anniversary_day = loan_date.day
            try:
                this_month_anniversary = today.replace(day=anniversary_day)
            except ValueError: 
                this_month_anniversary = today.replace(day=monthrange(today.year, today.month)[1])

            if today < this_month_anniversary:
                months -= 1

            last_anniversary_month = loan_date.month + months
            last_anniversary_year = loan_date.year + (last_anniversary_month - 1) // 12
            last_anniversary_month = (last_anniversary_month - 1) % 12 + 1
            
            try:
                last_anniversary_date = datetime.date(last_anniversary_year, last_anniversary_month, loan_date.day)
            except ValueError:
                last_anniversary_date = datetime.date(last_anniversary_year, last_anniversary_month, monthrange(last_anniversary_year, last_anniversary_month)[1])

            days_into_current_month = (today - last_anniversary_date).days

            fraction = 0.0
            if days_into_current_month > 15:
                fraction = 1.0
            elif days_into_current_month >= 1: # 1 day or more counts as half
                fraction = 0.5
            
            return months + fraction
        except (ValueError, TypeError) as e:
            print(f"Error calculating months: {e}")
            return 0.0

    # --- ADDED: New functions for loading/calculating rates ---
    
    

    # File: pages/outer_loan_page.py
# Inside class OuterLoanPage:

    # File: pages/outer_loan_page.py
# Inside class OuterLoanPage:

    def _calculate_auto_interest_and_doc_charge(self):
        """
        MODIFIED:
        - Calculates and sets interest/doc charge based on date-effective rates.
        - Finds the most recent rate from self.places_data that was effective
          on or before the loan's 'transaction_date' (Outer Loan Date).
        - Interest is rounded UP (ceil).
        - Doc Charge is TRUNCATED (int).
        """
        if not self.original_outer_data:
            self.interest_var.set(0.0)
            self.doc_charge_var.set(0.0)
            return

        try:
            # 1. Get base values
            outer_amount = self.original_outer_data.get('outer_amount', 0.0)
            original_date_str = self.original_outer_data.get('transaction_date')
            place_name = self.original_outer_data.get('place_name')
            
            if outer_amount <= 0 or not original_date_str or not place_name:
                self.interest_var.set(0.0)
                self.doc_charge_var.set(0.0)
                return
            
            # 2. Get the list of all rates for THIS place
            rates_list_for_place = self.places_data.get(place_name)
            if not rates_list_for_place:
                messagebox.showerror("Rate Error", f"Cannot find any rates for place '{place_name}'.\nPlease add rates via 'Manage Places'.")
                return

            # 3. Find the correct rate
            loan_date_obj = datetime.datetime.strptime(original_date_str, "%d/%m/%Y").date()
            correct_rate_settings = None
            
            # The list is pre-sorted by date, descending (newest first)
            for rate_info in rates_list_for_place:
                if loan_date_obj >= rate_info['date_obj']:
                    correct_rate_settings = rate_info
                    break # Found the most recent rate that applies
            
            if not correct_rate_settings:
                messagebox.showerror("Rate Error", f"No rate found for '{place_name}' effective on or before the loan date ({original_date_str}).")
                return

            interest_rate = correct_rate_settings['interest_rate']
            doc_charge_rate = correct_rate_settings['doc_charge_rate']

            # 4. Calculate Months based on your logic
            num_months = self._calculate_months(original_date_str)

            # 5. Calculate Interest
            interest_raw = outer_amount * interest_rate * num_months
            
            # 6. Calculate Doc Charge
            doc_charge_raw = outer_amount * doc_charge_rate

            # 7. Apply rounding rules
            rounded_interest = math.ceil(interest_raw)
            rounded_doc_charge = int(doc_charge_raw)
            
            # 8. Set the UI variables
            self.interest_var.set(rounded_interest)
            self.doc_charge_var.set(rounded_doc_charge)

        except Exception as e:
            print(f"Error during auto-calculation: {e}")
            self.interest_var.set(0.0)
            self.doc_charge_var.set(0.0)

    def _on_mousewheel(self, event):
        if sys.platform.startswith('linux'):
            if event.num == 4: self.canvas.yview_scroll(-1, "units")
            elif event.num == 5: self.canvas.yview_scroll(1, "units")
        else: self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _scroll_up(self, event):
        try:
            focused_widget = self.focus_get()
            if isinstance(focused_widget, (tk.Text, tk.Listbox, ttk.Treeview, ttk.Combobox)):
                return
        except KeyError:
            return

        if hasattr(self, 'suggestion_popup') and self.suggestion_popup.winfo_viewable():
            return
            
        self.canvas.yview_scroll(-5, "units")
        return "break"

    def _scroll_down(self, event):
        try:
            focused_widget = self.focus_get()
            if isinstance(focused_widget, (tk.Text, tk.Listbox, ttk.Treeview, ttk.Combobox)):
                return
        except KeyError:
            return

        if hasattr(self, 'suggestion_popup') and self.suggestion_popup.winfo_viewable():
            return

        self.canvas.yview_scroll(5, "units")
        return "break"

    def _bind_mousewheel_to_children(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel)
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel_to_children(child)

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=10, borderwidth=0)
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=30, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', '#a9cce3')])
        
    def _create_widgets(self):
        self.canvas = tk.Canvas(self, bg=styles.COLOR_BACKGROUND, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        scrollable_frame = tk.Frame(self.canvas, bg=styles.COLOR_BACKGROUND)

        scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        def on_canvas_configure(event):
            self.canvas.itemconfig(canvas_window, width=event.width)
        self.canvas.bind("<Configure>", on_canvas_configure)

        canvas_window = self.canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        main_frame = scrollable_frame
        main_frame.columnconfigure(0, weight=1)

        header_container = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        header_container.pack(fill="x", pady=(20, 15), padx=25)
        header_container.columnconfigure(0, weight=1) 
        header_container.columnconfigure(1, weight=0) 
        header_container.columnconfigure(2, weight=1) 

        tk.Label(header_container, text="Outer Loan & Released", font=styles.FONT_TITLE, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).grid(row=0, column=0, sticky="w")

        capital_option_frame = tk.LabelFrame(header_container, text="Transaction Options", font=styles.FONT_SMALL, bg=styles.COLOR_BACKGROUND, bd=2, relief="groove")
        capital_option_frame.grid(row=0, column=1, sticky="ew")
        tk.Radiobutton(capital_option_frame, text="Affect Capital", variable=self.affect_capital_var, value=True, bg=styles.COLOR_BACKGROUND, font=styles.FONT_BODY).pack(side="left", padx=5)
        tk.Radiobutton(capital_option_frame, text="Don't Affect Capital", variable=self.affect_capital_var, value=False, bg=styles.COLOR_BACKGROUND, font=styles.FONT_BODY).pack(side="left", padx=5)
        
        date_entry_frame = tk.Frame(header_container, bg=styles.COLOR_BACKGROUND)
        date_entry_frame.grid(row=0, column=2, sticky="e")
        tk.Label(date_entry_frame, text="Transaction Date", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="right")
        DateEntry(
            date_entry_frame, 
            textvariable=self.transaction_date_var, 
            width=15, 
            date_pattern='dd/mm/y', 
            font=styles.FONT_BODY_BOLD,
            relief="solid",
            borderwidth=1
        ).pack(side="left", padx=5)

        entry_frame = tk.Frame(main_frame, bg=styles.COLOR_SURFACE, highlightbackground="#d5dbdb", highlightthickness=1)
        entry_frame.pack(fill="x", padx=25, pady=10)
        entry_frame.columnconfigure(4, weight=1) 
        
        trans_type_frame = tk.Frame(entry_frame, bg=styles.COLOR_SURFACE)
        trans_type_frame.grid(row=0, column=0, padx=10, pady=(10,0), sticky="w")
        tk.Label(trans_type_frame, text="Transaction Type", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(side="left")
        self.settings_btn = tk.Button(trans_type_frame, text="M", font=styles.FONT_SMALL, bg="#6c757d", fg="white", command=self._open_place_manager, relief="flat")
        self.settings_btn.pack(side="left", padx=5)
        
        tk.Label(entry_frame, text="Search Loan No.", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=1, padx=10, pady=(10,0), sticky="w")
        tk.Label(entry_frame, text="Place Name", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=2, padx=10, pady=(10,0), sticky="w")
        tk.Label(entry_frame, text="Outer No.", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=3, padx=10, pady=(10,0), sticky="w")
        tk.Label(entry_frame, text="Outer Amt (₹)", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=5, padx=10, pady=(10,0), sticky="w")
        tk.Label(entry_frame, text="Interest (₹)", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=6, padx=10, pady=(10,0), sticky="w")
        tk.Label(entry_frame, text="Doc(₹)", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=7, padx=10, pady=(10,0), sticky="w")
        
        trans_options = ["Outer Loan", "Outer Released", "Update Loan", "Transfer Loan"]
        self.trans_type_combo = ttk.Combobox(entry_frame, textvariable=self.transaction_type_var, font=styles.FONT_BODY, values=trans_options, state="readonly", width=14)
        self.trans_type_combo.grid(row=1, column=0, padx=10, pady=(0,10), sticky="w")
        self.trans_type_combo.bind("<<ComboboxSelected>>", self._update_ui_for_transaction_type)

        loan_frame = tk.Frame(entry_frame, bg=styles.COLOR_SURFACE)
        loan_frame.grid(row=1, column=1, padx=10, pady=(0,10), sticky="w")
        self.loan_search_entry = tk.Entry(loan_frame, textvariable=self.loan_search_var, font=styles.FONT_BODY, width=15)
        self.loan_search_entry.pack(side="left"); self.loan_search_entry.bind("<KeyRelease>", self._search_loan_live)
        self.add_loan_btn = tk.Button(loan_frame, text="+", font=styles.FONT_BODY_BOLD, bg="#e0e0e0", relief="flat", command=self._add_loan_to_list)
        self.add_loan_btn.pack(side="left", padx=5)

        self.place_combo = ttk.Combobox(entry_frame, textvariable=self.place_name_var, font=styles.FONT_BODY, width=10)
        self.place_combo.grid(row=1, column=2, padx=10, pady=(0,10), sticky="w")
        self.place_combo.bind("<<ComboboxSelected>>", self._handle_new_place)

        self.outer_loan_no_entry = tk.Entry(entry_frame, textvariable=self.outer_loan_no_var, font=styles.FONT_BODY, width=10)
        self.outer_loan_no_entry.grid(row=1, column=3, padx=10, pady=(0,10), sticky="w")

        tk.Label(entry_frame, text="Added Loan:", font=styles.FONT_SMALL, bg=styles.COLOR_SURFACE).grid(row=0, column=4, padx=10, pady=(10,0), sticky="w")
        self.loan_list_entry = tk.Entry(entry_frame, font=styles.FONT_BODY, width=15, state="readonly")
        self.loan_list_entry.grid(row=1, column=4, padx=10, pady=(0,10), sticky="w")

        self.outer_amount_entry = tk.Entry(entry_frame, textvariable=self.outer_amount_var, font=styles.FONT_BODY, justify="right", width=10)
        self.outer_amount_entry.grid(row=1, column=5, padx=10, pady=(0,10), sticky="w")
        self.interest_entry = tk.Entry(entry_frame, textvariable=self.interest_var, font=styles.FONT_BODY, justify="right", width=10)
        self.interest_entry.grid(row=1, column=6, padx=10, pady=(0,10), sticky="w")
        self.doc_charge_entry = tk.Entry(entry_frame, textvariable=self.doc_charge_var, font=styles.FONT_BODY, justify="right", width=5)
        self.doc_charge_entry.grid(row=1, column=7, padx=10, pady=(0,10), sticky="w")
        
        self.search_feedback_container = tk.Frame(entry_frame, bg=styles.COLOR_SURFACE)
        self.search_feedback_container.grid(row=2, column=1, columnspan=7, padx=10, pady=5, sticky="ew")
        
        self.search_result_frame = tk.Frame(self.search_feedback_container, bg="#fdf6e3", highlightbackground="#cccccc", highlightthickness=1)
        self.search_result_frame.columnconfigure(1, weight=1); self.search_result_frame.columnconfigure(3, weight=1)

        tk.Label(self.search_result_frame, text="Name:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        self.name_label = tk.Label(self.search_result_frame, text="", font=styles.FONT_SMALL, bg="#fdf6e3"); self.name_label.grid(row=0, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.search_result_frame, text="Status:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=0, column=2, sticky="w", padx=5, pady=2)
        self.status_label = tk.Label(self.search_result_frame, text="", font=styles.FONT_SMALL, bg="#fdf6e3"); self.status_label.grid(row=0, column=3, sticky="w", padx=5, pady=2)
        tk.Label(self.search_result_frame, text="Loan Date:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        self.loan_date_label = tk.Label(self.search_result_frame, text="", font=styles.FONT_SMALL, bg="#fdf6e3"); self.loan_date_label.grid(row=1, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.search_result_frame, text="Close Date:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=1, column=2, sticky="w", padx=5, pady=2)
        self.close_date_label = tk.Label(self.search_result_frame, text="", font=styles.FONT_SMALL, bg="#fdf6e3"); self.close_date_label.grid(row=1, column=3, sticky="w", padx=5, pady=2)
        tk.Label(self.search_result_frame, text="Present Amt:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=2, column=0, sticky="w", padx=5, pady=2)
        self.amount_label = tk.Label(self.search_result_frame, text="", font=styles.FONT_SMALL, bg="#fdf6e3"); self.amount_label.grid(row=2, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.search_result_frame, text="Notes:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=3, column=0, sticky="nw", padx=5, pady=2)
        notes_container = tk.Frame(self.search_result_frame, bg="#fdf6e3")
        notes_container.grid(row=3, column=1, columnspan=3, sticky="ew", padx=5, pady=2)
        notes_container.rowconfigure(0, weight=1); notes_container.columnconfigure(0, weight=1)
        self.notes_text = tk.Text(notes_container, font=styles.FONT_SMALL, height=3, width=70, relief="flat", bg="#fdf6e3", wrap="word")
        self.notes_text.grid(row=0, column=0, sticky="nsew")
        notes_scrollbar = ttk.Scrollbar(notes_container, orient="vertical", command=self.notes_text.yview)
        notes_scrollbar.grid(row=0, column=1, sticky="ns")
        self.notes_text.config(yscrollcommand=notes_scrollbar.set)
        
        self.loan_search_status_label = tk.Label(self.search_feedback_container, textvariable=self.loan_search_status_var, font=styles.FONT_SMALL, bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_RED)
        
        self.transfer_frame = tk.Frame(entry_frame, bg=styles.COLOR_SURFACE)
        self.transfer_frame.grid(row=3, column=0, columnspan=8, pady=10, sticky="ew")
        self.transfer_frame.columnconfigure(1, weight=1)
        
        tk.Label(self.transfer_frame, text="Destination Loan No.", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=0, padx=10, pady=5, sticky="w")
        dest_search_entry = tk.Entry(self.transfer_frame, textvariable=self.destination_loan_search_var, font=styles.FONT_BODY, width=20)
        dest_search_entry.grid(row=0, column=1, padx=10, pady=5, sticky="w")
        dest_search_entry.bind("<KeyRelease>", self._search_destination_loan_live)
        
        self.destination_search_result_frame = tk.Frame(self.transfer_frame, bg="#d4efdf", highlightbackground="#cccccc", highlightthickness=1)
        self.destination_search_result_frame.grid(row=1, column=0, columnspan=2, padx=10, pady=5, sticky="ew")
        self.destination_search_result_frame.columnconfigure(1, weight=1)
        self.destination_search_result_frame.columnconfigure(3, weight=1)

        tk.Label(self.destination_search_result_frame, text="Name:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        self.dest_name_label = tk.Label(self.destination_search_result_frame, text="", font=styles.FONT_SMALL, bg="#d4efdf"); self.dest_name_label.grid(row=0, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.destination_search_result_frame, text="Status:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=0, column=2, sticky="w", padx=5, pady=2)
        self.dest_status_label = tk.Label(self.destination_search_result_frame, text="", font=styles.FONT_SMALL, bg="#d4efdf"); self.dest_status_label.grid(row=0, column=3, sticky="w", padx=5, pady=2)
        tk.Label(self.destination_search_result_frame, text="Loan Date:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        self.dest_loan_date_label = tk.Label(self.destination_search_result_frame, text="", font=styles.FONT_SMALL, bg="#d4efdf"); self.dest_loan_date_label.grid(row=1, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.destination_search_result_frame, text="Close Date:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=1, column=2, sticky="w", padx=5, pady=2)
        self.dest_close_date_label = tk.Label(self.destination_search_result_frame, text="", font=styles.FONT_SMALL, bg="#d4efdf"); self.dest_close_date_label.grid(row=1, column=3, sticky="w", padx=5, pady=2)
        tk.Label(self.destination_search_result_frame, text="Present Amt:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=2, column=0, sticky="w", padx=5, pady=2)
        self.dest_amount_label = tk.Label(self.destination_search_result_frame, text="", font=styles.FONT_SMALL, bg="#d4efdf"); self.dest_amount_label.grid(row=2, column=1, sticky="w", padx=5, pady=2)
        tk.Label(self.destination_search_result_frame, text="Notes:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#d4efdf").grid(row=3, column=0, sticky="nw", padx=5, pady=2)
        dest_notes_container = tk.Frame(self.destination_search_result_frame, bg="#d4efdf")
        dest_notes_container.grid(row=3, column=1, columnspan=3, sticky="ew", padx=5, pady=2)
        dest_notes_container.rowconfigure(0, weight=1); dest_notes_container.columnconfigure(0, weight=1)
        self.dest_notes_text = tk.Text(dest_notes_container, font=styles.FONT_SMALL, height=3, width=70, relief="flat", bg="#d4efdf", wrap="word")
        self.dest_notes_text.grid(row=0, column=0, sticky="nsew")
        dest_notes_scrollbar = ttk.Scrollbar(dest_notes_container, orient="vertical", command=self.dest_notes_text.yview)
        dest_notes_scrollbar.grid(row=0, column=1, sticky="ns")
        self.dest_notes_text.config(yscrollcommand=dest_notes_scrollbar.set)

        add_btn_frame = tk.Frame(entry_frame, bg=styles.COLOR_SURFACE); add_btn_frame.grid(row=4, column=0, columnspan=8, pady=10)
        self.action_button = tk.Button(add_btn_frame, textvariable=self.action_button_text_var, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat", command=self._submit_transaction); self.action_button.pack(ipady=5)
        
        released_frame = tk.LabelFrame(main_frame, text="Today's Loans Released (Double-click a row to auto-fill)", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, padx=10, pady=10)
        released_frame.pack(fill="x", padx=25, pady=10)
        released_frame.columnconfigure(0, weight=1)
        
        released_tree_container = tk.Frame(released_frame)
        released_tree_container.grid(row=0, column=0, sticky="nsew") 
        released_tree_container.rowconfigure(0, weight=1)
        released_tree_container.columnconfigure(0, weight=1)
        
        # --- MODIFIED: Added "Copy" to columns ---
        released_cols = ("Copy", "LoanNo", "LoanDate", "OuterLoanDate", "OuterLoanNo", "Status", "PresentAmt", "ClosingAmt", "OuterStatus")
        self.released_tree = ttk.Treeview(released_tree_container, columns=released_cols, show="headings", height=5)
        self.released_tree.grid(row=0, column=0, sticky="nsew")
        
        # --- MODIFIED: Configured the Copy column ---
        self.released_tree.heading("Copy", text="📋")
        self.released_tree.column("Copy", width=40, anchor="center", stretch=False)
        
        self.released_tree.heading("LoanNo", text="Loan No"); self.released_tree.column("LoanNo", width=100)
        self.released_tree.heading("LoanDate", text="Loan Date"); self.released_tree.column("LoanDate", width=100)
        self.released_tree.heading("OuterLoanDate", text="Outer Loan Date"); self.released_tree.column("OuterLoanDate", width=100)
        self.released_tree.heading("OuterLoanNo", text="Outer Loan No"); self.released_tree.column("OuterLoanNo", width=100)
        self.released_tree.heading("Status", text="Loan Status"); self.released_tree.column("Status", width=80, anchor="center")
        self.released_tree.heading("PresentAmt", text="Present Amt"); self.released_tree.column("PresentAmt", width=120, anchor="e")
        self.released_tree.heading("ClosingAmt", text="Closing Amt"); self.released_tree.column("ClosingAmt", width=120, anchor="e")
        self.released_tree.heading("OuterStatus", text="Outer Status"); self.released_tree.column("OuterStatus", width=100, anchor="center")
        
        released_scrollbar = ttk.Scrollbar(released_tree_container, orient="vertical", command=self.released_tree.yview); released_scrollbar.grid(row=0, column=1, sticky="ns"); self.released_tree.configure(yscrollcommand=released_scrollbar.set)
        
        # --- MODIFIED: Bind single click for copy ---
        self.released_tree.bind("<Button-1>", self._on_released_tree_click)
        self.released_tree.bind("<Double-1>", self._autofill_release_data)
        
        self.released_tree.tag_configure('released', foreground='grey')
        summary_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND); summary_frame.pack(fill="x", padx=35, pady=(0, 10)); tk.Label(summary_frame, textvariable=self.loans_given_today_count, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_ACCENT_RED).pack(side="left"); tk.Label(summary_frame, textvariable=self.loans_released_today_count, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_ACCENT_GREEN).pack(side="left", padx=20)
        
        filter_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        filter_frame.pack(fill="x", padx=25, pady=10)
        tk.Label(filter_frame, text="From:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        from_cal = DateEntry(filter_frame, textvariable=self.from_date_var, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        from_cal.pack(side="left", padx=(0, 15))
        from_cal.bind("<<DateEntrySelected>>", self._schedule_filter)
        tk.Label(filter_frame, text="To:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        to_cal = DateEntry(filter_frame, textvariable=self.to_date_var, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        to_cal.pack(side="left", padx=(0, 15))
        to_cal.bind("<<DateEntrySelected>>", self._schedule_filter)
        
        filter_values = ["All", "Outer Loan", "Outer Released", "Transferred"]
        tk.Label(filter_frame, text="Filter Type:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        type_combo = ttk.Combobox(filter_frame, textvariable=self.filter_type_var, values=filter_values, state="readonly", width=15, font=styles.FONT_BODY)
        type_combo.pack(side="left")
        type_combo.bind("<<ComboboxSelected>>", self._schedule_filter)

        tk.Label(filter_frame, text="Filter Place:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        self.place_filter_combo = ttk.Combobox(filter_frame, textvariable=self.filter_place_var, state="readonly", width=15, font=styles.FONT_BODY)
        self.place_filter_combo.pack(side="left")
        self.place_filter_combo.bind("<<ComboboxSelected>>", self._schedule_filter)

        tk.Label(filter_frame, text="Search Outer Loan:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(20, 5))
        outer_search_entry = tk.Entry(filter_frame, textvariable=self.outer_search_var, font=styles.FONT_BODY, width=20)
        outer_search_entry.pack(side="left", padx=(0, 5))
        outer_search_entry.bind("<Return>", self._search_outer_loans)
        tk.Button(filter_frame, text="Search", font=styles.FONT_BODY_BOLD, bg="#6c757d", fg="white", relief="flat", command=self._search_outer_loans).pack(side="left")
        
        tree_container = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        tree_container.pack(fill="both", expand=True, padx=25, pady=(5,0))
        
        tree_cols = ("Copy", "LoanNo", "LoanDate", "OuterLoanDate", "OuterLoanNo", "Place", "Type", "Amount", "LoanStatus", "OuterStatus", "OuterCloseDate")
        self.tree = ttk.Treeview(tree_container, columns=tree_cols, show="headings")
        tree_scrollbar = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scrollbar.set)
        
        self.tree.heading("Copy", text="📋")
        self.tree.column("Copy", width=40, anchor="center", stretch=False)
        self.tree.heading("LoanNo", text="Loan No"); self.tree.column("LoanNo", width=120)
        self.tree.heading("LoanDate", text="Loan Date"); self.tree.column("LoanDate", width=100, anchor="center")
        self.tree.heading("OuterLoanDate", text="Outer Loan Date"); self.tree.column("OuterLoanDate", width=120, anchor="center")
        self.tree.heading("OuterLoanNo", text="Outer Loan No"); self.tree.column("OuterLoanNo", width=120)
        self.tree.heading("Place", text="Place"); self.tree.column("Place", width=120)
        self.tree.heading("Type", text="Transaction Type"); self.tree.column("Type", width=150)
        self.tree.heading("Amount", text="Outer Amount"); self.tree.column("Amount", width=120, anchor="e")
        self.tree.heading("LoanStatus", text="Loan Status"); self.tree.column("LoanStatus", width=100, anchor="center")
        self.tree.heading("OuterStatus", text="Outer Status"); self.tree.column("OuterStatus", width=100, anchor="center")
        self.tree.heading("OuterCloseDate", text="Outer Closing Date")
        self.tree.column("OuterCloseDate", width=120, anchor="center")

        tree_scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Button-1>", self._on_tree_click)
        
        print_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND); print_frame.pack(fill="x", padx=25, pady=(5, 15)); print_button = tk.Button(print_frame, text="Print Report", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", command=self._print_report); print_button.pack(side="right")

        self.outer_loan_no_entry.bind("<Tab>", self._move_focus_to_outer_amount)
        self.action_button.bind("<Tab>", self._move_focus_to_trans_type)
    
    def _log_capital_entry(self, conn, capital_type, amount, description):
        """
        MODIFIED: Logs outer loan related cash movements to the daily transaction log
        for notation only. This does NOT affect the Main Capital Account balance.
        """
        if not self.affect_capital_var.get():
            return

        cursor = conn.cursor()
        current_date = self.transaction_date_var.get()
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        
        cursor.execute(
            "INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
            (current_date, current_time, capital_type, amount, description)
        )

    def _log_outer_capital_entry(self, conn, place_name, capital_type, amount, description):
        if not self.affect_capital_var.get():
            return 
        
        cursor = conn.cursor()
        current_date = self.transaction_date_var.get()
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        
        cursor.execute(
            "INSERT INTO OuterCapitalAccount (transaction_date, transaction_time, place_name, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?, ?)",
            (current_date, current_time, place_name, capital_type, amount, description)
        )

    def _handle_outer_loan(self, conn):
        amount, outer_loan_no, place = self.outer_amount_var.get(), self.outer_loan_no_var.get().strip(), self.place_name_var.get()
        if amount <= 0: raise ValueError("For an Outer Loan, please enter an Amount > 0.")
        if not self.added_loans: raise ValueError("Please add an active internal Loan No.")
        if len(self.added_loans) > 1: raise ValueError("Only one internal Loan No. can be linked to an Outer Loan.")
        if not outer_loan_no: raise ValueError("Outer Loan No. is a mandatory field.")
        if not place or place == "Add New Place...": raise ValueError("Place Name is a mandatory field.")
        
        cursor = conn.cursor()

        # --- FIX: Prevent duplicate Active Outer Loan Numbers ---
        cursor.execute("SELECT 1 FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active' LIMIT 1", (outer_loan_no,))
        if cursor.fetchone():
            raise ValueError(f"Outer Loan No '{outer_loan_no}' is already Active for a different loan.\n\nPlease use a different number or release the existing one first.")
        # --- END FIX ---

        loan_nos_str = ", ".join(self.added_loans)
        current_date = self.transaction_date_var.get()
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        
        desc = f"Outer Loan at {place} for loans: {loan_nos_str}, Outer No: {outer_loan_no}"
        self._log_capital_entry(conn, "Credit", amount, desc)
        self._log_outer_capital_entry(conn, place, "Credit", amount, desc)
        
        cursor.execute("INSERT INTO outer_transactions (transaction_date, transaction_time, place_name, loan_nos, outer_amount, transaction_type, capital_type, outer_loan_no, outer_loan_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", 
                       (current_date, current_time, place, loan_nos_str, amount, "Outer Loan", "Credit", outer_loan_no, 'Active'))
        
        note_to_add = f"PLACE: {place}\nOUTLOAN: ₹{amount:,.2f} (Credit)\nOUTLOAN NO: {outer_loan_no}\nDATE: {current_date}"
        self._update_loan_notes(conn, note_to_add, self.added_loans)
        
    def _handle_outer_released(self, conn):
        amount, interest, doc_charge, outer_loan_no, place = (
            self.outer_amount_var.get(), self.interest_var.get(), self.doc_charge_var.get(),
            self.outer_loan_no_var.get().strip(), self.place_name_var.get()
        )
        
        if amount <= 0: raise ValueError("Outer Amount must be greater than zero.")
        if not self.added_loans: raise ValueError("Please add the Loan No. being released.")
        if not outer_loan_no: raise ValueError("Outer Loan No. must be filled to close a loan.")
        if not place or place == "Add New Place...": raise ValueError("Place Name cannot be empty.")
        
        loan_no_str = ", ".join(self.added_loans)
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active'", (outer_loan_no,))
        if not cursor.fetchone():
            raise ValueError(f"No active Outer Loan found with number '{outer_loan_no}'.")
        
        self._log_capital_entry(conn, "Debit", amount, f"Outer Released ({loan_no_str}, {outer_loan_no})")
        self._log_outer_capital_entry(conn, place, "Debit", amount, f"Outer Released ({loan_no_str}), {self.original_outer_data['outer_loan_no']}")
        
        if interest > 0: 
            self._log_capital_entry(conn, "Debit", interest, f"Outer Released Interest ({loan_no_str}, {outer_loan_no})")
            self._log_outer_capital_entry(conn, place, "Debit", interest, f"Outer Released Interest ({loan_no_str}), {self.original_outer_data['outer_loan_no']}")

        if doc_charge > 0:
            self._log_capital_entry(conn, "Debit", doc_charge, f"Outer Doc Charge ({loan_no_str}, {outer_loan_no})")
            self._log_outer_capital_entry(conn, place, "Debit", doc_charge, f"Outer Doc Charge ({loan_no_str}, {self.original_outer_data['outer_loan_no']})")

        current_date = self.transaction_date_var.get()
        
        cursor.execute("""
            UPDATE outer_transactions 
            SET outer_loan_status = ?, outer_loan_closing_date = ?, interest = ?, doc_charge = ?, transaction_type = ?
            WHERE outer_loan_no = ? AND outer_loan_status = ?
        """, ('Outer Closed', current_date, interest, doc_charge, 'Outer Released', outer_loan_no, 'Active'))

        note_to_add = f"PLACE: {place}\nOUTLOAN CLOSED: ₹{amount:,.2f} (Debit)\nOUTLOAN NO: {outer_loan_no}"
        if interest > 0: note_to_add += f"\nINTEREST: ₹{interest:,.2f}"
        if doc_charge > 0: note_to_add += f"\nDOC CHARGE: ₹{doc_charge:,.2f}"
        note_to_add += f"\nDATE: {current_date}"
        self._update_loan_notes(conn, note_to_add, self.added_loans)
        
        if interest > 0:
            cursor.execute("INSERT INTO interest_log (log_date, log_time, related_form_no, source, amount) VALUES (?, ?, ?, ?, ?)", 
                           (self.transaction_date_var.get(), datetime.datetime.now().strftime("%H:%M:%S"), loan_no_str, "Outer Loan Closure", interest))
            
    def _move_focus_to_outer_amount(self, event):
        """Callback to move focus directly to the outer amount entry."""
        self.outer_amount_entry.focus_set()
        return "break"

    def _move_focus_to_trans_type(self, event):
        """Callback to move focus from the action button back to the transaction type."""
        self.trans_type_combo.focus_set()
        return "break"

    def _handle_transfer_loan(self, conn):
        new_amount, new_place, new_outer_loan_no = self.outer_amount_var.get(), self.place_name_var.get(), self.outer_loan_no_var.get().strip()
        
        if not self.original_outer_data: raise ValueError("No source loan with an active outer loan was found. Please search for the source loan again.")
        if not self.current_destination_loan: raise ValueError("Please search for and select a valid destination loan.")
        if not self.added_loans: raise ValueError("No source loan is specified.")
        if not new_place or new_place == "Add New Place...": raise ValueError("A destination place must be selected.")
        
        source_loan_no, dest_loan_no = self.added_loans[0], self.current_destination_loan
        if source_loan_no == dest_loan_no: raise ValueError("Source and Destination loans cannot be the same.")

        cursor = conn.cursor()

        # Only check for duplicates if the user is changing the outer loan number to a NEW one
        if new_outer_loan_no != str(self.original_outer_data['outer_loan_no']).strip():
            cursor.execute("SELECT 1 FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active' LIMIT 1", (new_outer_loan_no,))
            if cursor.fetchone():
                raise ValueError(f"Outer Loan No '{new_outer_loan_no}' is already Active for another loan.\n\nCannot transfer to this active outer loan number.")
        
        current_date = self.transaction_date_var.get()
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        original_transaction_date = self.original_outer_data['transaction_date']

        cursor.execute(
            "UPDATE outer_transactions SET outer_loan_status = 'Transferred', transaction_type = 'Transferred Loan', outer_loan_closing_date = ? WHERE id = ?", 
            (current_date, self.original_outer_data['id'])
        )
        
        cursor.execute(
            "INSERT INTO outer_transactions (transaction_date, transaction_time, place_name, loan_nos, outer_amount, transaction_type, capital_type, outer_loan_no, outer_loan_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", 
            (original_transaction_date, current_time, new_place, dest_loan_no, new_amount, "Outer Loan", "Credit", new_outer_loan_no, 'Active')
        )
        
        old_amount = self.original_outer_data['outer_amount']
        old_place = self.original_outer_data['place_name']
        
        self._log_outer_capital_entry(conn, old_place, 'Debit', old_amount, f"Transfer Out: {source_loan_no} -> {dest_loan_no} (Outer No: {self.original_outer_data['outer_loan_no']})")
        self._log_outer_capital_entry(conn, new_place, 'Credit', new_amount, f"Transfer In: {source_loan_no} -> {dest_loan_no} (Outer No: {new_outer_loan_no})")

        mention_desc = f"Outer Loan Transfer: {source_loan_no} -> {dest_loan_no}"

        if self.affect_capital_var.get():
            self._log_capital_entry(conn, 'Credit', new_amount, mention_desc)
            self._log_capital_entry(conn, 'Debit', old_amount, mention_desc)

        source_note = f"PLACE: {old_place}\nOUTLOAN TRANSFERRED TO: {dest_loan_no}\nOUTLOAN NO: {self.original_outer_data['outer_loan_no']}\nDATE: {current_date}"
        self._update_loan_notes(conn, source_note, [source_loan_no])
        
        dest_note = f"PLACE: {new_place}\nOUTLOAN TRANSFERRED FROM: {source_loan_no}\nAMOUNT: ₹{new_amount:,.2f}\nOUTLOAN NO: {new_outer_loan_no}\nDATE: {current_date}"
        self._update_loan_notes(conn, dest_note, [dest_loan_no])

    def _handle_update_loan(self, conn):
        new_amount, new_place, new_outer_loan_no = self.outer_amount_var.get(), self.place_name_var.get(), self.outer_loan_no_var.get().strip()
        if not self.original_outer_data: raise ValueError("No active Outer Loan was found. Please search for the loan again.")
        if not self.added_loans: raise ValueError("No internal loan is linked to this transaction.")
        if not new_outer_loan_no or not new_place or new_place == "Add New Place...": raise ValueError("Place Name and Outer Loan No. cannot be empty for an update.")
        
        cursor = conn.cursor()

        # --- FIX: Only check for duplicates if the user is changing the outer loan number to a NEW one ---
        if new_outer_loan_no != str(self.original_outer_data['outer_loan_no']).strip():
            cursor.execute("SELECT 1 FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active' LIMIT 1", (new_outer_loan_no,))
            if cursor.fetchone():
                raise ValueError(f"Outer Loan No '{new_outer_loan_no}' is already Active for another loan.\n\nPlease choose a different number.")
        # --- END FIX ---

        old_amount = self.original_outer_data['outer_amount']
        old_place = self.original_outer_data['place_name']
        
        desc = f"Outer Loan Update for {self.added_loans[0]} (Outer No: {self.original_outer_data['outer_loan_no']})"
        
        if old_place != new_place:
            self._log_outer_capital_entry(conn, old_place, 'Debit', old_amount, f"Update (Move Out): {desc}")
            self._log_outer_capital_entry(conn, new_place, 'Credit', new_amount, f"Update (Move In): {desc}")
        else:
            amount_difference = new_amount - old_amount
            if abs(amount_difference) > 0.01:
                capital_type = 'Credit' if amount_difference > 0 else 'Debit'
                self._log_outer_capital_entry(conn, new_place, capital_type, abs(amount_difference), f"Update (Amount Adj): {desc}")

        net_difference = new_amount - old_amount
        if abs(net_difference) > 0.01:
            main_capital_type = 'Credit' if net_difference > 0 else 'Debit'
            self._log_capital_entry(conn, main_capital_type, abs(net_difference), desc)

        conn.execute("UPDATE outer_transactions SET outer_amount = ?, place_name = ?, outer_loan_no = ? WHERE id = ?", (new_amount, new_place, new_outer_loan_no, self.original_outer_data['id']))
        
        date_str = self.transaction_date_var.get()
        note_to_add = f"PLACE: {new_place}\nOUTLOAN UPDATED: FROM ₹{old_amount:,.2f} TO ₹{new_amount:,.2f}\nOUTLOAN NO: {new_outer_loan_no}\nDATE: {date_str}"
        self._update_loan_notes(conn, note_to_add, self.added_loans)

    def _handle_doc_charge(self, conn):
        amount = self.outer_amount_var.get()
        if amount <= 0: raise ValueError("Please enter a Document Charge amount > 0.")
        
        self._log_capital_entry(conn, "Debit", amount, "Outer Doc Charge")
        self._log_outer_capital_entry(conn, "N/A", "Debit", amount, "Outer Doc Charge")

        cursor = conn.cursor()
        current_date = self.transaction_date_var.get()
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        cursor.execute("INSERT INTO outer_transactions (transaction_date, transaction_time, place_name, loan_nos, outer_amount, transaction_type, capital_type, doc_charge) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (current_date, current_time, "N/A", "N/A", amount, "Outer Doc Charge", "Debit", amount))
    
    def _handle_update_loan(self, conn):
        new_amount, new_place, new_outer_loan_no = self.outer_amount_var.get(), self.place_name_var.get(), self.outer_loan_no_var.get().strip()
        if not self.original_outer_data: raise ValueError("No active Outer Loan was found. Please search for the loan again.")
        if not self.added_loans: raise ValueError("No internal loan is linked to this transaction.")
        if not new_outer_loan_no or not new_place or new_place == "Add New Place...": raise ValueError("Place Name and Outer Loan No. cannot be empty for an update.")
        
        cursor = conn.cursor()

        # --- FIX: Only check for duplicates if the user is changing the outer loan number to a NEW one ---
        if new_outer_loan_no != str(self.original_outer_data['outer_loan_no']).strip():
            cursor.execute("SELECT 1 FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active' LIMIT 1", (new_outer_loan_no,))
            if cursor.fetchone():
                raise ValueError(f"Outer Loan No '{new_outer_loan_no}' is already Active for another loan.\n\nPlease choose a different number.")
        # --- END FIX ---

        old_amount = self.original_outer_data['outer_amount']
        old_place = self.original_outer_data['place_name']
        
        desc = f"Outer Loan Update for {self.added_loans[0]} (Outer No: {self.original_outer_data['outer_loan_no']})"
        
        if old_place != new_place:
            self._log_outer_capital_entry(conn, old_place, 'Debit', old_amount, f"Update (Move Out): {desc}")
            self._log_outer_capital_entry(conn, new_place, 'Credit', new_amount, f"Update (Move In): {desc}")
        else:
            amount_difference = new_amount - old_amount
            if abs(amount_difference) > 0.01:
                capital_type = 'Credit' if amount_difference > 0 else 'Debit'
                self._log_outer_capital_entry(conn, new_place, capital_type, abs(amount_difference), f"Update (Amount Adj): {desc}")

        net_difference = new_amount - old_amount
        if abs(net_difference) > 0.01:
            main_capital_type = 'Credit' if net_difference > 0 else 'Debit'
            self._log_capital_entry(conn, main_capital_type, abs(net_difference), desc)

        conn.execute("UPDATE outer_transactions SET outer_amount = ?, place_name = ?, outer_loan_no = ? WHERE id = ?", (new_amount, new_place, new_outer_loan_no, self.original_outer_data['id']))
        
        date_str = self.transaction_date_var.get()
        note_to_add = f"PLACE: {new_place}\nOUTLOAN UPDATED: FROM ₹{old_amount:,.2f} TO ₹{new_amount:,.2f}\nOUTLOAN NO: {new_outer_loan_no}\nDATE: {date_str}"
        self._update_loan_notes(conn, note_to_add, self.added_loans)

    def _on_tree_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        column_id = self.tree.identify_column(event.x)
        if column_id == "#1":
            item_id = self.tree.identify_row(event.y)
            if item_id:
                loan_nos = self.tree.item(item_id, "values")[1] 
                self.clipboard_clear(); self.clipboard_append(loan_nos)
                messagebox.showinfo("Copied", f"Loan number '{loan_nos}' copied to clipboard.", parent=self)

    def _schedule_filter(self, event=None):
        if self._after_id: self.after_cancel(self._after_id)
        self._after_id = self.after(400, self._load_transactions)
        
    def _update_ui_for_transaction_type(self, event=None):
        trans_type = self.transaction_type_var.get()
        self.transfer_frame.grid_remove()

        self.doc_charge_entry.config(state="disabled")
        self.doc_charge_var.set(0.0)

        if trans_type == "Outer Loan":
            self.action_button_text_var.set("Add Outer Loan (CTRL+Z)")
            self.interest_entry.config(state="disabled"); self.interest_var.set(0.0)
            self.outer_amount_entry.config(state="normal"); self.place_combo.config(state="normal"); self.outer_loan_no_entry.config(state="normal")
        
        elif trans_type == "Outer Released":
            self.action_button_text_var.set("Close Outer Loan (CTRL+Z)")
            self.interest_entry.config(state="normal")
            self.doc_charge_entry.config(state="normal")
            self.outer_amount_entry.config(state="normal")
            self.place_combo.config(state="readonly"); self.outer_loan_no_entry.config(state="readonly")

        elif trans_type == "Update Loan":
            self.action_button_text_var.set("UPDATE LOAN (CTRL+Z)")
            self.interest_entry.config(state="disabled"); self.interest_var.set(0.0)
            self.outer_amount_entry.config(state="normal"); self.place_combo.config(state="normal"); self.outer_loan_no_entry.config(state="normal")
        
        elif trans_type == "Transfer Loan":
            self.action_button_text_var.set("TRANSFER LOAN (CTRL+Z)")
            self.transfer_frame.grid()
            self.interest_entry.config(state="disabled"); self.interest_var.set(0.0)
            self.outer_amount_entry.config(state="normal"); self.place_combo.config(state="normal"); self.outer_loan_no_entry.config(state="normal")

        elif trans_type == "Outer Doc Charge":
            self.action_button_text_var.set("ADD DOC CHARGE")
            self.interest_entry.config(state="disabled"); self.interest_var.set(0.0)
            self.outer_amount_entry.config(state="normal")
            self.place_combo.config(state="disabled"); self.outer_loan_no_entry.config(state="disabled")

        if self.loan_search_var.get().strip():
            self._search_loan_live()

    def _handle_shortcut_submit(self, event=None):
        if self.action_button.cget('state') == 'normal':
            self._submit_transaction()
        return "break"

    def _load_transactions(self, search_term=None, search_by=None):
        for i in self.tree.get_children(): self.tree.delete(i)
        from_date_str, to_date_str, filter_type = self.from_date_var.get(), self.to_date_var.get(), self.filter_type_var.get()
        filter_place = self.filter_place_var.get()
        try:
            conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; cursor = conn.cursor()
            base_query = "SELECT * FROM outer_transactions"; where_clauses = []; params = []
            if search_term and search_by:
                where_clauses.append(f"(loan_nos LIKE ? OR outer_loan_no LIKE ?)")
                params.extend([f"%{search_term}%", f"%{search_term}%"])
            else:
                from_sql_date = datetime.datetime.strptime(from_date_str, "%d/%m/%Y").strftime("%Y%m%d")
                to_sql_date = datetime.datetime.strptime(to_date_str, "%d/%m/%Y").strftime("%Y%m%d")
                date_clause = "(substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) BETWEEN ? AND ?"
                where_clauses.append(date_clause); params.extend([from_sql_date, to_sql_date])
                if filter_type == "Outer Loan": where_clauses.append("outer_loan_status = ?"); params.append("Active")
                elif filter_type == "Outer Released": where_clauses.append("transaction_type = ?"); params.append("Outer Released")
                elif filter_type == "Transferred": where_clauses.append("outer_loan_status = ?"); params.append("Transferred")
                if filter_place != "All": where_clauses.append("place_name = ?"); params.append(filter_place)
            if where_clauses: base_query += " WHERE " + " AND ".join(where_clauses)
            base_query += " ORDER BY id DESC"; cursor.execute(base_query, params); rows = cursor.fetchall()
            all_loan_nos = set()
            for row in rows:
                loan_nos_list = [no.strip() for no in row['loan_nos'].split(',') if no.strip()]
                all_loan_nos.update(loan_nos_list)
            loan_details_map = self._get_multiple_loan_details(conn, list(all_loan_nos))
            for row in rows:
                loan_nos_str = row['loan_nos']; first_loan_no = loan_nos_str.split(',')[0].strip() if loan_nos_str else None
                loan_date = "N/A"; loan_status = "N/A"
                if first_loan_no and first_loan_no in loan_details_map:
                    loan_date = loan_details_map[first_loan_no]['loan_date']; loan_status = loan_details_map[first_loan_no]['status']
                amount_str = f"₹{row['outer_amount']:,.2f}"
                self.tree.insert("", "end", values=("📋", loan_nos_str, loan_date, row['transaction_date'], row['outer_loan_no'], row['place_name'], row['transaction_type'], amount_str, loan_status, row['outer_loan_status'], row['outer_loan_closing_date'] or "" ))
            conn.close()
        except (sqlite3.Error, ValueError) as e: messagebox.showerror("Database Error", f"Could not load transactions: {e}")

    def _search_outer_loans(self, event=None):
        search_term = self.outer_search_var.get().strip()
        if not search_term: self._schedule_filter(); return
        self._load_transactions(search_term=search_term, search_by="loan_no")

    def _get_multiple_loan_details(self, conn, loan_nos):
        if not loan_nos: return {}
        details_map = {}; placeholders = ','.join('?' for _ in loan_nos)
        base_query = "SELECT form_no, loan_date, status FROM {table} WHERE form_no IN ({placeholders})"
        loan_tables = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
        for table in loan_tables:
            query = base_query.format(table=table, placeholders=placeholders)
            try:
                cursor = conn.cursor()
                cursor.execute(query, loan_nos)
                for row in cursor.fetchall():
                    details_map[row['form_no']] = {'loan_date': row['loan_date'], 'status': row['status']}
            except sqlite3.Error as e: print(f"Error querying {table}: {e}")
        return details_map
        
    # --- MODIFIED: Renamed function and logic updated to use selected date ---
    def _load_todays_released_loans(self):
        for i in self.released_tree.get_children(): self.released_tree.delete(i)
        
        today_str = datetime.date.today().strftime("%d/%m/%Y")
        
        try:
            conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; cursor = conn.cursor()
            all_closed_loans = []
            loan_tables = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
            for table in loan_tables:
                cursor.execute(f"SELECT form_no, loan_date, closing_date, status, present_amount, close_total_in_amount FROM {table} WHERE status IN ('Closed', 'Sold') AND closing_date = ?", (today_str,))
                all_closed_loans.extend(cursor.fetchall())

            for loan in all_closed_loans:
                cursor.execute("SELECT place_name, transaction_date, outer_loan_no, outer_loan_status, outer_loan_closing_date FROM outer_transactions WHERE loan_nos LIKE ? ORDER BY id DESC LIMIT 1", (f"%{loan['form_no']}%",))
                outer_loan_record = cursor.fetchone()

                if outer_loan_record:
                    is_active = outer_loan_record['outer_loan_status'] == 'Active'
                    was_processed_today = outer_loan_record['outer_loan_closing_date'] == today_str
                    
                    if is_active or was_processed_today:
                        # --- FIX: Check status string directly for graying out ---
                        outer_status = outer_loan_record['outer_loan_status']
                        
                        # If status is NOT 'Active' (e.g., 'Outer Closed', 'Transferred'), apply gray tag
                        tags = ('released',) if outer_status != 'Active' else ()
                        
                        self.released_tree.insert("", "end", values=(
                            "📋",
                            loan['form_no'], 
                            loan['loan_date'], 
                            outer_loan_record['transaction_date'], 
                            outer_loan_record['outer_loan_no'], 
                            loan['status'], 
                            f"₹{loan['present_amount']:,.2f}", 
                            f"₹{loan['close_total_in_amount']:,.2f}", 
                            outer_status
                        ), tags=tags)
            conn.close()
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to load today's released loans: {e}")

    def _on_released_tree_click(self, event):
        """Handles click on the copy icon in the released tree."""
        region = self.released_tree.identify_region(event.x, event.y)
        if region != "cell": return
        
        column_id = self.released_tree.identify_column(event.x)
        # The Copy column is the first one, which usually has ID "#1"
        if column_id == "#1":
            item_id = self.released_tree.identify_row(event.y)
            if item_id:
                # The Loan No is now at index 1 because index 0 is the clipboard icon
                loan_no = self.released_tree.item(item_id, "values")[1] 
                self.clipboard_clear()
                self.clipboard_append(loan_no)
                messagebox.showinfo("Copied", f"Loan number '{loan_no}' copied to clipboard.", parent=self)
        
        # We don't return "break" here so the Double-Click event (for auto-fill) 
        # can still trigger if the user clicks other columns.

    def _autofill_release_data(self, event):
        item_id = self.released_tree.identify_row(event.y)
        if not item_id: return
        
        # Check if already released
        if 'released' in self.released_tree.item(item_id, 'tags'):
            messagebox.showinfo("Already Processed", "This loan has already been marked as Outer Released.")
            return

        loan_details = self.released_tree.item(item_id, 'values')
        
        # --- FIXED INDICES (Shifted by +1 due to Copy column) ---
        # Index 0 is "Copy" (Clipboard symbol)
        # Index 1 is LoanNo
        # Index 4 is OuterLoanNo
        # Index 8 is OuterStatus
        
        outer_loan_status = loan_details[8]  # Changed from 7 to 8
        
        if outer_loan_status != 'Active': 
            messagebox.showwarning("Cannot Auto-fill", f"This loan cannot be auto-filled for release because its outer status is '{outer_loan_status}', not 'Active'.")
            return
            
        loan_no = loan_details[1]       # Changed from 0 to 1
        outer_loan_no = loan_details[4] # Changed from 3 to 4
        
        # --- Logic continues as before ---
        self.added_loans.clear()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row 
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM outer_transactions WHERE outer_loan_no = ? AND outer_loan_status = 'Active' ORDER BY id DESC LIMIT 1", (outer_loan_no,))
                original_loan_row = cursor.fetchone()
                
                if original_loan_row: 
                    self.original_outer_data = dict(original_loan_row) 
                    self.outer_amount_var.set(self.original_outer_data['outer_amount'])
                    self.place_name_var.set(self.original_outer_data['place_name'])
                else: 
                    self.original_outer_data = None 
                    self.outer_amount_var.set(0.0)
                    self.place_name_var.set("")
        except sqlite3.Error: 
            self.original_outer_data = None
            self.outer_amount_var.set(0.0)
            self.place_name_var.set("")
            
        self.outer_loan_no_var.set(outer_loan_no)
        self.interest_var.set(0.0)
        self.doc_charge_var.set(0.0)
        self.transaction_type_var.set("Outer Released")
        
        self.added_loans.append(loan_no)
        self.loan_list_entry.config(state="normal")
        self.loan_list_entry.delete(0, tk.END)
        self.loan_list_entry.insert(0, ", ".join(self.added_loans))
        self.loan_list_entry.config(state="readonly")
        
        self._display_loan_details(loan_no)
        self._update_ui_for_transaction_type()
        
        messagebox.showinfo("Auto-filled", f"Form set for loan {loan_no}.\nPlease enter the Interest and Doc Charge values.")
        self._calculate_auto_interest_and_doc_charge()
        
    def _print_report(self):
        if not self.tree.get_children(): messagebox.showinfo("Print Report", "There is nothing to print."); return
        from_date, to_date = self.from_date_var.get(), self.to_date_var.get()
        html = f"""<!DOCTYPE html><html><head><title>Outer Loan Report</title><style>@page {{ size: A4 landscape; margin: 1cm; }} body {{ font-family: Arial, sans-serif; font-size: 9pt; }} .header {{ text-align: center; margin-bottom: 20px; }} .header h1 {{ margin: 0; color: #2c3e50; font-size: 18pt; }} .header p {{ margin: 2px; font-size: 10pt; color: #555; }} .timestamp {{ text-align: left; font-size: 8pt; color: #777; }} table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }} th, td {{ border: 1px solid #cccccc; text-align: left; padding: 5px; }} thead {{ background-color: #e8e8e8; font-weight: bold; }} tr:nth-child(even) {{ background-color: #f7f7f7; }} .amount {{ text-align: right; }}</style></head><body><div class="header"><h1>Outer Loan & Released Report</h1><p>Period: {from_date} to {to_date}</p></div><p class="timestamp">Printed on: {datetime.datetime.now().strftime('%d/%m/%Y %I:%M:%S %p')}</p><table><thead><tr><th>Loan No</th><th>Loan Date</th><th>Outer Loan Date</th><th>Outer Loan No</th><th>Place</th><th>Transaction Type</th><th class="amount">Outer Amount</th><th>Loan Status</th><th>Outer Status</th><th>Outer Closing Date</th></tr></thead><tbody>"""
        for item_id in self.tree.get_children():
            values = self.tree.item(item_id, 'values')
            if not values: continue
            _, loan_no, loan_date, outer_date, outer_no, place, trans_type, amount, loan_status, outer_status, outer_close_date = values
            html += f"""<tr><td>{loan_no}</td><td>{loan_date}</td><td>{outer_date}</td><td>{outer_no}</td><td>{place}</td><td>{trans_type}</td><td class="amount">{amount}</td><td>{loan_status}</td><td>{outer_status}</td><td>{outer_close_date}</td></tr>"""
        html += """</tbody></table></body></html>"""
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f: f.write(html); file_path = f.name
            webbrowser.open(f'file://{os.path.realpath(file_path)}')
        except Exception as e: messagebox.showerror("Error", f"Could not open print preview: {e}")

    def _get_loan_details(self, conn, loan_no):
        cursor = conn.cursor(); tables = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
        for table in tables:
            cursor.execute(f"SELECT * FROM {table} WHERE form_no = ?", (loan_no,)); result = cursor.fetchone()
            if result: 
                self.current_loan_details = dict(result) 
                return dict(result)
        self.current_loan_details = None 
        return None

    def _display_loan_details(self, loan_no, is_destination=False):
        conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; result = self._get_loan_details(conn, loan_no); conn.close()
        if is_destination:
            if result:
                self.dest_name_label.config(text=result['name']); self.dest_status_label.config(text=result['status']); self.dest_loan_date_label.config(text=result['loan_date']); self.dest_close_date_label.config(text=result['closing_date'] or "N/A"); self.dest_amount_label.config(text=f"₹{result['present_amount']:,.2f}")
                self.dest_notes_text.config(state="normal"); self.dest_notes_text.delete("1.0", tk.END); self.dest_notes_text.insert("1.0", result['notes'] or "No notes."); self.dest_notes_text.config(state="disabled")
                self.destination_search_result_frame.grid(); return True
            else:
                for label in [self.dest_name_label, self.dest_status_label, self.dest_loan_date_label, self.dest_close_date_label, self.dest_amount_label]: label.config(text="N/A")
                self.dest_notes_text.config(state="normal"); self.dest_notes_text.delete("1.0", tk.END); self.dest_notes_text.config(state="disabled"); self.destination_search_result_frame.grid(); return False
        else:
            if result:
                self.loan_search_status_label.pack_forget(); self.search_result_frame.pack(fill="x", pady=5)
                self.name_label.config(text=result['name']); self.status_label.config(text=result['status']); self.loan_date_label.config(text=result['loan_date']); self.close_date_label.config(text=result['closing_date'] or "N/A"); self.amount_label.config(text=f"₹{result['present_amount']:,.2f}")
                self.notes_text.config(state="normal"); self.notes_text.delete("1.0", tk.END); self.notes_text.insert("1.0", result['notes'] or "No notes."); self.notes_text.config(state="disabled"); return True
            else:
                self.search_result_frame.pack_forget(); self.loan_search_status_var.set("No loan found."); self.loan_search_status_label.pack(); return False
            
    def _is_loan_in_active_outer_loan(self, conn, loan_no):
        if not loan_no: return False
        cursor = conn.cursor()
        query = "SELECT 1 FROM outer_transactions WHERE loan_nos LIKE ? AND outer_loan_status = 'Active' LIMIT 1"
        cursor.execute(query, (f'%{loan_no}%',))
        return cursor.fetchone() is not None
    
    def _search_loan_live(self, event=None):
        form_no = self.loan_search_var.get().strip().upper()
        transaction_type = self.transaction_type_var.get()

        self.loan_search_status_var.set("")
        self.loan_search_status_label.pack_forget()
        self.add_loan_btn.config(state="normal")
        self.action_button.config(state="normal") 

        if not form_no:
            self.search_result_frame.pack_forget()
            self.current_searched_loan = None
            return

        self.original_outer_data = None
        
        if self._display_loan_details(form_no):
            self.current_searched_loan = form_no
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                    
                    cursor.execute(
                        "SELECT * FROM outer_transactions WHERE loan_nos LIKE ? AND outer_loan_status = 'Active' ORDER BY id DESC LIMIT 1",
                        (f'%{form_no}%',)
                    )
                    outer_loan_record = cursor.fetchone()

                    if outer_loan_record:
                        self.original_outer_data = dict(outer_loan_record)
                        self.place_name_var.set(self.original_outer_data['place_name'])
                        self.outer_amount_var.set(self.original_outer_data['outer_amount'])
                        self.outer_loan_no_var.set(self.original_outer_data['outer_loan_no'])

                        # --- ADD THIS IF-STATEMENT ---
                        if transaction_type == "Outer Released":
                            self._calculate_auto_interest_and_doc_charge()
                        # --- END ADDED ---

                        if transaction_type == "Outer Loan":
                            self.loan_search_status_var.set(f"'{form_no}' is already in an Active outer loan.")
                            self.loan_search_status_label.pack()
                            self.add_loan_btn.config(state="disabled")
                            self.action_button.config(state="disabled")
                    else:
                        self.original_outer_data = None
                        if transaction_type not in ["Outer Released", "Update Loan", "Transfer Loan"]:
                             self.place_name_var.set(self.place_names[0] if self.place_names else "")
                             self.outer_amount_var.set(0.0)
                             self.outer_loan_no_var.set("")

                        if transaction_type in ["Outer Released", "Update Loan", "Transfer Loan"]:
                            self.loan_search_status_var.set(f"'{form_no}' is not part of any Active outer loan.")
                            self.loan_search_status_label.pack()
                            self.action_button.config(state="disabled")

            except sqlite3.Error as e: messagebox.showerror("Database Error", f"An error occurred while checking the loan status: {e}")
        else:
            self.current_searched_loan = None

    def _search_destination_loan_live(self, event=None):
        form_no = self.destination_loan_search_var.get().strip().upper()
        self.action_button.config(state="normal")
        self.dest_status_label.config(fg="black")

        if not form_no:
            self.destination_search_result_frame.grid_remove()
            self.current_destination_loan = None
            return

        if self._display_loan_details(form_no, is_destination=True):
            self.current_destination_loan = form_no
            destination_loan_data = self.current_loan_details

            if destination_loan_data and destination_loan_data.get('status') == 'Closed':
                self.dest_status_label.config(text="CLOSED", fg="red")
                self.action_button.config(state="disabled")
                return 

            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    if self._is_loan_in_active_outer_loan(conn, form_no):
                        self.dest_status_label.config(text="IN ACTIVE OUTER LOAN", fg="red")
                        self.action_button.config(state="disabled")
            except sqlite3.Error as e:
                print(f"DB Error on destination search check: {e}")
        else:
            self.current_destination_loan = None
    
    # File: pages/outer_loan_page.py
# Inside class OuterLoanPage:

    def _load_place_names(self):
        """
        MODIFIED:
        - Loads place names from 'outer_loan_places' for dropdowns.
        - Loads all rates from 'outer_loan_rates' into self.places_data.
        - self.places_data is now a dict: 
          {'PlaceName': [{'date_obj': date, 'ir': 0.02, 'dr': 0.001}, ...]}
        - The list for each place is sorted by date DESCENDING.
        """
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # 1. Load unique place names for dropdowns
            cursor.execute("SELECT place_name FROM outer_loan_places ORDER BY place_name ASC")
            self.place_names = [row['place_name'] for row in cursor.fetchall()]

            # 2. Load all rates and organize them
            self.places_data.clear()
            cursor.execute("SELECT place_name, effective_date, interest_rate, doc_charge_rate FROM outer_loan_rates")
            all_rates = cursor.fetchall()
            
            conn.close()

            temp_data = {}
            for row in all_rates:
                try:
                    date_obj = datetime.datetime.strptime(row['effective_date'], "%d/%m/%Y").date()
                    rate_info = {
                        'date_str': row['effective_date'],
                        'date_obj': date_obj,
                        'interest_rate': row['interest_rate'],
                        'doc_charge_rate': row['doc_charge_rate']
                    }
                    # Add this rate_info to the list for its place
                    temp_data.setdefault(row['place_name'], []).append(rate_info)
                except ValueError:
                    print(f"Skipping rate for {row['place_name']} due to invalid date: {row['effective_date']}")

            # 3. Sort the rates list for each place by date, descending
            self.places_data = {}
            for place_name, rates_list in temp_data.items():
                rates_list.sort(key=lambda x: x['date_obj'], reverse=True)
                self.places_data[place_name] = rates_list

        except sqlite3.Error as e: 
            self.place_names = []
            self.places_data = {}
            messagebox.showerror("Database Error", f"Could not load place names and rates: {e}")
        
        # 4. Update the UI dropdowns
        all_places_with_add = self.place_names + ["Add New Place..."]
        self.place_combo['values'] = all_places_with_add
        if self.place_names: 
            self.place_name_var.set(self.place_names[0])
            
        if hasattr(self, 'place_filter_combo'): 
            self.place_filter_combo['values'] = ["All"] + self.place_names

    def _handle_new_place(self, event):
        if self.place_name_var.get() == "Add New Place...":
            self._open_place_manager()
            if self.place_names: self.place_name_var.set(self.place_names[0])
            else: self.place_name_var.set("")

    # File: pages/outer_loan_page.py
# Inside class OuterLoanPage:

    def _open_place_manager(self):
        """
        MODIFIED:
        - Creates a new master-detail window to manage places and their rates.
        - Left side: Listbox of Places (from outer_loan_places).
        - Right side: Treeview of Rates for the selected place (from outer_loan_rates).
        """
        manager_win = tk.Toplevel(self)
        manager_win.title("Manage Places & Rates")
        manager_win.geometry("750x450")
        manager_win.transient(self)
        manager_win.grab_set()

        tk.Label(manager_win, text="Manage Outer Loan Places & Rates", font=styles.FONT_HEADER).pack(pady=10)
        
        main_pane = tk.PanedWindow(manager_win, orient=tk.HORIZONTAL, sashrelief=tk.RAISED, bg=styles.COLOR_BACKGROUND)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # --- Left Frame (Places) ---
        place_frame = tk.LabelFrame(main_pane, text="Places", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, padx=5, pady=5)
        place_frame.columnconfigure(0, weight=1)
        place_frame.rowconfigure(0, weight=1)
        main_pane.add(place_frame, width=250)

        place_list_frame = tk.Frame(place_frame)
        place_list_frame.grid(row=0, column=0, columnspan=2, sticky='nsew')
        place_list_frame.columnconfigure(0, weight=1)
        place_list_frame.rowconfigure(0, weight=1)
        
        place_scrollbar = ttk.Scrollbar(place_list_frame, orient=tk.VERTICAL)
        place_listbox = tk.Listbox(place_list_frame, yscrollcommand=place_scrollbar.set, exportselection=False, font=styles.FONT_BODY, height=15)
        place_scrollbar.config(command=place_listbox.yview)
        place_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        place_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # --- Right Frame (Rates) ---
        rates_frame = tk.LabelFrame(main_pane, text="Rates for Selected Place", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, padx=5, pady=5)
        rates_frame.columnconfigure(0, weight=1)
        rates_frame.rowconfigure(0, weight=1)
        main_pane.add(rates_frame)

        tree_frame = ttk.Frame(rates_frame)
        tree_frame.grid(row=0, column=0, columnspan=3, sticky='nsew', padx=5, pady=5)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        
        tree = ttk.Treeview(tree_frame, columns=("Date", "Interest", "DocCharge", "ID"), show="headings", displaycolumns=("Date", "Interest", "DocCharge"))
        tree.heading("Date", text="Effective Date")
        tree.column("Date", width=120, anchor="center")
        tree.heading("Interest", text="Interest Rate")
        tree.column("Interest", width=120, anchor="e")
        tree.heading("DocCharge", text="Doc Charge Rate")
        tree.column("DocCharge", width=150, anchor="e")
        
        tree_scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.config(yscrollcommand=tree_scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        tree_scrollbar.pack(side="right", fill="y")
        
        # --- Functions ---
        def populate_places_list():
            place_listbox.delete(0, tk.END)
            for place in self.place_names:
                place_listbox.insert(tk.END, place)

        def populate_rates_tree(place_name=None):
            tree.delete(*tree.get_children())
            if place_name and place_name in self.places_data:
                # Sort by date_obj ascending for display
                sorted_rates = sorted(self.places_data[place_name], key=lambda x: x['date_obj'])
                
                for rate in sorted_rates:
                    # Load the ID from the DB to allow editing
                    conn = sqlite3.connect(styles.DB_PATH)
                    cursor = conn.cursor()
                    cursor.execute("SELECT id FROM outer_loan_rates WHERE place_name = ? AND effective_date = ?", (place_name, rate['date_str']))
                    rate_id_row = cursor.fetchone()
                    conn.close()
                    rate_id = rate_id_row[0] if rate_id_row else None
                    
                    if rate_id:
                        interest_pct = f"{rate['interest_rate'] * 100.0:.2f} %"
                        doc_charge_pct = f"{rate['doc_charge_rate'] * 100.0:.3f} %"
                        tree.insert("", "end", values=(rate['date_str'], interest_pct, doc_charge_pct, rate_id))

        def on_place_select(event):
            selected_indices = place_listbox.curselection()
            if selected_indices:
                selected_place = place_listbox.get(selected_indices[0])
                rates_frame.config(text=f"Rates for {selected_place}")
                populate_rates_tree(selected_place)
            else:
                rates_frame.config(text="Rates for Selected Place")
                populate_rates_tree(None)
        
        place_listbox.bind('<<ListboxSelect>>', on_place_select)

        def refresh_all_data():
            """Reloads all data on main page and in this dialog."""
            self._load_place_names() # Reload data on main page
            populate_places_list()
            on_place_select(None)
            
        def add_place():
            place_name = simpledialog.askstring("Add New Place", "Enter the name for the new place:", parent=manager_win)
            if place_name:
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("INSERT OR IGNORE INTO outer_loan_places (place_name) VALUES (?)", (place_name,))
                    refresh_all_data()
                except sqlite3.Error as e:
                    messagebox.showerror("Database Error", f"Could not add place: {e}", parent=manager_win)

        def delete_place():
            selected_indices = place_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("No Selection", "Please select a place to delete.", parent=manager_win)
                return
            
            place_to_delete = place_listbox.get(selected_indices[0])
            if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete '{place_to_delete}'?\n\nThis will delete the place AND all associated rates.", parent=manager_win):
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        # FOREIGN KEY ON DELETE CASCADE should handle deleting rates
                        conn.execute("DELETE FROM outer_loan_places WHERE place_name = ?", (place_to_delete,))
                    refresh_all_data()
                except sqlite3.Error as e:
                    messagebox.showerror("Database Error", f"Could not delete place: {e}", parent=manager_win)

        def add_rate():
            selected_indices = place_listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("No Selection", "Please select a place first to add a rate to it.", parent=manager_win)
                return
            place_name = place_listbox.get(selected_indices[0])
            self._open_add_edit_rate_dialog(manager_win, refresh_all_data, place_name)

        def edit_rate():
            selected_item = tree.selection()
            if not selected_item:
                messagebox.showwarning("No Selection", "Please select a rate to edit.", parent=manager_win)
                return
            
            selected_indices = place_listbox.curselection()
            if not selected_indices:
                return # Should not happen if a rate is selected
            place_name = place_listbox.get(selected_indices[0])

            item_values = tree.item(selected_item[0], 'values')
            rate_id = item_values[3]
            self._open_add_edit_rate_dialog(manager_win, refresh_all_data, place_name, is_edit=True, rate_id=rate_id)

        def delete_rate():
            selected_item = tree.selection()
            if not selected_item:
                messagebox.showwarning("No Selection", "Please select a rate to delete.", parent=manager_win)
                return
            
            item_values = tree.item(selected_item[0], 'values')
            rate_id = item_values[3]
            date_str = item_values[0]

            if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete the rate for {date_str}?", parent=manager_win):
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM outer_loan_rates WHERE id = ?", (rate_id,))
                    refresh_all_data()
                except sqlite3.Error as e:
                    messagebox.showerror("Database Error", f"Could not delete rate: {e}", parent=manager_win)

        # --- Buttons ---
        place_btn_frame = tk.Frame(place_frame, bg=styles.COLOR_BACKGROUND)
        place_btn_frame.grid(row=1, column=0, columnspan=2, pady=(5,0))
        tk.Button(place_btn_frame, text="Add Place", command=add_place, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=10)
        tk.Button(place_btn_frame, text="Delete Place", command=delete_place, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=10)
        
        rate_btn_frame = tk.Frame(rates_frame, bg=styles.COLOR_BACKGROUND)
        rate_btn_frame.grid(row=1, column=0, columnspan=3, pady=(5,0))
        tk.Button(rate_btn_frame, text="Add Rate", command=add_rate, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=10)
        tk.Button(rate_btn_frame, text="Edit Rate", command=edit_rate, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white").pack(side="left", padx=10)
        tk.Button(rate_btn_frame, text="Delete Rate", command=delete_rate, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=10)
        
        populate_places_list()
        manager_win.wait_window()

    def _open_add_edit_rate_dialog(self, parent, refresh_callback, place_name, is_edit=False, rate_id=None):
        """A helper dialog to add or edit a rate entry for a specific place."""
        
        dialog = tk.Toplevel(parent)
        title = f"Edit Rate for {place_name}" if is_edit else f"Add New Rate for {place_name}"
        dialog.title(title)
        dialog.geometry("400x300")
        dialog.transient(parent)
        dialog.grab_set()

        date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        interest_var = tk.DoubleVar()
        doc_charge_var = tk.DoubleVar()

        if is_edit and rate_id:
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    cursor.execute("SELECT effective_date, interest_rate, doc_charge_rate FROM outer_loan_rates WHERE id = ?", (rate_id,))
                    data = cursor.fetchone()
                    
                    if data:
                        date_var.set(data['effective_date'])
                        interest_var.set(data['interest_rate'] * 100.0)
                        doc_charge_var.set(data['doc_charge_rate'] * 100.0)
                    else:
                        messagebox.showerror("Error", "Could not find rate to edit.", parent=dialog)
                        dialog.destroy()
                        return
            except sqlite3.Error as e:
                messagebox.showerror("Error", f"Could not load rate: {e}", parent=dialog)
                dialog.destroy()
                return
        else:
            interest_var.set(2.0)
            doc_charge_var.set(0.1)

        frame = tk.Frame(dialog, padx=20, pady=10)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        tk.Label(frame, text="Effective Date:").grid(row=0, column=0, sticky="w", pady=5)
        DateEntry(
            frame, 
            textvariable=date_var, 
            width=15, 
            date_pattern='dd/mm/y', 
            font=styles.FONT_BODY,
            relief="solid",
            borderwidth=1
        ).grid(row=0, column=1, sticky="ew", pady=5)
        
        tk.Label(frame, text="Interest Rate (%):").grid(row=1, column=0, sticky="w", pady=5)
        tk.Entry(frame, textvariable=interest_var, justify="right").grid(row=1, column=1, columnspan=2, sticky="ew", pady=5)
        
        tk.Label(frame, text="Doc Charge Rate (%):").grid(row=2, column=0, sticky="w", pady=5)
        tk.Entry(frame, textvariable=doc_charge_var, justify="right").grid(row=2, column=1, columnspan=2, sticky="ew", pady=5)
        
        tk.Label(frame, text="(e.g., 0.1 for 0.1%)", font=styles.FONT_SMALL).grid(row=3, column=1, sticky="w")

        def on_save():
            effective_date = date_var.get()
            if not effective_date:
                messagebox.showerror("Error", "Effective Date cannot be empty.", parent=dialog)
                return
            try:
                # Convert percentage (e.g., 2.0) back to decimal (0.02) for saving
                interest_rate = interest_var.get() / 100.0
                doc_charge_rate = doc_charge_var.get() / 100.0
                
                with sqlite3.connect(styles.DB_PATH) as conn:
                    if is_edit:
                        conn.execute("""
                            UPDATE outer_loan_rates 
                            SET effective_date = ?, interest_rate = ?, doc_charge_rate = ?
                            WHERE id = ?
                        """, (effective_date, interest_rate, doc_charge_rate, rate_id))
                    else:
                        conn.execute("""
                            INSERT OR REPLACE INTO outer_loan_rates 
                            (place_name, effective_date, interest_rate, doc_charge_rate) 
                            VALUES (?, ?, ?, ?)
                        """, (place_name, effective_date, interest_rate, doc_charge_rate))
                
                refresh_callback() # Refresh the main page and manager list
                dialog.destroy()
                
            except tk.TclError:
                messagebox.showerror("Error", "Please enter valid numbers for rates.", parent=dialog)
            except sqlite3.Error as e:
                if "UNIQUE constraint failed" in str(e):
                    messagebox.showerror("DB Error", f"A rate for '{place_name}' on '{effective_date}' already exists.", parent=dialog)
                else:
                    messagebox.showerror("DB Error", f"Could not save rate: {e}", parent=dialog)

        save_btn = tk.Button(frame, text="Save", command=on_save, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white")
        save_btn.grid(row=4, column=1, pady=20, sticky="e")

    def _add_loan_to_list(self):
        if not self.current_searched_loan:
            messagebox.showwarning("Invalid Loan", "A valid loan must be displayed below before you can add it.")
            return

        trans_type = self.transaction_type_var.get()

        if trans_type == "Outer Loan":
            if self.current_loan_details and self.current_loan_details.get('status') == 'Closed':
                messagebox.showerror("Validation Error", f"Loan '{self.current_searched_loan}' is already Closed and cannot be added to a new outer loan.")
                return

        if self.added_loans:
            if messagebox.askyesno("Replace Loan?", "Only one loan can be added at a time. Do you want to replace the current loan with this one?"):
                self.added_loans.clear()
            else:
                return
        
        self.added_loans.append(self.current_searched_loan)
        self.loan_list_entry.config(state="normal")
        self.loan_list_entry.delete(0, tk.END)
        self.loan_list_entry.insert(0, ", ".join(self.added_loans))
        self.loan_list_entry.config(state="readonly")
        
        self.loan_search_var.set("")
        self.loan_search_status_var.set(f"Added {self.current_searched_loan}.")
        self.loan_search_status_label.pack()
        self.current_searched_loan = None

    def _reset_form(self):
        self.loan_search_var.set(""); self.destination_loan_search_var.set(""); self.outer_loan_no_var.set(""); self.loan_search_status_var.set(""); self.outer_amount_var.set(0.0); self.interest_var.set(0.0); self.doc_charge_var.set(0.0); self.transaction_type_var.set("Outer Loan")
        self.added_loans.clear(); self.loan_list_entry.config(state="normal"); self.loan_list_entry.delete(0, tk.END); self.loan_list_entry.config(state="readonly")
        self.search_result_frame.pack_forget(); self.loan_search_status_label.pack_forget(); self.destination_search_result_frame.grid_remove()
        self.current_searched_loan = None; self.current_destination_loan = None; self.original_outer_data = None
        if self.place_names: self.place_name_var.set(self.place_names[0])
        else: self.place_name_var.set("")
        self._update_ui_for_transaction_type()

    def _submit_transaction(self):
        trans_type = self.transaction_type_var.get()
        if not trans_type: messagebox.showerror("Error", "Please select a transaction type."); return
        conn = sqlite3.connect(styles.DB_PATH)
        try:
            if trans_type == "Outer Loan": self._handle_outer_loan(conn)
            elif trans_type == "Outer Released": self._handle_outer_released(conn)
            elif trans_type == "Outer Doc Charge": self._handle_doc_charge(conn)
            elif trans_type == "Update Loan": self._handle_update_loan(conn)
            elif trans_type == "Transfer Loan": self._handle_transfer_loan(conn)
            conn.commit(); messagebox.showinfo("Success", "Transaction saved successfully.")
            
            # --- MODIFIED: Call renamed function ---
            self._reset_form(); self._load_transactions(); self._load_todays_released_loans(); self._update_daily_summary_counts()
            
            self.trans_type_combo.focus_set()

        except ValueError as e: messagebox.showerror("Validation Error", str(e))
        except sqlite3.Error as e: conn.rollback(); messagebox.showerror("Database Error", f"An error occurred: {e}")
        finally:
            if conn: conn.close()
            
    def _update_loan_notes(self, conn, note_info, loan_nos_list):
        cursor = conn.cursor()
        if not loan_nos_list: return
        tables_to_check = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
        for form_no in loan_nos_list:
            for table in tables_to_check:
                cursor.execute(f"SELECT notes FROM {table} WHERE form_no = ?", (form_no,)); res = cursor.fetchone()
                if res:
                    existing_notes = res[0] or ""
                    lines = [line for line in existing_notes.split('\n') if line.strip()]
                    next_number = 1
                    if lines:
                        last_line = lines[-1].strip()
                        match = re.match(r'^(\d+)\.', last_line)
                        if match: next_number = int(match.group(1)) + 1
                    new_note_line = f"{next_number}. {note_info.strip()}"
                    final_notes = f"{existing_notes}\n\n{new_note_line}".strip()
                    cursor.execute(f"UPDATE {table} SET notes = ? WHERE form_no = ?", (final_notes, form_no)); break
    
    # --- MODIFIED: This function now queries 'outer_loan_closing_date' ---
    def _update_daily_summary_counts(self):
        today_str = datetime.date.today().strftime("%d/%m/%Y")
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(DISTINCT outer_loan_no) FROM outer_transactions WHERE transaction_date = ? AND transaction_type = 'Outer Loan'", (today_str,))
                loan_count = cursor.fetchone()[0]
                
                # --- THIS IS THE FIX ---
                # This query now correctly counts any loan that had its
                # outer_loan_closing_date set to today, which includes
                # both "Outer Released" and "Transferred Loan" types.
                cursor.execute(
                    "SELECT COUNT(DISTINCT outer_loan_no) FROM outer_transactions WHERE outer_loan_closing_date = ?", 
                    (today_str,)
                )
                released_count = cursor.fetchone()[0]
                # --- END OF FIX ---

            self.loans_given_today_count.set(f"Outer Loans Given Today: {loan_count}")
            self.loans_released_today_count.set(f"Outer Loans Released Today: {released_count}")
        except sqlite3.Error as e: print(f"Error updating daily counts: {e}")