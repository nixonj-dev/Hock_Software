# File: pages/temp_loan_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles
import tempfile
import webbrowser
import os
import re
import json

# Force JSON to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

class TempLoanPage(tk.Frame):
    # --- MODIFIED: Added serial_no=None ---
    def __init__(self, parent, serial_no=None):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)

        self.config_key = "temp_loan"
        self.form_prefix = "TL"
        
        config = self._load_config(self.config_key)
        if config is None:
            if not self._perform_first_time_setup(self.config_key, "First-Time Temp Loan Setup"):
                parent.winfo_toplevel().destroy()
                return
            config = self._load_config(self.config_key)
        self.series_prefix = config.get("series_prefix", "A")

        self.serial_no_var = tk.StringVar()
        self.loan_no_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.phone_no_var = tk.StringVar()
        self.amount_var = tk.DoubleVar()
        self.trans_type_var = tk.StringVar(value="Debit")
        
        # --- NEW: Payment Mode Variable ---
        self.payment_mode_var = tk.StringVar(value="Cash")
        # ----------------------------------
        
        self.search_var = tk.StringVar()
        self.from_date_var = tk.StringVar(value="01/01/2020")
        self.to_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.filter_status_var = tk.StringVar(value="Active")
        
        self.last_transaction_date_var = tk.StringVar()
        self.active_transaction_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.address_var = tk.StringVar()
        
        self.affect_capital_var = tk.BooleanVar(value=True)

        self.detail_loan_no_var = tk.StringVar()
        self.detail_name_var = tk.StringVar()
        self.detail_father_name_var = tk.StringVar()
        self.detail_present_amount_var = tk.StringVar()
        self.detail_loan_date_var = tk.StringVar()
        self.detail_status_var = tk.StringVar()
        self.current_loan_status = None
        
        self.editing_id = None
        self.action_button_text = tk.StringVar(value="Save Transaction")
        self._after_id = None
        self._loan_search_after_id = None

        self._create_styles()
        self._create_widgets()
        self._reset_form()
        self._load_temp_loans()
        
        if serial_no:
            self.serial_no_var.set(serial_no)
            self._autofill_from_serial(serial_no)

    def _scroll_left(self, event):
        """Scrolls the Treeview horizontally to the left."""
        self.tree.xview_scroll(-1000, "units")
        return "break"

    def _scroll_right(self, event):
        """Scrolls the Treeview horizontally to the right."""
        self.tree.xview_scroll(1000, "units")
        return "break"

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=10, borderwidth=0)
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=30, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', '#a9cce3')])
        
        style.configure("Status.TLabel", font=(styles.FONT_BODY[0], styles.FONT_BODY[1], 'bold'), background="#fdf6e3")
        style.configure("Active.Status.TLabel", foreground="green")
        style.configure("OverDue.Status.TLabel", foreground="orange")
        style.configure("Closed.Status.TLabel", foreground="red")
        style.configure("Default.Status.TLabel", foreground="black")

    def _schedule_search(self, *args):
        if self._after_id: self.after_cancel(self._after_id)
        self._after_id = self.after(400, self._load_temp_loans)
    
    def _create_widgets(self):
        main_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        main_frame.pack(fill="both", expand=True, padx=25, pady=20)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(3, weight=1)

        input_lf = tk.LabelFrame(main_frame, text="Temporary Transaction Entry / Edit", font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        input_lf.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        input_lf.columnconfigure((1, 3, 5, 7), weight=1)
        
        vcmd_phone = (self.register(self._validate_digit_input), '%P', '10')

        # Row 0
        tk.Label(input_lf, text="Serial No:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.serial_entry = tk.Entry(input_lf, textvariable=self.serial_no_var, font=styles.FONT_BODY)
        self.serial_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.serial_entry.bind("<Return>", lambda e: self._autofill_from_serial(self.serial_no_var.get()))

        tk.Label(input_lf, text="Name:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=0, column=2, padx=5, pady=5, sticky="w")
        name_entry = tk.Entry(input_lf, textvariable=self.name_var, font=styles.FONT_BODY)
        name_entry.grid(row=0, column=3, padx=5, pady=5, sticky="ew")
        self.after(200, lambda: name_entry.focus_set())
        
        tk.Label(input_lf, text="Phone No:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=0, column=4, padx=5, pady=5, sticky="w")
        phone_no_entry = tk.Entry(input_lf, textvariable=self.phone_no_var, font=styles.FONT_BODY, validate="key", validatecommand=vcmd_phone)
        phone_no_entry.grid(row=0, column=5, padx=5, pady=5, sticky="ew")
        
        tk.Label(input_lf, text="Transaction Date:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=0, column=6, padx=(10,5), pady=5, sticky="w")
        date_entry = DateEntry(input_lf, textvariable=self.active_transaction_date_var, width=15, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        date_entry.grid(row=0, column=7, padx=5, pady=5, sticky="w")
        
        # Row 1
        tk.Label(input_lf, text="Amount:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=1, column=0, padx=5, pady=5, sticky="w")
        amount_entry = tk.Entry(input_lf, textvariable=self.amount_var, font=styles.FONT_BODY)
        amount_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        tk.Label(input_lf, text="Type:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=1, column=2, padx=5, pady=5, sticky="w")
        type_combo = ttk.Combobox(input_lf, textvariable=self.trans_type_var, values=["Debit", "Credit"], state="readonly", font=styles.FONT_BODY)
        type_combo.grid(row=1, column=3, padx=5, pady=5, sticky="ew")
        type_combo.bind("<<ComboboxSelected>>", self._on_type_change)

        tk.Label(input_lf, text="Link to Loan No:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=1, column=4, padx=5, pady=5, sticky="w")
        loan_no_entry = tk.Entry(input_lf, textvariable=self.loan_no_var, font=styles.FONT_BODY)
        loan_no_entry.grid(row=1, column=5, padx=5, pady=5, sticky="ew")
        loan_no_entry.bind("<KeyRelease>", self._schedule_loan_search)

        tk.Label(input_lf, text="Last Trans. Date:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=1, column=6, padx=(10,5), pady=5, sticky="w")
        last_date_entry = DateEntry(input_lf, textvariable=self.last_transaction_date_var, width=15, date_pattern='dd/mm/y', font=styles.FONT_BODY, state='disabled')
        last_date_entry.grid(row=1, column=7, padx=5, pady=5, sticky="w")
        
        # Row 2 (Redesigned to fit Payment Mode)
        tk.Label(input_lf, text="Payment Mode:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=2, column=0, padx=5, pady=5, sticky="w")
        mode_cb = ttk.Combobox(input_lf, textvariable=self.payment_mode_var, values=["Cash", "GPay"], state="readonly", font=styles.FONT_BODY)
        mode_cb.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        tk.Label(input_lf, text="Address:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).grid(row=2, column=2, padx=5, pady=5, sticky="w")
        address_entry = tk.Entry(input_lf, textvariable=self.address_var, font=styles.FONT_BODY)
        address_entry.grid(row=2, column=3, columnspan=2, padx=5, pady=5, sticky="ew") # Span 2 columns

        capital_option_frame = tk.LabelFrame(input_lf, text="Capital Action", font=styles.FONT_SMALL, bg=styles.COLOR_SURFACE, bd=1, relief="groove")
        capital_option_frame.grid(row=2, column=5, columnspan=2, padx=10, pady=5, sticky="ew")
        capital_radio_affect = tk.Radiobutton(capital_option_frame, text="Affect Capital", variable=self.affect_capital_var, value=True, bg=styles.COLOR_SURFACE, font=styles.FONT_BODY)
        capital_radio_affect.pack(side="left", expand=True)
        capital_radio_dont_affect = tk.Radiobutton(capital_option_frame, text="Don't Affect", variable=self.affect_capital_var, value=False, bg=styles.COLOR_SURFACE, font=styles.FONT_BODY)
        capital_radio_dont_affect.pack(side="left", expand=True)

        self.details_frame = tk.Frame(main_frame, bg="#fdf6e3", highlightbackground="#cccccc", highlightthickness=1)
        self.details_frame.columnconfigure((1, 3), weight=1)
        tk.Label(self.details_frame, text="Loan No:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=0, column=0, padx=10, pady=2, sticky="w")
        tk.Label(self.details_frame, textvariable=self.detail_loan_no_var, font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=0, column=1, padx=5, pady=2, sticky="w")
        tk.Label(self.details_frame, text="Name:", font=(styles.FONT_SMALL[0], styles.FONT_SMALL[1], 'bold'), bg="#fdf6e3").grid(row=1, column=0, padx=10, pady=2, sticky="w")
        tk.Label(self.details_frame, textvariable=self.detail_name_var, font=styles.FONT_SMALL, bg="#fdf6e3").grid(row=1, column=1, padx=5, pady=2, sticky="w")
        self.status_label = ttk.Label(self.details_frame, textvariable=self.detail_status_var, style="Status.TLabel")
        self.status_label.grid(row=1, column=3, padx=5, pady=2, sticky="w")

        action_button_frame = tk.Frame(input_lf, bg=styles.COLOR_SURFACE)
        action_button_frame.grid(row=2, column=7, padx=10, pady=5, sticky="e")
        self.save_or_update_btn = tk.Button(action_button_frame, textvariable=self.action_button_text, command=self._on_save_click, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat")
        self.save_or_update_btn.pack(side="left", ipady=2, ipadx=5)
        tk.Button(action_button_frame, text="Reset Form", command=self._reset_form, font=styles.FONT_BODY_BOLD, bg="#6c757d", fg="white", relief="flat").pack(side="left", ipady=2, ipadx=5, padx=(5,0))
        
        # Updated input widgets list
        self.input_widgets = [loan_no_entry, name_entry, phone_no_entry, amount_entry, type_combo, mode_cb, date_entry, capital_radio_affect, capital_radio_dont_affect, address_entry]

        filter_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        filter_frame.grid(row=2, column=0, sticky="ew", pady=10)
        from_date_entry = DateEntry(filter_frame, textvariable=self.from_date_var, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY, year=2020, month=1, day=1)
        from_date_entry.pack(side="left", padx=(0, 15))
        to_date_entry = DateEntry(filter_frame, textvariable=self.to_date_var, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        to_date_entry.pack(side="left", padx=(0, 15))
        
        status_combo = ttk.Combobox(filter_frame, textvariable=self.filter_status_var, values=["All", "Active", "Closed"], state="readonly", font=styles.FONT_BODY, width=10)
        status_combo.pack(side="left", padx=(0,15))
        self.filter_status_var.trace_add("write", self._schedule_search)

        self.search_entry = tk.Entry(filter_frame, textvariable=self.search_var, font=styles.FONT_BODY, width=25)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 20))
        tk.Button(filter_frame, text="Print", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", command=self._print_report).pack(side="right")
        self.search_entry.bind("<KeyRelease>", self._schedule_search)
        self.search_entry.bind("<Return>", self._search_by_serial_and_autofill)
        
        from_date_entry.bind("<<DateEntrySelected>>", self._schedule_search)
        to_date_entry.bind("<<DateEntrySelected>>", self._schedule_search)
        
        tree_container = tk.Frame(main_frame)
        tree_container.grid(row=3, column=0, sticky="nsew")
        tree_container.rowconfigure(0, weight=1); tree_container.columnconfigure(0, weight=1)
        
        # --- MODIFIED COLUMNS: Added Mode ---
        tree_cols = ("Copy", "SerialNo", "Date", "Time", "LoanNo", "Name", "Address", "PhoneNo", "Amount", "Mode", "Status")
        self.tree = ttk.Treeview(tree_container, columns=tree_cols, show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")

        self.tree.bind("<Left>", self._scroll_left)
        self.tree.bind("<Right>", self._scroll_right)

        self.tree.heading("Copy", text="📋"); self.tree.column("Copy", width=40, anchor="center", stretch=False)
        self.tree.heading("SerialNo", text="Serial No"); self.tree.column("SerialNo", width=100, anchor="center")
        self.tree.heading("Date", text="Date"); self.tree.column("Date", width=80, anchor="center")
        self.tree.heading("Time", text="Time"); self.tree.column("Time", width=80, anchor="center")
        self.tree.heading("LoanNo", text="Loan No."); self.tree.column("LoanNo", width=80)
        self.tree.heading("Name", text="Name"); self.tree.column("Name", width=100)
        self.tree.heading("Address", text="Address"); self.tree.column("Address", width=180)
        self.tree.heading("PhoneNo", text="Phone No"); self.tree.column("PhoneNo", width=120, anchor="center")
        self.tree.heading("Amount", text="Amount (₹)"); self.tree.column("Amount", width=80, anchor="e")
        
        # --- New Mode Column ---
        self.tree.heading("Mode", text="Mode"); self.tree.column("Mode", width=80, anchor="center")
        # -----------------------

        self.tree.heading("Status", text="Status"); self.tree.column("Status", width=50, anchor="center")

        self.tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN)
        self.tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)
        self.tree.tag_configure('closed', foreground="#919157")
        
        v_scrollbar = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        v_scrollbar.grid(row=0, column=1, sticky="ns")
        h_scrollbar = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview)
        h_scrollbar.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        self.tree.bind("<Button-1>", self._on_tree_click)

        action_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        action_frame.grid(row=4, column=0, sticky="w", pady=(10,0))
        self.edit_btn = tk.Button(action_frame, text="Edit Selected", command=self._on_edit_click, state="disabled", font=styles.FONT_BODY, bg="#ffc107")
        self.edit_btn.pack(side="left", padx=(0, 5))
        self.delete_btn = tk.Button(action_frame, text="Delete Selected", command=self._on_delete_click, state="disabled", font=styles.FONT_BODY, bg=styles.COLOR_ACCENT_RED, fg="white")
        self.delete_btn.pack(side="left")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", self._on_double_click_autofill)

    def _load_temp_loans(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        try:
            from_date = datetime.datetime.strptime(self.from_date_var.get(), "%d/%m/%Y").strftime("%Y%m%d")
            to_date = datetime.datetime.strptime(self.to_date_var.get(), "%d/%m/%Y").strftime("%Y%m%d")
            search_term = self.search_var.get()
            status_filter = self.filter_status_var.get()

            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                where_clauses = ["(substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) BETWEEN ? AND ?"]
                params = [from_date, to_date]
                if search_term:
                    where_clauses.append("(name LIKE ? OR loan_no LIKE ? OR phone_no LIKE ? OR serial_no LIKE ? OR address LIKE ?)")
                    params.extend([f"%{search_term}%", f"%{search_term}%", f"%{search_term}%", f"%{search_term}%", f"%{search_term}%"])
                
                if status_filter != "All":
                    where_clauses.append("status = ?")
                    params.append(status_filter)

                query = f"SELECT * FROM temp_loans WHERE {' AND '.join(where_clauses)} ORDER BY id DESC"
                cursor.execute(query, params)
                
                for row in cursor.fetchall():
                    tags = []
                    if row['status'] == 'Closed':
                        tags.append('closed')
                    else:
                        if row['transaction_type'] == 'Credit':
                            tags.append('credit')
                        else:
                            tags.append('debit')
                    
                    amount_val = f"₹{row['amount']:,.2f}"
                    time_val = datetime.datetime.strptime(row['transaction_time'], "%H:%M:%S").strftime("%I:%M:%S %p")
                    
                    # --- MODIFIED INSERT: Include payment_mode ---
                    # Using row.get('payment_mode', 'Cash') to handle cases where the column might be empty initially
                    mode = row.keys().__contains__('payment_mode') and row['payment_mode'] or "Cash"
                    
                    self.tree.insert("", "end", iid=row['id'], values=(
                        "📋", row['serial_no'], row['transaction_date'], time_val, 
                        row['loan_no'] or "N/A", row['name'], row['address'] or "", row['phone_no'] or "N/A", 
                        amount_val, mode, row['status']
                    ), tags=tuple(tags))
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to load temporary loans: {e}")

    def _reset_form(self):
        self.editing_id = None
        self.serial_no_var.set(self._get_next_serial_number())
        self.loan_no_var.set(""); self.name_var.set(""); self.phone_no_var.set("")
        self.address_var.set("")
        self.amount_var.set(0.0); self.trans_type_var.set("Debit")
        # --- NEW ---
        self.payment_mode_var.set("Cash")
        # -----------
        self.last_transaction_date_var.set("")
        self.active_transaction_date_var.set(datetime.date.today().strftime("%d/%m/%Y"))
        self.affect_capital_var.set(True)
        self.edit_btn.config(state="disabled"); self.delete_btn.config(state="disabled")
        self.details_frame.grid_forget()
        for var in [self.detail_loan_no_var, self.detail_name_var, self.detail_father_name_var, self.detail_present_amount_var, self.detail_loan_date_var, self.detail_status_var]:
            var.set("")
        self.current_loan_status = None
        
        for widget in self.input_widgets:
            state = "readonly" if isinstance(widget, ttk.Combobox) else "normal"
            widget.config(state=state)
        self.serial_entry.config(state="normal")
        self.save_or_update_btn.config(state="normal")
        self._on_type_change()

    def _populate_form_with_data(self, data):
        self.editing_id = data.get('id')
        self.serial_no_var.set(data.get('serial_no', ''))
        self.loan_no_var.set(data.get('loan_no') or "")
        self.name_var.set(data.get('name', ''))
        self.address_var.set(data.get('address') or "")
        self.phone_no_var.set(data.get('phone_no') or "")
        self.amount_var.set(data.get('amount', 0.0))
        self.trans_type_var.set(data.get('transaction_type', 'Debit'))
        # --- NEW ---
        self.payment_mode_var.set(data.get('payment_mode', 'Cash'))
        # -----------
        self.last_transaction_date_var.set(data.get('transaction_date', ''))
        self.active_transaction_date_var.set(datetime.date.today().strftime("%d/%m/%Y"))
        self.affect_capital_var.set(True)

        self._search_loan_live()
        is_closed = data.get('status') == 'Closed'
        self.save_or_update_btn.config(state="disabled" if is_closed else "normal")
        
        self.serial_entry.config(state="normal")
        
        for widget in self.input_widgets:
            if is_closed:
                widget.config(state="disabled")
            else:
                state = "readonly" if isinstance(widget, ttk.Combobox) else "normal"
                widget.config(state=state)
        
        if is_closed:
            self.action_button_text.set(f"Closed: {data.get('closing_date', 'N/A')}")
        else:
            self._on_type_change()

    def _on_save_click(self):
        name = self.name_var.get().strip()
        phone = self.phone_no_var.get().strip()
        loan_no = self.loan_no_var.get().strip().upper() or None
        address = self.address_var.get().strip()
        amount, trans_type = self.amount_var.get(), self.trans_type_var.get()

        if not name or amount <= 0: messagebox.showerror("Invalid Input", "Name and a positive Amount are required."); return
        if phone and len(phone) != 10: messagebox.showerror("Invalid Input", "Phone Number must be 10 digits."); return
        if loan_no and self.current_loan_status not in ['Active', 'OverDue']: messagebox.showerror("Validation Error", "Cannot link to a loan that is already Closed."); return
        
        if self.editing_id:
            self._update_transaction(self.editing_id, loan_no, name, phone, address, amount, trans_type)
        else:
            self._save_transaction(loan_no, name, phone, address, amount, trans_type)

    def _save_transaction(self, loan_no, name, phone, address, amount, trans_type):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                date_str = self.active_transaction_date_var.get()
                time_str = datetime.datetime.now().strftime("%H:%M:%S")
                serial_no = self._get_next_serial_number()
                mode = self.payment_mode_var.get()
                
                cursor.execute(
                    "INSERT INTO temp_loans (serial_no, transaction_date, transaction_time, loan_no, name, phone_no, address, amount, transaction_type, payment_mode, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (serial_no, date_str, time_str, loan_no, name, phone, address, amount, trans_type, mode, 'Active')
                )
                new_id = cursor.lastrowid
                
                if self.affect_capital_var.get():
                    desc = f"Temp Loan ({serial_no}) - {name} [{mode}]" + (f" ({loan_no})" if loan_no else "")
                    # PASS MODE HERE
                    self._log_capital_transaction(conn, trans_type, amount, desc, mode)
                
                if loan_no:
                    data = self._get_temp_loan_data(conn, new_id)
                    self._update_loan_temp_details(conn, data, action='CREATE')
                
                config = self._load_config(self.config_key)
                if config:
                    _, series, num, _ = self._parse_form_no(serial_no)
                    config["series_prefix"] = series
                    config["last_number"] = num
                    self._save_config(self.config_key, config, conn=conn)

                conn.commit()
            messagebox.showinfo("Success", "Transaction saved successfully.")
        except Exception as e: messagebox.showerror("Database Error", f"Failed to save: {e}")
        finally: self._reset_form(); self._load_temp_loans()
    
    def _update_transaction(self, record_id, loan_no, name, phone, address, amount, trans_type):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                old_data_row = cursor.execute("SELECT * FROM temp_loans WHERE id = ?", (record_id,)).fetchone()
                if not old_data_row: 
                    messagebox.showerror("Error", "Could not find the original transaction to update.")
                    return False
                
                old_data = dict(old_data_row)
                adjustment_info = None
                if self.affect_capital_var.get():
                    old_signed = old_data['amount'] if old_data['transaction_type'] == 'Credit' else -old_data['amount']
                    new_signed = amount if trans_type == 'Credit' else -amount
                    adjustment = new_signed - old_signed
                    
                    if abs(adjustment) > 0.01:
                        adj_type = "Credit" if adjustment > 0 else "Debit"
                        desc = f"ADJUSTMENT for Temp Loan ({old_data['serial_no']}): {name}"
                        self._log_capital_transaction(conn, adj_type, abs(adjustment), desc)
                        adjustment_info = {'amount': abs(adjustment), 'type': adj_type}

                date_str = self.active_transaction_date_var.get()
                mode = self.payment_mode_var.get()
                
                # --- UPDATED UPDATE QUERY ---
                cursor.execute(
                    "UPDATE temp_loans SET transaction_date=?, loan_no=?, name=?, phone_no=?, address=?, amount=?, transaction_type=?, payment_mode=? WHERE id=?", 
                    (date_str, loan_no, name, phone, address, amount, trans_type, mode, record_id)
                )
                
                if old_data['loan_no'] or loan_no:
                    new_data = self._get_temp_loan_data(conn, record_id)
                    self._update_loan_temp_details(conn, new_data, action='UPDATE', old_data=old_data, adjustment_info=adjustment_info)
                    
                conn.commit()
            
            messagebox.showinfo("Success", "Transaction updated successfully.")
            return True
        except Exception as e: 
            messagebox.showerror("Database Error", f"Failed to update: {e}")
            return False

    def _log_capital_transaction(self, conn, t_type, amount, description, mode="Cash"):
        """
        Routes the transaction to the correct capital account (Cash or GPay)
        based on the 'mode' selected.
        """
        # 1. Determine if it is Credit (Money In) or Debit (Money Out)
        # The input t_type comes from the dropdown: "Debit" or "Credit"
        if "Credit" in t_type:
            capital_type = "Credit"
        else:
            capital_type = "Debit"
            
        cursor = conn.cursor()
        current_date = datetime.date.today().strftime("%d/%m/%Y")
        current_time = datetime.datetime.now().strftime("%H:%M:%S")
        
        if mode == "GPay":
            # --- FIX: TRANSLATE TERMS FOR GPAY TABLES ---
            
            # GpayAccount table ONLY accepts 'Incoming' or 'Outgoing'
            gpay_daily_type = "Incoming" if capital_type == "Credit" else "Outgoing"
            
            # 1. Update Daily Log (Visible in Daily Payments Page)
            cursor.execute("""
                INSERT INTO GpayAccount 
                (transaction_date, transaction_time, transaction_type, amount, description) 
                VALUES (?, ?, ?, ?, ?)
            """, (current_date, current_time, gpay_daily_type, amount, description))
            
            # 2. Update Capital Ledger (Visible in GPay Capital Page)
            # GpayCapitalAccount accepts 'Credit' or 'Debit', so we use capital_type here
            cursor.execute("""
                INSERT INTO GpayCapitalAccount 
                (transaction_date, transaction_time, transaction_type, amount, description) 
                VALUES (?, ?, ?, ?, ?)
            """, (current_date, current_time, capital_type, amount, description))
            
        else:
            # --- CASH LOGIC (Standard) ---
            
            # 1. Update Daily Log (Visible in Daily Payments Page)
            cursor.execute("""
                INSERT INTO capital_transactions 
                (transaction_date, transaction_time, transaction_type, amount, description) 
                VALUES (?, ?, ?, ?, ?)
            """, (current_date, current_time, capital_type, amount, description))
            
            # 2. Update Capital Ledger (Visible in Capital Account Page)
            cursor.execute("""
                INSERT INTO MainCapitalAccount 
                (transaction_date, transaction_time, transaction_type, amount, description) 
                VALUES (?, ?, ?, ?, ?)
            """, (current_date, current_time, capital_type, amount, description))
    
    def _update_loan_temp_details(self, conn, data, action, old_data=None, adjustment_info=None):
        loan_no = data.get('loan_no')
        if not loan_no: return

        tables = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
        cursor = conn.cursor()
        
        for table in tables:
            cursor.execute(f"SELECT TEMP_LOAN_DETAILS FROM {table} WHERE form_no = ?", (loan_no,))
            res = cursor.fetchone()
            if res:
                try: temp_details = json.loads(res[0]) if res[0] else []
                except json.JSONDecodeError: temp_details = []

                active_record_index = -1
                for i, detail in enumerate(temp_details):
                    if detail.get('serial_no') == data['serial_no'] and detail.get('status') == 'Active':
                        active_record_index = i
                        break
                
                if active_record_index != -1:
                    temp_details.pop(active_record_index)

                timestamp = datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
                
                if action == 'CREATE':
                    new_entry = {**data, 'status': 'Active', 'timestamp': timestamp}
                    temp_details.append(new_entry)

                elif action == 'UPDATE':
                    if old_data:
                        details_str = f"From ₹{old_data['amount']:,.2f} ({old_data['transaction_type']}) to ₹{data['amount']:,.2f} ({data['transaction_type']})."
                        if adjustment_info:
                            adj_type, adj_amount = adjustment_info['type'], adjustment_info['amount']
                            details_str += f" Capital Adj: {adj_type} of ₹{adj_amount:,.2f}."
                        
                        update_log = {
                            'serial_no': data['serial_no'], 'name': data['name'], 'address': data.get('address', ''), 
                            'status': 'Updated', 'timestamp': timestamp, 'details': details_str
                        }
                        temp_details.append(update_log)
                    new_entry = {**data, 'status': 'Active', 'timestamp': timestamp}
                    temp_details.append(new_entry)

                elif action == 'CLOSE':
                    close_log = {
                        'serial_no': data['serial_no'], 'name': data['name'], 'address': data.get('address', ''), 
                        'status': 'Closed', 'timestamp': timestamp,
                        'details': f"Closed with amount ₹{data['amount']:,.2f}"
                    }
                    temp_details.append(close_log)
                
                elif action == 'DELETE':
                    delete_log = {
                        'serial_no': data['serial_no'], 'name': data['name'], 'address': data.get('address', ''), 
                        'status': 'Deleted', 'timestamp': timestamp,
                        'details': f"Deleted transaction of ₹{data['amount']:,.2f}"
                    }
                    temp_details.append(delete_log)
                
                new_details_json = json.dumps(temp_details, indent=2)
                cursor.execute(f"UPDATE {table} SET TEMP_LOAN_DETAILS = ? WHERE form_no = ?", (new_details_json, loan_no))
                break
    
    def _generate_html(self, data):
        from_date_str, to_date_str = self.from_date_var.get(), self.to_date_var.get()
        rows_html, total_amount = "", 0.0

        for row in data:
            _, serial, date, time, loan_no, name, address, phone, amount, status = row
            rows_html += f"<tr><td>{serial}</td><td>{date}</td><td>{time}</td><td>{loan_no}</td><td>{name}</td><td>{address}</td><td>{phone}</td><td class='amount'>{amount}</td><td>{status}</td></tr>"
            amount_val_str = amount.replace('₹', '').replace(',', '')
            if amount_val_str: total_amount += float(amount_val_str)
            
        return f"""
        <!DOCTYPE html><html><head><title>Temp Loan Report</title><style>
        body {{ font-family: Arial, sans-serif; font-size: 10pt; }}
        table {{ width: 100%; border-collapse: collapse; }} th, td {{ border: 1px solid #ccc; padding: 6px; }}
        thead {{ background-color: #f2f2f2; }} .amount {{ text-align: right; }}
        </style></head><body>
        <h2>Temporary Loan Report ({from_date_str} to {to_date_str})</h2>
        <table><thead><tr><th>Serial No</th><th>Date</th><th>Time</th><th>Loan No.</th><th>Name</th><th>Address</th><th>Phone No</th><th class="amount">Amount (₹)</th><th>Status</th></tr></thead>
        <tbody>{rows_html}</tbody>
        <tfoot><tr><td colspan="7" class="amount"><b>Total</b></td><td class="amount"><b>{total_amount:,.2f}</b></td><td></td></tr></tfoot>
        </table></body></html>
        """

    def _on_tree_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        
        column_id = self.tree.identify_column(event.x)
        if column_id == "#1":
            item_id = self.tree.identify_row(event.y)
            if not item_id: return
            
            serial_no = self.tree.item(item_id, "values")[1]
            self.clipboard_clear()
            self.clipboard_append(serial_no)
            messagebox.showinfo("Copied", f"Serial No '{serial_no}' copied to clipboard.", parent=self)

    def _save_entry(self):
        name = self.name_var.get()
        phone = self.phone_no_var.get()
        amount = self.amount_var.get()
        trans_type = self.trans_type_var.get()
        desc = self.description_var.get()
        mode = self.payment_mode_var.get()
        
        if not name or amount <= 0:
            messagebox.showerror("Error", "Name and valid Amount are required.")
            return

        loan_no = self._generate_loan_no()
        date_str = datetime.date.today().strftime("%d/%m/%Y")
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO temp_loans (
                        loan_no, entry_date, customer_name, phone, amount, 
                        transaction_type, payment_mode, description, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Active')
                """, (loan_no, date_str, name, phone, amount, trans_type, mode, desc))
                
                # Update Capital if needed, passing the Mode
                # We assume "Debit (Given)" implies money leaving the shop (Debit in capital)
                # and "Credit (Received)" implies money coming in (Credit in capital)
                # The _log_capital_transaction logic handles the string parsing.
                self._log_capital_transaction(conn, trans_type, amount, f"Temp Loan: {name} ({mode})", mode)
                
                self._update_serial_number()

            messagebox.showinfo("Success", "Temp loan entry saved.")
            self._clear_form()
            self._populate_tree()

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save: {e}")

    def _on_type_change(self, event=None):
        if self.editing_id:
            # Check the database for the original transaction type
            original_type = None
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT transaction_type FROM temp_loans WHERE id = ?", (self.editing_id,))
                    res = cursor.fetchone()
                    if res:
                        original_type = res[0]
            except Exception:
                pass
            
            current_type = self.trans_type_var.get()
            
            # If the new type is different from the original type, it triggers the Close action
            if original_type and current_type != original_type:
                self.action_button_text.set("Close Loan")
                self.save_or_update_btn.config(bg="orange", fg="black", command=self._close_transaction)
            else:
                self.action_button_text.set("Update Transaction")
                self.save_or_update_btn.config(bg=styles.COLOR_ACCENT_GREEN, fg="white", command=self._on_save_click)
        else:
            self.action_button_text.set("Save Transaction")
            self.save_or_update_btn.config(bg=styles.COLOR_ACCENT_GREEN, fg="white", command=self._on_save_click)

    def _on_double_click_autofill(self, event):
        if not self.tree.selection(): return
        self._on_edit_click()

    def _validate_digit_input(self, P, max_len):
        return P == "" or (P.isdigit() and len(P) <= int(max_len))

    def _schedule_loan_search(self, *args):
        if self._loan_search_after_id: self.after_cancel(self._loan_search_after_id)
        self._loan_search_after_id = self.after(400, self._search_loan_live)
        
    def _search_loan_live(self):
        loan_no = self.loan_no_var.get().strip().upper()
        if not loan_no:
            self.details_frame.grid_forget(); self.current_loan_status = None
            return
        conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row
        cursor = conn.cursor(); loan_data = None
        tables = ['gold_loan', 'silver_loan', 'BigLoanGold', 'BigLoanSilver', 'BoxLoanGold', 'BoxLoanSilver']
        for table in tables:
            cursor.execute(f"SELECT form_no, name, father_name, present_amount, loan_date, status FROM {table} WHERE form_no = ?", (loan_no,))
            result = cursor.fetchone()
            if result: loan_data = result; break
        conn.close()
        
        if loan_data:
            self.details_frame.grid(row=1, column=0, sticky="ew", pady=10, padx=25)
            self.detail_loan_no_var.set(loan_data['form_no'])
            self.detail_name_var.set(loan_data['name'])
            self.detail_father_name_var.set(loan_data['father_name'])
            self.detail_present_amount_var.set(f"₹ {loan_data['present_amount']:,.2f}")
            self.detail_loan_date_var.set(loan_data['loan_date'])
            self.detail_status_var.set(loan_data['status'])
            self.current_loan_status = loan_data['status']
            
            status_style = f"{self.current_loan_status}.Status.TLabel" if self.current_loan_status in ['Active', 'OverDue', 'Closed'] else "Default.Status.TLabel"
            self.status_label.config(style=status_style)
        else:
            self.details_frame.grid_forget(); self.current_loan_status = None
            
    def _on_tree_select(self, event=None):
        if not self.tree.selection():
            self.edit_btn.config(state="disabled"); self.delete_btn.config(state="disabled")
            return
            
        selected_id = int(self.tree.selection()[0])
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            data = conn.execute("SELECT status FROM temp_loans WHERE id = ?", (selected_id,)).fetchone()
        
        if data and data['status'] == 'Closed':
            self.edit_btn.config(state="disabled"); self.delete_btn.config(state="disabled")
        else:
            self.edit_btn.config(state="normal"); self.delete_btn.config(state="normal")
            
    def _on_edit_click(self):
        if not self.tree.selection(): return
        
        selected_id = int(self.tree.selection()[0])
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                data = conn.execute("SELECT * FROM temp_loans WHERE id = ?", (selected_id,)).fetchone()
            if data:
                self._populate_form_with_data(dict(data))
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Could not fetch loan details: {e}")
    
    def _on_delete_click(self):
        if not self.tree.selection(): return
        selected_id = int(self.tree.selection()[0])
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                old_data_row = cursor.execute("SELECT * FROM temp_loans WHERE id = ?", (selected_id,)).fetchone()
                if not old_data_row: messagebox.showerror("Error", "Transaction not found."); return
                
                old_data = dict(old_data_row)
                if old_data['status'] == 'Closed': messagebox.showinfo("Not Allowed", "Closed transactions cannot be deleted."); return
                if not messagebox.askyesno("Confirm Delete", "Delete this transaction? This may create a reversal entry in the capital account."): return
                
                if self.affect_capital_var.get():
                    reversal_type = "Debit" if old_data['transaction_type'] == 'Credit' else 'Credit'
                    desc = f"REVERSAL for Temp Loan ({old_data['serial_no']}): {old_data['name']}"
                    # Retrieve mode from old_data, default to Cash if missing
                    mode = old_data.get('payment_mode', 'Cash')
                    self._log_capital_transaction(conn, reversal_type, old_data['amount'], desc, mode)
                    
                if old_data['loan_no']: 
                    self._update_loan_temp_details(conn, old_data, action='DELETE')
                
                cursor.execute("DELETE FROM temp_loans WHERE id = ?", (selected_id,))
                conn.commit()
            messagebox.showinfo("Success", "Transaction deleted successfully.")
        except Exception as e: messagebox.showerror("Database Error", f"Failed to delete: {e}")
        finally: self._reset_form(); self._load_temp_loans()
    
    def _close_transaction(self):
        if not self.editing_id: return

        loan_no = self.loan_no_var.get().strip().upper() or None
        name = self.name_var.get().strip()
        phone = self.phone_no_var.get().strip()
        address = self.address_var.get().strip()
        amount_in_form = self.amount_var.get()
        closing_mode = self.payment_mode_var.get()

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                old_data_row = cursor.execute("SELECT * FROM temp_loans WHERE id = ?", (self.editing_id,)).fetchone()
                
                if not old_data_row or old_data_row['status'] == 'Closed': 
                    messagebox.showerror("Error", "Transaction not found or already closed.")
                    return
                
                old_data = dict(old_data_row)
                if not messagebox.askyesno("Confirm Close", f"Are you sure you want to close this transaction?\n\nThis will log a reversal of ₹{old_data['amount']:,.2f} to the {closing_mode} account."): 
                    return

                if self.affect_capital_var.get():
                    # Check what the original type was, and do the EXACT OPPOSITE to balance the capital account
                    reversal_type = "Debit" if old_data['transaction_type'] == "Credit" else "Credit"
                    
                    self._log_capital_transaction(conn, reversal_type, old_data['amount'], f"Closing Temp Loan ({old_data['serial_no']}) - {name}", closing_mode)
                    
                    amount_difference = amount_in_form - old_data['amount']
                    if abs(amount_difference) > 0.01:
                        # Handle adjusting the amounts if they closed it for a different amount than originally taken
                        adj_type = "Debit" if amount_difference > 0 else "Credit"
                        if old_data['transaction_type'] == "Credit":
                            adj_type = "Credit" if amount_difference > 0 else "Debit"
                            
                        self._log_capital_transaction(conn, adj_type, abs(amount_difference), f"ADJUSTMENT for Temp Loan ({old_data['serial_no']}) on close", closing_mode)

                closing_date_str = self.active_transaction_date_var.get()
                cursor.execute("UPDATE temp_loans SET loan_no=?, name=?, phone_no=?, address=?, amount=?, status='Closed', closing_date=? WHERE id=?", 
                               (loan_no, name, phone, address, amount_in_form, closing_date_str, self.editing_id))

                if loan_no or old_data['loan_no']:
                    updated_data_for_note = dict(old_data)
                    updated_data_for_note.update({'loan_no': loan_no, 'name': name, 'phone_no': phone, 'address': address, 'amount': amount_in_form})
                    self._update_loan_temp_details(conn, updated_data_for_note, action='CLOSE')
                
                conn.commit()
                messagebox.showinfo("Success", "Transaction closed.")
        except Exception as e: 
            messagebox.showerror("Database Error", f"Failed to close transaction: {e}")
        finally: 
            self._reset_form()
            self._load_temp_loans()

    def _get_temp_loan_data(self, conn, record_id):
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        data = cursor.execute("SELECT * FROM temp_loans WHERE id = ?", (record_id,)).fetchone()
        return dict(data) if data else None

    def _autofill_from_serial(self, serial_no):
        if not serial_no: return
        serial_no = serial_no.strip().upper()
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM temp_loans WHERE serial_no = ?", (serial_no,))
                data_row = cursor.fetchone()

            if data_row:
                self._populate_form_with_data(dict(data_row))
            else:
                messagebox.showinfo("Not Found", f"No transaction found with Serial No '{serial_no}'.")
        except Exception as e:
            messagebox.showerror("Search Error", f"An error occurred: {e}")
    
    def _search_by_serial_and_autofill(self, event=None):
        self._autofill_from_serial(self.search_var.get())

    def _perform_first_time_setup(self, key, title):
        prefix_example = f"{self.form_prefix}-A-1"
        prompt_message = f"Please enter the starting Serial Number (e.g., {prefix_example}):"
        while True:
            start_form_no = simpledialog.askstring(title, prompt_message, parent=self)
            if start_form_no is None: return False
            loan_prefix, series, num, _ = self._parse_form_no(start_form_no)
            if loan_prefix and series and num is not None:
                self._save_config(key, { "series_prefix": series, "last_number": num - 1 })
                return True
            else: messagebox.showerror("Invalid Format", f"Please use the format {self.form_prefix}-A-1.")

    def _get_next_serial_number(self):
        config = self._load_config(self.config_key)
        if not config:
            # --- MODIFIED ERROR MESSAGE to reflect dual failure ---
            messagebox.showerror("Error", f"Configuration for '{self.config_key}' is missing in both database and file. Please run setup.") 
            return "CONFIG-ERROR"
        last_num, series = config.get("last_number", 0), config.get("series_prefix", "A")
        return f"{self.form_prefix}-{series}-{last_num + 1}"

    def _parse_form_no(self, form_no_str):
        if not form_no_str: return None, self.series_prefix, 0, 1
        match = re.match(r'^([A-Z]+)-([A-Z]+)-(\d+)$', form_no_str, re.IGNORECASE)
        if match: return match.group(1).upper(), match.group(2), int(match.group(3)), len(match.group(3))
        return None, self.series_prefix, 0, 1
    
   

    def _load_config(self, key):
        """
        Loads configuration from JSON file first. If found, synchronizes with DB. 
        If not found in JSON, tries to load from DB.
        """
        db_config = None
        json_config = None
    
        try:
            # 1. Try to load from JSON file
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    full_config = json.load(f)
                    json_config = full_config.get(key)
        except (json.JSONDecodeError, IOError):
            pass
        
        try:
            # 2. Try to load from DB
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT series_prefix, last_number FROM app_config WHERE config_key = ?", (key,))
                result = cursor.fetchone()
                if result:
                    db_config = {'series_prefix': result['series_prefix'], 'last_number': result['last_number']}
        except sqlite3.Error:
            pass
        
        # 3. Prioritize JSON (local file is the working copy), but if only DB exists, use DB.
        final_config = json_config if json_config else db_config
    
        if final_config and json_config is None:
            # If we successfully loaded from DB but not JSON, synchronize DB->JSON
            # This occurs on first run after moving the config to the DB.
            self._save_config_to_json(key, final_config)
            return final_config
        
        return final_config
    
    def _load_config(self, key):
        db_config = None
        json_config = None

        try:
            if os.path.exists(CONFIG_FILE):
                # FIXED: Added encoding='utf-8' here
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    full_config = json.load(f)
                    json_config = full_config.get(key)
        except (json.JSONDecodeError, IOError):
            pass

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT series_prefix, last_number FROM app_config WHERE config_key = ?", (key,))
                result = cursor.fetchone()
                if result:
                    db_config = {'series_prefix': result['series_prefix'], 'last_number': result['last_number']}
        except sqlite3.Error:
            pass

        final_config = json_config if json_config else db_config

        if final_config and json_config is None:
            self._save_config_to_json(key, final_config)
            return final_config

        return final_config

    def _save_config(self, key, data_to_save, conn=None):
        def save_to_db(cursor_or_conn):
            cursor_or_conn.execute(
                "INSERT OR REPLACE INTO app_config (config_key, series_prefix, last_number) VALUES (?, ?, ?)",
                (key, data_to_save["series_prefix"], data_to_save["last_number"])
            )

        try:
            if conn:
                save_to_db(conn)
            else:
                with sqlite3.connect(styles.DB_PATH) as new_conn:
                    save_to_db(new_conn)
                    new_conn.commit()
        except sqlite3.Error as e:
            messagebox.showerror("DB Save Error", f"Failed to save configuration to database for {key}: {e}")

        self._save_config_to_json(key, data_to_save)

    def _save_config_to_json(self, key, data_to_save):
        full_config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                # FIXED: Added encoding='utf-8' here
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    full_config = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        full_config[key] = data_to_save

        try:
            # FIXED: Added encoding='utf-8' and ensure_ascii=False here
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(full_config, f, indent=4, ensure_ascii=False)
            return True
        except IOError:
            messagebox.showerror("Config Save Error", f"Could not save configuration to JSON file for {key}.")
            return False
    
        
    def _print_report(self):
        if not self.tree.get_children():
            messagebox.showinfo("Print Error", "There is no data to print.")
            return

        report_data = [self.tree.item(item, 'values') for item in self.tree.get_children()]
        html_content = self._generate_html(report_data)
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html_content)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open print preview: {e}")