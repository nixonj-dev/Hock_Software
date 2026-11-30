# File: pages/dashboard_page.py
# MODIFIED: Updated loan_tables list to include BoxLoanGold and BoxLoanSilver for accurate counts.

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
import threading
import json # <--- Add this
import os   # <--- Add this
import app_styles as styles
from pages.gold_rate_dialog import GoldRateDialog
from pages.dropbox_backup import DropboxBackup
from pages.web_backup import WebBackup
from pages.terabox_backup import TeraBoxBackup

class DashboardPage(tk.Frame):
    def __init__(self, parent, logged_in_user="Guest"):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)

        self.logged_in_user_var = tk.StringVar(value=f"👤 {logged_in_user}")
        self.time_var = tk.StringVar()
        self.date_var = tk.StringVar()
        self.cash_capital_var = tk.StringVar(value="₹ 0.00")
        self.gpay_capital_var = tk.StringVar(value="₹ 0.00")
        self.active_loans_var = tk.StringVar(value="0")
        self.overdue_loans_var = tk.StringVar(value="0")
        
        self.gold_market_rate_var = tk.StringVar(value="₹ 0.00")
        self.silver_market_rate_var = tk.StringVar(value="₹ 0.00")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=0)
        self.rowconfigure(2, weight=1)  # Recent Cash & GPay Activity
        self.rowconfigure(3, weight=1)  # 1-Year Old Outer Loans

        self._create_styles()
        self._create_widgets()
        
        self._update_dashboard_data()
        self._update_clock()

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=5, borderwidth=0)
        style.map("Treeview.Heading", background=[('active', '#f8f9fa')])
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=25, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', '#a9cce3')])

    def _create_widgets(self):
        # ── ROW 0: Compact Hero Frame (Clock/Rates + Cash Capital) ───────────
        hero_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        hero_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(10, 4))
        hero_frame.columnconfigure((0, 1), weight=1)

        clock_card = tk.Frame(hero_frame, bg=styles.COLOR_PRIMARY_TEXT)
        clock_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        clock_card.columnconfigure(0, weight=1)
        clock_card.rowconfigure(0, weight=0)
        clock_card.rowconfigure(1, weight=0)
        clock_card.rowconfigure(2, weight=1)
        
        time_frame = tk.Frame(clock_card, bg=styles.COLOR_PRIMARY_TEXT)
        time_frame.grid(row=0, column=0, sticky="ew", pady=(6, 2))
        
        tk.Label(time_frame, textvariable=self.date_var, font=styles.FONT_CLOCK_DATE, bg=styles.COLOR_PRIMARY_TEXT, fg="#bdc3c7").pack()
        tk.Label(time_frame, textvariable=self.time_var, font=("Arial", 22, "bold"), bg=styles.COLOR_PRIMARY_TEXT, fg=styles.COLOR_SURFACE).pack(pady=(0, 2))

        ttk.Separator(clock_card, orient='horizontal').grid(row=1, column=0, sticky='ew', padx=15)

        rates_frame = tk.Frame(clock_card, bg=styles.COLOR_PRIMARY_TEXT)
        rates_frame.grid(row=2, column=0, sticky="nsew", pady=(2, 6))
        rates_frame.columnconfigure((0, 1), weight=1)
        
        gold_rate_frame = tk.Frame(rates_frame, bg=styles.COLOR_PRIMARY_TEXT)
        gold_rate_frame.grid(row=0, column=0, sticky="nsew")
        tk.Label(gold_rate_frame, text="Gold Rate (g)", font=styles.FONT_CLOCK_DATE, bg=styles.COLOR_PRIMARY_TEXT, fg="#bdc3c7").pack(pady=(2, 0))
        tk.Label(gold_rate_frame, textvariable=self.gold_market_rate_var, font=("Arial", 18, "bold"), bg=styles.COLOR_PRIMARY_TEXT, fg="#DAA520").pack(pady=(0, 2))
        
        silver_rate_frame = tk.Frame(rates_frame, bg=styles.COLOR_PRIMARY_TEXT)
        silver_rate_frame.grid(row=0, column=1, sticky="nsew")
        tk.Label(silver_rate_frame, text="Silver Rate (g)", font=styles.FONT_CLOCK_DATE, bg=styles.COLOR_PRIMARY_TEXT, fg="#bdc3c7").pack(pady=(2, 0))
        tk.Label(silver_rate_frame, textvariable=self.silver_market_rate_var, font=("Arial", 18, "bold"), bg=styles.COLOR_PRIMARY_TEXT, fg="#7f8c8d").pack(pady=(0, 2))

        capital_card = tk.Frame(hero_frame, bg=styles.COLOR_SURFACE, highlightbackground="#d5dbdb", highlightthickness=1)
        capital_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        
        top_bar_frame = tk.Frame(capital_card, bg=styles.COLOR_SURFACE)
        top_bar_frame.pack(fill="x", padx=10, pady=(4, 0))
        tk.Label(top_bar_frame, textvariable=self.logged_in_user_var, font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(side="right")

        tk.Label(capital_card, text="Cash Capital", font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(pady=(0, 0))
        tk.Label(capital_card, textvariable=self.cash_capital_var, font=("Arial", 26, "bold"), bg=styles.COLOR_SURFACE, fg=styles.COLOR_PRIMARY_TEXT).pack(pady=(0, 6), padx=15, expand=True)

        gold_rate_button = tk.Button(capital_card, text="Set/Edit Today's Gold Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", command=self._open_gold_rate_editor)
        gold_rate_button.pack(pady=(0, 8), padx=15, fill="x")

        # ── ROW 1: Compact Stat Cards ────────────────────────────────────────
        stats_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        stats_frame.grid(row=1, column=0, sticky="ew", padx=15, pady=4)
        stats_frame.columnconfigure((0, 1, 2), weight=1)
        
        self._create_stat_card(stats_frame, 0, "GPay Capital", self.gpay_capital_var, "📱")
        self._create_stat_card(stats_frame, 1, "Active Loans", self.active_loans_var, "📄", value_color=styles.COLOR_ACCENT_GREEN)
        self._create_stat_card(stats_frame, 2, "Overdue Loans", self.overdue_loans_var, "⚠️", value_color=styles.COLOR_ACCENT_RED)

        # ── ROW 2: Recent Cash & GPay Activity (Shows 5+ Rows Clearly) ───────
        activity_container = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        activity_container.grid(row=2, column=0, sticky="nsew", padx=20, pady=4)
        activity_container.columnconfigure((0, 1), weight=1, uniform="activity_cols")
        activity_container.rowconfigure(0, weight=1)
        
        cash_activity_frame = tk.Frame(activity_container, bg=styles.COLOR_BACKGROUND)
        cash_activity_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(cash_activity_frame, text="Recent Cash Activity", font=("Arial", 11, "bold"), bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).pack(anchor="w", pady=(0, 3))
        self.cash_tree = self._create_activity_tree(cash_activity_frame)

        gpay_activity_frame = tk.Frame(activity_container, bg=styles.COLOR_BACKGROUND)
        gpay_activity_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(gpay_activity_frame, text="Recent GPay Activity", font=("Arial", 11, "bold"), bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).pack(anchor="w", pady=(0, 3))
        self.gpay_tree = self._create_activity_tree(gpay_activity_frame)

        # ── ROW 3: 1-Year Old Outer Release Loans Table ──────────────────────
        outer_release_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        outer_release_frame.grid(row=3, column=0, sticky="nsew", padx=20, pady=(4, 10))
        outer_release_frame.columnconfigure(0, weight=1)
        outer_release_frame.rowconfigure(1, weight=1)
        
        tk.Label(
            outer_release_frame, 
            text="🚨 1-Year Old Outer Loans (Due for Release / Renewal)", 
            font=("Arial", 11, "bold"), 
            bg=styles.COLOR_BACKGROUND, 
            fg="#d35400"
        ).grid(row=0, column=0, sticky="w", pady=(0, 3))
        
        self.outer_release_tree = self._create_outer_release_tree(outer_release_frame)

    def _create_activity_tree(self, parent):
        tree_frame = tk.Frame(parent, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        tree_frame.pack(fill="both", expand=True)

        tree = ttk.Treeview(tree_frame, columns=("Time", "Description", "Amount"), show="headings", height=5)
        tree.heading("Time", text="Time")
        tree.column("Time", width=92, minwidth=85, anchor="center", stretch=False)

        tree.heading("Description", text="Description")
        tree.column("Description", width=180, minwidth=120, anchor="w", stretch=True)

        tree.heading("Amount", text="Amount")
        tree.column("Amount", width=110, minwidth=95, anchor="e", stretch=False)
        
        tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN)
        tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        
        return tree

    def _create_stat_card(self, parent, col, title, var, icon, value_color=None):
        card = tk.Frame(parent, bg="white", bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        card.grid(row=0, column=col, sticky="ew", padx=5, pady=2)
        tk.Label(card, text=icon, font=("Arial", 20), bg="white").pack(side="left", padx=12, pady=6)
        text_frame = tk.Frame(card, bg="white")
        text_frame.pack(side="left", pady=6)
        tk.Label(text_frame, text=title, font=styles.FONT_BODY, bg="white", fg=styles.COLOR_SECONDARY_TEXT).pack(anchor="w")
        display_color = value_color if value_color else styles.COLOR_PRIMARY_TEXT
        tk.Label(text_frame, textvariable=var, font=("Arial", 15, "bold"), bg="white", fg=display_color).pack(anchor="w")

    def _create_outer_release_tree(self, parent):
        tree_frame = tk.Frame(parent, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        tree_frame.grid(row=1, column=0, sticky="nsew")

        cols = ("LoanNo", "OuterNo", "OuterPlace", "OuterAmt", "OuterDate", "Status")
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=5)
        
        tree.heading("LoanNo", text="Main Loan(s)"); tree.column("LoanNo", width=150, anchor="w")
        tree.heading("OuterNo", text="Outer No"); tree.column("OuterNo", width=100, anchor="center")
        tree.heading("OuterPlace", text="Place"); tree.column("OuterPlace", width=120, anchor="center")
        tree.heading("OuterAmt", text="Amount (₹)"); tree.column("OuterAmt", width=100, anchor="e")
        tree.heading("OuterDate", text="Outer Date"); tree.column("OuterDate", width=100, anchor="center")
        tree.heading("Status", text="Status"); tree.column("Status", width=100, anchor="center")
        
        tree.tag_configure('urgent', background='#fadbd8', foreground='#900C3F', font=("Arial", 9, "bold"))
        tree.tag_configure('due_today', background='#fcf3cf', foreground='#b7950b', font=("Arial", 9, "bold"))
        tree.tag_configure('group_header', background='#ebedef', foreground='#2c3e50', font=("Arial", 10, "bold"))
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)

        def on_double_click(event):
            region = tree.identify_region(event.x, event.y)
            if region != "cell":
                return
            
            col_id = tree.identify_column(event.x)
            item_id = tree.identify_row(event.y)
            if not item_id:
                return
            
            if col_id in ("#1", "#2"):
                col_idx = int(col_id.replace("#", "")) - 1
                item_values = tree.item(item_id, "values")
                
                if item_values and len(item_values) > col_idx and str(item_values[col_idx]).strip():
                    text_to_copy = str(item_values[col_idx]).strip()
                    if not text_to_copy.startswith("📅") and not text_to_copy.startswith("Count:"):
                        self.clipboard_clear()
                        self.clipboard_append(text_to_copy)
                        messagebox.showinfo("Copied", f"Copied to clipboard:\n{text_to_copy}", parent=self)
                        
        tree.bind("<Double-1>", on_double_click)
        
        return tree

    def _open_gold_rate_editor(self):
         """Opens the dialog to edit the current day's gold rates."""
         GoldRateDialog(self, edit_mode=True)

    # Add this method inside DashboardPage class
    def _open_layout_editor(self):
        """Opens a window to adjust print layout coordinates (mm)."""
        editor = tk.Toplevel(self)
        editor.title("Adjust Print Layout (mm)")
        editor.geometry("400x500")
        editor.transient(self)
        editor.grab_set()

        # Import defaults locally to ensure we have the structure
        from pages.customer_print import DEFAULT_LAYOUT, CONFIG_FILE

        # Load current config
        current_config = DEFAULT_LAYOUT.copy()
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    current_config.update(json.load(f))
            except Exception: pass

        # Create UI
        tk.Label(editor, text="Adjust Top & Left margins (in mm)", font=("Arial", 12, "bold")).pack(pady=10)
        
        main_frame = tk.Frame(editor)
        main_frame.pack(fill="both", expand=True, padx=20)
        
        entries = {}

        # Header Row
        tk.Label(main_frame, text="Field", font=("Arial", 10, "bold")).grid(row=0, column=0, padx=5, pady=5, sticky="w")
        tk.Label(main_frame, text="Top (mm)", font=("Arial", 10, "bold")).grid(row=0, column=1, padx=5, pady=5)
        tk.Label(main_frame, text="Left (mm)", font=("Arial", 10, "bold")).grid(row=0, column=2, padx=5, pady=5)

        # Field Rows
        row = 1
        # Map friendly names to keys
        fields = [
            ("Date", "date"), ("Time", "time"), ("Name", "name"), ("Father Name", "father_name"),
            ("Address", "address"), ("Phone", "phone"), 
            ("Original Amount", "original_amount"), ("Value Amount", "value_amount"),
            ("Items Table", "items_table")
        ]

        for label_text, key in fields:
            tk.Label(main_frame, text=label_text).grid(row=row, column=0, padx=5, pady=5, sticky="w")
            
            # This fetches the 'top' and 'left' values from your JSON for the 'time' key
            t_var = tk.DoubleVar(value=current_config.get(key, {}).get("top", 0.0))
            l_var = tk.DoubleVar(value=current_config.get(key, {}).get("left", 0.0))
            
            t_entry = tk.Entry(main_frame, textvariable=t_var, width=8)
            t_entry.grid(row=row, column=1, padx=5, pady=5)
            
            l_entry = tk.Entry(main_frame, textvariable=l_var, width=8)
            l_entry.grid(row=row, column=2, padx=5, pady=5)
            
            entries[key] = (t_var, l_var)
            row += 1

        def save_layout():
            new_config = {}
            for key, (t, l) in entries.items():
                new_config[key] = {"top": t.get(), "left": l.get()}
            
            try:
                with open(CONFIG_FILE, 'w') as f:
                    json.dump(new_config, f, indent=4)
                messagebox.showinfo("Success", "Layout updated successfully!", parent=editor)
                editor.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save: {e}", parent=editor)

        def reset_defaults():
            if messagebox.askyesno("Reset", "Reset all fields to original defaults?", parent=editor):
                for key, (t, l) in entries.items():
                    def_val = DEFAULT_LAYOUT.get(key, {})
                    t.set(def_val.get("top", 0.0))
                    l.set(def_val.get("left", 0.0))

        btn_frame = tk.Frame(editor)
        btn_frame.pack(pady=20)
        tk.Button(btn_frame, text="Save Layout", bg="green", fg="white", font=("Arial", 10, "bold"), command=save_layout).pack(side="left", padx=10)
        tk.Button(btn_frame, text="Reset Defaults", bg="orange", fg="black", command=reset_defaults).pack(side="left", padx=10)

    
        
    
    def _update_clock(self):
        now = datetime.datetime.now()
        date_str = now.strftime("%A, %d %B %Y")
        time_str = now.strftime("%I:%M:%S %p")
        self.date_var.set(date_str)
        self.time_var.set(time_str)
        self.after(1000, self._update_clock)
        
    # File: pages/dashboard_page.py
# (Inside the DashboardPage class)

    def _update_dashboard_data(self):
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # --- 1. Cash Capital Balance ---
            total_cash_balance = 0.0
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

            opening_amount = 0.0
            extra_balance = 0.0
            transactions_to_sum = []
            
            if latest_opening:
                opening_amount = latest_opening['amount']
                opening_date_obj = latest_opening['date']
                
                for trans in all_transactions:
                    is_after = trans['date'] > opening_date_obj
                    is_same_day_not_self = (trans['date'] == opening_date_obj and trans['id'] != latest_opening['id'])
                    
                    if is_after or is_same_day_not_self:
                        transactions_to_sum.append(trans)
            else:
                transactions_to_sum = all_transactions
            
            for trans in transactions_to_sum:
                if trans['type'] == 'Credit':
                    extra_balance += trans['amount']
                else:
                    extra_balance -= trans['amount']

            total_cash_balance = opening_amount + extra_balance
            self.cash_capital_var.set(f"₹ {total_cash_balance or 0:,.2f}")

            # --- 2. GPay Capital Balance ---
            cursor.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM GpayCapitalAccount")
            gpay_capital = cursor.fetchone()[0]
            self.gpay_capital_var.set(f"₹ {gpay_capital or 0:,.2f}")
            
            # --- 3. Today's Gold & Silver Rates ---
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            
            query = """
                SELECT rate_key, rate_value 
                FROM gold_rates
                WHERE rate_key IN ('online_rate_gold', 'online_rate_silver')
                  AND rate_date = (
                    SELECT MAX(rate_date) 
                    FROM gold_rates 
                    WHERE rate_date <= ?
                  )
            """
            cursor.execute(query, (today_str,))
            rates = dict(cursor.fetchall())
            
            self.gold_market_rate_var.set(f"₹ {rates.get('online_rate_gold', 0.0):,.2f}")
            self.silver_market_rate_var.set(f"₹ {rates.get('online_rate_silver', 0.0):,.2f}")
            
            # --- 4. Active & Overdue Loan Counts ---
            active_count = 0
            overdue_count = 0
            
            loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
            
            for table in loan_tables:
                try:
                    cursor.execute(f"SELECT COUNT(id) FROM {table} WHERE status IN ('Active', 'OverDue')")
                    active_count += cursor.fetchone()[0] or 0
                    cursor.execute(f"SELECT COUNT(id) FROM {table} WHERE status = 'OverDue'")
                    overdue_count += cursor.fetchone()[0] or 0
                except sqlite3.OperationalError:
                    print(f"Warning: Table '{table}' not found during dashboard count.")
                    
            self.active_loans_var.set(f"{active_count}")
            self.overdue_loans_var.set(f"{overdue_count}")
            
            # --- 5. Recent Cash Activity (Left Table) ---
            try:
                for i in self.cash_tree.get_children(): self.cash_tree.delete(i)
                cursor.execute("SELECT transaction_time, description, transaction_type, amount FROM capital_transactions ORDER BY id DESC LIMIT 15")
                for row in cursor.fetchall():
                    # Fallback for old/bad time strings so it doesn't crash
                    try:
                        time_str = datetime.datetime.strptime(row['transaction_time'], "%H:%M:%S").strftime("%I:%M:%S %p")
                    except ValueError:
                        time_str = str(row['transaction_time'])

                    desc, type, amt = row['description'], row['transaction_type'], row['amount']
                    tag = 'credit' if type == 'Credit' else 'debit'
                    formatted_amt = f"+ ₹{amt:,.2f}" if type == 'Credit' else f"- ₹{amt:,.2f}"
                    self.cash_tree.insert("", "end", values=(time_str, desc, formatted_amt), tags=(tag,))
            except Exception as e:
                print(f"Error loading cash activity: {e}")

            # --- 6. Recent GPay Activity (Right Table) ---
            try:
                for i in self.gpay_tree.get_children(): self.gpay_tree.delete(i)
                cursor.execute("SELECT transaction_time, description, transaction_type, amount FROM GpayAccount ORDER BY id DESC LIMIT 15")
                for row in cursor.fetchall():
                    # Fallback for old/bad time strings
                    try:
                        time_str = datetime.datetime.strptime(row['transaction_time'], "%H:%M:%S").strftime("%I:%M:%S %p")
                    except ValueError:
                        time_str = str(row['transaction_time'])
                        
                    desc, type, amt = row['description'], row['transaction_type'], row['amount']
                    tag = 'credit' if type == 'Incoming' else 'debit'
                    formatted_amt = f"+ ₹{amt:,.2f}" if type == 'Incoming' else f"- ₹{amt:,.2f}"
                    self.gpay_tree.insert("", "end", values=(time_str, desc, formatted_amt), tags=(tag,))
            except Exception as e:
                print(f"Error loading GPay activity: {e}")
            
            # --- 7. NEW: 1-Year Old Outer Release Loans (Bottom Table) ---
            try:
                for i in self.outer_release_tree.get_children(): 
                    self.outer_release_tree.delete(i)
                    
                # Calculate exactly 1 year ago, safely handling leap years
                today = datetime.date.today()
                try:
                    one_year_ago_obj = today.replace(year=today.year - 1)
                except ValueError:
                    one_year_ago_obj = today.replace(year=today.year - 1, day=28)
                
                one_year_ago_ymd = one_year_ago_obj.strftime("%Y%m%d")

                # Fetch Active Outer Loans pledged exactly 1 year ago or earlier
                cursor.execute(f"""
                    SELECT loan_nos, outer_loan_no, place_name, outer_amount, transaction_date, outer_loan_status 
                    FROM outer_transactions 
                    WHERE outer_loan_status = 'Active'
                      AND transaction_type = 'Outer Loan'
                      AND (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) <= ?
                    ORDER BY 
                      (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) DESC
                """, (one_year_ago_ymd,))
                
                outer_records = cursor.fetchall()
                
                if outer_records:
                    grouped_outer = {}
                    for row in outer_records:
                        t_date = row['transaction_date']
                        if t_date not in grouped_outer:
                            grouped_outer[t_date] = []
                        grouped_outer[t_date].append(row)
                    
                    for date_key, records in grouped_outer.items():
                        # Group Header Row
                        self.outer_release_tree.insert("", "end", values=(
                            f"📅 Date: {date_key}", "", "", f"Count: {len(records)}", "", ""
                        ), tags=('group_header',))
                        
                        # Determine if exactly 1 year or older
                        try:
                            record_date_obj = datetime.datetime.strptime(date_key, "%d/%m/%Y").date()
                            if record_date_obj == one_year_ago_obj:
                                row_tag = 'due_today'
                            else:
                                row_tag = 'urgent'
                        except Exception:
                            row_tag = 'urgent'
                            
                        # Insert individual outer loans
                        for rec in records:
                            loan_nos = rec['loan_nos']
                            outer_no = rec['outer_loan_no'] if rec['outer_loan_no'] else "N/A"
                            place = rec['place_name']
                            amt = f"₹ {rec['outer_amount']:,.2f}"
                            status = rec['outer_loan_status']
                            
                            self.outer_release_tree.insert("", "end", values=(
                                loan_nos, outer_no, place, amt, date_key, status
                            ), tags=(row_tag,))
                else:
                    self.outer_release_tree.insert("", "end", values=("No outer loans pending release for this period.", "", "", "", "", ""))
                    
            except Exception as outer_e:
                print(f"Error fetching outer release data: {outer_e}")

            conn.close()
        except sqlite3.Error as e:
            print(f"Database error on dashboard: {e}")
            
    def _perform_backup(self):
        """Starts the backup process, but first checks Daily Tally and auto-saves Outer Capital Tally."""
        today_str = datetime.datetime.now().strftime("%d/%m/%Y")
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                # 1. BLOCK: Check if Daily Payment Tally is saved for TODAY
                cursor.execute("SELECT 1 FROM FinalTally WHERE tally_date = ?", (today_str,))
                if not cursor.fetchone():
                    messagebox.showwarning("Save Tally Required", "Please save today's 'Daily Payment Tally' before backing up!", parent=self)
                    return # Stop the backup

                # 2. AUTO-SAVE: Save Outer Capital Tally for all places silently
                tally_sql_date = datetime.datetime.now().strftime("%Y%m%d")
                cursor.execute(f"""
                    SELECT place_name, SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) as balance 
                    FROM OuterCapitalAccount 
                    WHERE (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) <= ?
                    GROUP BY place_name
                """, (tally_sql_date,))
                all_balances = {row[0]: row[1] for row in cursor.fetchall()}

                cursor.execute("SELECT place_name FROM outer_loan_places")
                places = [row[0] for row in cursor.fetchall()]

                tally_data_to_insert = [(today_str, place, all_balances.get(place, 0.0)) for place in places]
                if tally_data_to_insert:
                    cursor.executemany("INSERT OR REPLACE INTO OuterCapitalTally (tally_date, place_name, closing_balance) VALUES (?, ?, ?)", tally_data_to_insert)
                
                conn.commit()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Pre-backup check failed: {e}", parent=self)
            return

        # 3. Proceed with Backup if checks passed
        if messagebox.askyesno("Confirm Backup", "This will upload a copy of your database to your configured cloud storage.\n\n(Note: Outer Capital has been auto-saved for today).\n\nDo you want to continue?"):
            backup_thread = threading.Thread(target=self._run_backup_task)
            backup_thread.start()
            messagebox.showinfo("Backup Started", "The backup process has started in the background. You will be notified when it is complete.", parent=self)

    def _run_backup_task(self):
        """Runs all configured backups in sequence and reports a combined result."""
        results = []

        # 1. Dropbox
        try:
            backup_handler = DropboxBackup()
            file_name, error = backup_handler.backup_database(styles.DB_PATH)
            results.append(("Dropbox", file_name, error))
        except Exception as e:
            results.append(("Dropbox", None, str(e)))

        # 2. Website (PythonAnywhere)
        try:
            web_backup = WebBackup()
            file_name, error = web_backup.backup_database(styles.DB_PATH)
            results.append(("Website", file_name, error))
        except Exception as e:
            results.append(("Website", None, str(e)))

        # 3. TeraBox (only runs if user has configured a folder path; otherwise skipped silently)
        try:
            tb_backup = TeraBoxBackup()
            file_name, error = tb_backup.backup_database(styles.DB_PATH)
            if error != "Skipped (Not Configured)":
                results.append(("TeraBox", file_name, error))
        except Exception as e:
            results.append(("TeraBox", None, str(e)))

        # Build a combined summary message
        success_lines = []
        fail_lines = []
        for name, file_name, error in results:
            if error:
                fail_lines.append(f"❌ {name}: {error}")
            else:
                success_lines.append(f"✅ {name}: {file_name}")

        summary = ""
        if success_lines:
            summary += "Successful:\n" + "\n".join(success_lines) + "\n\n"
        if fail_lines:
            summary += "Failed:\n" + "\n".join(fail_lines)

        if fail_lines and not success_lines:
            messagebox.showerror("Backup Failed", summary)
        elif fail_lines:
            messagebox.showwarning("Backup Completed (with issues)", summary)
        else:
            messagebox.showinfo("Backup Successful", summary)