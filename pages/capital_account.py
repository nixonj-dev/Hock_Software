# File: pages/capital_account.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles
import tempfile
import webbrowser
import os

class CapitalAccountPage(tk.Frame):
    def __init__(self, parent, user_role="Employee"):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)
        
        self.user_role = user_role  # Store the user role
        self.total_capital = tk.StringVar(value="₹ 0.00")
        
        # Variables for filtered totals (Admin Only)
        self.filtered_credit_var = tk.StringVar(value="Credit: ₹ 0.00")
        self.filtered_debit_var = tk.StringVar(value="Debit: ₹ 0.00")

        self.from_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.to_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.filter_type_var = tk.StringVar(value="All")
        self.loan_trans_filter = {"new": True, "close": True, "due": True}
        self.filter_main_var = tk.StringVar(value="All")
        self.filter_sub_var = tk.StringVar(value="All")
        # --- NEW: Variable for the new dropdown ---
        self.filter_source_var = tk.StringVar(value="All") 
        # ------------------------------------------
        
        self._create_styles()
        self._create_widgets()
        self.fetch_and_display_data()

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=10, borderwidth=0)
        style.map("Treeview.Heading", background=[('active', '#f8f9fa')])
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=30, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', '#a9cce3')])
        
        style.configure("Edit.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_BLUE, foreground="white")
        style.map("Edit.TButton", background=[('active', '#0056b3')])
        style.configure("Remove.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_RED, foreground="white")
        style.map("Remove.TButton", background=[('active', '#b21f2d')])

    

    def _create_widgets(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        header_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        header_frame.grid(row=0, column=0, sticky="ew", padx=25, pady=(20, 10))
        tk.Label(header_frame, text="Main Capital Management", font=styles.FONT_TITLE, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).pack(side="left")

        summary_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        summary_frame.grid(row=1, column=0, sticky="ew", padx=25, pady=10)
        
        balance_card = tk.Frame(summary_frame, bg=styles.COLOR_SURFACE, bd=1, relief="solid", highlightbackground="#d5dbdb", highlightthickness=1)
        balance_card.pack(side="left", fill="x", expand=True)
        tk.Label(balance_card, text="Current Main Capital Balance", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(padx=20, pady=(10, 0))
        tk.Label(balance_card, textvariable=self.total_capital, font=("Arial", 22, "bold"), bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_BLUE).pack(padx=20, pady=(0, 10))

        action_frame = tk.Frame(summary_frame, bg=styles.COLOR_BACKGROUND)
        action_frame.pack(side="left", padx=20)
        tk.Button(action_frame, text="+ Add Capital", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat", width=15, command=lambda: self._open_transaction_dialog('Credit')).pack(pady=5, fill="x")
        tk.Button(action_frame, text="- Withdraw Capital", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white", relief="flat", width=15, command=lambda: self._open_transaction_dialog('Debit')).pack(pady=5, fill="x")
        # NEW CODE: Transfer Button
        tk.Button(action_frame, text="⇄ Transfer to GPay", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", width=15, command=self._transfer_to_gpay).pack(pady=5, fill="x")
        
        filter_container = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        filter_container.grid(row=2, column=0, sticky="ew", padx=25, pady=10)
        
        filter_frame_row1 = tk.Frame(filter_container, bg=styles.COLOR_BACKGROUND)
        filter_frame_row1.pack(fill="x", pady=(0, 5))
        
        tk.Label(filter_frame_row1, text="From:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        from_cal = DateEntry(filter_frame_row1, textvariable=self.from_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        from_cal.pack(side="left", padx=(0, 20))
        from_cal.bind("<<DateEntrySelected>>", self.fetch_and_display_data)

        tk.Label(filter_frame_row1, text="To:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        to_cal = DateEntry(filter_frame_row1, textvariable=self.to_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        to_cal.pack(side="left", padx=(0, 20))
        to_cal.bind("<<DateEntrySelected>>", self.fetch_and_display_data)

        tk.Label(filter_frame_row1, text="Filter by Type:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        
        filter_combo = ttk.Combobox(filter_frame_row1, textvariable=self.filter_type_var, 
                                    values=["All", "Capital Transactions", "Loan Transactions", "Temp Loan Transactions", "Outer Loan Transactions"],
                                    state="readonly", font=styles.FONT_BODY)
        filter_combo.pack(side="left")
        filter_combo.bind("<<ComboboxSelected>>", self._on_filter_type_change)
        # --- NEW CODE START: Add Source Dropdown ---
        tk.Label(filter_frame_row1, text="Select Type:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        
        self.source_combo = ttk.Combobox(filter_frame_row1, textvariable=self.filter_source_var, 
                                    values=["All", "Main Capital", "Daily Payment"],
                                    state="readonly", font=styles.FONT_BODY)
        self.source_combo.pack(side="left")
        self.source_combo.bind("<<ComboboxSelected>>", self._on_source_filter_change)
        # --- NEW CODE END ---
        
        print_button = tk.Button(filter_frame_row1, text="Print", font=styles.FONT_BODY_BOLD, bg="#007bff", fg="white", relief="flat", command=self._handle_report_generation)
        print_button.pack(side="right", padx=(20, 0))
        
        filter_frame_row2 = tk.Frame(filter_container, bg=styles.COLOR_BACKGROUND)
        filter_frame_row2.pack(fill="x", pady=(5, 0))

        tk.Label(filter_frame_row2, text="Main Category:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        self.main_filter_combo = ttk.Combobox(filter_frame_row2, textvariable=self.filter_main_var, state="readonly", font=styles.FONT_BODY, width=25)
        self.main_filter_combo.pack(side="left", padx=(0, 15))
        self.main_filter_combo.bind("<<ComboboxSelected>>", self._on_main_filter_change)

        tk.Label(filter_frame_row2, text="Sub Category:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        self.sub_filter_combo = ttk.Combobox(filter_frame_row2, textvariable=self.filter_sub_var, state="readonly", font=styles.FONT_BODY, width=25)
        self.sub_filter_combo.pack(side="left", fill="x", expand=True)
        self.sub_filter_combo.bind("<<ComboboxSelected>>", self._on_filter_type_change)

        tree_container = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        tree_container.grid(row=3, column=0, sticky="nsew", padx=25, pady=10)
        tree_container.rowconfigure(0, weight=1); tree_container.columnconfigure(0, weight=1)
        
        tree_frame = tk.Frame(tree_container)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        tree_frame.rowconfigure(0, weight=1); tree_frame.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(tree_frame, columns=("Date", "Time", "Description", "Credit", "Debit"), show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")
        
        self.tree.heading("Date", text="Date"); self.tree.column("Date", width=120, anchor="center")
        self.tree.heading("Time", text="Time"); self.tree.column("Time", width=120, anchor="center")
        self.tree.heading("Description", text="Description"); self.tree.column("Description", width=400)
        self.tree.heading("Credit", text="Credit (₹)"); self.tree.column("Credit", width=150, anchor="e")
        self.tree.heading("Debit", text="Debit (₹)"); self.tree.column("Debit", width=150, anchor="e")
        
        self.tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN)
        self.tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        action_button_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        action_button_frame.grid(row=4, column=0, sticky="w", padx=25, pady=(5, 10))
        
        self.remove_btn = ttk.Button(action_button_frame, text="Delete Selected", state="disabled",
                                     style="Remove.TButton", command=self._delete_transaction)
        self.remove_btn.pack(side="left")

        # --- MODIFIED: Show Totals for Admin Only ---
        if self.user_role == 'Admin':
            total_frame = tk.Frame(action_button_frame, bg=styles.COLOR_BACKGROUND)
            total_frame.pack(side="right", padx=10)

            tk.Label(total_frame, textvariable=self.filtered_debit_var, font=styles.FONT_BODY_BOLD, fg=styles.COLOR_ACCENT_RED, bg=styles.COLOR_BACKGROUND).pack(side="right", padx=10)
            tk.Label(total_frame, textvariable=self.filtered_credit_var, font=styles.FONT_BODY_BOLD, fg=styles.COLOR_ACCENT_GREEN, bg=styles.COLOR_BACKGROUND).pack(side="right", padx=10)
            tk.Label(total_frame, text="Filtered Totals:", font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(side="right")
        
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        
        self._load_filter_options()

    def _load_filter_options(self):
        """Initial load - delegates to the source filter change logic to populate categories."""
        # Triggers population of Main Category based on the default Source ('All')
        self._on_source_filter_change()
        
    def _on_source_filter_change(self, event=None):
        """Populates Main Category based on the selected Source Type."""
        source = self.filter_source_var.get()
        
        # Reset Category selections
        self.filter_main_var.set("All")
        self.filter_sub_var.set("All")
        self.sub_filter_combo['values'] = ["All"]

        # --- FIX: If Source is 'All', Main Category shows ONLY 'All' ---
        if source == "All":
            self.main_filter_combo['values'] = ["All"]
            self.fetch_and_display_data()
            return
        # ---------------------------------------------------------------

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                items = []
                
                if source == "Main Capital":
                    # Fetch from transaction_categories where category_type is Cash
                    rows = conn.execute(
                        "SELECT DISTINCT main_category FROM transaction_categories WHERE category_type = 'Cash' ORDER BY main_category"
                    ).fetchall()
                    items = [r[0] for r in rows]
                    
                elif source == "Daily Payment":
                    # Fetch from transaction_descriptions where type is Cash
                    rows = conn.execute(
                        "SELECT description FROM transaction_descriptions WHERE type = 'Cash' ORDER BY description"
                    ).fetchall()
                    items = [r[0] for r in rows]

                self.main_filter_combo['values'] = ["All"] + items
                
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Could not load categories: {e}")
        
        self.fetch_and_display_data()

    def _on_main_filter_change(self, event=None):
        """Loads Sub Categories based on selected Main Category and Source."""
        selected_main = self.filter_main_var.get()
        source = self.filter_source_var.get()
        self.filter_sub_var.set("All")
        
        if selected_main == "All":
            self.sub_filter_combo['values'] = ["All"]
            self.fetch_and_display_data()
            return

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                sub_items = []
                
                if source == "Main Capital":
                    # Fetch from transaction_categories
                    rows = conn.execute(
                        "SELECT sub_category FROM transaction_categories WHERE category_type = 'Cash' AND main_category = ? ORDER BY sub_category", 
                        (selected_main,)
                    ).fetchall()
                    sub_items = [r[0] for r in rows if r[0] != '-']

                elif source == "Daily Payment":
                    # Fetch from transaction_sub_descriptions
                    rows = conn.execute(
                        "SELECT sub_description FROM transaction_sub_descriptions WHERE type = 'Cash' AND parent_description = ? ORDER BY sub_description", 
                        (selected_main,)
                    ).fetchall()
                    sub_items = [r[0] for r in rows]

                else: # "All" - Check both tables
                    rows1 = conn.execute("SELECT sub_description FROM transaction_sub_descriptions WHERE type = 'Cash' AND parent_description = ?", (selected_main,)).fetchall()
                    rows2 = conn.execute("SELECT sub_category FROM transaction_categories WHERE category_type = 'Cash' AND main_category = ?", (selected_main,)).fetchall()
                    combined = [r[0] for r in rows1] + [r[0] for r in rows2]
                    sub_items = sorted(list(set([x for x in combined if x != '-'])))

                self.sub_filter_combo['values'] = ["All"] + sub_items
                
        except sqlite3.Error as e:
            print(f"Error loading sub-categories: {e}")
            
        self.fetch_and_display_data()

    def _on_filter_type_change(self, event=None):
        if self.filter_type_var.get() == "Loan Transactions":
            self._open_loan_transaction_type_dialog()
        else:
            self.fetch_and_display_data()

    def _open_loan_transaction_type_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Filter Loan Transactions")
        dialog.geometry("320x220")
        dialog.configure(bg=styles.COLOR_SURFACE)
        dialog.transient(self)
        dialog.grab_set()

        tk.Label(dialog, text="Show only these transaction types:",
                 font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).pack(pady=(15, 10), padx=15, anchor="w")

        new_var   = tk.BooleanVar(value=self.loan_trans_filter.get("new", True))
        close_var = tk.BooleanVar(value=self.loan_trans_filter.get("close", True))
        due_var   = tk.BooleanVar(value=self.loan_trans_filter.get("due", True))

        tk.Checkbutton(dialog, text="New Loan Transaction", variable=new_var,
                       font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(anchor="w", padx=25, pady=4)
        tk.Checkbutton(dialog, text="Close Transaction", variable=close_var,
                       font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(anchor="w", padx=25, pady=4)
        tk.Checkbutton(dialog, text="Due Transaction", variable=due_var,
                       font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(anchor="w", padx=25, pady=4)

        def on_apply():
            if not (new_var.get() or close_var.get() or due_var.get()):
                messagebox.showwarning("Selection Required", "Please select at least one type.", parent=dialog)
                return
            self.loan_trans_filter = {
                "new": new_var.get(),
                "close": close_var.get(),
                "due": due_var.get()
            }
            dialog.destroy()
            self.fetch_and_display_data()

        def on_cancel():
            dialog.destroy()
            self.filter_type_var.set("All")
            self.fetch_and_display_data()

        btn_frame = tk.Frame(dialog, bg=styles.COLOR_SURFACE)
        btn_frame.pack(pady=15)
        tk.Button(btn_frame, text="Apply", command=on_apply, font=styles.FONT_BODY_BOLD,
                  bg=styles.COLOR_ACCENT_GREEN, fg="white", padx=15).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Cancel", command=on_cancel, font=styles.FONT_BODY_BOLD,
                  bg=styles.COLOR_ACCENT_GRAY, fg="white", padx=15).pack(side="left", padx=5)

    def fetch_and_display_data(self, event=None):
        """Fetches data and updates Admin-only totals."""
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
    
                # --- Balance Calculation (Standard) ---
                total_balance = 0.0
                opening_amount = 0.0
                extra_balance = 0.0
                today_obj = datetime.datetime.now()

                cursor.execute("SELECT id, transaction_date, transaction_type, amount, description FROM MainCapitalAccount")
                all_transactions = []
                for row in cursor.fetchall():
                    try:
                        trans_date = datetime.datetime.strptime(row['transaction_date'], "%d/%m/%Y")
                        all_transactions.append({
                            'id': row['id'],
                            'date': trans_date,
                            'type': row['transaction_type'],
                            'amount': float(row['amount']),
                            'desc': row['description']
                        })
                    except (ValueError, TypeError):
                        continue

                all_transactions.sort(key=lambda x: (x['date'], x['id']))

                latest_opening = None
                for trans in all_transactions:
                    if trans['desc'] == 'Opening Capital' and trans['date'].date() <= today_obj.date():
                        latest_opening = trans

                transactions_to_sum = []
                if latest_opening:
                    opening_amount = latest_opening['amount']
                    opening_date_obj = latest_opening['date']
                    for trans in all_transactions:
                        is_after = trans['date'] > opening_date_obj
                        is_same_day_not_self = (trans['date'] == opening_date_obj and trans['id'] != latest_opening['id'])
                        if (is_after or is_same_day_not_self):
                            transactions_to_sum.append(trans)
                else:
                    transactions_to_sum = all_transactions
                
                for trans in transactions_to_sum:
                    if trans['type'] == 'Credit':
                        extra_balance += trans['amount']
                    else:
                        extra_balance -= trans['amount']

                total_balance = opening_amount + extra_balance
                self.total_capital.set(f"₹ {total_balance:,.2f}")
    
                # --- Filter Logic ---
                # 1. Convert Input Dates to YYYY-MM-DD for comparison
                try:
                    from_d = datetime.datetime.strptime(self.from_date.get(), "%d/%m/%Y").strftime("%Y-%m-%d")
                    to_d = datetime.datetime.strptime(self.to_date.get(), "%d/%m/%Y").strftime("%Y-%m-%d")
                except ValueError:
                    # Fallback default range if parsing fails
                    from_d = "0000-00-00"
                    to_d = "9999-12-31"

                # 2. Create SQL snippet to transform DB column (DD/MM/YYYY) -> YYYY-MM-DD
                date_sql = "substr(transaction_date, 7, 4) || '-' || substr(transaction_date, 4, 2) || '-' || substr(transaction_date, 1, 2)"

                filter_source = self.filter_source_var.get()
                filter_type = self.filter_type_var.get()
                filter_main = self.filter_main_var.get()
                filter_sub = self.filter_sub_var.get()
    
                params = [from_d, to_d]
                # 3. Use the transformed date_sql in the WHERE clause
                where_clauses = [f"{date_sql} BETWEEN ? AND ?"]
    
                # --- Source Filter Logic ---
                if filter_source == "Main Capital":
                    where_clauses.append("(description LIKE 'CASH CAPITAL:%' OR description LIKE 'CAPITAL:%' OR description = 'Opening Capital')")
                elif filter_source == "Daily Payment":
                    where_clauses.append("description NOT LIKE 'CASH CAPITAL:%' AND description NOT LIKE 'CAPITAL:%' AND description != 'Opening Capital'")
                
                # --- Type Filter Logic ---
                if filter_type == "Capital Transactions":
                    where_clauses.append("(description LIKE 'CASH CAPITAL:%' OR description LIKE 'CAPITAL:%' OR description = 'Opening Capital')")
                elif filter_type == "Loan Transactions":
                    sub_clauses = []
                    if self.loan_trans_filter.get("new", True):
                        sub_clauses.append("description LIKE 'New Loan%'")
                    if self.loan_trans_filter.get("close", True):
                        sub_clauses.append("description LIKE 'Loan Closed%'")
                    if self.loan_trans_filter.get("due", True):
                        sub_clauses.append("(description LIKE 'Due Payment%' OR description LIKE 'Extra Amount%' OR description LIKE 'Part Payment%')")
                    if sub_clauses:
                        where_clauses.append("(" + " OR ".join(sub_clauses) + ")")
                elif filter_type == "Temp Loan Transactions":
                    where_clauses.append("description LIKE '%Temp Loan%'")
                elif filter_type == "Outer Loan Transactions":
                    where_clauses.append("description LIKE 'Outer%'")
    
                # --- Category Filter Logic ---
                if filter_main != "All":
                    if filter_sub != "All":
                        where_clauses.append("description LIKE '%' || ? || ' - ' || ? || '%'")
                        params.extend([filter_main, filter_sub])
                    else:
                        where_clauses.append("(description LIKE '%' || ? || ' - %' OR description LIKE '%: ' || ? OR description = ?)")
                        params.extend([filter_main, filter_main, filter_main])
    
                where_sql = " AND ".join(where_clauses)
                query = f"""
                    SELECT id, transaction_date, transaction_time, transaction_type, amount, description
                    FROM capital_transactions
                    WHERE {where_sql}
                    ORDER BY id DESC
                """
    
                cursor.execute(query, params)
                transactions = cursor.fetchall()
    
                for i in self.tree.get_children():
                    self.tree.delete(i)
    
                # --- Calculate Filtered Totals & Display ---
                filtered_credit = 0.0
                filtered_debit = 0.0

                for trans in transactions:
                    if trans['transaction_type'] == 'Credit':
                        filtered_credit += trans['amount']
                    else:
                        filtered_debit += trans['amount']

                    tag = 'credit' if trans['transaction_type'] == 'Credit' else 'debit'
                    try:
                        time_obj = datetime.datetime.strptime(trans['transaction_time'], "%H:%M:%S")
                        formatted_time = time_obj.strftime("%I:%M:%S %p")
                    except ValueError:
                        formatted_time = trans['transaction_time']
    
                    amount_formatted = f"{trans['amount']:,.2f}"
                    credit_val = amount_formatted if trans['transaction_type'] == 'Credit' else ""
                    debit_val = amount_formatted if trans['transaction_type'] == 'Debit' else ""
    
                    self.tree.insert(
                        "", "end", iid=trans['id'],
                        values=(trans['transaction_date'], formatted_time, trans['description'], credit_val, debit_val),
                        tags=(tag,)
                    )
                
                self.filtered_credit_var.set(f"Credit: ₹ {filtered_credit:,.2f}")
                self.filtered_debit_var.set(f"Debit: ₹ {filtered_debit:,.2f}")
    
            self._on_tree_select()
    
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to fetch Capital data: {e}")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
    

    def _manage_categories(self, parent_dialog, update_callback):
        """Opens a popup to Add/Delete Cash Categories (Single Level)."""
        manage_win = tk.Toplevel(parent_dialog)
        manage_win.title("Manage Categories")
        manage_win.geometry("400x350")
        manage_win.transient(parent_dialog)
        manage_win.grab_set()

        # Input Area
        input_frame = tk.Frame(manage_win, bg=styles.COLOR_BACKGROUND)
        input_frame.pack(fill="x", padx=10, pady=10)

        tk.Label(input_frame, text="Category Name:", bg=styles.COLOR_BACKGROUND, font=styles.FONT_BODY).pack(side="left", padx=5)
        cat_entry = tk.Entry(input_frame, font=styles.FONT_BODY, width=20)
        cat_entry.pack(side="left", padx=5)

        # Treeview Area
        tree_frame = tk.Frame(manage_win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        cat_tree = ttk.Treeview(tree_frame, columns=("Category",), show="headings", height=10)
        cat_tree.heading("Category", text="Category Name")
        cat_tree.column("Category", width=300)
        cat_tree.pack(side="left", fill="both", expand=True)
        
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=cat_tree.yview)
        scroll.pack(side="right", fill="y")
        cat_tree.configure(yscrollcommand=scroll.set)

        def load_cats():
            for i in cat_tree.get_children(): cat_tree.delete(i)
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    # We use 'main_category' column to store the single category name
                    rows = conn.execute("SELECT id, main_category FROM transaction_categories WHERE category_type='Cash' ORDER BY main_category").fetchall()
                    for r in rows: cat_tree.insert("", "end", iid=r[0], values=(r[1],))
            except Exception: pass

        def add_cat():
            name = cat_entry.get().strip()
            if name:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    # Insert 'name' into main_category, leave sub_category empty or dash
                    conn.execute("INSERT INTO transaction_categories (category_type, main_category, sub_category) VALUES ('Cash', ?, '-')", (name,))
                cat_entry.delete(0, tk.END)
                load_cats(); update_callback()
            else:
                messagebox.showerror("Error", "Enter a category name.", parent=manage_win)

        def del_cat():
            sel = cat_tree.selection()
            if sel:
                if messagebox.askyesno("Confirm", "Delete selected category?", parent=manage_win):
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM transaction_categories WHERE id=?", (sel[0],))
                    load_cats(); update_callback()

        tk.Button(input_frame, text="Add", command=add_cat, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=styles.FONT_BODY_BOLD).pack(side="left", padx=10)
        tk.Button(manage_win, text="Delete Selected", command=del_cat, bg=styles.COLOR_ACCENT_RED, fg="white", font=styles.FONT_BODY_BOLD).pack(pady=10)
        
        load_cats()

    def _manage_categories(self, parent_dialog, update_callback):
        """Opens a popup to Add/Delete Cash categories."""
        manage_win = tk.Toplevel(parent_dialog)
        manage_win.title("Manage Cash Categories")
        manage_win.geometry("500x400")
        manage_win.transient(parent_dialog)
        manage_win.grab_set()

        # Input Area
        input_frame = tk.Frame(manage_win, bg=styles.COLOR_BACKGROUND)
        input_frame.pack(fill="x", padx=10, pady=10)

        tk.Label(input_frame, text="Main Category:", bg=styles.COLOR_BACKGROUND, font=styles.FONT_BODY).grid(row=0, column=0, padx=5, sticky="w")
        main_entry = tk.Entry(input_frame, font=styles.FONT_BODY, width=20)
        main_entry.grid(row=1, column=0, padx=5)

        tk.Label(input_frame, text="Sub Category:", bg=styles.COLOR_BACKGROUND, font=styles.FONT_BODY).grid(row=0, column=1, padx=5, sticky="w")
        sub_entry = tk.Entry(input_frame, font=styles.FONT_BODY, width=20)
        sub_entry.grid(row=1, column=1, padx=5)

        # Treeview Area
        tree_frame = tk.Frame(manage_win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        cols = ("Main", "Sub")
        cat_tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=10)
        cat_tree.heading("Main", text="Main Category")
        cat_tree.heading("Sub", text="Sub Category")
        cat_tree.column("Main", width=150)
        cat_tree.column("Sub", width=150)
        cat_tree.pack(side="left", fill="both", expand=True)
        
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=cat_tree.yview)
        scroll.pack(side="right", fill="y")
        cat_tree.configure(yscrollcommand=scroll.set)

        def load_cats():
            for i in cat_tree.get_children(): cat_tree.delete(i)
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    rows = conn.execute("SELECT id, main_category, sub_category FROM transaction_categories WHERE category_type='Cash' ORDER BY main_category, sub_category").fetchall()
                    for r in rows: cat_tree.insert("", "end", iid=r[0], values=(r[1], r[2]))
            except Exception: pass

        def add_cat():
            m, s = main_entry.get().strip(), sub_entry.get().strip()
            if m and s:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.execute("INSERT INTO transaction_categories (category_type, main_category, sub_category) VALUES ('Cash', ?, ?)", (m, s))
                main_entry.delete(0, tk.END); sub_entry.delete(0, tk.END)
                load_cats(); update_callback()
            else:
                messagebox.showerror("Error", "Enter both Main and Sub categories.", parent=manage_win)

        def del_cat():
            sel = cat_tree.selection()
            if sel:
                if messagebox.askyesno("Confirm", "Delete selected category?", parent=manage_win):
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM transaction_categories WHERE id=?", (sel[0],))
                    load_cats(); update_callback()

        tk.Button(input_frame, text="Add New", command=add_cat, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=styles.FONT_BODY_BOLD).grid(row=1, column=2, padx=10)
        tk.Button(manage_win, text="Delete Selected", command=del_cat, bg=styles.COLOR_ACCENT_RED, fg="white", font=styles.FONT_BODY_BOLD).pack(pady=10)
        
        load_cats()

    def _manage_categories(self, parent_dialog, update_callback):
        """Opens a two-pane window to manage Main and Sub categories separately."""
        manage_win = tk.Toplevel(parent_dialog)
        manage_win.title("Manage Cash Categories")
        manage_win.geometry("600x450")
        manage_win.transient(parent_dialog)
        manage_win.grab_set()

        # Layout: Two columns
        manage_win.columnconfigure(0, weight=1)
        manage_win.columnconfigure(1, weight=1)
        manage_win.rowconfigure(0, weight=1)

        # --- LEFT PANE: Main Categories ---
        left_frame = tk.LabelFrame(manage_win, text="Main Categories", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, padx=10, pady=10)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        left_frame.rowconfigure(0, weight=1)
        left_frame.columnconfigure(0, weight=1)

        # Listbox for Main Categories
        main_list = tk.Listbox(left_frame, font=styles.FONT_BODY, exportselection=False)
        main_list.grid(row=0, column=0, sticky="nsew")
        main_scroll = ttk.Scrollbar(left_frame, orient="vertical", command=main_list.yview)
        main_scroll.grid(row=0, column=1, sticky="ns")
        main_list.config(yscrollcommand=main_scroll.set)

        # Buttons for Main
        main_btn_frame = tk.Frame(left_frame, bg=styles.COLOR_BACKGROUND)
        main_btn_frame.grid(row=1, column=0, columnspan=2, pady=5)
        
        # --- RIGHT PANE: Sub Categories ---
        right_frame = tk.LabelFrame(manage_win, text="Sub Categories", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, padx=10, pady=10)
        right_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        right_frame.rowconfigure(0, weight=1)
        right_frame.columnconfigure(0, weight=1)

        # Listbox for Sub Categories
        sub_list = tk.Listbox(right_frame, font=styles.FONT_BODY, exportselection=False)
        sub_list.grid(row=0, column=0, sticky="nsew")
        sub_scroll = ttk.Scrollbar(right_frame, orient="vertical", command=sub_list.yview)
        sub_scroll.grid(row=0, column=1, sticky="ns")
        sub_list.config(yscrollcommand=sub_scroll.set)

        # Buttons for Sub
        sub_btn_frame = tk.Frame(right_frame, bg=styles.COLOR_BACKGROUND)
        sub_btn_frame.grid(row=1, column=0, columnspan=2, pady=5)

        # --- Logic Functions ---
        def load_mains():
            main_list.delete(0, tk.END)
            sub_list.delete(0, tk.END)
            with sqlite3.connect(styles.DB_PATH) as conn:
                rows = conn.execute("SELECT DISTINCT main_category FROM transaction_categories WHERE category_type='Cash' ORDER BY main_category").fetchall()
                for r in rows:
                    main_list.insert(tk.END, r[0])

        def on_main_select(event):
            sel = main_list.curselection()
            sub_list.delete(0, tk.END)
            if sel:
                main_cat = main_list.get(sel[0])
                with sqlite3.connect(styles.DB_PATH) as conn:
                    rows = conn.execute("SELECT sub_category FROM transaction_categories WHERE category_type='Cash' AND main_category=? ORDER BY sub_category", (main_cat,)).fetchall()
                    for r in rows:
                        if r[0] != '-': # Don't show the placeholder if it exists
                            sub_list.insert(tk.END, r[0])

        main_list.bind("<<ListboxSelect>>", on_main_select)

        # --- Main Category Actions ---
        def add_main():
            new_main = simpledialog.askstring("Add Main Category", "Enter Main Category Name:", parent=manage_win)
            if new_main and new_main.strip():
                with sqlite3.connect(styles.DB_PATH) as conn:
                    # Insert with a placeholder sub-category to ensure it exists in DB
                    conn.execute("INSERT INTO transaction_categories (category_type, main_category, sub_category) VALUES ('Cash', ?, '-')", (new_main.strip(),))
                load_mains()
                update_callback()

        def del_main():
            sel = main_list.curselection()
            if not sel: return
            main_cat = main_list.get(sel[0])
            if messagebox.askyesno("Confirm", f"Delete '{main_cat}' and all its sub-categories?", parent=manage_win):
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.execute("DELETE FROM transaction_categories WHERE category_type='Cash' AND main_category=?", (main_cat,))
                load_mains()
                update_callback()

        tk.Button(main_btn_frame, text="Add", command=add_main, bg=styles.COLOR_ACCENT_GREEN, fg="white", width=8).pack(side="left", padx=5)
        tk.Button(main_btn_frame, text="Delete", command=del_main, bg=styles.COLOR_ACCENT_RED, fg="white", width=8).pack(side="left", padx=5)

        # --- Sub Category Actions ---
        def add_sub():
            sel_main = main_list.curselection()
            if not sel_main:
                messagebox.showerror("Error", "Please select a Main Category first.", parent=manage_win)
                return
            main_cat = main_list.get(sel_main[0])
            
            new_sub = simpledialog.askstring("Add Sub Category", f"Enter Sub Category for '{main_cat}':", parent=manage_win)
            if new_sub and new_sub.strip():
                with sqlite3.connect(styles.DB_PATH) as conn:
                    # Check if placeholder exists and remove it if adding a real sub
                    conn.execute("DELETE FROM transaction_categories WHERE category_type='Cash' AND main_category=? AND sub_category='-'", (main_cat,))
                    conn.execute("INSERT INTO transaction_categories (category_type, main_category, sub_category) VALUES ('Cash', ?, ?)", (main_cat, new_sub.strip()))
                on_main_select(None) # Refresh sub list
                update_callback()

        def del_sub():
            sel_sub = sub_list.curselection()
            sel_main = main_list.curselection()
            if not sel_sub or not sel_main: return
            
            sub_cat = sub_list.get(sel_sub[0])
            main_cat = main_list.get(sel_main[0])
            
            if messagebox.askyesno("Confirm", f"Delete sub-category '{sub_cat}'?", parent=manage_win):
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.execute("DELETE FROM transaction_categories WHERE category_type='Cash' AND main_category=? AND sub_category=?", (main_cat, sub_cat))
                    # If no subs left, re-insert placeholder so Main doesn't disappear
                    count = conn.execute("SELECT COUNT(*) FROM transaction_categories WHERE category_type='Cash' AND main_category=?", (main_cat,)).fetchone()[0]
                    if count == 0:
                        conn.execute("INSERT INTO transaction_categories (category_type, main_category, sub_category) VALUES ('Cash', ?, '-')", (main_cat,))
                on_main_select(None)
                update_callback()

        tk.Button(sub_btn_frame, text="Add", command=add_sub, bg=styles.COLOR_ACCENT_GREEN, fg="white", width=8).pack(side="left", padx=5)
        tk.Button(sub_btn_frame, text="Delete", command=del_sub, bg=styles.COLOR_ACCENT_RED, fg="white", width=8).pack(side="left", padx=5)

        load_mains()

    def _open_transaction_dialog(self, transaction_type, is_edit=False, trans_data=None):
        title = "Edit Transaction" if is_edit else ("Add Main Capital" if transaction_type == 'Credit' else "Withdraw Main Capital")
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.geometry("250x300")
        dialog.transient(self)
        dialog.grab_set()

        amount_var = tk.DoubleVar()
        main_var = tk.StringVar()
        sub_var = tk.StringVar()
        type_var = tk.StringVar(value=transaction_type)

        # --- Logic: Auto-select text in Amount box ---
        def select_all(event):
            event.widget.select_range(0, 'end')
            event.widget.icursor('end')
            return 'break' # Prevent default handling

        # Dropdown Helpers
        def get_mains():
            with sqlite3.connect(styles.DB_PATH) as conn:
                return [r[0] for r in conn.execute("SELECT DISTINCT main_category FROM transaction_categories WHERE category_type='Cash' ORDER BY main_category")]

        def get_subs(main):
            with sqlite3.connect(styles.DB_PATH) as conn:
                # Exclude the placeholder '-'
                return [r[0] for r in conn.execute("SELECT sub_category FROM transaction_categories WHERE category_type='Cash' AND main_category=? AND sub_category != '-' ORDER BY sub_category", (main,))]

        def update_sub_combo(event=None):
            subs = get_subs(main_var.get())
            sub_combo['values'] = subs
            if subs: sub_combo.current(0)
            else: sub_var.set("")

        def refresh_combos():
            mains = get_mains()
            main_combo['values'] = mains
            if mains and not is_edit:
                main_combo.current(0)
                update_sub_combo()

        # Parse Existing Data for Edit
        if is_edit and trans_data:
            amount_var.set(trans_data['amount'])
            clean_desc = trans_data['description'].replace("CASH CAPITAL: ", "").replace("CAPITAL: ", "").replace("Capital Amount : ", "")
            if " - " in clean_desc:
                m, s = clean_desc.split(" - ", 1)
                main_var.set(m)
                sub_combo['values'] = get_subs(m)
                sub_var.set(s)
            else:
                main_var.set(clean_desc)

        # UI Layout
        if is_edit:
            tk.Label(dialog, text="Type:", font=styles.FONT_BODY).pack(pady=(10,0))
            ttk.Combobox(dialog, textvariable=type_var, values=["Credit", "Debit"], state="readonly").pack(pady=5, padx=20, fill="x")

        tk.Label(dialog, text="Amount (₹):", font=styles.FONT_BODY).pack(pady=(10,0))
        amt_entry = tk.Entry(dialog, textvariable=amount_var, font=styles.FONT_BODY)
        amt_entry.pack(pady=5, padx=20, fill="x")
        
        # Bind events for auto-selection
        amt_entry.bind("<FocusIn>", select_all)
        amt_entry.bind("<Button-1>", lambda e: dialog.after(10, select_all, e)) # Delay slightly for mouse click

        tk.Label(dialog, text="Main Category:", font=styles.FONT_BODY).pack(pady=(10,0))
        main_combo = ttk.Combobox(dialog, textvariable=main_var, values=get_mains(), state="readonly", font=styles.FONT_BODY)
        main_combo.pack(pady=5, padx=20, fill="x")
        main_combo.bind("<<ComboboxSelected>>", update_sub_combo)

        tk.Label(dialog, text="Sub Category:", font=styles.FONT_BODY).pack(pady=(10,0))
        sub_combo = ttk.Combobox(dialog, textvariable=sub_var, state="readonly", font=styles.FONT_BODY)
        sub_combo.pack(pady=5, padx=20, fill="x")
        
        if not is_edit:
            mains = get_mains()
            if mains:
                main_combo.current(0)
                update_sub_combo()
            amt_entry.focus_set() # Focus amount box immediately

        tk.Button(dialog, text="Manage Categories", command=lambda: self._manage_categories(dialog, refresh_combos), bg="#6c757d", fg="white").pack(pady=10)

        def on_save():
            amt = amount_var.get()
            m, s = main_var.get(), sub_var.get()
            if amt <= 0: return messagebox.showerror("Error", "Amount must be > 0", parent=dialog)
            if not m or not s: return messagebox.showerror("Error", "Select Main and Sub Category", parent=dialog)
            
            final_desc = f"CASH CAPITAL: {m} - {s}"
            
            if is_edit: self._update_transaction(trans_data, amt, final_desc, type_var.get())
            else: self._save_transaction(transaction_type, amt, final_desc)
            dialog.destroy()

        tk.Button(dialog, text="Save", command=on_save, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=styles.FONT_BODY_BOLD).pack(pady=10)

    def _save_transaction(self, transaction_type, amount, description):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                current_date = datetime.date.today().strftime("%d/%m/%Y")
                current_time = datetime.datetime.now().strftime("%H:%M:%S")
                
                # --- CHANGED: We save the EXACT description to both tables now.
                # No more adding "CAPITAL: " prefix here, because description already has "CASH CAPITAL: "
                cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, transaction_type, amount, description))
                cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, transaction_type, amount, description))
                
                conn.commit()
            self.fetch_and_display_data()
            messagebox.showinfo("Success", "Transaction saved successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save transaction: {e}")

    def _transfer_to_gpay(self):
        """Debits Cash Capital and Credits GPay Capital."""
        amount = simpledialog.askfloat("Transfer to GPay", "Enter amount to transfer to GPay Capital:", parent=self)
        
        if not amount or amount <= 0:
            return
            
        if messagebox.askyesno("Confirm Transfer", f"Are you sure you want to transfer ₹ {amount:,.2f} from Cash to GPay?", parent=self):
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cursor = conn.cursor()
                    current_date = datetime.date.today().strftime("%d/%m/%Y")
                    current_time = datetime.datetime.now().strftime("%H:%M:%S")
                    
                    # 1. Debit from Cash Capital
                    cash_desc = "CASH CAPITAL: Transfer - To GPay"
                    cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, 'Debit', amount, cash_desc))
                    cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, 'Debit', amount, cash_desc))
                    
                    # 2. Credit to GPay Capital
                    gpay_desc = "Gpay Capital : Transfer - From Cash"
                    cursor.execute("INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, 'Credit', amount, gpay_desc))
                    log_desc = f"Capital: {gpay_desc}"
                    cursor.execute("INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, 'Incoming', amount, log_desc))
                    
                    conn.commit()
                
                self.fetch_and_display_data()
                messagebox.showinfo("Success", f"₹ {amount:,.2f} successfully transferred to GPay Capital.", parent=self)
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", f"Transfer failed: {e}", parent=self)

    # ### MODIFIED: Updated check for the new description format ###
    # def _is_transaction_modifiable(self, selected_id):
    #     if not selected_id: return False
    #     item = self.tree.item(selected_id, 'values');
    #     if not item: return False
    #     return item[2].startswith("CAPITAL: Capital Amount :")

    def _on_tree_select(self, event=None):
        selected_id = self.tree.selection()[0] if self.tree.selection() else None
        if self._is_transaction_modifiable(selected_id): self.remove_btn.config(state="normal")
        else: self.remove_btn.config(state="disabled")

    # ### MODIFIED: Fetches from capital_transactions table ###
    def _get_transaction_from_db(self, trans_id):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                result = conn.cursor().execute("SELECT * FROM capital_transactions WHERE id = ?", (trans_id,)).fetchone()
                return dict(result) if result else None
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to fetch transaction details: {e}"); return None

    def _edit_transaction(self):
        if not self.tree.selection(): return
        selected_id = int(self.tree.selection()[0])
        trans_data = self._get_transaction_from_db(selected_id)
        if trans_data:
            # We need to remove the 'CAPITAL: ' prefix before showing it in the dialog
            original_desc = trans_data['description'].replace("CAPITAL: ", "", 1)
            trans_data['description'] = original_desc
            self._open_transaction_dialog(trans_data['transaction_type'], is_edit=True, trans_data=trans_data)

    # ### MODIFIED: Updates both capital_transactions and MainCapitalAccount tables ###
    def _update_transaction(self, old_trans_data, new_amount, new_description, new_type):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                # --- CHANGED: Use new_description directly (it already has CASH CAPITAL prefix)
                cursor.execute(
                    "UPDATE capital_transactions SET amount = ?, description = ?, transaction_type = ? WHERE id = ?",
                    (new_amount, new_description, new_type, old_trans_data['id'])
                )
                
                # For MainCapitalAccount, we try to match the OLD description to find the record
                # Note: old_trans_data['description'] comes from DB, so it matches exactly
                cursor.execute(
                    "UPDATE MainCapitalAccount SET amount = ?, description = ?, transaction_type = ? WHERE transaction_date = ? AND transaction_time = ? AND description = ?",
                    (new_amount, new_description, new_type, old_trans_data['transaction_date'], old_trans_data['transaction_time'], old_trans_data['description'])
                )

            self.fetch_and_display_data()
            messagebox.showinfo("Success", "Transaction updated successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to update transaction: {e}")
    
    # ### MODIFIED: Deletes from both capital_transactions and MainCapitalAccount tables ###
    def _delete_transaction(self):
        if not self.tree.selection(): return
        selected_id = int(self.tree.selection()[0])
        trans_data = self._get_transaction_from_db(selected_id)
        if not trans_data: return
        
        if not messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete?\n\n'{trans_data['description']}'"): return
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                # 1. Delete from log
                cursor.execute("DELETE FROM capital_transactions WHERE id = ?", (trans_data['id'],))
                
                # 2. Delete from Balance table
                # --- CHANGED: We use the description exactly as is, since both tables match now
                cursor.execute(
                    "DELETE FROM MainCapitalAccount WHERE transaction_date = ? AND transaction_time = ? AND description = ?",
                    (trans_data['transaction_date'], trans_data['transaction_time'], trans_data['description'])
                )

            self.fetch_and_display_data()
            messagebox.showinfo("Success", "Transaction deleted successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to delete transaction: {e}")

    def _is_transaction_modifiable(self, selected_id):
        if not selected_id: return False
        item = self.tree.item(selected_id, 'values')
        if not item: return False
        # --- CHANGED: Recognizes the new prefix
        return item[2].startswith("CASH CAPITAL:") or item[2].startswith("CAPITAL:")

    def _handle_report_generation(self):
        items = self.tree.get_children()
        if not items: messagebox.showinfo("No Data", "There is no data in the table to generate a report."); return
        report_data = [self.tree.item(item, 'values') for item in items]
        html_content = self._generate_capital_report_html(report_data)
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                report_path = f.name; f.write(html_content)
            webbrowser.open(f'file://{os.path.realpath(report_path)}')
        except Exception as e: messagebox.showerror("Preview Error", f"Could not open the report in browser:\n{e}")

    def _generate_capital_report_html(self, report_data):
        from_date_str, to_date_str, print_timestamp = self.from_date.get(), self.to_date.get(), datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
        title_filename = f"CAPITAL-REPORT-{from_date_str.replace('/', '-')}-{to_date_str.replace('/', '-')}"
        rows_html, total_credit, total_debit = "", 0.0, 0.0
        for row in report_data:
            date, time, desc, credit, debit = row
            if credit: total_credit += float(credit.replace(',', ''))
            if debit: total_debit += float(debit.replace(',', ''))
            rows_html += f"<tr><td>{date}</td><td>{time}</td><td>{desc}</td><td class='credit text-right'>{credit}</td><td class='debit text-right'>{debit}</td></tr>"
        return f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><title>{title_filename}</title><style>@import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap'); body {{ font-family: 'Roboto', sans-serif; margin: 0; padding: 0;  color: #343a40; }} .container {{ max-width: 1100px; margin: 20px auto; padding: 25px; border-radius: 8px; }} .header {{ text-align: center; border-bottom: 2px solid #007bff; padding-bottom: 15px; margin-bottom: 25px; position: relative; }} .header h1 {{ margin: 0; color: #212529; font-size: 26px; }} .header p {{ margin: 5px 0 0; color: #495057; font-size: 16px; }} .print-time {{ position: absolute; top: 0; left: 0; font-size: 12px; color: #6c757d; }} table {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 14px; }} th, td {{ border: 1px solid #dee2e6; padding: 12px; text-align: left; }} thead {{ background-color: #e9ecef; }} th {{ font-weight: 500; color: #495057; }} tfoot td {{ font-weight: 700; background-color: #f1f3f5; }} .credit {{ color: #28a745; }} .debit {{ color: #dc3545; }} .text-right {{ text-align: right; }}</style></head><body><div class="container"><div class="header"><div class="print-time">Printed on: {print_timestamp}</div><h1>Capital Report</h1><p>For the period: {from_date_str} to {to_date_str}</p></div><table><thead><tr><th>Date</th><th>Time</th><th>Description</th><th class="text-right">Credit (₹)</th><th class="text-right">Debit (₹)</th></tr></thead><tbody>{rows_html}</tbody><tfoot><tr><td colspan="3" class="text-right"><strong>Total</strong></td><td class="text-right credit"><strong>{total_credit:,.2f}</strong></td><td class="text-right debit"><strong>{total_debit:,.2f}</strong></td></tr></tfoot></table></div></body></html>"""