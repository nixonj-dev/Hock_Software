# File: pages/analysis_page.py

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.dates as mdates
from tkcalendar import DateEntry
import app_styles as styles
import tempfile
import webbrowser
import os
import io
import base64
import json

# Set a modern style for the plots
plt.style.use('seaborn-v0_8-darkgrid')

class AnalysisPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)
        self.parent = parent

        # --- View State Variables ---
        self.view_type_int = "Line" 
        self.view_type_doc = "Line"
        self.view_type_grand = "Line" 

        # --- Date Variables ---
        self.from_date_var = tk.StringVar(value=datetime.date.today().replace(day=1).strftime("%d/%m/%Y"))
        self.to_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        
        # --- Metric Variables ---
        self.total_loan_amt_var = tk.StringVar(value="₹ 0.00")
        self.total_loan_count_var = tk.StringVar(value="0")
        self.active_qty_var = tk.StringVar(value="0")
        self.closed_qty_var = tk.StringVar(value="0")
        self.sold_qty_var = tk.StringVar(value="0")

        # --- NEW: Specific Interest Breakdown Variables ---
        self.total_1m_interest_var = tk.StringVar(value="₹ 0.00")
        self.total_due_interest_var = tk.StringVar(value="₹ 0.00")
        self.total_close_interest_var = tk.StringVar(value="₹ 0.00")
        self.total_sale_amount_var = tk.StringVar(value="₹ 0.00")
        
        # Interest Section
        self.net_loan_int_var = tk.StringVar(value="₹ 0.00")
        self.net_outer_int_var = tk.StringVar(value="₹ 0.00")
        self.profit_int_var = tk.StringVar(value="₹ 0.00")
        
        # Doc Charge Section
        self.net_loan_doc_var = tk.StringVar(value="₹ 0.00")
        self.net_outer_doc_var = tk.StringVar(value="₹ 0.00")
        self.profit_doc_var = tk.StringVar(value="₹ 0.00")
        
        # Daily Profit (Misc) Section
        self.misc_credit_var = tk.StringVar(value="₹ 0.00")
        self.misc_debit_var = tk.StringVar(value="₹ 0.00")
        self.profit_misc_var = tk.StringVar(value="₹ 0.00")
        
        # Grand Total
        self.grand_total_var = tk.StringVar(value="₹ 0.00")
        self.grand_total_formula_var = tk.StringVar(value="(Int + Doc + Misc)")

        # --- Data Storage ---
        self.df_int_daily = pd.DataFrame()
        self.df_doc_daily = pd.DataFrame()
        self.df_misc_daily = pd.DataFrame()
        
        self.df_interest_plot = pd.DataFrame()
        self.df_doc_plot = pd.DataFrame()
        self.df_grand_plot = pd.DataFrame()
        
        self.current_freq_label = "Daily"
        self.current_date_fmt = "%d-%b"

        self._setup_scrollable_frame()
        self._create_ui()
        
        self.after(500, self._perform_analysis)

    def _setup_scrollable_frame(self):
        self.canvas = tk.Canvas(self, bg=styles.COLOR_BACKGROUND, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=styles.COLOR_BACKGROUND)

        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self._bind_mousewheel(self.scrollable_frame)

    def _bind_mousewheel(self, widget):
        widget.bind("<MouseWheel>", self._on_mousewheel)
        widget.bind("<Button-4>", self._on_mousewheel)
        widget.bind("<Button-5>", self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel(child)

    def _on_mousewheel(self, event):
        if event.num == 4 or event.delta > 0: self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0: self.canvas.yview_scroll(1, "units")

    def _create_ui(self):
        main = self.scrollable_frame
        main.columnconfigure(0, weight=1)

        # --- 1. Header & Filter ---
        header_frame = tk.Frame(main, bg=styles.COLOR_BACKGROUND)
        header_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=20)
        
        tk.Label(header_frame, text="BUSINESS ANALYSIS", font=("Segoe UI", 24, "bold"), bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).pack(side="left")
        
        filter_box = tk.LabelFrame(header_frame, text="Select Period", font=styles.FONT_BODY_BOLD, bg="white", padx=10, pady=5, bd=0, highlightthickness=1, highlightbackground="#ccc")
        filter_box.pack(side="right")
        
        tk.Label(filter_box, text="From:", bg="white").pack(side="left", padx=5)
        DateEntry(filter_box, textvariable=self.from_date_var, width=11, date_pattern='dd/mm/y').pack(side="left", padx=5)
        tk.Label(filter_box, text="To:", bg="white").pack(side="left", padx=5)
        DateEntry(filter_box, textvariable=self.to_date_var, width=11, date_pattern='dd/mm/y').pack(side="left", padx=5)
        
        tk.Button(filter_box, text="ANALYZE", command=self._perform_analysis, bg=styles.COLOR_ACCENT_BLUE, fg="white", font=("Arial", 10, "bold"), relief="flat", padx=10).pack(side="left", padx=10)
        tk.Button(filter_box, text="PRINT REPORT", command=self._print_analysis, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=("Arial", 10, "bold"), relief="flat", padx=10).pack(side="left", padx=10)

        # --- 2. Loan Overview Cards ---
        cards_frame = tk.Frame(main, bg=styles.COLOR_BACKGROUND)
        cards_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=5)
        for i in range(5): cards_frame.columnconfigure(i, weight=1)

        self._create_modern_card(cards_frame, 0, "Total Loan Amount", self.total_loan_amt_var, "#4a90e2", "💰")
        self._create_modern_card(cards_frame, 1, "Total Loan Count", self.total_loan_count_var, "#3498db", "🔢")
        self._create_modern_card(cards_frame, 2, "Active Loans", self.active_qty_var, "#27ae60", "🟢")
        self._create_modern_card(cards_frame, 3, "Closed Loans", self.closed_qty_var, "#7f8c8d", "📁")
        self._create_modern_card(cards_frame, 4, "Sold Loans", self.sold_qty_var, "#e74c3c", "⚖️")

        # --- 3. Profit Interest Section (UPDATED) ---
        int_header_frame = tk.Frame(main, bg=styles.COLOR_BACKGROUND)
        int_header_frame.grid(row=2, column=0, sticky="ew", padx=20, pady=(25, 5))
        tk.Label(int_header_frame, text="PROFIT INTEREST (Loan vs Outer)", font=("Segoe UI", 12, "bold"), bg=styles.COLOR_BACKGROUND, fg="#555").pack(side="left")
        self.btn_switch_int = tk.Button(int_header_frame, text="🔄 Switch View", command=self._toggle_int_view, font=("Arial", 9), bg="#bdc3c7", relief="flat")
        self.btn_switch_int.pack(side="right")

        int_container = tk.Frame(main, bg="white", bd=1, relief="solid", highlightbackground="#ddd", highlightthickness=1)
        int_container.grid(row=3, column=0, sticky="nsew", padx=20, pady=5)
        int_container.columnconfigure(0, weight=3)
        int_container.columnconfigure(1, weight=1)

        self.fig_int = Figure(figsize=(5, 3.5), dpi=100)
        self.ax_int = self.fig_int.add_subplot(111)
        self.canvas_int = FigureCanvasTkAgg(self.fig_int, int_container)
        self.canvas_int.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        int_stats = tk.Frame(int_container, bg="white")
        int_stats.grid(row=0, column=1, sticky="nsew", padx=10, pady=20)
        
        # --- SHOW BREAKDOWN HERE ---
        tk.Label(int_stats, text="Loan Interest Breakdown:", font=("Segoe UI", 9, "bold"), bg="white", fg="#777").pack(anchor="w", pady=(0, 5))
        self._create_stat_item(int_stats, "   • 1M Interest:", self.total_1m_interest_var, "#555")
        self._create_stat_item(int_stats, "   • Due Interest:", self.total_due_interest_var, "#555")
        self._create_stat_item(int_stats, "   • Close Interest:", self.total_close_interest_var, "#555")
        ttk.Separator(int_stats).pack(fill="x", pady=5)
        
        self._create_stat_item(int_stats, "Total Loan Interest (+)", self.net_loan_int_var, "green", is_total=True)
        self._create_stat_item(int_stats, "Total Outer Interest (-)", self.net_outer_int_var, "red")
        ttk.Separator(int_stats).pack(fill="x", pady=15)
        self._create_stat_item(int_stats, "NET PROFIT INTEREST", self.profit_int_var, "#2980b9", is_total=True)

        # --- 4. Profit Doc Charges Section ---
        doc_header_frame = tk.Frame(main, bg=styles.COLOR_BACKGROUND)
        doc_header_frame.grid(row=4, column=0, sticky="ew", padx=20, pady=(25, 5))
        tk.Label(doc_header_frame, text="PROFIT DOC CHARGES (Loan vs Outer)", font=("Segoe UI", 12, "bold"), bg=styles.COLOR_BACKGROUND, fg="#555").pack(side="left")
        self.btn_switch_doc = tk.Button(doc_header_frame, text="🔄 Switch View", command=self._toggle_doc_view, font=("Arial", 9), bg="#bdc3c7", relief="flat")
        self.btn_switch_doc.pack(side="right")
        
        doc_container = tk.Frame(main, bg="white", bd=1, relief="solid", highlightbackground="#ddd", highlightthickness=1)
        doc_container.grid(row=5, column=0, sticky="nsew", padx=20, pady=5)
        doc_container.columnconfigure(0, weight=3)
        doc_container.columnconfigure(1, weight=1)

        self.fig_doc = Figure(figsize=(5, 3.5), dpi=100)
        self.ax_doc = self.fig_doc.add_subplot(111)
        self.canvas_doc = FigureCanvasTkAgg(self.fig_doc, doc_container)
        self.canvas_doc.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        doc_stats = tk.Frame(doc_container, bg="white")
        doc_stats.grid(row=0, column=1, sticky="nsew", padx=10, pady=20)
        self._create_stat_item(doc_stats, "Total Loan Doc (+)", self.net_loan_doc_var, "green")
        self._create_stat_item(doc_stats, "Total Outer Doc (-)", self.net_outer_doc_var, "red")
        ttk.Separator(doc_stats).pack(fill="x", pady=15)
        self._create_stat_item(doc_stats, "NET PROFIT DOC", self.profit_doc_var, "#2980b9", is_total=True)

        # --- 5. Daily Profit Section (Hierarchical View) ---
        self._create_section_header(main, 6, "DAILY PROFIT (Hierarchy: Type > Main > Sub)")
        
        misc_container = tk.Frame(main, bg="white", bd=1, relief="solid", highlightbackground="#ddd", highlightthickness=1)
        misc_container.grid(row=7, column=0, sticky="nsew", padx=20, pady=5)
        misc_container.columnconfigure(0, weight=1)

        # Treeview setup for Hierarchy
        self.misc_tree = ttk.Treeview(misc_container, columns=("credit", "debit"), show="tree headings", height=10)
        
        # Configure the Tree Column (#0) for the expandable Category/Description
        self.misc_tree.heading("#0", text="Category / Description", anchor="w")
        self.misc_tree.column("#0", width=300, anchor="w")
        
        # Configure Data Columns
        self.misc_tree.heading("credit", text="Credit (₹)")
        self.misc_tree.heading("debit", text="Debit (₹)")
        self.misc_tree.column("credit", width=120, anchor="e")
        self.misc_tree.column("debit", width=120, anchor="e")
        
        self.misc_tree.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        # Scrollbar for tree
        misc_scroll = ttk.Scrollbar(misc_container, orient="vertical", command=self.misc_tree.yview)
        misc_scroll.grid(row=0, column=1, sticky="ns")
        self.misc_tree.configure(yscrollcommand=misc_scroll.set)
        
        misc_stats = tk.Frame(misc_container, bg="white")
        misc_stats.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=10, pady=10)
        self._create_stat_item(misc_stats, "Total Misc Credit (+)", self.misc_credit_var, "green")
        self._create_stat_item(misc_stats, "Total Misc Debit (-)", self.misc_debit_var, "red")
        ttk.Separator(misc_stats).pack(fill="x", pady=10)
        self._create_stat_item(misc_stats, "NET DAILY PROFIT", self.profit_misc_var, "#2980b9", is_total=True)

        # --- 6. Grand Total & Graph Section ---
        grand_header_frame = tk.Frame(main, bg=styles.COLOR_BACKGROUND)
        grand_header_frame.grid(row=8, column=0, sticky="ew", padx=20, pady=(25, 5))
        tk.Label(grand_header_frame, text="GRAND PROFIT TREND (Date Based)", font=("Segoe UI", 12, "bold"), bg=styles.COLOR_BACKGROUND, fg="#555").pack(side="left")
        
        self.btn_switch_grand = tk.Button(grand_header_frame, text="🔄 Switch View", command=self._toggle_grand_view, font=("Arial", 9), bg="#bdc3c7", relief="flat")
        self.btn_switch_grand.pack(side="right")
        
        grand_container = tk.Frame(main, bg="white", bd=1, relief="solid", highlightbackground="#ddd", highlightthickness=1)
        grand_container.grid(row=9, column=0, sticky="ew", padx=20, pady=5)
        
        self.fig_grand = Figure(figsize=(6, 3), dpi=100)
        self.ax_grand = self.fig_grand.add_subplot(111)
        self.canvas_grand = FigureCanvasTkAgg(self.fig_grand, grand_container)
        self.canvas_grand.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        footer = tk.Frame(main, bg="#2c3e50", pady=20)
        footer.grid(row=10, column=0, sticky="ew", padx=20, pady=30)
        
        tk.Label(footer, text="GRAND TOTAL PROFIT", font=("Arial", 14), bg="#2c3e50", fg="#ecf0f1").pack()
        tk.Label(footer, textvariable=self.grand_total_formula_var, font=("Arial", 10), bg="#2c3e50", fg="#bdc3c7").pack()
        tk.Label(footer, textvariable=self.grand_total_var, font=("Arial", 36, "bold"), bg="#2c3e50", fg="#2ecc71").pack(pady=(5,0))

    def _create_modern_card(self, parent, col, title, var, color, icon):
        card = tk.Frame(parent, bg="white", bd=0, highlightthickness=1, highlightbackground="#e0e0e0")
        card.grid(row=0, column=col, sticky="ew", padx=10, ipady=5)
        tk.Frame(card, bg=color, width=5).pack(side="left", fill="y")
        content = tk.Frame(card, bg="white", padx=10)
        content.pack(side="left", fill="both", expand=True)
        header = tk.Frame(content, bg="white")
        header.pack(fill="x", pady=(5,0))
        tk.Label(header, text=icon, bg="white", font=("Arial", 14)).pack(side="right")
        tk.Label(header, text=title.upper(), bg="white", fg="#95a5a6", font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(content, textvariable=var, bg="white", fg="#2c3e50", font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(5,5))

    def _create_section_header(self, parent, row, text):
        f = tk.Frame(parent, bg=styles.COLOR_BACKGROUND)
        f.grid(row=row, column=0, sticky="ew", padx=20, pady=(25, 5))
        tk.Label(f, text=text, font=("Segoe UI", 12, "bold"), bg=styles.COLOR_BACKGROUND, fg="#555").pack(side="left")

    def _create_stat_item(self, parent, label, var, color, is_total=False):
        font_lbl = ("Segoe UI", 10) if not is_total else ("Segoe UI", 12, "bold")
        font_val = ("Segoe UI", 12, "bold") if not is_total else ("Segoe UI", 16, "bold")
        f = tk.Frame(parent, bg="white")
        f.pack(fill="x", pady=2)
        tk.Label(f, text=label, font=font_lbl, bg="white", fg="#555").pack(anchor="w")
        tk.Label(f, textvariable=var, font=font_val, bg="white", fg=color).pack(anchor="e")

    # --- TOGGLE FUNCTIONS ---
    def _toggle_int_view(self):
        self.view_type_int = "Bar" if self.view_type_int == "Line" else "Line"
        self._update_interest_graph()

    def _toggle_doc_view(self):
        self.view_type_doc = "Bar" if self.view_type_doc == "Line" else "Line"
        self._update_doc_graph()

    def _toggle_grand_view(self):
        self.view_type_grand = "Bar" if self.view_type_grand == "Line" else "Line"
        self._update_grand_graph()

    # --- ANALYSIS LOGIC ---
    def _perform_analysis(self):
        try:
            from_dt = datetime.datetime.strptime(self.from_date_var.get(), "%d/%m/%Y")
            to_dt = datetime.datetime.strptime(self.to_date_var.get(), "%d/%m/%Y")
            from_sql = from_dt.strftime("%Y%m%d")
            to_sql = to_dt.strftime("%Y%m%d")
            delta = to_dt - from_dt
            num_days = delta.days
        except ValueError:
            messagebox.showerror("Error", "Invalid Date Format")
            return

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            # 1. Analyze Loans AND get the Total Interest (1M + Due + Close)
            calculated_loan_int = self._analyze_loans(conn, from_sql, to_sql)
            
            # 2. Pass the calculated interest to _analyze_interest_data
            p_int = self._analyze_interest_data(conn, from_sql, to_sql, num_days, loan_int_override=calculated_loan_int)
            
            p_doc = self._analyze_doc_data(conn, from_sql, to_sql, num_days)
            p_misc = self._analyze_misc_filtered(conn, from_date_var=self.from_date_var.get(), to_date_var=self.to_date_var.get())
            
            total = p_int + p_doc + p_misc
            self.grand_total_var.set(f"₹ {total:,.2f}")
            self.grand_total_formula_var.set(f"(Int: {p_int:,.0f} + Doc: {p_doc:,.0f} + Daily: {p_misc:,.0f})")

            self._calculate_grand_trend(num_days)

        except Exception as e:
            messagebox.showerror("Error", f"Analysis Failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            conn.close()

    def _analyze_loans(self, conn, from_sql, to_sql):
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
        
        total_amt = 0.0
        active = 0
        closed = 0
        sold = 0
        
        # Interest Components
        total_1m_int = 0.0
        total_due_int = 0.0
        total_close_int = 0.0
        
        # Sale
        total_sale = 0.0
        
        # --- NEW: Date Objects for JSON Comparison ---
        try:
            dt_from = datetime.datetime.strptime(from_sql, "%Y%m%d").date()
            dt_to = datetime.datetime.strptime(to_sql, "%Y%m%d").date()
        except ValueError:
            dt_from = datetime.date.min
            dt_to = datetime.date.max

        for t in tables:
            # --- A. LOAN DATE BASED (Original Amount, 1M Interest) ---
            # Used for calculating New Loan Interest and Amounts
            where_loan = f"WHERE (substr(loan_date, 7, 4) || substr(loan_date, 4, 2) || substr(loan_date, 1, 2)) BETWEEN ? AND ?"
            
            row_loan = conn.execute(f"SELECT SUM(original_amount), SUM(one_month_interest) FROM {t} {where_loan}", (from_sql, to_sql)).fetchone()
            if row_loan:
                total_amt += (row_loan[0] or 0.0)
                total_1m_int += (row_loan[1] or 0.0)

            # Active Count (Created in period)
            res_active = conn.execute(f"SELECT COUNT(*) FROM {t} {where_loan} AND status IN ('Active', 'OverDue')", (from_sql, to_sql)).fetchone()[0]
            if res_active: active += res_active

            # --- B. CLOSING DATE BASED (Closed/Sold Count, Close Int, Sale Amt) ---
            # Used for calculating Closure Interest and Counts
            where_close = f"WHERE (substr(closing_date, 7, 4) || substr(closing_date, 4, 2) || substr(closing_date, 1, 2)) BETWEEN ? AND ?"
            
            # Counts
            res_closed = conn.execute(f"SELECT COUNT(*) FROM {t} {where_close} AND status='Closed'", (from_sql, to_sql)).fetchone()[0]
            if res_closed: closed += res_closed
            
            res_sold = conn.execute(f"SELECT COUNT(*) FROM {t} {where_close} AND status='Sold'", (from_sql, to_sql)).fetchone()[0]
            if res_sold: sold += res_sold
            
            # Amounts (Close Interest, Sale Amount)
            # NOTE: Removed 'due_amount_month' from here as it is now calculated via JSON below
            row_close = conn.execute(f"SELECT SUM(close_total_interest), SUM(sale_amount) FROM {t} {where_close}", (from_sql, to_sql)).fetchone()
            if row_close:
                total_close_int += (row_close[0] or 0.0)
                total_sale += (row_close[1] or 0.0)

            # --- C. JSON BASED (Due Interest) ---
            # Calculates Due Interest paid within the range for ALL loans in this table
            cursor_json = conn.execute(f"SELECT due_details_all FROM {t} WHERE due_details_all IS NOT NULL AND due_details_all != '' AND due_details_all != '[]'")
            
            for row in cursor_json:
                try:
                    details = json.loads(row[0])
                    for entry in details:
                        d_str = entry.get('date', '')
                        try:
                            # Parse date: dd/mm/yyyy
                            d_obj = datetime.datetime.strptime(d_str, "%d/%m/%Y").date()
                            
                            # Check if payment date is within selected range
                            if dt_from <= d_obj <= dt_to:
                                amt_part = float(entry.get('amount_of_month', 0))
                                extra_part = float(entry.get('extra_interest', 0))
                                total_due_int += (amt_part + extra_part)
                        except (ValueError, TypeError):
                            continue
                except (json.JSONDecodeError, TypeError):
                    continue

        # Update Basic UI
        self.total_loan_amt_var.set(f"₹ {total_amt:,.2f}")
        self.total_loan_count_var.set(str(active + closed + sold))
        self.active_qty_var.set(str(active))
        self.closed_qty_var.set(str(closed))
        self.sold_qty_var.set(str(sold))

        # Update Detail Variables (Breakdown)
        if hasattr(self, 'total_1m_interest_var'):
            self.total_1m_interest_var.set(f"₹ {total_1m_int:,.2f}") 
            self.total_due_interest_var.set(f"₹ {total_due_int:,.2f}")
            self.total_close_interest_var.set(f"₹ {total_close_int:,.2f}")
            self.total_sale_amount_var.set(f"₹ {total_sale:,.2f}")

        # --- CALCULATE & RETURN GRAND TOTAL INTEREST ---
        grand_total_interest = total_1m_int + total_due_int + total_close_int
        
        return grand_total_interest

    def _resample_data(self, df, num_days):
        if df.empty: return df, "Daily", "%d-%b"
        if not isinstance(df.index, pd.DatetimeIndex): df.index = pd.to_datetime(df.index)
        if num_days > 365:
            df_res = df.resample('ME').sum()
            freq = "Monthly"; fmt = "%b %Y"
        elif num_days > 30:
            df_res = df.resample('W-MON').sum()
            freq = "Weekly"; fmt = "%d-%b"
        else:
            df_res = df
            freq = "Daily"; fmt = "%d-%b"
        return df_res, freq, fmt

    # --- INTEREST ANALYSIS ---
    def _analyze_interest_data(self, conn, from_sql, to_sql, num_days, loan_int_override=None):
        query = "SELECT log_date, source, amount FROM interest_log WHERE (substr(log_date, 7, 4) || substr(log_date, 4, 2) || substr(log_date, 1, 2)) BETWEEN ? AND ?"
        df = pd.read_sql_query(query, conn, params=(from_sql, to_sql))
        total_loan = 0
        total_outer = 0
        self.df_int_daily = pd.DataFrame()

        if not df.empty:
            df['date'] = pd.to_datetime(df['log_date'], format="%d/%m/%Y")
            
            # Use data for graph
            df_grp = df.pivot_table(index='date', columns='source', values='amount', aggfunc='sum').fillna(0)
            df_grp['Loan_Int'] = df_grp[[c for c in df_grp.columns if c in ['New Loan', 'Loan Closure', 'Due/Extra Payment']]].sum(axis=1)
            df_grp['Outer_Int'] = df_grp[[c for c in df_grp.columns if c == 'Outer Loan Closure']].sum(axis=1)
            df_grp['Net_Int'] = df_grp['Loan_Int'] - df_grp['Outer_Int']
            self.df_int_daily = df_grp[['Loan_Int', 'Outer_Int', 'Net_Int']]
            self.df_interest_plot, self.current_freq_label, self.current_date_fmt = self._resample_data(self.df_int_daily[['Loan_Int', 'Outer_Int']], num_days)
            
            # Calculate Outer Total from logs
            outer_mask = df['source'] == 'Outer Loan Closure'
            total_outer = df[outer_mask]['amount'].sum()
        else:
            self.df_interest_plot = pd.DataFrame(columns=['Loan_Int', 'Outer_Int'])
            self.current_freq_label = "Daily"; self.current_date_fmt = "%d-%b"

        # --- CRITICAL CHANGE: USE OVERRIDE IF PROVIDED ---
        if loan_int_override is not None:
            total_loan = loan_int_override
        elif not df.empty:
            loan_mask = df['source'].isin(['New Loan', 'Loan Closure', 'Due/Extra Payment'])
            total_loan = df[loan_mask]['amount'].sum()

        self.net_loan_int_var.set(f"₹ {total_loan:,.2f}")
        self.net_outer_int_var.set(f"₹ {total_outer:,.2f}")
        
        profit = total_loan - total_outer
        self.profit_int_var.set(f"₹ {profit:,.2f}")
        self._update_interest_graph()
        return profit

    # --- DOC CHARGES ANALYSIS ---
    def _analyze_doc_data(self, conn, from_sql, to_sql, num_days):
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
        loan_docs = 0; daily_loan_doc = {}; daily_outer_doc = {} 
        self.df_doc_daily = pd.DataFrame()

        for t in tables:
            rows = conn.execute(f"SELECT loan_date, paper_amount FROM {t} WHERE (substr(loan_date, 7, 4) || substr(loan_date, 4, 2) || substr(loan_date, 1, 2)) BETWEEN ? AND ?", (from_sql, to_sql)).fetchall()
            for d, amt in rows:
                if amt: dt = datetime.datetime.strptime(d, "%d/%m/%Y"); daily_loan_doc[dt] = daily_loan_doc.get(dt, 0) + amt; loan_docs += amt
        
        rows_a = conn.execute("SELECT transaction_date, doc_charge FROM outer_transactions WHERE (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) BETWEEN ? AND ?", (from_sql, to_sql)).fetchall()
        rows_b = conn.execute("SELECT outer_loan_closing_date, doc_charge FROM outer_transactions WHERE (substr(outer_loan_closing_date, 7, 4) || substr(outer_loan_closing_date, 4, 2) || substr(outer_loan_closing_date, 1, 2)) BETWEEN ? AND ?", (from_sql, to_sql)).fetchall()
        outer_docs = 0
        for r in rows_a + rows_b:
            d_str, amt = r[0], r[1]
            if d_str and amt:
                try: dt = datetime.datetime.strptime(d_str, "%d/%m/%Y"); daily_outer_doc[dt] = daily_outer_doc.get(dt, 0) + amt; outer_docs += amt
                except: pass

        self.net_loan_doc_var.set(f"₹ {loan_docs:,.2f}")
        self.net_outer_doc_var.set(f"₹ {outer_docs:,.2f}")
        profit = loan_docs - outer_docs
        self.profit_doc_var.set(f"₹ {profit:,.2f}")

        all_dates = sorted(list(set(daily_loan_doc.keys()) | set(daily_outer_doc.keys())))
        data = []
        for d in all_dates: 
            l_d = daily_loan_doc.get(d, 0)
            o_d = daily_outer_doc.get(d, 0)
            data.append({'date': d, 'Loan_Doc': l_d, 'Outer_Doc': o_d, 'Net_Doc': l_d - o_d})
        
        df_raw = pd.DataFrame(data)
        if not df_raw.empty:
            df_raw.set_index('date', inplace=True)
            self.df_doc_daily = df_raw
            self.df_doc_plot, _, _ = self._resample_data(df_raw[['Loan_Doc', 'Outer_Doc']], num_days)
        else: 
            self.df_doc_plot = pd.DataFrame()

        self._update_doc_graph()
        return profit

    # --- MISC ANALYSIS ---
    def _analyze_misc_filtered(self, conn, from_date_var, to_date_var):
        """
        Analyzes Cash and GPay transactions for Daily Profit.
        STRICT MODE REVISED:
        1. Loads allowed categories from DB.
        2. Fetches ALL transactions in date range (to ensure nothing is missed by SQL LIKE).
        3. Python logic strips prefixes and matches strictly against allowed categories.
        """
        # 1. Clear existing tree
        for item in self.misc_tree.get_children():
            self.misc_tree.delete(item)

        # 2. Initialize Data Structure
        hierarchy = {
            'Cash': {'credit': 0.0, 'debit': 0.0, 'mains': {}},
            'GPay': {'credit': 0.0, 'debit': 0.0, 'mains': {}}
        }
        
        grand_credit = 0.0
        grand_debit = 0.0
        
        # Prefixes to strip (Order matters: longest first to avoid partial replacements)
        # We include all variations (Old and New)
        PREFIXES = [
            "Capital: Gpay Capital : ", "Capital: Gpay Capital :", # GPay Double Prefix
            "Gpay Capital : ", "Gpay Capital :",                   # GPay Single
            "CASH CAPITAL: ", "CASH CAPITAL:",                     # New Cash
            "Capital Amount : ", "Capital Amount :",               # Old Cash
            "CAPITAL: ", "CAPITAL:",                               # Intermediate Cash
            "Capital: "                                            # Generic
        ]

        # Categories to explicitly HIDE (Equity/Capital Injection)
        EXCLUDED_KEYS = [
            "CAPITAL AMOUNT:", "CAPITAL AMOUNT", 
            "GPAY CAPITAL ADDED:", "GPAY CAPITAL ADDED",
            "Capital", "GPay Capital", "Opening Capital",
            "ADJUSTMENT", "REVERSAL"
        ]

        try:
            s_dt = datetime.datetime.strptime(from_date_var, "%d/%m/%Y")
            e_dt = datetime.datetime.strptime(to_date_var, "%d/%m/%Y")
        except ValueError:
            return 0.0

        cursor = conn.cursor()

        # --- STEP A: LOAD STRICT SKELETON FROM DB TABLES ---
        try:
            # 1. Load Main Categories from transaction_descriptions
            for type_key in ['Cash', 'GPay']:
                rows = cursor.execute("SELECT description FROM transaction_descriptions WHERE type=? ORDER BY description", (type_key,)).fetchall()
                for r in rows:
                    main_cat = r[0].strip()
                    if main_cat in EXCLUDED_KEYS: continue
                    hierarchy[type_key]['mains'][main_cat] = {'credit': 0.0, 'debit': 0.0, 'subs': {}}

            # 2. Load Sub Categories from transaction_sub_descriptions
            for type_key in ['Cash', 'GPay']:
                rows = cursor.execute("SELECT parent_description, sub_description FROM transaction_sub_descriptions WHERE type=? ORDER BY sub_description", (type_key,)).fetchall()
                for parent, sub in rows:
                    p_clean = parent.strip()
                    s_clean = sub.strip()
                    if p_clean in hierarchy[type_key]['mains']:
                        hierarchy[type_key]['mains'][p_clean]['subs'][s_clean] = {'credit': 0.0, 'debit': 0.0}

        except sqlite3.OperationalError:
            pass 

        # --- STEP B: PROCESS TRANSACTIONS (Robust Python Matching) ---
        def process_transactions(root_type, query, params):
            nonlocal grand_credit, grand_debit
            rows = conn.execute(query, params).fetchall()
            
            for r in rows:
                d_str, raw_desc, t_type, amt = r
                try:
                    cur_dt = datetime.datetime.strptime(d_str, "%d/%m/%Y")
                    if not (s_dt <= cur_dt <= e_dt): continue

                    # 1. Clean Description (Strip Prefixes)
                    clean_desc = raw_desc.strip()
                    found_prefix = False
                    for prefix in PREFIXES:
                        # Case-insensitive check
                        if clean_desc.lower().startswith(prefix.lower()):
                            clean_desc = clean_desc[len(prefix):].strip()
                            found_prefix = True
                            break
                    
                    if not clean_desc: continue

                    # 2. Split "Main - Sub"
                    if " - " in clean_desc:
                        parts = clean_desc.split(" - ", 1)
                        main_cat = parts[0].strip()
                        sub_cat = parts[1].strip()
                    else:
                        main_cat = clean_desc.strip()
                        sub_cat = "-"

                    # 3. STRICT MATCHING
                    # We check if 'main_cat' is in our loaded hierarchy.
                    # This naturally filters out "New Loan", "Outer Loan" etc. because they aren't in the hierarchy.
                    if main_cat in hierarchy[root_type]['mains']:
                        
                        mains_dict = hierarchy[root_type]['mains']
                        subs_dict = mains_dict[main_cat]['subs']
                        
                        # Match Sub Category
                        target_sub = None
                        if sub_cat in subs_dict:
                            target_sub = sub_cat
                        
                        is_credit = (t_type in ['Credit', 'Incoming'])
                        val_credit = amt if is_credit else 0.0
                        val_debit = amt if not is_credit else 0.0

                        # Update Totals
                        grand_credit += val_credit
                        grand_debit += val_debit
                        
                        hierarchy[root_type]['credit'] += val_credit
                        hierarchy[root_type]['debit'] += val_debit

                        mains_dict[main_cat]['credit'] += val_credit
                        mains_dict[main_cat]['debit'] += val_debit
                        
                        if target_sub:
                            subs_dict[target_sub]['credit'] += val_credit
                            subs_dict[target_sub]['debit'] += val_debit

                except (ValueError, IndexError):
                    continue

        # --- UPDATED QUERY STRATEGY: FETCH ALL, FILTER IN PYTHON ---
        # This ensures we don't miss rows due to SQL LIKE nuances
        
        # 1. Cash Data
        # We fetch ALL from capital_transactions. 
        # The 'if main_cat in hierarchy' check above will ignore Loans/Outer Loans.
        cash_sql = "SELECT transaction_date, description, transaction_type, amount FROM capital_transactions"
        process_transactions('Cash', cash_sql, ())
        
        # 2. GPay Data
        gpay_sql = "SELECT transaction_date, description, transaction_type, amount FROM GpayAccount"
        process_transactions('GPay', gpay_sql, ())

        # --- STEP C: DISPLAY IN TREEVIEW ---
        for root_name in ['Cash', 'GPay']:
            root_data = hierarchy[root_name]
            
            # Show Root if it has activity or categories
            if root_data['credit'] > 0 or root_data['debit'] > 0 or root_data['mains']:
                
                root_id = self.misc_tree.insert("", "end", text=root_name, open=True, 
                                              values=(f"₹ {root_data['credit']:,.2f}", f"₹ {root_data['debit']:,.2f}"))
                
                sorted_mains = sorted(root_data['mains'].items())
                
                for main_name, main_data in sorted_mains:
                    # Show Main Category row
                    if main_data['credit'] > 0 or main_data['debit'] > 0 or main_data['subs']:
                        
                        main_id = self.misc_tree.insert(root_id, "end", text=main_name, open=False,
                                                      values=(f"₹ {main_data['credit']:,.2f}", f"₹ {main_data['debit']:,.2f}"))
                        
                        sorted_subs = sorted(main_data['subs'].items())
                        
                        for sub_name, sub_data in sorted_subs:
                            # Show Sub Category row
                            self.misc_tree.insert(main_id, "end", text=sub_name,
                                                values=(f"₹ {sub_data['credit']:,.2f}", f"₹ {sub_data['debit']:,.2f}"))

        # Update Labels
        self.misc_credit_var.set(f"₹ {grand_credit:,.2f}")
        self.misc_debit_var.set(f"₹ {grand_debit:,.2f}")
        profit = grand_credit - grand_debit
        self.profit_misc_var.set(f"₹ {profit:,.2f}")
        
        self.df_misc_daily = pd.DataFrame() 
        return profit

    # --- GRAND TREND CALCULATION ---
    def _calculate_grand_trend(self, num_days):
        dfs = []
        if not self.df_int_daily.empty: dfs.append(self.df_int_daily[['Net_Int']])
        if not self.df_doc_daily.empty: dfs.append(self.df_doc_daily[['Net_Doc']])
        if not self.df_misc_daily.empty: dfs.append(self.df_misc_daily[['Net_Misc']])
        
        if dfs:
            df_master = pd.concat(dfs, axis=1).fillna(0)
            df_master['Total_Profit'] = df_master.sum(axis=1)
            self.df_grand_plot, _, _ = self._resample_data(df_master[['Total_Profit']], num_days)
        else:
            self.df_grand_plot = pd.DataFrame()
            
        self._update_grand_graph()

    # --- DRAWING FUNCTIONS ---

    def _update_interest_graph(self):
        self.ax_int.clear()
        if not self.df_interest_plot.empty:
            if self.view_type_int == "Line":
                self.ax_int.plot(self.df_interest_plot.index, self.df_interest_plot['Loan_Int'], label='Loan', color='#27ae60', marker='o', markersize=4)
                self.ax_int.plot(self.df_interest_plot.index, self.df_interest_plot['Outer_Int'], label='Outer', color='#c0392b', marker='o', markersize=4)
                self.ax_int.set_title(f"Interest Trends (Line - {self.current_freq_label})", fontsize=10)
                self._add_hover(self.fig_int, self.ax_int, self.df_interest_plot, self.current_date_fmt, [('Loan_Int', 'Loan'), ('Outer_Int', 'Outer')])
            else:
                x_vals = mdates.date2num(self.df_interest_plot.index)
                width = 8 if self.current_freq_label == "Monthly" else (2 if self.current_freq_label == "Weekly" else 0.35)
                self.ax_int.bar(x_vals - width/2, self.df_interest_plot['Loan_Int'], width=width, label='Loan', color='#27ae60', align='center')
                self.ax_int.bar(x_vals + width/2, self.df_interest_plot['Outer_Int'], width=width, label='Outer', color='#c0392b', align='center')
                self.ax_int.set_title(f"Interest Volume (Bar - {self.current_freq_label})", fontsize=10)
                self._add_bar_hover(self.fig_int, self.ax_int)
            self.ax_int.legend(fontsize=8)
            self.ax_int.xaxis.set_major_formatter(mdates.DateFormatter(self.current_date_fmt))
            self.fig_int.autofmt_xdate()
        self.canvas_int.draw()

    def _update_doc_graph(self):
        self.ax_doc.clear()
        if not self.df_doc_plot.empty:
            if self.view_type_doc == "Line":
                self.ax_doc.plot(self.df_doc_plot.index, self.df_doc_plot['Loan_Doc'], label='Loan', color='#27ae60', marker='o', markersize=4)
                self.ax_doc.plot(self.df_doc_plot.index, self.df_doc_plot['Outer_Doc'], label='Outer', color='#c0392b', marker='o', markersize=4)
                self.ax_doc.set_title(f"Doc Trends (Line - {self.current_freq_label})", fontsize=10)
                self._add_hover(self.fig_doc, self.ax_doc, self.df_doc_plot, self.current_date_fmt, [('Loan_Doc', 'Loan'), ('Outer_Doc', 'Outer')])
            else:
                x_vals = mdates.date2num(self.df_doc_plot.index)
                width = 8 if self.current_freq_label == "Monthly" else (2 if self.current_freq_label == "Weekly" else 0.35)
                self.ax_doc.bar(x_vals - width/2, self.df_doc_plot['Loan_Doc'], width=width, label='Loan', color='#27ae60', align='center')
                self.ax_doc.bar(x_vals + width/2, self.df_doc_plot['Outer_Doc'], width=width, label='Outer', color='#c0392b', align='center')
                self.ax_doc.set_title(f"Doc Volume (Bar - {self.current_freq_label})", fontsize=10)
                self._add_bar_hover(self.fig_doc, self.ax_doc)
            self.ax_doc.legend(fontsize=8)
            self.ax_doc.xaxis.set_major_formatter(mdates.DateFormatter(self.current_date_fmt))
            self.fig_doc.autofmt_xdate()
        self.canvas_doc.draw()

    def _update_grand_graph(self):
        self.ax_grand.clear()
        if not self.df_grand_plot.empty:
            colors = ['#27ae60' if v >= 0 else '#c0392b' for v in self.df_grand_plot['Total_Profit']]
            if self.view_type_grand == "Line":
                self.ax_grand.plot(self.df_grand_plot.index, self.df_grand_plot['Total_Profit'], label='Net Profit', color='#2980b9', marker='o', markersize=4, linewidth=2)
                self.ax_grand.axhline(0, color='black', linewidth=0.8, linestyle='--')
                self.ax_grand.set_title(f"Total Net Profit Trend (Line - {self.current_freq_label})", fontsize=10)
                self._add_hover(self.fig_grand, self.ax_grand, self.df_grand_plot, self.current_date_fmt, [('Total_Profit', 'Profit')])
            else:
                x_vals = mdates.date2num(self.df_grand_plot.index)
                width = 8 if self.current_freq_label == "Monthly" else (2 if self.current_freq_label == "Weekly" else 0.35)
                self.ax_grand.bar(x_vals, self.df_grand_plot['Total_Profit'], width=width, label='Net Profit', color=colors, align='center')
                self.ax_grand.axhline(0, color='black', linewidth=0.8)
                self.ax_grand.set_title(f"Total Net Profit (Bar - {self.current_freq_label})", fontsize=10)
                self._add_bar_hover(self.fig_grand, self.ax_grand)
            self.ax_grand.xaxis.set_major_formatter(mdates.DateFormatter(self.current_date_fmt))
            self.fig_grand.autofmt_xdate()
        else:
            self.ax_grand.text(0.5, 0.5, "No Data", ha='center', va='center')
        self.canvas_grand.draw()

    # --- HOVER TOOLS ---
    def _add_hover(self, fig, ax, df, date_fmt, cols_config):
        annot = ax.annotate("", xy=(0,0), xytext=(15,15), textcoords="offset points", bbox=dict(boxstyle="round", fc="white", alpha=0.9, ec="#ccc"), arrowprops=dict(arrowstyle="->"))
        annot.set_visible(False)
        def update_annot(event):
            x = event.xdata
            if x is not None:
                x_date = mdates.num2date(x).replace(tzinfo=None)
                if df.empty: return
                nearest_idx = df.index.get_indexer([x_date], method='nearest')[0]
                date_val = df.index[nearest_idx]
                x_start, x_end = ax.get_xlim()
                if x > x_start + (x_end - x_start) * 0.75: annot.set_position((-15, 15)); annot.set_horizontalalignment('right')
                else: annot.set_position((15, 15)); annot.set_horizontalalignment('left')
                annot.xy = (x, event.ydata)
                tooltip_text = f"{date_val.strftime(date_fmt)}"
                for col_name, label in cols_config:
                    if col_name in df.columns:
                        val = df.loc[date_val, col_name]
                        tooltip_text += f"\n{label}: ₹{val:,.0f}"
                annot.set_text(tooltip_text)
        def hover(event):
            vis = annot.get_visible()
            if event.inaxes == ax: update_annot(event); annot.set_visible(True); fig.canvas.draw_idle()
            else:
                if vis: annot.set_visible(False); fig.canvas.draw_idle()
        fig.canvas.mpl_connect("motion_notify_event", hover)

    def _add_bar_hover(self, fig, ax):
        annot = ax.annotate("", xy=(0,0), xytext=(10,10), textcoords="offset points", bbox=dict(boxstyle="round", fc="white", alpha=0.9, ec="#ccc"), arrowprops=dict(arrowstyle="->"))
        annot.set_visible(False)
        def hover(event):
            vis = annot.get_visible()
            if event.inaxes == ax:
                for bar in ax.containers:
                    for rect in bar:
                        if rect.contains(event)[0]:
                            x = rect.get_x() + rect.get_width() / 2; y = rect.get_height()
                            x_start, x_end = ax.get_xlim()
                            if x > x_start + (x_end - x_start) * 0.75: annot.set_position((-15, 10)); annot.set_horizontalalignment('right')
                            else: annot.set_position((15, 10)); annot.set_horizontalalignment('left')
                            annot.xy = (x, y); annot.set_text(f"₹{y:,.0f}"); annot.set_visible(True); fig.canvas.draw_idle(); return
            if vis: annot.set_visible(False); fig.canvas.draw_idle()
        fig.canvas.mpl_connect("motion_notify_event", hover)

    # --- PRINT FUNCTIONALITY ---

    def _save_graph_as_image(self, df_plot, graph_type, title, cols=None, is_grand=False):
        """Generates a HIGH-RES ROTATED image for print."""
        fig = Figure(figsize=(12, 7), dpi=100)
        ax = fig.add_subplot(111)
        
        if not df_plot.empty:
            if is_grand:
                col_name = 'Total_Profit'
                if graph_type == "Line":
                    ax.plot(df_plot.index, df_plot[col_name], label='Net Profit', color='#2980b9', marker='o', linewidth=2)
                    ax.axhline(0, color='black', linewidth=0.8, linestyle='--')
                else:
                    colors = ['#27ae60' if v >= 0 else '#c0392b' for v in df_plot[col_name]]
                    x_vals = mdates.date2num(df_plot.index)
                    width = 0.35
                    if self.current_freq_label == "Monthly": width = 10
                    if self.current_freq_label == "Weekly": width = 3
                    ax.bar(x_vals, df_plot[col_name], width=width, label='Net Profit', color=colors)
                    ax.axhline(0, color='black', linewidth=0.8)
            
            elif cols:
                col_loan, col_outer = cols
                if graph_type == "Line":
                    ax.plot(df_plot.index, df_plot[col_loan], label='Loan', color='#27ae60', marker='o', linewidth=2)
                    ax.plot(df_plot.index, df_plot[col_outer], label='Outer', color='#c0392b', marker='o', linewidth=2)
                else:
                    x_vals = mdates.date2num(df_plot.index)
                    width = 0.35
                    if self.current_freq_label == "Monthly": width = 10
                    if self.current_freq_label == "Weekly": width = 3
                    ax.bar(x_vals - width/2, df_plot[col_loan], width=width, label='Loan', color='#27ae60')
                    ax.bar(x_vals + width/2, df_plot[col_outer], width=width, label='Outer', color='#c0392b')
            
            ax.xaxis.set_major_formatter(mdates.DateFormatter(self.current_date_fmt))
            ax.legend(fontsize=12)
            fig.autofmt_xdate()

        ax.set_title(title, fontsize=16, fontweight='bold')
        
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight')
        buf.seek(0)
        return base64.b64encode(buf.read()).decode('utf-8')

    def _print_analysis(self):
        # --- 1. Ask User Preference (With/Without Graph) ---
        dialog = tk.Toplevel(self)
        dialog.title("Report Settings")
        dialog.geometry("300x150")
        dialog.transient(self)
        dialog.grab_set()
        
        # Center the popup
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - 300) // 2
        y = self.winfo_rooty() + (self.winfo_height() - 150) // 2
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="Generate Professional Report", font=("Segoe UI", 11, "bold")).pack(pady=15)
        
        include_graphs_var = tk.BooleanVar(value=True)
        chk = tk.Checkbutton(dialog, text="Include Charts & Graphs", variable=include_graphs_var, font=("Segoe UI", 10))
        chk.pack(pady=5)
        
        user_choice = {'proceed': False}
        def on_confirm():
            user_choice['proceed'] = True
            dialog.destroy()

        tk.Button(dialog, text="Print Preview", command=on_confirm, bg=styles.COLOR_ACCENT_BLUE, fg="white", font=("Segoe UI", 10, "bold"), padx=15).pack(pady=10)
        self.wait_window(dialog)
        
        if not user_choice['proceed']: return

        include_graphs = include_graphs_var.get()
        date_range = f"{self.from_date_var.get()} to {self.to_date_var.get()}"
        print_time = datetime.datetime.now().strftime("%d-%b-%Y %I:%M %p")
        
        # --- 2. Generate Images (Only if requested) ---
        img_int = img_doc = img_grand = ""
        if include_graphs:
            try:
                img_int = self._save_graph_as_image(self.df_interest_plot, self.view_type_int, "Interest Analysis Trend", cols=('Loan_Int', 'Outer_Int'))
                img_doc = self._save_graph_as_image(self.df_doc_plot, self.view_type_doc, "Doc Charges Analysis Trend", cols=('Loan_Doc', 'Outer_Doc'))
                img_grand = self._save_graph_as_image(self.df_grand_plot, self.view_type_grand, "Grand Net Profit Trend", is_grand=True)
            except Exception as e:
                messagebox.showwarning("Graph Warning", f"Could not generate graphs: {e}")
                include_graphs = False

        # --- 3. Build Table Rows (With Hierarchy Indicators) ---
        table_rows = ""
        def process_node(item_id, level=0):
            nonlocal table_rows
            item = self.misc_tree.item(item_id)
            name = item['text']
            vals = item['values']
            
            credit_val = vals[0] if len(vals) > 0 else "₹ 0.00"
            debit_val = vals[1] if len(vals) > 1 else "₹ 0.00"
            
            # Icons for hierarchy
            icon = ""
            if level == 0: icon = "▼ "
            elif level == 1: icon = "&nbsp;&nbsp;↳ "
            elif level == 2: icon = "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;• "
            
            # Styling based on level
            row_class = "root-row" if level == 0 else ("main-row" if level == 1 else "sub-row")
            display_name = f"{icon}{name}"
            
            table_rows += f"""
            <tr class="{row_class}">
                <td style="padding-left: 10px;">{display_name}</td>
                <td class="text-right credit">{credit_val}</td>
                <td class="text-right debit">{debit_val}</td>
            </tr>
            """
            for child in self.misc_tree.get_children(item_id):
                process_node(child, level + 1)

        for child in self.misc_tree.get_children():
            process_node(child, level=0)

        # --- 4. HTML Template ---
        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <title>Business Analysis Report</title>
            <style>
                @page {{ size: A4; margin: 10mm; }}
                body {{ font-family: 'Roboto', 'Segoe UI', Helvetica, Arial, sans-serif; color: #333; line-height: 1.4; font-size: 10pt; -webkit-print-color-adjust: exact; }}
                
                /* PROFESSIONAL HEADER STRIP */
                .header-strip {{
                    background-color: #2c3e50;
                    color: #fff;
                    padding: 20px 40px;
                    margin: -0mm -10mm 20px -10mm; /* Bleed to edges */
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                }}
                .company-name {{ font-size: 20pt; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; margin: 0; }}
                .report-name {{ font-size: 12pt; font-weight: 400; opacity: 0.9; margin-top: 5px; }}
                .meta-data {{ text-align: right; font-size: 9pt; opacity: 0.8; line-height: 1.6; }}

                /* KPI CARDS */
                .kpi-container {{ display: flex; gap: 15px; margin-bottom: 25px; }}
                .kpi-card {{ 
                    flex: 1; 
                    background: #fff; 
                    border: 1px solid #e0e0e0; 
                    border-radius: 6px; 
                    padding: 12px; 
                    text-align: center; 
                    box-shadow: 0 2px 5px rgba(0,0,0,0.03);
                }}
                .kpi-title {{ font-size: 8pt; text-transform: uppercase; color: #7f8c8d; font-weight: 700; margin-bottom: 5px; }}
                .kpi-value {{ font-size: 14pt; color: #2c3e50; font-weight: 800; }}

                /* SECTION HEADERS */
                .section-title {{ 
                    font-size: 11pt; 
                    font-weight: 700; 
                    color: #2c3e50; 
                    border-bottom: 2px solid #3498db; 
                    padding-bottom: 5px; 
                    margin: 20px 0 10px 0; 
                    text-transform: uppercase;
                }}

                /* TABLES */
                table {{ width: 100%; border-collapse: collapse; margin-bottom: 15px; font-variant-numeric: tabular-nums; }}
                th {{ 
                    background-color: #f1f3f5; 
                    color: #495057; 
                    font-weight: 700; 
                    text-align: left; 
                    padding: 8px 12px; 
                    font-size: 9pt; 
                    border-bottom: 2px solid #dee2e6;
                    text-transform: uppercase;
                }}
                td {{ padding: 8px 12px; border-bottom: 1px solid #f1f3f5; font-size: 10pt; vertical-align: middle; }}
                
                .text-right {{ text-align: right; }}
                .credit {{ color: #27ae60; font-weight: 600; }}
                .debit {{ color: #c0392b; font-weight: 600; }}
                
                /* HIERARCHY STYLES */
                .root-row td {{ background-color: #fdfefe; font-weight: 800; color: #2c3e50; border-top: 1px solid #e0e0e0; }}
                .main-row td {{ font-weight: 600; color: #34495e; }}
                .sub-row td {{ color: #555; font-size: 9.5pt; }}

                /* SUMMARY TABLES */
                .summary-table td:first-child {{ color: #555; width: 60%; }}
                .total-row td {{ background-color: #f8f9fa; font-weight: 800; border-top: 2px solid #ced4da; color: #2c3e50; }}

                /* GRAND TOTAL */
                .grand-total-container {{
                    background: #2c3e50;
                    color: #fff;
                    padding: 15px;
                    border-radius: 6px;
                    text-align: center;
                    margin-top: 20px;
                    page-break-inside: avoid;
                }}
                .gt-label {{ font-size: 10pt; font-weight: 400; opacity: 0.9; text-transform: uppercase; }}
                .gt-value {{ font-size: 24pt; font-weight: 800; color: #2ecc71; margin: 5px 0; }}
                .gt-formula {{ font-size: 9pt; color: #bdc3c7; }}

                /* GRAPH STYLING (UNCHANGED AS REQUESTED) */
                .graph-title {{
                    text-align: center; font-size: 18pt; font-weight: 800; color: #2c3e50;
                    margin-top: 20px; margin-bottom: 5px; border-bottom: 2px solid #3498db;
                    display: inline-block; padding: 0 20px 10px 20px;
                }}
                .graph-wrapper {{
                    position: relative; width: 100%; height: 900px; 
                    border: 1px solid #f0f0f0; margin-top: 10px;
                }}
                .rotated-graph {{
                    position: absolute; top: 50%; left: 50%;
                    width: 800px; height: auto;
                    transform: translate(-50%, -50%) rotate(90deg);
                    transform-origin: center center;
                    box-shadow: 0 4px 10px rgba(0,0,0,0.1);
                }}
                .page-break {{ page-break-after: always; }}
            </style>
        </head>
        <body>
            <div class="header-strip">
                <div>
                    <div class="company-name">Business Analysis</div>
                    <div class="report-name">Performance Report</div>
                </div>
                <div class="meta-data">
                    Period: {date_range}<br>
                    Generated: {print_time}
                </div>
            </div>

            <div class="kpi-container">
                <div class="kpi-card" style="border-top: 3px solid #4a90e2;">
                    <div class="kpi-title">Total Amount</div>
                    <div class="kpi-value">{self.total_loan_amt_var.get()}</div>
                </div>
                <div class="kpi-card" style="border-top: 3px solid #3498db;">
                    <div class="kpi-title">Loan Count</div>
                    <div class="kpi-value">{self.total_loan_count_var.get()}</div>
                </div>
                <div class="kpi-card" style="border-top: 3px solid #27ae60;">
                    <div class="kpi-title">Active</div>
                    <div class="kpi-value">{self.active_qty_var.get()}</div>
                </div>
                <div class="kpi-card" style="border-top: 3px solid #7f8c8d;">
                    <div class="kpi-title">Closed</div>
                    <div class="kpi-value">{self.closed_qty_var.get()}</div>
                </div>
                <div class="kpi-card" style="border-top: 3px solid #e74c3c;">
                    <div class="kpi-title">Sold</div>
                    <div class="kpi-value">{self.sold_qty_var.get()}</div>
                </div>
            </div>

            <div class="section-title">Interest Analysis</div>
            <table class="summary-table">
                <tr><td>New Loan (1 Month) Interest</td><td class="text-right">{self.total_1m_interest_var.get()}</td></tr>
                <tr><td>Due Payment Interest</td><td class="text-right">{self.total_due_interest_var.get()}</td></tr>
                <tr><td>Loan Closure Interest</td><td class="text-right">{self.total_close_interest_var.get()}</td></tr>
                <tr><td><strong>Total Loan Interest (+)</strong></td><td class="text-right credit">{self.net_loan_int_var.get()}</td></tr>
                <tr><td>Total Outer Interest (-)</td><td class="text-right debit">{self.net_outer_int_var.get()}</td></tr>
                <tr class="total-row"><td>NET INTEREST PROFIT</td><td class="text-right">{self.profit_int_var.get()}</td></tr>
            </table>

            <div class="section-title">Document Charges Analysis</div>
            <table class="summary-table">
                <tr><td>Total Loan Doc Charges (+)</td><td class="text-right credit">{self.net_loan_doc_var.get()}</td></tr>
                <tr><td>Total Outer Doc Charges (-)</td><td class="text-right debit">{self.net_outer_doc_var.get()}</td></tr>
                <tr class="total-row"><td>NET DOC PROFIT</td><td class="text-right">{self.profit_doc_var.get()}</td></tr>
            </table>

            <div class="section-title">Daily Profit (Misc) Breakdown</div>
            <table>
                <thead>
                    <tr><th>Category / Description</th><th class="text-right">Credit</th><th class="text-right">Debit</th></tr>
                </thead>
                <tbody>
                    {table_rows}
                </tbody>
                <tfoot>
                    <tr class="total-row">
                        <td>TOTALS</td>
                        <td class="text-right credit">{self.misc_credit_var.get()}</td>
                        <td class="text-right debit">{self.misc_debit_var.get()}</td>
                    </tr>
                    <tr>
                        <td colspan="3" style="text-align:center; padding: 10px; font-weight:bold; color:#3498db; background:#f0f8ff; border-top:1px solid #b3e5fc;">
                            NET MISC PROFIT: {self.profit_misc_var.get()}
                        </td>
                    </tr>
                </tfoot>
            </table>

            <div class="grand-total-container">
                <div class="gt-label">Grand Total Profit</div>
                <div class="gt-value">{self.grand_total_var.get()}</div>
                <div class="gt-formula">{self.grand_total_formula_var.get()}</div>
            </div>
        """

        # --- 5. Add Graphs if requested (UNCHANGED) ---
        if include_graphs:
            html += f"""
            <div class="page-break"></div>
            <div style="text-align:center;"><div class="graph-title">Interest Trend</div></div>
            <div class="graph-wrapper">
                <img src="data:image/png;base64,{img_int}" class="rotated-graph">
            </div>

            <div class="page-break"></div>
            <div style="text-align:center;"><div class="graph-title">Doc Charges Trend</div></div>
            <div class="graph-wrapper">
                <img src="data:image/png;base64,{img_doc}" class="rotated-graph">
            </div>

            <div class="page-break"></div>
            <div style="text-align:center;"><div class="graph-title">Grand Profit Trend</div></div>
            <div class="graph-wrapper">
                <img src="data:image/png;base64,{img_grand}" class="rotated-graph">
            </div>
            """

        html += "</body></html>"

        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html)
                webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Print Error", f"Could not generate report: {e}")