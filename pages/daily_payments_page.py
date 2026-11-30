# File: pages/daily_payments_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles 
import webbrowser
import tempfile
import os
from collections import defaultdict
import re
import json
import time
import subprocess
try:
    import win32print
    import win32ui
    import win32con
except ImportError:
    win32print = None
    win32ui = None
    win32con = None

class DailyPaymentsPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)
        self.parent = parent 
        
        self.canvas = tk.Canvas(self, bg=styles.COLOR_BACKGROUND, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=styles.COLOR_BACKGROUND)
        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")

        self.canvas.bind("<Button-1>", self._focus_on_click)
        self.scrollable_frame.bind("<Button-1>", self._focus_on_click)

        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.selected_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.summary_from_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.summary_to_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.total_new_loans = tk.StringVar(value="0")
        self.total_closed = tk.StringVar(value="0")
        self.total_outer_loans = tk.StringVar(value="0")
        self.total_outer_closed = tk.StringVar(value="0")
        
        self.capital_by_system = tk.StringVar(value="₹ 0.00")
        self.capital_by_owner = tk.DoubleVar(value=0.0)
        self.final_tally = tk.StringVar(value="₹ 0.00")
        self.credit_total_var = tk.StringVar(value="₹ 0.00")
        self.debit_total_var = tk.StringVar(value="₹ 0.00")
        self.transactions_data = []
        self.gpay_credit_total_var = tk.StringVar(value="₹ 0.00")
        self.gpay_debit_total_var = tk.StringVar(value="₹ 0.00")
        self.gpay_transactions_data = []
        self.gpay_by_system = tk.StringVar(value="₹ 0.00")
        
        # --- ADDED: Variables for the new Outer Transaction table ---
        self.outer_transactions_data = []
        self.outer_credit_total_var = tk.StringVar(value="₹ 0.00")
        self.outer_debit_total_var = tk.StringVar(value="₹ 0.00")
        # --- END ADDED ---

        self.denomination_vars = {} 
        self.denomination_subtotal_vars = {}
        self.denomination_types = {}
        self.total_calculated_var = tk.StringVar(value="₹ 0.00")
        
        self.report_data_for_printing = {}
        
        self._create_styles()
        self.create_widgets()
        self.fetch_and_display_transactions()
        
        self._bind_mouse_scroll(self.scrollable_frame)
        self.bind_all("<Up>", self._scroll_up)
        self.bind_all("<Down>", self._scroll_down)

    def _on_mousewheel(self, event):
        if isinstance(event.widget, (ttk.Treeview, tk.Text, tk.Listbox)):
            return

        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")

    def _scroll_up(self, event):
        """Scrolls the main canvas view up when the Up arrow key is pressed."""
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
        """Scrolls the main canvas view down when the Down arrow key is pressed."""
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
    
    def _focus_on_click(self, event):
        """Sets focus to the main frame when empty space is clicked."""
        self.focus_set()

    def _bind_mouse_scroll(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel)
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mouse_scroll(child)

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=10, borderwidth=0)
        style.map("Treeview.Heading", background=[('active', '#f8f9fa')])
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=30, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', "#000000")])
        
        style.configure("Edit.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_BLUE, foreground="white")
        style.map("Edit.TButton", background=[('active', '#0056b3')])
        style.configure("Remove.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_RED, foreground="white")
        style.map("Remove.TButton", background=[('active', '#b21f2d')])

    def create_widgets(self):
        main_frame = self.scrollable_frame
        main_frame.columnconfigure(0, weight=1)
        
        header_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        header_frame.grid(row=0, column=0, sticky="ew", padx=25, pady=(20, 10))
        header_frame.columnconfigure(1, weight=1)
        
        tk.Label(header_frame, text="Daily Tally Report", font=styles.FONT_TITLE, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).grid(row=0, column=0, sticky="w")
        
        date_selector_frame = tk.Frame(header_frame, bg=styles.COLOR_BACKGROUND)
        date_selector_frame.grid(row=0, column=1)

        tk.Label(date_selector_frame, text="Select Date:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(0, 5))
        date_entry = DateEntry(date_selector_frame, textvariable=self.selected_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        date_entry.pack(side="left")
        date_entry.bind("<<DateEntrySelected>>", self.fetch_and_display_transactions)

        summary_report_frame = tk.LabelFrame(main_frame, text="Multi-Day Summary Report", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        summary_report_frame.grid(row=1, column=0, sticky="ew", padx=25, pady=(10, 5))

        tk.Label(summary_report_frame, text="From:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(side="left", padx=(0, 5))
        summary_from_entry = DateEntry(summary_report_frame, textvariable=self.summary_from_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        summary_from_entry.pack(side="left", padx=(0, 20))
        
        tk.Label(summary_report_frame, text="To:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).pack(side="left", padx=(0, 5))
        summary_to_entry = DateEntry(summary_report_frame, textvariable=self.summary_to_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        summary_to_entry.pack(side="left", padx=(0, 20))

        summary_print_btn = tk.Button(summary_report_frame, text="Summary Print", font=styles.FONT_BODY_BOLD, bg="#6c757d", fg="white", relief="flat", padx=10, command=self._generate_summary_report)
        summary_print_btn.pack(side="left")

        self._create_transaction_table(main_frame, "Cash Transaction History", 2, is_gpay=False)
        self._create_transaction_table(main_frame, "GPay Transaction History", 3, is_gpay=True)
        
        self._create_outer_transaction_table(main_frame, "Outer Transaction History (From Capital Log)", 4)
        
        stats_frame = tk.Frame(main_frame, bg=styles.COLOR_BACKGROUND)
        stats_frame.grid(row=5, column=0, sticky="ew", padx=20, pady=10)
        stats_frame.columnconfigure((0, 1, 2, 3), weight=1)
        self._create_stat_card(stats_frame, 0, "New Loans Today", self.total_new_loans, "📈")
        self._create_stat_card(stats_frame, 1, "Closed Loans Today", self.total_closed, "📁")
        self._create_stat_card(stats_frame, 2, "Outer Loans Today", self.total_outer_loans, "📤")
        self._create_stat_card(stats_frame, 3, "Outer Released Today", self.total_outer_closed, "📥")
        
        self._create_denomination_calculator(main_frame, row=6)

        tally_frame = tk.Frame(main_frame, bg=styles.COLOR_SURFACE, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        tally_frame.grid(row=7, column=0, sticky="ew", padx=25, pady=(10, 20), ipady=15)
        tally_frame.columnconfigure((0, 1, 2, 3), weight=1)
        tally_frame.columnconfigure(4, weight=0)

        self._create_tally_entry(tally_frame, 0, "Capital by System", self.capital_by_system, is_readonly=True)
        self._create_tally_entry(tally_frame, 1, "GPay by System", self.gpay_by_system, is_readonly=True)
        self._create_tally_entry(tally_frame, 2, "Capital by Owner (Hand Cash)", self.capital_by_owner, is_readonly=True)
        self._create_tally_entry(tally_frame, 3, "Final Tally", self.final_tally, is_readonly=True, is_final=True)
        
        button_container = tk.Frame(tally_frame, bg=styles.COLOR_SURFACE)
        button_container.grid(row=0, column=4, rowspan=2, padx=20)
        self.save_button = tk.Button(button_container, text="Save Tally", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat", width=15, command=self._save_tally)
        self.save_button.pack(pady=2)
        self.print_button = tk.Button(button_container, text="Preview Report", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", width=15, command=self._handle_report_generation, state="disabled")
        self.print_button.pack(pady=2)
        
        self.reverse_button = tk.Button(button_container, text="Reverse Tally", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white", relief="flat", width=15, command=self._reverse_tally, state="disabled")
        self.reverse_button.pack(pady=2)

    


    # --- ADDED: This is the new function to create the Outer Transaction table ---
    def _create_outer_transaction_table(self, parent, title, row):
        """Creates the read-only treeview for outer loan capital transactions."""
        table_main_frame = tk.LabelFrame(parent, text=title, font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        table_main_frame.grid(row=row, column=0, sticky="nsew", padx=25, pady=10)
        table_main_frame.rowconfigure(0, weight=1)
        table_main_frame.columnconfigure(0, weight=1)

        tree_frame = tk.Frame(table_main_frame, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        tree_frame.grid(row=0, column=0, sticky="nsew") # Placed at row 0
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        
        tree_columns = ("SNo", "Date", "ID", "Time", "Description", "Credit", "Debit")
        self.outer_tree = ttk.Treeview(tree_frame, columns=tree_columns, show="headings", height=5) # Set a height
        self.outer_tree.grid(row=0, column=0, sticky="nsew")

        self.outer_tree.heading("SNo", text="S.No"); self.outer_tree.column("SNo", width=50, anchor="center", stretch=False)
        self.outer_tree.heading("Date", text="Date"); self.outer_tree.column("Date", width=100, anchor="center", stretch=False)
        self.outer_tree.heading("ID", text="Trans. ID"); self.outer_tree.column("ID", width=80, anchor="center", stretch=False)
        self.outer_tree.heading("Time", text="Time"); self.outer_tree.column("Time", width=110, anchor="center", stretch=False)
        self.outer_tree.heading("Description", text="Description"); self.outer_tree.column("Description")
        self.outer_tree.heading("Credit", text="Credit (₹)"); self.outer_tree.column("Credit", width=120, anchor="e", stretch=False)
        self.outer_tree.heading("Debit", text="Debit (₹)"); self.outer_tree.column("Debit", width=120, anchor="e", stretch=False)

        self.outer_tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN)
        self.outer_tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)
        self.outer_tree.tag_configure('oddrow', background='#ffffff')
        self.outer_tree.tag_configure('evenrow', background='#f9f9f9')
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.outer_tree.yview)
        self.outer_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")
        
        bottom_frame = tk.Frame(table_main_frame, bg=styles.COLOR_SURFACE)
        bottom_frame.grid(row=1, column=0, sticky="ew", pady=(5, 0)) # Placed at row 1
        
        totals_container = tk.Frame(bottom_frame, bg=styles.COLOR_SURFACE)
        totals_container.pack(side="right")
        
        credit_var, debit_var = self.outer_credit_total_var, self.outer_debit_total_var
        
        debit_total_badge = tk.Frame(totals_container, bg="#fadbd8", bd=1, relief="solid", borderwidth=1, highlightbackground="#f1948a", highlightthickness=1)
        debit_total_badge.pack(side="right", padx=(10,0))
        tk.Label(debit_total_badge, textvariable=debit_var, font=styles.FONT_BODY_BOLD, bg="#fadbd8", fg=styles.COLOR_ACCENT_RED).pack(padx=10, pady=3)
        credit_total_badge = tk.Frame(totals_container, bg="#d4efdf", bd=1, relief="solid", borderwidth=1, highlightbackground="#7dcea0", highlightthickness=1)
        credit_total_badge.pack(side="right")
        tk.Label(credit_total_badge, textvariable=credit_var, font=styles.FONT_BODY_BOLD, bg="#d4efdf", fg=styles.COLOR_ACCENT_GREEN).pack(padx=10, pady=3)
        tk.Label(totals_container, text="TOTALS:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(side="right", padx=10)

    def _create_denomination_calculator(self, parent, row):
        self.calculator_frame = tk.LabelFrame(parent, text="Denomination Calculator", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        self.calculator_frame.grid(row=row, column=0, sticky="ew", padx=25, pady=10)
        self.calculator_frame.columnconfigure((0, 1, 2, 3, 4, 5), weight=1)
        self._rebuild_calculator_entries()

    def _rebuild_calculator_entries(self):
        for widget in self.calculator_frame.winfo_children():
            widget.destroy()

        self.denomination_vars.clear()
        self.denomination_subtotal_vars.clear()

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                # Order by ID to maintain a consistent layout
                cursor.execute("SELECT name, type FROM DenominationTypes ORDER BY id")
                denominations = cursor.fetchall()
                self.denomination_types = {name: type for name, type in denominations}
        except sqlite3.Error:
            denominations = []
            messagebox.showerror("DB Error", "Could not load denomination types.")

        # Configure columns for a 3-column layout of items
        for i in [1, 5, 9]:
            self.calculator_frame.columnconfigure(i, weight=1) # Entry columns
        for i in [2, 6, 10]:
            self.calculator_frame.columnconfigure(i, weight=2) # Subtotal columns
        self.calculator_frame.columnconfigure((3, 7), minsize=20) # Spacers

        row_num = 0
        for i, (name, type) in enumerate(denominations):
            col_offset = (i % 3) * 4  

            self.denomination_vars[name] = tk.DoubleVar(value=0.0)
            self.denomination_subtotal_vars[name] = tk.StringVar(value="₹ 0.00")
            
            op_label_text = "x" if type == "count" else "₹"
            
            tk.Label(self.calculator_frame, text=f"{name} {op_label_text}", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=row_num, column=col_offset, sticky="e", padx=(10, 2), pady=2)
            
            entry = tk.Entry(self.calculator_frame, textvariable=self.denomination_vars[name], font=styles.FONT_BODY, width=10, justify="right")
            entry.grid(row=row_num, column=col_offset + 1, sticky="ew", padx=2, pady=2)

            tk.Label(self.calculator_frame, textvariable=self.denomination_subtotal_vars[name], font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, fg="blue").grid(row=row_num, column=col_offset + 2, sticky="w", padx=(5, 10), pady=2)
            
            entry.bind("<KeyRelease>", self._calculate_denomination_total)
            
            if (i + 1) % 3 == 0:
                row_num += 1

        footer_frame = tk.Frame(self.calculator_frame, bg=styles.COLOR_SURFACE)
        footer_frame.grid(row=row_num + 1, column=0, columnspan=11, sticky="ew", pady=(10, 0))
        
        tk.Label(footer_frame, text="Total Calculated Amount:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE).pack(side="left", padx=10)
        tk.Label(footer_frame, textvariable=self.total_calculated_var, font=("Arial", 16, "bold"), bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_GREEN).pack(side="left")
        
        self.save_denominations_button = tk.Button(footer_frame, text="Save Denominations", font=styles.FONT_SMALL, command=self._save_or_update_denominations, bg=styles.COLOR_ACCENT_GREEN, fg="white")
        self.save_denominations_button.pack(side="right", padx=10)
        tk.Button(footer_frame, text="Print Calculator", font=styles.FONT_SMALL, command=self._print_denomination_calculator).pack(side="right", padx=10)
        tk.Button(footer_frame, text="Manage Denominations", font=styles.FONT_SMALL, command=self._manage_denominations_window).pack(side="right", padx=10)
        
        self._load_denomination_tally()
    
    def _print_denomination_calculator(self):
        """Sends the Denomination Calculator report directly to the Windows Spooler with a structured grid layout."""
        if not any(var.get() > 0 for var in self.denomination_vars.values()):
            messagebox.showinfo("Empty Calculator", "There are no values in the calculator to print.")
            return

        date_str = self.selected_date.get()
        
        # 1. Load the target printer using the reliable fallback method
        target_printer = "None"
        try:
            cfg = styles.load_json_with_db_fallback('config.json', {})
            if isinstance(cfg, dict):
                target_printer = cfg.get("denom_printer", "None")
        except Exception:
            pass
                
        if not target_printer or target_printer == "None":
            messagebox.showwarning("Printer Not Set", "No Denomination Printer configured.\n\nPlease go to Settings -> Printer Hardware to select a default printer.")
            return

        # 2. Extract Data
        current_details = {}
        for name, var in self.denomination_vars.items():
            value = var.get()
            if value > 0:
                current_details[name] = value

        # 3. Native Windows GDI Print with Table Grid Layout
        if win32print and win32ui and win32con:
            try:
                hDC = win32ui.CreateDC()
                hDC.CreatePrinterDC(target_printer)
                hDC.StartDoc("Denomination_Report")
                hDC.StartPage()

                dpi_x = hDC.GetDeviceCaps(win32con.LOGPIXELSX) if hasattr(win32con, 'LOGPIXELSX') else 300
                dpi_y = hDC.GetDeviceCaps(win32con.LOGPIXELSY) if hasattr(win32con, 'LOGPIXELSY') else 300
                
                # Setup Fonts (Using DEFAULT_CHARSET to support Tamil characters if present)
                font_title = win32ui.CreateFont({"name": "Arial", "height": -int(14 * dpi_y / 72), "weight": win32con.FW_BOLD, "charset": win32con.DEFAULT_CHARSET})
                font_sub = win32ui.CreateFont({"name": "Arial", "height": -int(10 * dpi_y / 72), "weight": win32con.FW_NORMAL, "charset": win32con.DEFAULT_CHARSET})
                font_bold = win32ui.CreateFont({"name": "Arial", "height": -int(10 * dpi_y / 72), "weight": win32con.FW_BOLD, "charset": win32con.DEFAULT_CHARSET})
                font_normal = win32ui.CreateFont({"name": "Arial", "height": -int(10 * dpi_y / 72), "weight": win32con.FW_NORMAL, "charset": win32con.DEFAULT_CHARSET})

                # Helpers for scaling millimeters to pixels
                def mm_x(mm): return int((mm / 25.4) * dpi_x)
                def mm_y(mm): return int((mm / 25.4) * dpi_y)

                # Define 3 Columns for ~72mm usable thermal width
                margin_l = mm_x(5)
                col1_w = mm_x(30)
                col2_w = mm_x(30)
                col3_w = mm_x(30)
                margin_r = margin_l + col1_w + col2_w + col3_w
                center_x = margin_l + (margin_r - margin_l) // 2

                col1_x = margin_l
                col2_x = margin_l + col1_w
                col3_x = margin_l + col1_w + col2_w

                # Drawing Helpers
                def draw_centered_text(hdc, text, y):
                    size = hdc.GetTextExtent(text)
                    hdc.TextOut(center_x - (size[0] // 2), y, text)

                def draw_right_text(hdc, text, x_right, y):
                    size = hdc.GetTextExtent(text)
                    hdc.TextOut(x_right - size[0], y, text)

                def draw_hline(y):
                    hDC.MoveTo(margin_l, y)
                    hDC.LineTo(margin_r, y)

                def draw_vline(x, y1, y2):
                    hDC.MoveTo(x, y1)
                    hDC.LineTo(x, y2)

                # --- NO WASTED SPACE: Start practically at the top (1mm) ---
                y_pos = mm_y(1)

                # --- Header Section ---
                hDC.SelectObject(font_title)
                draw_centered_text(hDC, "Denomination Tally", y_pos)
                y_pos += mm_y(5)

                hDC.SelectObject(font_sub)
                draw_centered_text(hDC, f"For Date: {date_str}", y_pos)
                y_pos += mm_y(4)

                # --- Table Configuration ---
                table_start_y = y_pos
                row_padding = mm_y(2)  # Minimal padding between rows
                cell_padding_x = mm_x(1)

                draw_hline(y_pos)
                y_pos += row_padding

                # --- Table Headers ---
                hDC.SelectObject(font_bold)
                hDC.TextOut(col1_x + cell_padding_x, y_pos, "Denomination")
                hDC.TextOut(col2_x + cell_padding_x, y_pos, "Count / Amt")
                draw_right_text(hDC, "Subtotal (₹)", col3_x + col3_w - cell_padding_x, y_pos)
                
                text_height = hDC.GetTextExtent("Wj")[1]
                y_pos += text_height + row_padding
                draw_hline(y_pos)

                # --- Table Data Rows ---
                hDC.SelectObject(font_normal)
                total_amount = 0.0
                sorted_keys = sorted(current_details.keys(), key=lambda x: float(x) if x.replace('.', '', 1).isdigit() else float('inf'))

                for name in sorted_keys:
                    y_pos += row_padding
                    value = current_details[name]
                    dtype = self.denomination_types.get(name)
                    
                    if dtype == "count":
                        display_val = f"{int(value):,}"
                        subtotal = value * float(name)
                    else:
                        display_val = f"₹ {value:,.2f}"
                        subtotal = value
                        
                    total_amount += subtotal

                    hDC.TextOut(col1_x + cell_padding_x, y_pos, str(name))
                    hDC.TextOut(col2_x + cell_padding_x, y_pos, display_val)
                    draw_right_text(hDC, f"₹ {subtotal:,.2f}", col3_x + col3_w - cell_padding_x, y_pos)
                    
                    y_pos += text_height + row_padding
                    draw_hline(y_pos)

                table_data_end_y = y_pos

                # --- Grand Total Row ---
                y_pos += row_padding
                hDC.SelectObject(font_bold)
                
                # Merging Columns 1 & 2 for "Grand Total" text
                draw_right_text(hDC, "Grand Total", col3_x - cell_padding_x, y_pos)
                draw_right_text(hDC, f"₹ {total_amount:,.2f}", col3_x + col3_w - cell_padding_x, y_pos)
                
                y_pos += text_height + row_padding
                draw_hline(y_pos)
                
                # --- GPay System Row ---
                y_pos += row_padding
                gpay_val_str = self.gpay_by_system.get()
                draw_right_text(hDC, "GPay by System", col3_x - cell_padding_x, y_pos)
                draw_right_text(hDC, f"{gpay_val_str}", col3_x + col3_w - cell_padding_x, y_pos)
                
                y_pos += text_height + row_padding
                draw_hline(y_pos)
                
                grand_total_end_y = y_pos

                # --- Draw Vertical Grid Lines ---
                # Left Border
                draw_vline(col1_x, table_start_y, grand_total_end_y)
                # Separator between Col 1 & Col 2 (stops before Grand Total row)
                draw_vline(col2_x, table_start_y, table_data_end_y)
                # Separator between Col 2 & Col 3 (runs full height)
                draw_vline(col3_x, table_start_y, grand_total_end_y)
                # Right Border
                draw_vline(margin_r, table_start_y, grand_total_end_y)

                hDC.EndPage()
                hDC.EndDoc()
                hDC.DeleteDC()
                
                messagebox.showinfo("Success", "Denomination Report added to printer queue!")
                return
            except Exception as e:
                messagebox.showerror("Print Error", f"Native GDI print failed: {e}")
                try:
                    hDC.AbortDoc()
                    hDC.DeleteDC()
                except:
                    pass
        else:
            messagebox.showerror("Error", "Required Windows printing modules (win32print, win32ui) are not available.")

    def _generate_denomination_html_table(self, details_dict):
        # Kept for PDF/Screen report compatibility in other parts of the app
        table_html = "<table class='data-table'><thead><tr><th>Denomination</th><th>Count / Amt</th><th class='amount'>Subtotal (₹)</th></tr></thead><tbody>"
        total_amount = 0.0
        sorted_keys = sorted(details_dict.keys(), key=lambda x: float(x) if x.replace('.', '', 1).isdigit() else float('inf'))

        for name in sorted_keys:
            value = details_dict[name]
            dtype = self.denomination_types.get(name)
            subtotal = value * float(name) if dtype == "count" else value
            display_value = f"{int(value):,}" if dtype == "count" else f"₹ {value:,.2f}"
            total_amount += subtotal
            table_html += f"<tr><td>{name}</td><td>{display_value}</td><td class='amount'>₹ {subtotal:,.2f}</td></tr>"
            
        # Get the GPay System value
        gpay_val_str = self.gpay_by_system.get()
            
        table_html += f"</tbody><tfoot>"
        table_html += f"<tr><td colspan='2' class='amount'><strong>Grand Total</strong></td><td class='amount'><strong>₹ {total_amount:,.2f}</strong></td></tr>"
        # --- NEW: GPay System Row ---
        table_html += f"<tr><td colspan='2' class='amount'><strong>GPay by System</strong></td><td class='amount'><strong>{gpay_val_str}</strong></td></tr>"
        table_html += f"</tfoot></table>"
        
        return table_html, total_amount

    def _manage_denominations_window(self):
        mg_win = tk.Toplevel(self)
        mg_win.title("Manage Denominations")
        mg_win.geometry("450x400")
        mg_win.transient(self)
        mg_win.grab_set()

        tk.Label(mg_win, text="Manage Denomination Types", font=styles.FONT_BODY_BOLD).pack(pady=10)
        
        list_frame = tk.Frame(mg_win)
        list_frame.pack(pady=5, padx=10, fill="both", expand=True)
        
        listbox = tk.Listbox(list_frame, font=styles.FONT_BODY)
        listbox.pack(side="left", fill="both", expand=True)
        
        def populate_listbox():
            listbox.delete(0, tk.END)
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name, type FROM DenominationTypes ORDER BY id")
                self.denomination_types = {name: type for name, type in cursor.fetchall()}
            
            for name, type in self.denomination_types.items():
                listbox.insert(tk.END, f"{name}  (Type: {type})")

        def add_item():
            add_win = tk.Toplevel(mg_win)
            add_win.title("Add Denomination")
            add_win.geometry("300x200")
            add_win.transient(mg_win)
            add_win.grab_set()
            
            name_var = tk.StringVar()
            type_var = tk.StringVar(value="count")
            
            tk.Label(add_win, text="Name (e.g., 2000 or Cheques):").pack(pady=5)
            tk.Entry(add_win, textvariable=name_var).pack(padx=10, fill="x")
            
            tk.Label(add_win, text="Calculation Type:").pack(pady=5)
            ttk.Combobox(add_win, textvariable=type_var, values=["count", "direct"], state="readonly").pack(padx=10, fill="x")

            def save_new():
                name, type = name_var.get().strip(), type_var.get()
                if not name:
                    messagebox.showerror("Error", "Name cannot be empty.", parent=add_win)
                    return
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("INSERT OR IGNORE INTO DenominationTypes(name, type) VALUES (?, ?)", (name, type))
                    populate_listbox()
                    self._rebuild_calculator_entries()
                    add_win.destroy()
                except sqlite3.Error as e:
                    messagebox.showerror("DB Error", f"Could not add item: {e}", parent=add_win)

            tk.Button(add_win, text="Save", command=save_new).pack(pady=10)

        def delete_item():
            selected_idx = listbox.curselection()
            if not selected_idx:
                messagebox.showwarning("No Selection", "Please select an item to delete.", parent=mg_win)
                return
            
            selected_text = listbox.get(selected_idx[0])
            name_to_delete = selected_text.split(" ")[0]
            
            if messagebox.askyesno("Confirm", f"Are you sure you want to delete '{name_to_delete}'?", parent=mg_win):
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM DenominationTypes WHERE name = ?", (name_to_delete,))
                    populate_listbox()
                    self._rebuild_calculator_entries()
                except sqlite3.Error as e:
                    messagebox.showerror("DB Error", f"Could not delete item: {e}", parent=mg_win)

        btn_frame = tk.Frame(mg_win)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Add New", command=add_item, font=styles.FONT_BODY, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=5)
        tk.Button(btn_frame, text="Delete Selected", command=delete_item, font=styles.FONT_BODY, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=5)
        populate_listbox()

    def _calculate_denomination_total(self, event=None):
        total = 0.0
        for name, var in self.denomination_vars.items():
            try:
                value_str = str(var.get())
                if not value_str.strip():
                    value = 0.0
                else:
                    value = float(value_str)

                type = self.denomination_types.get(name)
                subtotal = 0.0

                if type == "count":
                    try:
                        numeric_name = float(name)
                    except ValueError:
                        numeric_name = 0.0
                    subtotal = value * numeric_name
                elif type == "direct":
                    subtotal = value

                self.denomination_subtotal_vars[name].set(f"₹ {subtotal:,.2f}")
                total += subtotal

            except (ValueError, tk.TclError):
                continue

        # Always update the calculator's own total label
        self.total_calculated_var.set(f"₹ {total:,.2f}")
        
        # --- FIX: Only push to the Capital by Owner box if the tally is NOT saved ---
        # If the Save button is disabled (meaning tally is already saved/loaded), 
        # this ignores the calculator and keeps the fetched database amount untouched.
        if hasattr(self, 'save_button') and self.save_button.cget('state') == 'normal':
            self.capital_by_owner.set(total)
            self._calculate_final_tally()

        
    def _create_tally_entry(self, parent, col, title, var, is_readonly=False, is_final=False):
        cell = tk.Frame(parent, bg=styles.COLOR_SURFACE)
        cell.grid(row=0, column=col, rowspan=2, sticky="ns", padx=10)
        entry_font = ("Arial", 18, "bold") if is_final else ("Arial", 14, "bold")
        entry_color = "#0056b3" if is_final else styles.COLOR_PRIMARY_TEXT
        tk.Label(cell, text=title, font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(anchor="w", pady=(5,2))
        entry = ttk.Entry(cell, textvariable=var, font=entry_font, justify='right')
        entry.pack(anchor="w")
        
        # ALWAYS save reference for Capital By Owner
        if col == 2:
            self.owner_entry = entry

        if is_readonly: 
            entry.config(state="readonly", foreground=entry_color)
            if col == 0:
                # Ensure the button starts as disabled until a tally is saved
                self.daily_missing_button = tk.Button(cell, text="Daily Missing", font=styles.FONT_SMALL, bg="#17a2b8", fg="white", relief="flat", command=self._open_daily_missing_options, state="disabled")
                self.daily_missing_button.pack(anchor="w", pady=(5, 0))
        else: 
            if col == 2:
                self.owner_entry.bind("<KeyRelease>", self._calculate_final_tally)
    def fetch_and_display_transactions(self, event=None):
        """Fetch all transactions (cash, GPay, outer) and auto-update system balances, denomination, and capital."""
        date_str = self.selected_date.get()
        try:
            # --- THIS IS THE IMPORTANT CHANGE ---
            date_obj = datetime.datetime.strptime(date_str, "%d/%m/%Y")
            # --- END OF CHANGE ---
        except ValueError:
            messagebox.showerror("Invalid Date", "Please enter the date in DD/MM/YYYY format.")
            return

        # --- Clear all previous data ---
        self.transactions_data.clear()
        self.gpay_transactions_data.clear()
        self.outer_transactions_data.clear()

        # --- Initialize report data ---
        self.report_data_for_printing = {
            'date': date_str,
            'summary': {
                'new_loans_count': 0, 'new_loans_nos': '',
                'closed_loans_count': 0, 'closed_loans_nos': '',
                'outer_loans_count': 0, 'outer_loans_nos': '',
                'outer_closed_count': 0, 'outer_closed_nos': '',
            }
        }

        # --- Fetch all transactions ---
        self._fetch_capital_transactions(date_str)
        self._fetch_gpay_transactions(date_str)
        self._fetch_outer_transactions(date_str)

        # --- ✅ Update system capital balance directly from MainCapitalAccount ---
        # --- THIS IS THE IMPORTANT CHANGE ---
        self._update_capital_by_system(date_obj) # We now pass the date object
        # --- END OF CHANGE ---

        # --- Update displayed tables ---
        self._update_display(self.tree, self.transactions_data, self.credit_total_var, self.debit_total_var, is_gpay=False)
        self._update_display(self.gpay_tree, self.gpay_transactions_data, self.gpay_credit_total_var, self.gpay_debit_total_var, is_gpay=True)
        self._update_display(self.outer_tree, self.outer_transactions_data, self.outer_credit_total_var, self.outer_debit_total_var, is_gpay=False)

        # --- Load denomination calculator values ---
        self._load_denomination_tally()

        # --- Load saved tally (if already saved for the selected date) ---
        tally_was_loaded = self._load_saved_tally(date_str)
        if not tally_was_loaded:
            self._update_transaction_details()
            self._calculate_final_tally()

        # --- Denomination save/update button toggle ---
        if self._check_denominations_exist(date_str):
            self.save_denominations_button.config(text="Update Denominations")
        else:
            self.save_denominations_button.config(text="Save Denominations")

        # --- Reset remove button states ---
        self.cash_remove_btn.config(state="disabled")
        self.gpay_remove_btn.config(state="disabled")
        # --- ADDED: Load the daily reason for the selected date ---
        # self._load_daily_reason(date_str)

    

    def _update_capital_by_system(self, selected_date_obj=None):
        """
        Fetch the correct current main capital balance (same logic as CapitalAccountPage)
        so that both pages always show the same amount.
        """
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
    
                total_balance = 0.0
                opening_amount = 0.0
                extra_balance = 0.0
                today_obj = datetime.datetime.now()  # Always check till today
    
                # --- Get all MainCapitalAccount transactions ---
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
                    
                # Sort by date and ID
                all_transactions.sort(key=lambda x: (x['date'], x['id']))
    
                # --- Find latest Opening Capital on or before today ---
                latest_opening = None
                for trans in all_transactions:
                    if trans['desc'] == 'Opening Capital' and trans['date'].date() <= today_obj.date():
                        latest_opening = trans
    
                transactions_to_sum = []
                if latest_opening:
                    opening_amount = latest_opening['amount']
                    opening_date_obj = latest_opening['date']
    
                    # Sum all transactions after that opening
                    for trans in all_transactions:
                        is_after = trans['date'] > opening_date_obj
                        is_same_day_not_self = (trans['date'] == opening_date_obj and trans['id'] != latest_opening['id'])
                        if (is_after or is_same_day_not_self):
                            transactions_to_sum.append(trans)
                else:
                    opening_amount = 0.0
                    transactions_to_sum = all_transactions
    
                # --- Calculate total balance ---
                for trans in transactions_to_sum:
                    if trans['type'] == 'Credit':
                        extra_balance += trans['amount']
                    else:
                        extra_balance -= trans['amount']
    
                total_balance = opening_amount + extra_balance
    
                # ✅ Update UI to match CapitalAccountPage
                self.capital_by_system.set(f"₹ {total_balance:,.2f}")
    
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to fetch Capital Balance: {e}")
        except Exception as e:
            messagebox.showerror("Error", f"Unexpected error in capital calc: {e}")
    

    # def _update_capital_by_system(self):
    #     """Fetch the latest total capital balance from MainCapitalAccount and show it in 'Capital by System' box."""
    #     try:
    #         with sqlite3.connect(styles.DB_PATH) as conn:
    #             cursor = conn.cursor()
    
    #             # --- Get the latest Opening Capital ---
    #             cursor.execute("""
    #                 SELECT transaction_date, amount 
    #                 FROM MainCapitalAccount
    #                 WHERE description LIKE 'Opening Capital%' 
    #                 ORDER BY id DESC LIMIT 1
    #             """)
    #             latest_opening = cursor.fetchone()
    
    #             if latest_opening:
    #                 opening_date, opening_amount = latest_opening
    #                 opening_amount = float(opening_amount)
    
    #                 # --- Calculate only transactions after that Opening Capital ---
    #                 cursor.execute("""
    #                     SELECT 
    #                         SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END)
    #                     FROM MainCapitalAccount
    #                     WHERE 
    #                         (transaction_date > ?)
    #                         OR (transaction_date = ? AND description NOT LIKE 'Opening Capital%')
    #                 """, (opening_date, opening_date))
    
    #                 result = cursor.fetchone()
    #                 extra_balance = result[0] if result and result[0] is not None else 0.0
    #                 total_balance = opening_amount + extra_balance
    #             else:
    #                 # If no opening, calculate full balance
    #                 cursor.execute("""
    #                     SELECT 
    #                         SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END)
    #                     FROM MainCapitalAccount
    #                 """)
    #                 result = cursor.fetchone()
    #                 total_balance = result[0] if result and result[0] is not None else 0.0
    
    #         # --- Update the Capital by System box ---
    #         self.capital_by_system.set(f"₹ {total_balance:,.2f}")
    
    #     except sqlite3.Error as e:
    #         messagebox.showerror("Database Error", f"Failed to fetch Capital Balance: {e}")
    #     except Exception as e:
    #         messagebox.showerror("Error", f"Unexpected error: {e}")
    


    # File: pages/daily_payments_page.py
# (Inside the DailyPaymentsPage class)

    def _save_tally(self):
        """Saves the current day's tally and automatically updates the Denomination Tally."""
        date_str = self.selected_date.get()
        try:
            owner_capital = self.capital_by_owner.get()
            if owner_capital <= 0.0:
                messagebox.showwarning("Input Required", "Please enter a valid 'Capital by Owner' (e.g., > 0) before saving.")
                return

            system_capital = float(self.capital_by_system.get().replace("₹", "").replace(",", ""))
            gpay_system = float(self.gpay_by_system.get().replace("₹", "").replace(",", ""))
            final_tally = float(self.final_tally.get().replace("₹", "").replace(",", ""))

            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                denomination_details_json = self._get_denomination_details_as_json()

                # --- 1. Save Final Tally ---
                sql = """INSERT OR REPLACE INTO FinalTally 
                         (tally_date, total_new_loan, total_closed_loan, total_outer_loan, total_outer_released,
                          capital_by_system, capital_by_owner, final_tally_amount, updated_at, gpay_by_system, denomination_details) 
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
                params = (
                    date_str,
                    int(self.total_new_loans.get()),
                    int(self.total_closed.get()),
                    int(self.total_outer_loans.get()),
                    int(self.total_outer_closed.get()),
                    system_capital,
                    owner_capital,
                    final_tally,
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    gpay_system,
                    denomination_details_json
                )
                cursor.execute(sql, params)
                
                # --- 2. Auto-Save/Update Denomination Calculator values behind the scenes ---
                self._save_denomination_tally(conn, date_str)
                
                conn.commit()

            messagebox.showinfo("Success", f"Tally & Denominations for {date_str} have been saved successfully.")
            
            # Immediately change the button text to show it will update from now on
            self.save_denominations_button.config(text="Update Denominations")
            
            # Re-fetch data to lock the "Save" button and enable "Print"
            self.fetch_and_display_transactions()

        except (ValueError, tk.TclError):
            messagebox.showerror("Error", "Could not save tally. Ensure 'Capital by Owner' is a valid number.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save tally: {e}")


    def _save_denomination_tally(self, conn, date_str):
        cursor = conn.cursor()
        cursor.execute("DELETE FROM DenominationTally WHERE tally_date = ?", (date_str,))
        
        tally_data = []
        for name, var in self.denomination_vars.items():
            value = var.get()
            if value > 0:
                tally_data.append((date_str, name, value))
        
        if tally_data:
            cursor.executemany(
                "INSERT INTO DenominationTally (tally_date, description, entry_value) VALUES (?, ?, ?)",
                tally_data
            )

    def _get_denomination_details_as_json(self):
        details = {}
        for name, var in self.denomination_vars.items():
            value = var.get()
            if value > 0:
                details[name] = value
        return json.dumps(details)

    def _load_denomination_tally(self):
        for var in self.denomination_vars.values():
            var.set(0.0)
            
        date_str = self.selected_date.get()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT description, entry_value FROM DenominationTally WHERE tally_date = ?", (date_str,))
                for desc, value in cursor.fetchall():
                    if desc in self.denomination_vars:
                        self.denomination_vars[desc].set(value)
        except sqlite3.Error as e:
            print(f"Database error loading denomination tally: {e}")
        
        self._calculate_denomination_total()

    def _load_saved_tally(self, date_str):
        try:
            conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; cursor = conn.cursor()
            cursor.execute("SELECT * FROM FinalTally WHERE tally_date = ?", (date_str,))
            row = cursor.fetchone()
            conn.close()
            today_str = datetime.date.today().strftime("%d/%m/%Y")
            
            if row:
                self.owner_entry.config(state='readonly') # Keep it permanently locked
                self.save_button.config(state='disabled')
                self.print_button.config(state='normal')
                
                # --- FIX: Enable Daily Missing whenever a tally is saved for this date ---
                if hasattr(self, 'daily_missing_button'):
                    self.daily_missing_button.config(state='normal')
                
                # Reverse tally still restricted to current day only
                if date_str == today_str:
                    self.reverse_button.config(state='normal')
                else:
                    self.reverse_button.config(state='disabled')
                
                self.total_new_loans.set(row['total_new_loan'])
                self.total_closed.set(row['total_closed_loan'])
                self.total_outer_loans.set(row['total_outer_loan'])
                self.total_outer_closed.set(row['total_outer_released'])
                
                self.capital_by_owner.set(row['capital_by_owner'])
                self.capital_by_system.set(f"₹ {row['capital_by_system']:,.2f}")
                self.final_tally.set(f"₹ {row['final_tally_amount']:,.2f}")
                
                try:
                    gpay_val = row['gpay_by_system']
                    self.gpay_by_system.set(f"₹ {gpay_val:,.2f}")
                except (KeyError, sqlite3.Error):
                    self.gpay_by_system.set("₹ 0.00")

                self.report_data_for_printing['summary'].update({
                    'owner_capital': f"{row['capital_by_owner']:,.2f}",
                    'system_capital': f"₹ {row['capital_by_system']:,.2f}",
                    'tally': f"₹ {row['final_tally_amount']:,.2f}",
                    'gpay_system': self.gpay_by_system.get()
                })
                
                if row['denomination_details']:
                    try:
                        self.report_data_for_printing['denomination_details'] = json.loads(row['denomination_details'])
                    except json.JSONDecodeError:
                        self.report_data_for_printing['denomination_details'] = None
                
                self._load_denomination_tally() 
                return True
            else:
                # We NO LONGER set capital_by_owner to 0.0 here, so the Denomination total isn't wiped!
                self.owner_entry.config(state='readonly') # Keep it locked
                self.save_button.config(state='normal')
                self.print_button.config(state='disabled')
                
                # --- RULE FIX: When Save Tally is enabled (not saved), disable Daily Missing ---
                if hasattr(self, 'reverse_button'):
                    self.reverse_button.config(state='disabled')
                if hasattr(self, 'daily_missing_button'):
                    self.daily_missing_button.config(state='disabled')
                return False
        except sqlite3.Error as e:
            print(f"Database error loading saved tally: {e}")
            return False

    # --- NEW: Function to handle Tally Reversal ---
    def _reverse_tally(self):
        date_str = self.selected_date.get()
        today_str = datetime.date.today().strftime("%d/%m/%Y")
        
        # Double check: Only allow reversal on the exact same day
        if date_str != today_str:
            messagebox.showerror("Action Denied", "Tally reversal is only allowed on the same day it was created (before 12:00 AM midnight).")
            return
            
        confirm = messagebox.askyesno(
            "Confirm Reversal", 
            f"Are you sure you want to REVERSE the saved tally for {date_str}?\n\nThis will allow you to add or modify transactions again."
        )
        
        if confirm:
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cursor = conn.cursor()
                    # Delete the saved tally record for today
                    cursor.execute("DELETE FROM FinalTally WHERE tally_date = ?", (date_str,))
                    conn.commit()
                    
                messagebox.showinfo("Success", "Tally reversed successfully. You can now edit transactions.")
                # Refresh UI to unlock the Save button and inputs
                self.fetch_and_display_transactions()
                
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", f"Failed to reverse tally: {e}")
    
    def _on_tree_select(self, event, is_gpay):
        tree = self.gpay_tree if is_gpay else self.tree
        remove_btn = self.gpay_remove_btn if is_gpay else self.cash_remove_btn
        
        if tree.selection():
            remove_btn.config(state="normal")
        else:
            remove_btn.config(state="disabled")
            
    def _generate_summary_report(self):
        from_date_str = self.summary_from_date.get()
        to_date_str = self.summary_to_date.get()

        try:
            from_date = datetime.datetime.strptime(from_date_str, "%d/%m/%Y")
            to_date = datetime.datetime.strptime(to_date_str, "%d/%m/%Y")
            if from_date > to_date:
                messagebox.showerror("Invalid Range", "The 'From' date cannot be after the 'To' date.")
                return
        except ValueError:
            messagebox.showerror("Invalid Date", "Please ensure dates are in DD/MM/YYYY format.")
            return

        summary_data = self._fetch_summary_data(from_date, to_date)
        if not summary_data:
            messagebox.showinfo("No Data", "No relevant loan activity was found in the selected date range.")
            return

        html_content = self._generate_summary_html(summary_data, from_date_str, to_date_str)
        
        filename_suggestion = f"SUMMARY-{from_date.strftime('%d-%m-%Y')}-TO-{to_date.strftime('%d-%m-%Y')}.html"

        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8', prefix=filename_suggestion.replace(".html", "_")) as f:
                report_path = f.name
                f.write(html_content)
            
            webbrowser.open(f'file://{os.path.realpath(report_path)}')
        except Exception as e:
            messagebox.showerror("Preview Error", f"Could not open the report in browser:\n{e}")

    def _get_loan_category(self, form_no):
        """Categorizes a form_no string into 'normal', 'big', or 'box'."""
        form_no = str(form_no).upper()
        if form_no.startswith('BG') or form_no.startswith('BS'):
            return 'big'
        elif form_no.startswith('BXG') or form_no.startswith('BXS'):
            return 'box'
        elif form_no.startswith('GL') or form_no.startswith('SL'):
            return 'normal'
        else:
            # Default for any other loans (like old ones without prefixes)
            return 'normal'

    def _fetch_summary_data(self, from_date, to_date):
        """
        Fetches summary data, now categorized by loan type (normal, big, box).
        """
        summary = defaultdict(lambda: {
            'new_loans': {'normal': set(), 'big': set(), 'box': set()},
            'closed_loans': {'normal': set(), 'big': set(), 'box': set()},
            'outer_loans': {'normal': set(), 'big': set(), 'box': set()},
            'outer_released': {'normal': set(), 'big': set(), 'box': set()}
        })
        
        loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]

        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            
            current_date = from_date
            while current_date <= to_date:
                date_str = current_date.strftime("%d/%m/%Y")
                
                # 1. New Loans
                for table in loan_tables:
                    cursor.execute(f"SELECT form_no FROM {table} WHERE loan_date = ?", (date_str,))
                    for row in cursor.fetchall(): 
                        form_no = row[0]
                        category = self._get_loan_category(form_no)
                        summary[date_str]['new_loans'][category].add(form_no)
                
                # 2. Closed Loans (Now checking for 'Sold' status)
                for table in loan_tables:
                    cursor.execute(f"SELECT form_no, status FROM {table} WHERE closing_date = ? AND status IN ('Closed', 'Sold')", (date_str,))
                    for row in cursor.fetchall():
                        form_no = row[0]
                        status = row[1]
                        
                        display_form_no = f"{form_no}=S" if status == 'Sold' else form_no
                        category = self._get_loan_category(form_no)
                        summary[date_str]['closed_loans'][category].add(display_form_no)

                # 3. Outer Loans (New)
                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE transaction_date = ? AND transaction_type = 'Outer Loan'", (date_str,))
                for row in cursor.fetchall():
                    loan_nos_list = [ln.strip() for ln in row[0].split(',') if ln.strip()]
                    for form_no in loan_nos_list:
                        category = self._get_loan_category(form_no)
                        summary[date_str]['outer_loans'][category].add(form_no)


                # 4. Outer Released
                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE outer_loan_closing_date = ?", (date_str,))
                for row in cursor.fetchall():
                    loan_nos_list = [ln.strip() for ln in row[0].split(',') if ln.strip()]
                    for form_no in loan_nos_list:
                        category = self._get_loan_category(form_no)
                        summary[date_str]['outer_released'][category].add(form_no)

                current_date += datetime.timedelta(days=1)
            
            conn.close()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to fetch summary data: {e}")
            return None
        
        # Convert sets back to lists for the final dict
        final_summary = {}
        for date_key, data in summary.items():
            # Check if there is any data in any category
            has_data = any(
                data[key]['normal'] or data[key]['big'] or data[key]['box'] 
                for key in data
            )
            
            if has_data: # Only include days with activity
                final_summary[date_key] = {
                    'new_loans': {
                        'normal': list(data['new_loans']['normal']),
                        'big': list(data['new_loans']['big']),
                        'box': list(data['new_loans']['box']),
                    },
                    'closed_loans': {
                        'normal': list(data['closed_loans']['normal']),
                        'big': list(data['closed_loans']['big']),
                        'box': list(data['closed_loans']['box']),
                    },
                    'outer_loans': {
                        'normal': list(data['outer_loans']['normal']),
                        'big': list(data['outer_loans']['big']),
                        'box': list(data['outer_loans']['box']),
                    },
                    'outer_released': {
                        'normal': list(data['outer_released']['normal']),
                        'big': list(data['outer_released']['big']),
                        'box': list(data['outer_released']['box']),
                    }
                }
        
        return final_summary

    def _generate_summary_html(self, data, from_date_str, to_date_str):
        print_timestamp = datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
        report_title = f"Summary Report from {from_date_str} to {to_date_str}"

        # --- NEW: Nested helper function to format the categories ---
        def format_loan_list_html(category_dict):
            html = ""
            total_count = 0
            
            def build_str(name, loans):
                nonlocal total_count
                if not loans:
                    return ""
                count = len(loans)
                total_count += count
                # Using <p> tag for block-level separation
                return f"<p class='loan-category'><strong>{name} ({count}):</strong> {', '.join(sorted(loans))}</p>"

            html += build_str("Normal Loans (GL, SL)", category_dict.get('normal', []))
            html += build_str("Big Loans (BG, BS)", category_dict.get('big', []))
            html += build_str("Box Loans (BXG, BXS)", category_dict.get('box', []))
            
            if not html:
                html = "<p class='loan-category'>None</p>"
                
            return html, total_count
        # --- END of new helper function ---

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <title>{report_title.replace(' ', '_')}</title>
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap');
                body {{ font-family: 'Roboto', sans-serif; margin: 0; padding: 0; background-color: #f8f9fa; color: #343a40; }}
                .container {{ max-width: 1000px; margin: 20px auto; padding: 25px; background: #ffffff; box-shadow: 0 4px 8px rgba(0,0,0,0.1); border-radius: 8px; }}
                .header {{ text-align: center; border-bottom: 2px solid #007bff; padding-bottom: 15px; margin-bottom: 25px; position: relative; }}
                .header h1 {{ margin: 0; color: #212529; font-size: 26px; font-weight: 700; }}
                .header p {{ margin: 5px 0 0; color: #495057; font-size: 16px; }}
                .print-time {{ position: absolute; top: 0; left: 0; font-size: 11px; color: #6c757d; }}
                .day-section {{ margin-bottom: 30px; }}
                .day-header {{ display: flex; justify-content: space-between; align-items: center; background-color: #e9ecef; padding: 10px 15px; border-radius: 5px; margin-bottom: 15px; }}
                .day-header .date {{ font-size: 20px; font-weight: 700; color: #0056b3; }}
                .day-header .day-name {{ font-size: 18px; font-weight: 500; color: #495057; }}
                .summary-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
                .summary-table th, .summary-table td {{ border: 1px solid #dee2e6; padding: 10px; text-align: left; vertical-align: top; }}
                .summary-table th {{ background-color: #f8f9fa; font-weight: 500; width: 150px; }}
                .loan-nos {{ word-break: break-all; }}
                
                /* --- NEW CSS for categories --- */
                .loan-nos p.loan-category {{
                    margin: 5px 0;
                    padding: 0;
                    line-height: 1.4;
                }}
                .loan-nos p.loan-category:first-child {{
                    margin-top: 0;
                }}
                .loan-nos p.loan-category:last-child {{
                    margin-bottom: 0;
                }}
                .loan-category strong {{
                    color: #333;
                    display: inline-block;
                    min-width: 180px; /* Aligns the loan numbers */
                }}
                /* --- END NEW CSS --- */
                
                hr {{ border: 0; height: 1px; background: #ced4da; margin: 30px 0; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <div class="print-time">Printed on: {print_timestamp}</div>
                    <h1>Loan Activity Summary</h1>
                    <p>Period: {from_date_str} to {to_date_str}</p>
                </div>
        """
        
        sorted_dates = sorted(data.keys(), key=lambda d: datetime.datetime.strptime(d, "%d/%m/%Y"))

        for i, date_key in enumerate(sorted_dates):
            daily_data = data[date_key]
            date_obj = datetime.datetime.strptime(date_key, "%d/%m/%Y")
            day_name = date_obj.strftime('%A')
            
            # --- MODIFIED: Calls the new helper function ---
            new_loans_html, new_loans_count = format_loan_list_html(daily_data['new_loans'])
            closed_loans_html, closed_loans_count = format_loan_list_html(daily_data['closed_loans'])
            outer_loans_html, outer_loans_count = format_loan_list_html(daily_data['outer_loans'])
            outer_released_html, outer_released_count = format_loan_list_html(daily_data['outer_released'])
            # --- END MODIFICATION ---

            html += f"""
                <div class="day-section">
                    <div class="day-header">
                        <div class="date">{date_key}</div>
                        <div class="day-name">{day_name}</div>
                    </div>
                    <table class="summary-table">
                        <tbody>
                            <tr>
                                <th>New Loans ({new_loans_count})</th>
                                <td class="loan-nos">{new_loans_html}</td>
                            </tr>
                            <tr>
                                <th>Closed Loans ({closed_loans_count})</th>
                                <td class="loan-nos">{closed_loans_html}</td>
                            </tr>
                            <tr>
                                <th>Outer Loans ({outer_loans_count})</th>
                                <td class="loan-nos">{outer_loans_html}</td>
                            </tr>
                            <tr>
                                <th>Outer Released ({outer_released_count})</th>
                                <td class="loan-nos">{outer_released_html}</td>
                            </tr>
                            </tbody>
                    </table>
                </div>
            """
            if i < len(sorted_dates) - 1:
                html += "<hr>"

        html += """
            </div>
        </body>
        </html>
        """
        return html

    def _fetch_fresh_summary_data(self, date_str):
        summary = {}
        # Categorized sets for loan numbers
        new_loan_nos = {'normal': set(), 'big': set(), 'box': set()}
        closed_loan_nos = {'normal': set(), 'big': set(), 'box': set()}
        outer_loan_nos = {'normal': set(), 'big': set(), 'box': set()}
        outer_closed_nos = {'normal': set(), 'big': set(), 'box': set()}
        
        # Track total amount for Normal Loans (GL/SL) only
        normal_loan_total_amt = 0.0
        normal_closed_total_amt = 0.0  # --- NEW: Added closed loan tracker ---

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                # Tables to check for new and closed loans
                loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
                
                for table in loan_tables:
                    # 1. New Loans - Fetch form_no and original_amount
                    cursor.execute(f"SELECT form_no, original_amount FROM {table} WHERE loan_date = ?", (date_str,))
                    for row in cursor.fetchall():
                        form_no = row[0]
                        amount = float(row[1] or 0.0)
                        category = self._get_loan_category(form_no)
                        new_loan_nos[category].add(form_no)
                        
                        # Sum amount only if it's a Normal Loan (GL or SL)
                        if category == 'normal':
                            normal_loan_total_amt += amount

                    # 2. Closed Loans - --- MODIFIED to fetch original_amount and status ---
                    cursor.execute(f"SELECT form_no, original_amount, status FROM {table} WHERE closing_date = ? AND status IN ('Closed', 'Sold')", (date_str,))
                    for row in cursor.fetchall():
                        form_no = row[0]
                        amount = float(row[1] or 0.0)
                        status = row[2]
                        
                        display_form_no = f"{form_no} =S" if status == 'Sold' else form_no
                        category = self._get_loan_category(form_no)
                        closed_loan_nos[category].add(display_form_no)
                        
                        # Sum amount only if it's a Normal Loan (GL or SL)
                        if category == 'normal':
                            normal_closed_total_amt += amount

                # 3. Outer Loans (New)
                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE transaction_date = ? AND transaction_type = 'Outer Loan'", (date_str,))
                for row in cursor.fetchall():
                    for form_no in [ln.strip() for ln in row[0].split(',') if ln.strip()]:
                        category = self._get_loan_category(form_no)
                        outer_loan_nos[category].add(form_no)

                # 4. Outer Released
                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE outer_loan_closing_date = ?", (date_str,))
                for row in cursor.fetchall():
                    for form_no in [ln.strip() for ln in row[0].split(',') if ln.strip()]:
                        category = self._get_loan_category(form_no)
                        outer_closed_nos[category].add(form_no)
            
            # Helper to process categorized data
            def process_category(cat_dict, normal_amt=None):
                total_count = len(cat_dict['normal']) + len(cat_dict['big']) + len(cat_dict['box'])
                
                if total_count == 0:
                    return 0, "<p class='loan-category'>None</p>"

                def format_two_per_line(loans_list):
                    if not loans_list: return ""
                    def sort_key(loan):
                        import re
                        match = re.search(r'-([A-Za-z]+)-(\d+)', loan)
                        if match:
                            return (match.group(1), int(match.group(2)))
                        match = re.search(r'(\d+)', loan)
                        return ("", int(match.group(1)) if match else 0)

                    sorted_loans = sorted(loans_list, key=sort_key)
                    safe_loans = [f"<span style='white-space: nowrap;'>{l}</span>" for l in sorted_loans]
                    paired = [", ".join(safe_loans[i:i+2]) for i in range(0, len(safe_loans), 2)]
                    return "<br>".join(paired)

                nos_str = "<table style='width: 100%; border-collapse: collapse; border: 1px solid #dee2e6; margin-top: 5px; font-size: 11px;'>"
                
                if cat_dict['normal']:
                    amt_suffix = f"<br><span style='color:#28a745; font-weight:bold;'></span>" if normal_amt is not None else ""
                    formatted_loans = format_two_per_line(cat_dict['normal'])
                    nos_str += f"<tr style='background-color: #f1f3f5;'><th style='padding: 6px; border: 1px solid #dee2e6; text-align: left; color: #0056b3;'>GL/SL (Qty: {len(cat_dict['normal'])})</th></tr>"
                    nos_str += f"<tr><td style='padding: 6px; border: 1px solid #dee2e6; line-height: 1.4;'>{formatted_loans}{amt_suffix}</td></tr>"
                
                if cat_dict['big']:
                    formatted_loans = format_two_per_line(cat_dict['big'])
                    nos_str += f"<tr style='background-color: #f1f3f5;'><th style='padding: 6px; border: 1px solid #dee2e6; text-align: left; color: #0056b3;'>BG/BS (Qty: {len(cat_dict['big'])})</th></tr>"
                    nos_str += f"<tr><td style='padding: 6px; border: 1px solid #dee2e6; line-height: 1.4;'>{formatted_loans}</td></tr>"
                
                if cat_dict['box']:
                    formatted_loans = format_two_per_line(cat_dict['box'])
                    nos_str += f"<tr style='background-color: #f1f3f5;'><th style='padding: 6px; border: 1px solid #dee2e6; text-align: left; color: #0056b3;'>BXG/BXS (Qty: {len(cat_dict['box'])})</th></tr>"
                    nos_str += f"<tr><td style='padding: 6px; border: 1px solid #dee2e6; line-height: 1.4;'>{formatted_loans}</td></tr>"
                
                nos_str += "</table>"
                
                return total_count, nos_str

            summary['new_loans_count'], summary['new_loans_nos'] = process_category(new_loan_nos, normal_loan_total_amt)
            summary['closed_loans_count'], summary['closed_loans_nos'] = process_category(closed_loan_nos)
            summary['outer_loans_count'], summary['outer_loans_nos'] = process_category(outer_loan_nos)
            summary['outer_closed_count'], summary['outer_closed_nos'] = process_category(outer_closed_nos)
            
            # --- Store both totals for the HTML generator ---
            summary['normal_loan_total_amt'] = normal_loan_total_amt
            summary['normal_closed_total_amt'] = normal_closed_total_amt

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to refresh summary data for printing: {e}")
        
        return summary

    def _handle_report_generation(self):
        if not self.report_data_for_printing:
            messagebox.showwarning("No Report Data", "Please load a tally before generating a report.")
            return

        summary = self.report_data_for_printing.get('summary', {})
        if 'owner_capital' not in summary:
            messagebox.showerror("Report Error", "Cannot generate report: 'Owner Capital' has not been set. Please enter a value and save the tally first.")
            return
            
        # --- NEW: Popup Window for Section Selection ---
        sel_win = tk.Toplevel(self, bg=styles.COLOR_BACKGROUND)
        sel_win.title("Select Sections to Print")
        sel_win.geometry("350x420") # Increased height to fit the new checkbox
        sel_win.transient(self)
        sel_win.grab_set()

        tk.Label(sel_win, text="Select Report Sections:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(pady=10)

        # Variables for Checkboxes (Default = Checked/True)
        opt_cash = tk.BooleanVar(value=True)
        opt_gpay = tk.BooleanVar(value=True)
        opt_outer = tk.BooleanVar(value=True)
        opt_summary = tk.BooleanVar(value=True)
        opt_loan_list = tk.BooleanVar(value=True) # --- NEW CHECKBOX VARIABLE ---
        opt_tally = tk.BooleanVar(value=True)
        opt_denom = tk.BooleanVar(value=True)

        opts_frame = tk.Frame(sel_win, bg=styles.COLOR_BACKGROUND)
        opts_frame.pack(fill="x", padx=40, pady=5)

        tk.Checkbutton(opts_frame, text="Cash Transaction History", variable=opt_cash, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        tk.Checkbutton(opts_frame, text="GPay Transaction History", variable=opt_gpay, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        tk.Checkbutton(opts_frame, text="Outer Transaction History", variable=opt_outer, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        tk.Checkbutton(opts_frame, text="Count of Loans", variable=opt_summary, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        
        # --- NEW CHECKBOX FOR THE LIST OF LOAN NUMBERS ---
        tk.Checkbutton(opts_frame, text="List of Loan Nos (GL/SL Qty)", variable=opt_loan_list, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        
        tk.Checkbutton(opts_frame, text="Capital Totals (Tally)", variable=opt_tally, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)
        tk.Checkbutton(opts_frame, text="Denomination Calculator", variable=opt_denom, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND).pack(anchor="w", pady=4)

        def generate_action():
            options = {
                'cash': opt_cash.get(),
                'gpay': opt_gpay.get(),
                'outer': opt_outer.get(),
                'summary': opt_summary.get(),
                'loan_list': opt_loan_list.get(), # Map new option
                'tally': opt_tally.get(),
                'denom': opt_denom.get()
            }
            sel_win.destroy()
            
            # Fetch fresh summary data before generating
            date_str = self.report_data_for_printing.get('date', self.selected_date.get())
            fresh_summary_data = self._fetch_fresh_summary_data(date_str)
            self.report_data_for_printing['summary'].update(fresh_summary_data)

            # Generate the HTML based on selected options
            html_content = self._generate_daily_report_html(options)
            
            try:
                with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                    report_path = f.name
                    f.write(html_content)
                
                webbrowser.open(f'file://{os.path.realpath(report_path)}')
            except Exception as e:
                messagebox.showerror("Preview Error", f"Could not open the report in browser:\n{e}")

        tk.Button(sel_win, text="Generate Preview", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", command=generate_action, width=20).pack(pady=20)


    def _generate_daily_report_html(self, options=None):
        if options is None:
            # Fallback if no options are passed (print everything)
            options = {'cash': True, 'gpay': True, 'outer': True, 'summary': True, 'loan_list': True, 'tally': True, 'denom': True}

        data = self.report_data_for_printing
        summary = data.get('summary', {})
        date_str = data.get('date', 'N/A')
        print_timestamp = datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
        
        def format_value(value):
            return value if value else ''

        def build_transaction_rows(transactions, type_credit, type_debit):
            rows_html = ""
            for t in transactions:
                rows_html += f"""
                    <tr>
                        <td>{t['s_no']}</td>
                        <td>{t['time']}</td>
                        <td>{t['desc']}</td>
                        <td class="credit text-right">{format_value(t[type_credit])}</td>
                        <td class="debit text-right">{format_value(t[type_debit])}</td>
                    </tr>"""
            return rows_html
        
        cash_transactions = [
            {'s_no': i+1, 'time': datetime.datetime.strptime(t['timestamp'], "%Y-%m-%d %H:%M:%S").strftime("%I:%M:%S %p"), 
             'desc': t['description'], 
             'credit': f"{t['amount']:,.2f}" if t['type'] == 'Credit' else '',
             'debit': f"{t['amount']:,.2f}" if t['type'] == 'Debit' else ''
            } for i, t in enumerate(self.transactions_data)
        ]
        gpay_transactions = [
            {'s_no': i+1, 'time': datetime.datetime.strptime(t['timestamp'], "%Y-%m-%d %H:%M:%S").strftime("%I:%M:%S %p"), 
             'desc': t['description'], 
             'incoming': f"{t['amount']:,.2f}" if t['type'] == 'Incoming' else '',
             'outgoing': f"{t['amount']:,.2f}" if t['type'] == 'Outgoing' else ''
            } for i, t in enumerate(self.gpay_transactions_data)
        ]
        
        outer_transactions = [
            {'s_no': i+1, 'time': datetime.datetime.strptime(t['timestamp'], "%Y-%m-%d %H:%M:%S").strftime("%I:%M:%S %p"), 
             'desc': t['description'], 
             'credit': f"{t['amount']:,.2f}" if t['type'] == 'Credit' else '',
             'debit': f"{t['amount']:,.2f}" if t['type'] == 'Debit' else ''
            } for i, t in enumerate(self.outer_transactions_data)
        ]

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <title>Daily Report - {date_str}</title>
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap');
                body {{ font-family: 'Roboto', sans-serif; margin: 0; padding: 0;  color: #343a40; }}
                .container {{ max-width: 1100px; margin: auto; padding: 25px;  border-radius: 8px; }}
                .header {{ text-align: center; border-bottom: 2px solid #007bff; padding-bottom: 15px; margin-bottom: 15px; position: relative; }}
                .header h1 {{ margin: 0; color: #212529; font-size: 28px; font-weight: 700; }}
                .header p {{ margin: 5px 0 0; color: #495057; font-size: 18px; }}
                .print-time {{ position: absolute; top: 0; left: 0; font-size: 12px; color: #6c757d; }}
                h2 {{ color: #0056b3; border-bottom: 1px solid #dee2e6; padding-bottom: 10px; margin-top: 35px; font-size: 22px; font-weight: 500; page-break-after: avoid; break-after: avoid; }}
                table, .data-table {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 14px; page-break-before: avoid; break-before: avoid; }}
                tr {{ page-break-inside: avoid; break-inside: avoid; }}
                .summary-section {{ margin-top: 40px; page-break-inside: avoid; break-inside: avoid; }}
                th, td {{ border: 1px solid #dee2e6; padding: 6px; text-align: left; }}
                thead {{ background-color: #f8f9fa; }}
                th {{ font-weight: 500; color: #495057; }}
                .summary-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-top: 20px; }}
                .summary-card {{ background-color: #f8f9fa; border: 1px solid #e9ecef; border-left: 5px solid #007bff; padding: 5px; border-radius: 5px; }}
                .summary-card.tally {{ border-left-color: #dc3545; }}
                .summary-card h3 {{ margin-top: 0; margin-bottom: 8px; color: #495057; font-size: 14px; font-weight: 500; }}
                .summary-card p {{ margin: 0; font-size: 20px; font-weight: 700; color: #212529; }}
                .loan-nos {{ font-size: 12px; color: #6c757d; margin-top: 8px; line-height: 1.4; word-break: break-all; }}
                .loan-nos p.loan-category {{ margin: 5px 0; padding: 0; line-height: 1.4; font-size: 12px; color: #6c757d; }}
                .loan-category strong {{ color: #333; display: inline-block; min-width: 180px; }}
                .credit {{ color: #28a745; font-weight: 500; }}
                .debit {{ color: #dc3545; font-weight: 500; }}
                .text-right, .amount {{ text-align: right; }}
                .total-row td, .data-table tfoot td {{ font-weight: 700; background-color: #f1f3f5; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <div class="print-time">Printed: {print_timestamp}</div>
                    <h1>DAILY REPORT</h1>
                    <p>{date_str}</p>
                </div>
        """

        # Conditionally Append Sections based on Checkbox Options
        if options.get('cash'):
            html += f"""
                <h2>CASH TRANSACTIONS</h2>
                <table>
                    <thead><tr><th>S.No</th><th>Time</th><th>Description</th><th class="text-right">Credit (₹)</th><th class="text-right">Debit (₹)</th></tr></thead>
                    <tbody>
                        {build_transaction_rows(cash_transactions, 'credit', 'debit')}
                        <tr class="total-row">
                            <td colspan="3" class="text-right">TOTAL</td>
                            <td class="text-right credit">{self.credit_total_var.get().replace('₹ ', '')}</td>
                            <td class="text-right debit">{self.debit_total_var.get().replace('₹ ', '')}</td>
                        </tr>
                    </tbody>
                </table>
            """

        if options.get('gpay'):
            html += f"""
                <h2>GPAY TRANSACTIONS</h2>
                <table>
                    <thead><tr><th>S.No</th><th>Time</th><th>Description</th><th class="text-right">Incoming (₹)</th><th class="text-right">Outgoing (₹)</th></tr></thead>
                    <tbody>
                        {build_transaction_rows(gpay_transactions, 'incoming', 'outgoing')}
                        <tr class="total-row">
                            <td colspan="3" class="text-right">TOTAL</td>
                            <td class="text-right credit">{self.gpay_credit_total_var.get().replace('₹ ', '')}</td>
                            <td class="text-right debit">{self.gpay_debit_total_var.get().replace('₹ ', '')}</td>
                        </tr>
                    </tbody>
                </table>
            """

        if options.get('outer'):
            html += f"""
                <h2>OUTER TRANSACTIONS (From Capital Log)</h2>
                <table>
                    <thead><tr><th>S.No</th><th>Time</th><th>Description</th><th class="text-right">Credit (₹)</th><th class="text-right">Debit (₹)</th></tr></thead>
                    <tbody>
                        {build_transaction_rows(outer_transactions, 'credit', 'debit')}
                        <tr class="total-row">
                            <td colspan="3" class="text-right">TOTAL</td>
                            <td class="text-right credit">{self.outer_credit_total_var.get().replace('₹ ', '')}</td>
                            <td class="text-right debit">{self.outer_debit_total_var.get().replace('₹ ', '')}</td>
                        </tr>
                    </tbody>
                </table>
            """

        # Handle Summary / Tally Section
        if options.get('summary') or options.get('loan_list') or options.get('tally'):
            html += """<div class="summary-section">"""
            
            # Print the title for the section if Summary or Loan List is checked
            if options.get('summary') or options.get('loan_list'):
                html += f"""
                <h2>SUMMARY 
                    <span style="float: right; font-size: 15px; font-weight: normal; color: #495057;">
                        <strong style="color: #28a745;">New (GL/SL): ₹ {summary.get('normal_loan_total_amt', 0.0):,.2f}</strong> 
                        &nbsp;&nbsp;|&nbsp;&nbsp; 
                        <strong style="color: #dc3545;">Closed (GL/SL): ₹ {summary.get('normal_closed_total_amt', 0.0):,.2f}</strong>
                    </span>
                </h2>
                """
            else:
                html += "<h2>CAPITAL & TALLY TOTALS</h2>"

            html += """<div class="summary-grid">"""

            # Add Count of Loans & Detailed Lists
            if options.get('summary') or options.get('loan_list'):
                # Check what the user requested
                count_new = f"<p>{summary.get('new_loans_count', 0)}</p>" if options.get('summary') else ""
                list_new = f"<div class='loan-nos'>{summary.get('new_loans_nos') or 'None'}</div>" if options.get('loan_list') else ""
                
                # Calculate the exact count of Sold loans by checking for the '(Sold)' tag we added earlier
                raw_closed_nos_html = summary.get('closed_loans_nos') or 'None'
                sold_count = raw_closed_nos_html.count('=S')
                
                # Update the header to show "Closed: X | Sold: Y"
                total_closed_count = summary.get('closed_loans_count', 0)
                if sold_count > 0:
                    count_closed_display = f"<p>Closed: {total_closed_count - sold_count} | S: {sold_count}</p>"
                else:
                    count_closed_display = f"<p>{total_closed_count}</p>"
                    
                count_closed = count_closed_display if options.get('summary') else ""
                list_closed = f"<div class='loan-nos'>{raw_closed_nos_html}</div>" if options.get('loan_list') else ""
                
                count_outer = f"<p>{summary.get('outer_loans_count', 0)}</p>" if options.get('summary') else ""
                list_outer = f"<div class='loan-nos'>{summary.get('outer_loans_nos') or 'None'}</div>" if options.get('loan_list') else ""
                
                count_released = f"<p>{summary.get('outer_closed_count', 0)}</p>" if options.get('summary') else ""
                list_released = f"<div class='loan-nos'>{summary.get('outer_closed_nos') or 'None'}</div>" if options.get('loan_list') else ""

                html += f"""
                    <div class="summary-card"><h3>New Loans</h3>{count_new}{list_new}</div>
                    <div class="summary-card"><h3>Closed Loans</h3>{count_closed}{list_closed}</div>
                    <div class="summary-card"><h3>Outer Loans</h3>{count_outer}{list_outer}</div>
                    <div class="summary-card"><h3>Outer Released</h3>{count_released}{list_released}</div>
                """
            
            # Add Capital Totals
            if options.get('tally'):
                html += f"""
                    <div class="summary-card tally"><h3>Capital by System</h3><p>{summary.get('system_capital', '₹ 0.00')}</p></div>
                    <div class="summary-card tally"><h3>GPay by System</h3><p>{summary.get('gpay_system', '₹ 0.00')}</p></div>
                    <div class="summary-card tally"><h3>Owner Hand Cash</h3><p>₹ {summary.get('owner_capital', '0.00')}</p></div>
                    <div class="summary-card tally"><h3>Final Tally</h3><p>{summary.get('tally', '₹ 0.00')}</p></div>
                """

            html += """</div></div>"""

        # Handle Denominations
        if options.get('denom') and data.get('denomination_details'):
            table_content, _ = self._generate_denomination_html_table(data['denomination_details'])
            # --- NO WASTED SPACE: Strip the margin off the h2 ---
            html += f"<h2 style='margin-top: 15px; padding-top: 5px;'>Denomination Tally</h2>{table_content}"

        # Close the document
        html += """
            </div>
        </body>
        </html>
        """
        return html


    def _create_transaction_table(self, parent, title, row, is_gpay=False):
        table_main_frame = tk.Frame(parent, bg=styles.COLOR_BACKGROUND)
        table_main_frame.grid(row=row, column=0, sticky="nsew", padx=25, pady=10)
        table_main_frame.rowconfigure(1, weight=1)
        table_main_frame.columnconfigure(0, weight=1)

        title_frame = tk.Frame(table_main_frame, bg=styles.COLOR_BACKGROUND)
        title_frame.grid(row=0, column=0, sticky="ew", pady=(5, 10))
        tk.Label(title_frame, text=title, font=styles.FONT_HEADER, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).pack(side="left")

        add_btn_command = self._open_add_gpay_transaction_window if is_gpay else self._open_add_transaction_window
        add_btn_text = "+ Add GPay Transaction" if is_gpay else "+ Add Cash Transaction"
        add_btn = tk.Button(title_frame, text=add_btn_text, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", padx=10, command=add_btn_command)
        add_btn.pack(side="right")

        tree_frame = tk.Frame(table_main_frame, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        
        tree_columns = ("SNo", "Date", "ID", "Time", "Description", "Credit", "Debit")
        tree = ttk.Treeview(tree_frame, columns=tree_columns, show="headings", height=12)
        tree.grid(row=0, column=0, sticky="nsew")

        tree.heading("SNo", text="S.No"); tree.column("SNo", width=50, anchor="center", stretch=False)
        tree.heading("Date", text="Date"); tree.column("Date", width=100, anchor="center", stretch=False)
        tree.heading("ID", text="Trans. ID"); tree.column("ID", width=80, anchor="center", stretch=False)
        tree.heading("Time", text="Time"); tree.column("Time", width=110, anchor="center", stretch=False)
        
        tree.heading("Description", text="Description"); tree.column("Description")
        
        credit_text = "Incoming (₹)" if is_gpay else "Credit (₹)"
        debit_text = "Outgoing (₹)" if is_gpay else "Debit (₹)"
        tree.heading("Credit", text=credit_text); tree.column("Credit", width=120, anchor="e", stretch=False)
        tree.heading("Debit", text=debit_text); tree.column("Debit", width=120, anchor="e", stretch=False)

        tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN); tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)
        tree.tag_configure('oddrow', background='#ffffff'); tree.tag_configure('evenrow', background='#f9f9f9')
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")
        
        bottom_frame = tk.Frame(table_main_frame, bg=styles.COLOR_BACKGROUND)
        bottom_frame.grid(row=2, column=0, sticky="ew", pady=(5, 0))

        btn_container = tk.Frame(bottom_frame, bg=styles.COLOR_BACKGROUND)
        btn_container.pack(side="left", padx=5)

        remove_btn = ttk.Button(btn_container, text="Remove Selected", state="disabled", style="Remove.TButton",
                               command=lambda ig=is_gpay: self._remove_transaction(ig))
        remove_btn.pack(side="left")
        
        totals_container = tk.Frame(bottom_frame, bg=styles.COLOR_BACKGROUND)
        totals_container.pack(side="right")
        
        if is_gpay:
            self.gpay_tree = tree
            self.gpay_remove_btn = remove_btn
            tree.bind("<<TreeviewSelect>>", lambda e, ig=True: self._on_tree_select(e, ig))
            credit_var, debit_var = self.gpay_credit_total_var, self.gpay_debit_total_var
        else:
            self.tree = tree
            self.cash_remove_btn = remove_btn
            tree.bind("<<TreeviewSelect>>", lambda e, ig=False: self._on_tree_select(e, ig))
            credit_var, debit_var = self.credit_total_var, self.debit_total_var
        
        debit_total_badge = tk.Frame(totals_container, bg="#fadbd8", bd=1, relief="solid", borderwidth=1, highlightbackground="#f1948a", highlightthickness=1)
        debit_total_badge.pack(side="right", padx=(10,0))
        tk.Label(debit_total_badge, textvariable=debit_var, font=styles.FONT_BODY_BOLD, bg="#fadbd8", fg=styles.COLOR_ACCENT_RED).pack(padx=10, pady=3)
        credit_total_badge = tk.Frame(totals_container, bg="#d4efdf", bd=1, relief="solid", borderwidth=1, highlightbackground="#7dcea0", highlightthickness=1)
        credit_total_badge.pack(side="right")
        tk.Label(credit_total_badge, textvariable=credit_var, font=styles.FONT_BODY_BOLD, bg="#d4efdf", fg=styles.COLOR_ACCENT_GREEN).pack(padx=10, pady=3)
        tk.Label(totals_container, text="TOTALS:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_SECONDARY_TEXT).pack(side="right", padx=10)

    def _create_stat_card(self, parent, col, title, var, icon):
        card = tk.Frame(parent, bg=styles.COLOR_SURFACE, bd=1, relief="solid", borderwidth=1, highlightbackground="#d5dbdb", highlightthickness=1)
        card.grid(row=0, column=col, sticky="ew", padx=5, pady=5)
        tk.Label(card, text=icon, font=("Arial", 24), bg=styles.COLOR_SURFACE).pack(side="left", padx=15, pady=15)
        text_frame = tk.Frame(card, bg=styles.COLOR_SURFACE); text_frame.pack(side="left", pady=15)
        tk.Label(text_frame, text=title, font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).pack(anchor="w")
        tk.Label(text_frame, textvariable=var, font=("Arial", 16, "bold"), bg=styles.COLOR_SURFACE, fg=styles.COLOR_PRIMARY_TEXT).pack(anchor="w")

    def _update_transaction_details(self):
        date_str = self.selected_date.get()
        new_loan_nos, closed_loan_nos, outer_loan_nos, outer_closed_nos = set(), set(), set(), set()

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
                for table in loan_tables:
                    cursor.execute(f"SELECT form_no FROM {table} WHERE loan_date = ?", (date_str,))
                    for row in cursor.fetchall(): new_loan_nos.add(row[0])
                    cursor.execute(f"SELECT form_no FROM {table} WHERE closing_date = ?", (date_str,))
                    for row in cursor.fetchall(): closed_loan_nos.add(row[0])

                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE transaction_date = ?", (date_str,))
                for row in cursor.fetchall():
                    outer_loan_nos.update([ln.strip() for ln in row[0].split(',') if ln.strip()])

                cursor.execute("SELECT loan_nos FROM outer_transactions WHERE outer_loan_closing_date = ?", (date_str,))
                for row in cursor.fetchall():
                    outer_closed_nos.update([ln.strip() for ln in row[0].split(',') if ln.strip()])

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to calculate daily counts: {e}")

        self.total_new_loans.set(len(new_loan_nos))
        self.total_closed.set(len(closed_loan_nos))
        self.total_outer_loans.set(len(outer_loan_nos))
        self.total_outer_closed.set(len(outer_closed_nos))

        summary = self.report_data_for_printing['summary']
        summary['new_loans_count'] = len(new_loan_nos)
        summary['new_loans_nos'] = ", ".join(sorted(list(new_loan_nos)))
        summary['closed_loans_count'] = len(closed_loan_nos)
        summary['closed_loans_nos'] = ", ".join(sorted(list(closed_loan_nos)))
        summary['outer_loans_count'] = len(outer_loan_nos)
        summary['outer_loans_nos'] = ", ".join(sorted(list(outer_loan_nos)))
        summary['outer_closed_count'] = len(outer_closed_nos)
        summary['outer_closed_nos'] = ", ".join(sorted(list(outer_closed_nos)))

        # --- THIS IS THE FIX ---
        # The line below was the bug. It has been removed.
        # self._calculate_total_capital_balance() 
        # --- END OF FIX ---
        
        self._calculate_gpay_balance()
        
    def _fetch_capital_transactions(self, date_str):
        self.transactions_data.clear()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                # Fetch cash transactions excluding outer loans
                query = "SELECT * FROM capital_transactions WHERE transaction_date = ? AND description NOT LIKE 'Outer %'"
                cursor.execute(query, (date_str,))
                
                for row in cursor.fetchall():
                    # Safely handle the date formatting for display
                    t_date = row['transaction_date']
                    t_time = row['transaction_time']
                    try:
                        # Attempt to parse DD/MM/YYYY into YYYY-MM-DD for the timestamp sorting key
                        parsed_date = datetime.datetime.strptime(t_date, "%d/%m/%Y").strftime("%Y-%m-%d")
                    except ValueError:
                        parsed_date = t_date  # Fallback if already formatted differently
                        
                    self.transactions_data.append({
                        'id': row['id'], 
                        'timestamp': f"{parsed_date} {t_time}", 
                        'description': row['description'], 
                        'type': row['transaction_type'], 
                        'amount': row['amount']
                    })
        except sqlite3.Error as e: 
            print(f"Database error while fetching capital transactions: {e}")

    def _fetch_gpay_transactions(self, date_str):
        self.gpay_transactions_data.clear()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                query = "SELECT * FROM GpayAccount WHERE transaction_date = ?"
                cursor.execute(query, (date_str,))
                
                for row in cursor.fetchall():
                    t_date = row['transaction_date']
                    t_time = row['transaction_time']
                    try:
                        parsed_date = datetime.datetime.strptime(t_date, "%d/%m/%Y").strftime("%Y-%m-%d")
                    except ValueError:
                        parsed_date = t_date
                        
                    self.gpay_transactions_data.append({
                        'id': row['id'], 
                        'timestamp': f"{parsed_date} {t_time}", 
                        'description': row['description'], 
                        'type': row['transaction_type'], 
                        'amount': row['amount']
                    })
        except sqlite3.Error as e: 
            print(f"Database error while fetching GPay transactions: {e}")

    # --- ADDED: This new function fetches *only* the 'Outer %' transactions ---
    def _fetch_outer_transactions(self, date_str):
        """Fetches only outer loan-related transactions from the capital log."""
        try:
            conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; cursor = conn.cursor()
            
            # This query selects *only* the outer loan transactions
            query = "SELECT * FROM capital_transactions WHERE transaction_date = ? AND description LIKE 'Outer %'"
            cursor.execute(query, (date_str,))
            
            for row in cursor.fetchall():
                self.outer_transactions_data.append({'id': row['id'], 'timestamp': f"{datetime.datetime.strptime(row['transaction_date'], '%d/%m/%Y').strftime('%Y-%m-%d')} {row['transaction_time']}", 'description': row['description'], 'type': row['transaction_type'], 'amount': row['amount']})
            conn.close()
        except sqlite3.Error as e: print(f"Database error while fetching outer transactions: {e}")
    # --- END ADDED ---

    def _fetch_gpay_transactions(self, date_str):
        try:
            conn = sqlite3.connect(styles.DB_PATH); conn.row_factory = sqlite3.Row; cursor = conn.cursor()
            cursor.execute("SELECT * FROM GpayAccount WHERE transaction_date = ?", (date_str,))
            for row in cursor.fetchall():
                self.gpay_transactions_data.append({'id': row['id'], 'timestamp': f"{datetime.datetime.strptime(row['transaction_date'], '%d/%m/%Y').strftime('%Y-%m-%d')} {row['transaction_time']}", 'description': row['description'], 'type': row['transaction_type'], 'amount': row['amount']})
            conn.close()
        except sqlite3.Error as e: print(f"Database error while fetching GPay transactions: {e}")

    def _get_transaction_by_id(self, trans_id, is_gpay):
        data_list = self.gpay_transactions_data if is_gpay else self.transactions_data
        for trans in data_list:
            if trans['id'] == trans_id:
                return trans
        return None

    def _is_transaction_modifiable(self, trans_id, is_gpay):
        trans = self._get_transaction_by_id(trans_id, is_gpay)
        if not trans:
            return False

        desc = trans['description']
        protected_keywords = [
            "New Loan", "Loan Closed", "Due Payment", "Extra Amount", 
            "Outer Loan", "Outer Released", "REVERSAL", "ADJUSTMENT",
            "CAPITAL:", "Capital:"
        ]
        
        if any(keyword in desc for keyword in protected_keywords):
            return False
            
        return True

    def _remove_transaction(self, is_gpay):
        tree = self.gpay_tree if is_gpay else self.tree
        if not tree.selection():
            return
        selected_id = int(tree.selection()[0])
        
        trans_to_remove = self._get_transaction_by_id(selected_id, is_gpay)
        if not trans_to_remove: return
        
        confirm = messagebox.askyesno("Confirm Deletion", f"Are you sure you want to remove this transaction?\n\n'{trans_to_remove['description']}'\nAmount: ₹{trans_to_remove['amount']:,.2f}\n\nThis will create a reversal entry in the capital account.")
        if not confirm: return
        
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            daily_table = "GpayAccount" if is_gpay else "capital_transactions"
            capital_table = "GpayCapitalAccount" if is_gpay else "MainCapitalAccount"
            original_type = trans_to_remove['type']
            reversal_desc = f"REVERSAL of deleted transaction ID {selected_id}: {trans_to_remove['description']}"
            if is_gpay:
                reversal_type = 'Debit' if original_type == 'Incoming' else 'Credit'
            else:
                reversal_type = 'Debit' if original_type == 'Credit' else 'Credit'
            cursor.execute(f"DELETE FROM {daily_table} WHERE id = ?", (selected_id,))
            cursor.execute(f"INSERT INTO {capital_table} (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", 
                           (self.selected_date.get(), datetime.datetime.now().strftime("%H:%M:%S"), reversal_type, trans_to_remove['amount'], reversal_desc))
            conn.commit()
            conn.close()
            messagebox.showinfo("Success", "Transaction removed and capital account updated.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to remove transaction: {e}")
        finally:
            self.fetch_and_display_transactions()

    def _edit_transaction(self, is_gpay):
        tree = self.gpay_tree if is_gpay else self.tree
        if not tree.selection():
            return
        selected_id = int(tree.selection()[0])
        
        if not self._is_transaction_modifiable(selected_id, is_gpay):
            messagebox.showinfo("Edit Not Allowed", "This transaction was generated by the system or another page and cannot be edited here.")
            return

        trans_to_edit = self._get_transaction_by_id(selected_id, is_gpay)
        if not trans_to_edit: return
        
        if any(keyword in trans_to_edit['description'] for keyword in ["Loan", "Due", "Extra"]):
            messagebox.showinfo("Edit Not Allowed", "System-generated loan transactions cannot be edited here. Please use the appropriate loan pages.")
            return
            
        self._open_edit_transaction_window(trans_to_edit, is_gpay)

    def _update_display(self, tree, data_list, credit_var, debit_var, is_gpay):
        for i in tree.get_children(): 
            tree.delete(i)
        
        # --- FIX: Sort by database ID descending so the newest added transaction is ALWAYS at the very top ---
        data_list.sort(key=lambda x: int(x['id']), reverse=True)

        credit_total, debit_total = 0.0, 0.0
        
        credit_type = 'Incoming' if is_gpay else 'Credit'
        debit_type = 'Outgoing' if is_gpay else 'Debit'
        
        for i, trans in enumerate(data_list):
            stripe_tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            type_tag = 'credit' if trans['type'] == credit_type else 'debit'
            
            # Safely parse the timestamp for 12-hour display
            date_obj = datetime.datetime.strptime(trans['timestamp'], "%Y-%m-%d %H:%M:%S")
            date_str = date_obj.strftime("%d/%m/%Y")
            time_str = date_obj.strftime("%I:%M:%S %p")
            
            amount_str = f"{trans['amount']:,.2f}"
            credit_val = amount_str if trans['type'] == credit_type else ""
            debit_val = amount_str if trans['type'] == debit_type else ""
            
            # Insert into the table
            tree.insert("", "end", iid=trans['id'], values=(i+1, date_str, trans['id'], time_str, trans['description'], credit_val, debit_val), tags=(stripe_tag, type_tag))

            if trans['type'] == credit_type: 
                credit_total += trans['amount']
            else: 
                debit_total += trans['amount']
        
        credit_var.set(f"₹ {credit_total:,.2f}")
        debit_var.set(f"₹ {debit_total:,.2f}")

    def _open_edit_transaction_window(self, trans_data, is_gpay):
        edit_window = tk.Toplevel(self, bg="#f0f0f0")
        edit_window.title(f"Edit {'GPay' if is_gpay else 'Cash'} Transaction")
        edit_window.geometry("450x320")
        edit_window.transient(self); edit_window.grab_set()
        trans_type_var = tk.StringVar(value=trans_data['type'])
        amount_var = tk.DoubleVar(value=trans_data['amount'])
        description_var = tk.StringVar(value=trans_data['description'])
        
        desc_type = 'GPay' if is_gpay else 'Cash'
        type_options = ["Incoming", "Outgoing"] if is_gpay else ["Credit", "Debit"]
        desc_options = self._load_descriptions(desc_type)

        content_frame = tk.Frame(edit_window, bg="#f0f0f0", padx=20, pady=20); content_frame.pack(fill="both", expand=True)
        content_frame.columnconfigure(1, weight=1)
        ttk.Label(content_frame, text="Type:", font=styles.FONT_BODY_BOLD, background="#f0f0f0").grid(row=0, column=0, sticky="w", pady=10)
        ttk.Combobox(content_frame, textvariable=trans_type_var, font=styles.FONT_BODY, values=type_options, state="readonly").grid(row=0, column=1, sticky="ew", pady=10)
        ttk.Label(content_frame, text="Amount (₹):", font=styles.FONT_BODY_BOLD, background="#f0f0f0").grid(row=1, column=0, sticky="w", pady=10)
        ttk.Entry(content_frame, textvariable=amount_var, font=styles.FONT_BODY).grid(row=1, column=1, sticky="ew", pady=10)
        ttk.Label(content_frame, text="Description:", font=styles.FONT_BODY_BOLD, background="#f0f0f0").grid(row=2, column=0, sticky="w", pady=10)
        desc_combo = ttk.Combobox(content_frame, textvariable=description_var, font=styles.FONT_BODY, values=desc_options)
        desc_combo.grid(row=2, column=1, sticky="ew", pady=10)
        
        def save_edit_action():
            try:
                new_amount = amount_var.get()
                new_type = trans_type_var.get()
                new_desc = description_var.get().strip()
                if new_amount <= 0 or not new_desc:
                    messagebox.showerror("Invalid Input", "Amount must be positive and description cannot be empty.", parent=edit_window)
                    return
                self._add_description_if_new(desc_type, new_desc)
                self._update_transaction_in_db(trans_data, new_type, new_amount, new_desc, is_gpay)
                edit_window.destroy()
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter a valid number for amount.", parent=edit_window)
        button_frame = tk.Frame(edit_window, bg="#e0e0e0", pady=10)
        button_frame.pack(side="bottom", fill="x")
        tk.Button(button_frame, text="Save Changes", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", command=save_edit_action, width=15, relief="flat").pack(side="right", padx=10)
        tk.Button(button_frame, text="Cancel", font=styles.FONT_BODY_BOLD, command=edit_window.destroy, width=10, relief="flat").pack(side="right", padx=5)

    def _update_transaction_in_db(self, old_trans, new_type, new_amount, new_desc, is_gpay):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()

                daily_table = "GpayAccount" if is_gpay else "capital_transactions"
                capital_table = "GpayCapitalAccount" if is_gpay else "MainCapitalAccount"
                
                old_capital_type = 'Credit' if old_trans['type'] in ['Credit', 'Incoming'] else 'Debit'
                new_capital_type = 'Credit' if new_type in ['Credit', 'Incoming'] else 'Debit'
                old_amount = old_trans['amount']
                
                net_adjustment = 0.0
                old_signed_amount = old_amount if old_capital_type == 'Credit' else -old_amount
                new_signed_amount = new_amount if new_capital_type == 'Credit' else -new_amount
                
                if new_amount == old_amount and old_capital_type != new_capital_type:
                    net_adjustment = -old_signed_amount
                elif new_amount != old_amount:
                    net_adjustment = new_signed_amount
                
                if abs(net_adjustment) > 0.01:
                    adjustment_type = 'Credit' if net_adjustment > 0 else 'Debit'
                    adjustment_amount = abs(net_adjustment)
                    adjustment_desc = f"ADJUSTMENT for edit of trans ID {old_trans['id']}"
                    
                    cursor.execute(
                        f"INSERT INTO {capital_table} (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                        (self.selected_date.get(), datetime.datetime.now().strftime("%H:%M:%S"), adjustment_type, adjustment_amount, adjustment_desc)
                    )

                cursor.execute(
                    f"UPDATE {daily_table} SET transaction_type=?, amount=?, description=? WHERE id=?",
                    (new_type, new_amount, new_desc, old_trans['id'])
                )
                
            messagebox.showinfo("Success", "Transaction updated successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to update transaction: {e}")
        finally:
            self.fetch_and_display_transactions()

    def _calculate_final_tally(self, event=None):
        try:
            owner_capital = self.capital_by_owner.get()
            system_capital_str = self.capital_by_system.get().replace("₹", "").replace(",", "")
            
            # --- FIX: Check if the string is empty before converting ---
            system_capital = float(system_capital_str) if system_capital_str else 0.0
            
            tally = owner_capital - system_capital
            self.final_tally.set(f"₹ {tally:,.2f}")
            
            if 'summary' not in self.report_data_for_printing:
                self.report_data_for_printing['summary'] = {}
            summary = self.report_data_for_printing['summary']
            summary['owner_capital'] = f"{owner_capital:,.2f}"
            summary['tally'] = f"₹ {tally:,.2f}"
            
            # --- THIS IS THE FIX ---
            # We must check if 'print_button' exists before configuring it,
            # because this function is called once during setup before the button is created.
            if hasattr(self, 'print_button'):
                if owner_capital > 0:
                    self.print_button.config(state="normal")
            # --- END OF FIX ---

        except (ValueError, tk.TclError):
            self.final_tally.set("₹ 0.00")

    def _calculate_total_capital_balance(self):
        """
        Calculate and display the 'system' capital shown in the Daily Tally page.
    
        Behavior:
        - If there is an 'Opening Capital' entry for the selected date, show **that amount only**.
        - Otherwise, fall back to summing MainCapitalAccount as before.
        """
        total_capital = 0.0
        date_str = self.selected_date.get() if hasattr(self, 'selected_date') else None
    
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
    
            # 1) Try to fetch a specific Opening Capital for the selected date
            if date_str:
                cursor.execute("""
                    SELECT amount FROM MainCapitalAccount
                    WHERE transaction_date = ? AND description LIKE 'Opening Capital%'
                    ORDER BY id DESC LIMIT 1
                """, (date_str,))
                row = cursor.fetchone()
                if row and row[0] is not None:
                    total_capital = float(row[0])
                    conn.close()
                    # set display and return
                    self.capital_by_system.set(f"₹ {total_capital:,.2f}")
                    # keep printing summary consistent
                    if 'summary' not in self.report_data_for_printing:
                        self.report_data_for_printing['summary'] = {}
                    self.report_data_for_printing['summary']['system_capital'] = f"₹ {total_capital:,.2f}"
                    return
    
            # 2) No opening-capital found for date → fallback to previous global sum behaviour
            cursor.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM MainCapitalAccount")
            result = cursor.fetchone()
            if result and result[0] is not None:
                total_capital = float(result[0])
    
            conn.close()
        except sqlite3.Error as e:
            # leave total_capital as 0.0 and optionally log/notify
            print(f"Database error when calculating total capital balance: {e}")
    
        # Update UI variables
        self.capital_by_system.set(f"₹ {total_capital:,.2f}")
        if 'summary' not in self.report_data_for_printing:
            self.report_data_for_printing['summary'] = {}
        self.report_data_for_printing['summary']['system_capital'] = f"₹ {total_capital:,.2f}"
    

    def _calculate_gpay_balance(self):
        total_gpay = 0.0
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM GpayCapitalAccount")
            result = cursor.fetchone()
            if result and result[0] is not None: total_gpay = result[0]
            conn.close()
        except sqlite3.Error as e: print(f"Database error in GPay balance: {e}")
        self.gpay_by_system.set(f"₹ {total_gpay:,.2f}")
        self.report_data_for_printing['summary']['gpay_system'] = f"₹ {total_gpay:,.2f}"

    def _load_descriptions(self, trans_type):
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT description FROM transaction_descriptions WHERE type = ? ORDER BY description", (trans_type,))
            descriptions = [row[0] for row in cursor.fetchall()]
            conn.close()
            return descriptions
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Could not load descriptions: {e}")
            return []
    
    def _add_description_if_new(self, trans_type, desc):
        if not desc: return
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            cursor.execute("INSERT OR IGNORE INTO transaction_descriptions(type, description) VALUES (?, ?)", (trans_type, desc))
            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            messagebox.showwarning("DB Warning", f"Could not save new description: {e}")

    def _manage_descriptions_window(self, desc_type, parent_window):
        """
        Manages Main Categories and Sub Categories.
        Buttons are anchored to the BOTTOM of the window.
        """
        mg_win = tk.Toplevel(parent_window)
        mg_win.title(f"Manage {desc_type} Categories")
        mg_win.geometry("600x450")
        mg_win.transient(parent_window)
        mg_win.grab_set()

        # --- LEFT SIDE: Main Categories ---
        left_frame = tk.LabelFrame(mg_win, text="1. Main Category", font=styles.FONT_BODY_BOLD, padx=5, pady=5)
        left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        # 1. Define Button Frame (Pack it to BOTTOM first)
        btn_frame_left = tk.Frame(left_frame)
        btn_frame_left.pack(side="bottom", fill="x", pady=5)
        
        # 2. Define Listbox (Pack it to TOP to fill remaining space)
        main_listbox_frame = tk.Frame(left_frame)
        main_listbox_frame.pack(side="top", fill="both", expand=True)
        
        main_listbox = tk.Listbox(main_listbox_frame, font=styles.FONT_BODY, exportselection=False)
        main_listbox.pack(side="left", fill="both", expand=True)
        
        main_scroll = ttk.Scrollbar(main_listbox_frame, orient="vertical", command=main_listbox.yview)
        main_scroll.pack(side="right", fill="y")
        main_listbox.config(yscrollcommand=main_scroll.set)

        # --- RIGHT SIDE: Sub Categories ---
        right_frame = tk.LabelFrame(mg_win, text="2. Sub Category", font=styles.FONT_BODY_BOLD, padx=5, pady=5)
        right_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        # 1. Define Button Frame (Pack it to BOTTOM)
        btn_frame_right = tk.Frame(right_frame)
        btn_frame_right.pack(side="bottom", fill="x", pady=5)
        
        # 2. Define Listbox (Pack it to TOP)
        sub_listbox_frame = tk.Frame(right_frame)
        sub_listbox_frame.pack(side="top", fill="both", expand=True)
        
        sub_listbox = tk.Listbox(sub_listbox_frame, font=styles.FONT_BODY, exportselection=False)
        sub_listbox.pack(side="left", fill="both", expand=True)
        
        sub_scroll = ttk.Scrollbar(sub_listbox_frame, orient="vertical", command=sub_listbox.yview)
        sub_scroll.pack(side="right", fill="y")
        sub_listbox.config(yscrollcommand=sub_scroll.set)

        # --- LOAD DATA ---
        def load_mains():
            main_listbox.delete(0, tk.END)
            mains = self._load_descriptions(desc_type)
            for m in mains: main_listbox.insert(tk.END, m)

        def on_main_select(event):
            sub_listbox.delete(0, tk.END)
            if not main_listbox.curselection(): return
            
            selected_main = main_listbox.get(main_listbox.curselection())
            subs = self._get_sub_descriptions(desc_type, selected_main)
            for s in subs: sub_listbox.insert(tk.END, s)

        main_listbox.bind('<<ListboxSelect>>', on_main_select)
        load_mains()

        # --- BUTTON ACTIONS ---
        
        # 1. Add Main
        def add_main():
            new_desc = simpledialog.askstring("Add Category", "Enter new Main Category:", parent=mg_win)
            if new_desc and new_desc.strip():
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("INSERT OR IGNORE INTO transaction_descriptions (type, description) VALUES (?, ?)", (desc_type, new_desc.strip()))
                    load_mains()
                except sqlite3.Error as e: messagebox.showerror("Error", str(e), parent=mg_win)

        # 2. Delete Main
        def del_main():
            if not main_listbox.curselection(): return
            val = main_listbox.get(main_listbox.curselection())
            if messagebox.askyesno("Confirm", f"Delete '{val}' and ALL its sub-categories?", parent=mg_win):
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM transaction_descriptions WHERE type=? AND description=?", (desc_type, val))
                        conn.execute("DELETE FROM transaction_sub_descriptions WHERE type=? AND parent_description=?", (desc_type, val))
                    load_mains()
                    sub_listbox.delete(0, tk.END)
                except sqlite3.Error as e: messagebox.showerror("Error", str(e), parent=mg_win)

        # 3. Add Sub
        def add_sub():
            if not main_listbox.curselection(): 
                messagebox.showwarning("Select Main", "Please select a Main Category (Left) first.", parent=mg_win)
                return
            parent_val = main_listbox.get(main_listbox.curselection())
            new_sub = simpledialog.askstring("Add Sub", f"Add Sub-Category for '{parent_val}':", parent=mg_win)
            if new_sub and new_sub.strip():
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("INSERT OR IGNORE INTO transaction_sub_descriptions (type, parent_description, sub_description) VALUES (?, ?, ?)", (desc_type, parent_val, new_sub.strip()))
                    
                    # Refresh sub list manually
                    sub_listbox.insert(tk.END, new_sub.strip())
                except sqlite3.Error as e: messagebox.showerror("Error", str(e), parent=mg_win)

        # 4. Delete Sub
        def del_sub():
            if not sub_listbox.curselection() or not main_listbox.curselection(): return
            parent_val = main_listbox.get(main_listbox.curselection())
            sub_val = sub_listbox.get(sub_listbox.curselection())
            
            if messagebox.askyesno("Confirm", f"Delete Sub-Category '{sub_val}'?", parent=mg_win):
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("DELETE FROM transaction_sub_descriptions WHERE type=? AND parent_description=? AND sub_description=?", (desc_type, parent_val, sub_val))
                    sub_listbox.delete(sub_listbox.curselection())
                except sqlite3.Error as e: messagebox.showerror("Error", str(e), parent=mg_win)

        # --- Buttons UI (Packed into the bottom frames we created earlier) ---
        tk.Button(btn_frame_left, text="Add Main", command=add_main, bg=styles.COLOR_ACCENT_GREEN, fg="white", height=2).pack(side="left", fill="x", expand=True, padx=2)
        tk.Button(btn_frame_left, text="Delete Main", command=del_main, bg=styles.COLOR_ACCENT_RED, fg="white", height=2).pack(side="left", fill="x", expand=True, padx=2)
        
        tk.Button(btn_frame_right, text="Add Sub", command=add_sub, bg=styles.COLOR_ACCENT_GREEN, fg="white", height=2).pack(side="left", fill="x", expand=True, padx=2)
        tk.Button(btn_frame_right, text="Delete Sub", command=del_sub, bg=styles.COLOR_ACCENT_RED, fg="white", height=2).pack(side="left", fill="x", expand=True, padx=2)

    def _get_sub_descriptions(self, t_type, parent_desc):
        """Fetches sub-categories based on the main category selection."""
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT sub_description FROM transaction_sub_descriptions WHERE type = ? AND parent_description = ? ORDER BY sub_description", 
                    (t_type, parent_desc)
                )
                return [row[0] for row in cursor.fetchall()]
        except sqlite3.Error:
            return []
        
    def _open_add_transaction_window_generic(self, is_gpay):
        trans_type_str = "GPay" if is_gpay else "Cash"
        add_window = tk.Toplevel(self, bg=styles.COLOR_BACKGROUND)
        add_window.title(f"Add Manual {trans_type_str} Transaction")
        add_window.geometry("450x350")
        add_window.transient(self)
        add_window.grab_set()

        trans_type_var = tk.StringVar(value="Incoming" if is_gpay else "Credit")
        amount = tk.DoubleVar(value=0.0)
        
        main_desc_var = tk.StringVar()
        sub_desc_var = tk.StringVar()
        
        content_frame = tk.Frame(add_window, bg=styles.COLOR_BACKGROUND, padx=20, pady=20)
        content_frame.pack(fill="both", expand=True)
        content_frame.columnconfigure(1, weight=1)

        type_options = ["Incoming", "Outgoing"] if is_gpay else ["Credit", "Debit"]
        
        # 1. Amount
        ttk.Label(content_frame, text="Amount (₹):", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=0, column=0, sticky="w", pady=10)
        amount_entry = ttk.Entry(content_frame, textvariable=amount, font=styles.FONT_BODY)
        amount_entry.grid(row=0, column=1, columnspan=2, sticky="ew", pady=10)
        
        # 2. Type
        ttk.Label(content_frame, text="Amount Type:", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=1, column=0, sticky="w", pady=10)
        ttk.Combobox(content_frame, textvariable=trans_type_var, font=styles.FONT_BODY, values=type_options, state="readonly").grid(row=1, column=1, columnspan=2, sticky="ew", pady=10)
        
        # 3. Main Category
        ttk.Label(content_frame, text="Category (Main):", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=2, column=0, sticky="w", pady=10)
        
        def get_mains(): return self._load_descriptions(trans_type_str)
        
        main_combo = ttk.Combobox(content_frame, textvariable=main_desc_var, font=styles.FONT_BODY, values=get_mains(), state="readonly")
        main_combo.grid(row=2, column=1, sticky="ew", pady=10)
        
        manage_btn = tk.Button(content_frame, text="M", font=styles.FONT_SMALL, bg="#6c757d", fg="white",
                               command=lambda: self._manage_descriptions_window(trans_type_str, add_window), takefocus=0)
        manage_btn.grid(row=2, column=2, padx=(5,0), pady=10)
        
        # 4. Sub Category
        ttk.Label(content_frame, text="Sub-Category:", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=3, column=0, sticky="w", pady=10)
        
        # --- FIX: Added state="readonly" here ---
        sub_combo = ttk.Combobox(content_frame, textvariable=sub_desc_var, font=styles.FONT_BODY, state="readonly")
        sub_combo.grid(row=3, column=1, columnspan=2, sticky="ew", pady=10)

        # Logic: When Main changes, load Subs and set Default
        def update_sub_list(event=None):
            selected_main = main_desc_var.get()
            sub_combo.set("") 
            if selected_main:
                subs = self._get_sub_descriptions(trans_type_str, selected_main)
                sub_combo['values'] = subs
                # --- FIX: Auto-select first Sub-Category if available ---
                if subs:
                    sub_combo.current(0)
            else:
                sub_combo['values'] = []
        
        main_combo.bind("<<ComboboxSelected>>", update_sub_list)
        
        # --- FIX: Auto-select first Main Category if available ---
        if main_combo['values']:
            main_combo.current(0)
            update_sub_list() # Trigger sub update so it also selects default
        
        amount_entry.focus_set()

        def save_action():
            try:
                amount_val = float(amount.get())
                main_val = main_desc_var.get().strip()
                sub_val = sub_desc_var.get().strip()

                if amount_val <= 0: messagebox.showerror("Invalid Input", "Amount must be greater than zero.", parent=add_window); return
                if not main_val: messagebox.showerror("Input Error", "Main Category cannot be empty.", parent=add_window); return
                
                # --- CONCATENATE LOGIC ---
                final_description = main_val
                if sub_val:
                    final_description = f"{main_val} - {sub_val}"

                if is_gpay:
                    self._save_gpay_transaction(trans_type_var.get(), amount_val, final_description)
                else:
                    self._save_capital_transaction(trans_type_var.get(), amount_val, final_description)

                # Reset amount but keep selection
                amount.set(0.0)
                amount_entry.focus_set() 

            except ValueError: messagebox.showerror("Invalid Input", "Please enter a valid number for the amount.", parent=add_window)

        button_frame = tk.Frame(add_window, bg="#e0e0e0", pady=10)
        button_frame.pack(side="bottom", fill="x")
        
        save_btn = tk.Button(button_frame, text="Save", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", command=save_action, width=10, relief="flat")
        save_btn.pack(side="right", padx=10)
        
        cancel_btn = tk.Button(button_frame, text="Close", font=styles.FONT_BODY_BOLD, command=add_window.destroy, width=10, relief="flat")
        cancel_btn.pack(side="right", padx=5)

    def _check_tally_saved_error(self):
        date_str = self.selected_date.get()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1 FROM FinalTally WHERE tally_date = ?", (date_str,))
                if cursor.fetchone() is not None:
                    messagebox.showerror("Action Denied", "Tally is already saved for this date. Normal transactions cannot be added. Please use 'Daily Missing' if allowed.")
                    return True
        except:
            pass
        return False

    def _open_add_transaction_window(self):
        if self._check_tally_saved_error():
            return
        self._open_add_transaction_window_generic(is_gpay=False)

    def _open_add_gpay_transaction_window(self):
        if self._check_tally_saved_error():
            return
        self._open_add_transaction_window_generic(is_gpay=True)

    def _open_daily_missing_options(self):
        date_str = self.selected_date.get()

        choice_win = tk.Toplevel(self, bg=styles.COLOR_BACKGROUND)
        choice_win.title("Daily Missing Transaction")
        choice_win.geometry("320x160")
        choice_win.transient(self)
        choice_win.grab_set()

        tk.Label(choice_win, text="Select Transaction Type:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(pady=15)

        def choose_cash():
            choice_win.destroy()
            self._open_missing_transaction_window(is_gpay=False)

        def choose_gpay():
            choice_win.destroy()
            self._open_missing_transaction_window(is_gpay=True)

        tk.Button(choice_win, text="Cash Transaction", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white", width=20, command=choose_cash).pack(pady=5)
        tk.Button(choice_win, text="GPay Transaction", font=styles.FONT_BODY_BOLD, bg="#6f42c1", fg="white", width=20, command=choose_gpay).pack(pady=5)

    def _open_missing_transaction_window(self, is_gpay):
        trans_type_str = "GPay" if is_gpay else "Cash"
        add_window = tk.Toplevel(self, bg=styles.COLOR_BACKGROUND)
        add_window.title(f"Add Missing {trans_type_str} Transaction")
        
        # Increase minimum height further for safety on high-scaling displays
        add_window.geometry("450x480")
        add_window.minsize(450, 480)
        add_window.transient(self)
        add_window.grab_set()

        # --- FIX: We pack the button frame to the bottom FIRST ---
        # By packing to the bottom with fill="x" but NO expand, it anchors rigidly.
        button_frame = tk.Frame(add_window, bg="#e0e0e0", pady=15)
        button_frame.pack(side="bottom", fill="x")

        # --- Content Frame packed afterwards ---
        content_frame = tk.Frame(add_window, bg=styles.COLOR_BACKGROUND, padx=20, pady=20)
        content_frame.pack(side="top", fill="both", expand=True)
        content_frame.columnconfigure(1, weight=1)

        trans_type_var = tk.StringVar(value="Incoming" if is_gpay else "Credit")
        amount = tk.DoubleVar(value=0.0)
        
        main_desc_var = tk.StringVar()
        sub_desc_var = tk.StringVar()
        
        type_options = ["Incoming", "Outgoing"] if is_gpay else ["Credit", "Debit"]
        
        # --- UI Elements ---
        ttk.Label(content_frame, text="Amount (₹):", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=0, column=0, sticky="w", pady=10)
        amount_entry = ttk.Entry(content_frame, textvariable=amount, font=styles.FONT_BODY)
        amount_entry.grid(row=0, column=1, columnspan=2, sticky="ew", pady=10)
        
        ttk.Label(content_frame, text="Amount Type:", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=1, column=0, sticky="w", pady=10)
        ttk.Combobox(content_frame, textvariable=trans_type_var, font=styles.FONT_BODY, values=type_options, state="readonly").grid(row=1, column=1, columnspan=2, sticky="ew", pady=10)
        
        ttk.Label(content_frame, text="Category (Main):", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=2, column=0, sticky="w", pady=10)
        def get_mains(): return self._load_descriptions(trans_type_str)
        main_combo = ttk.Combobox(content_frame, textvariable=main_desc_var, font=styles.FONT_BODY, values=get_mains(), state="readonly")
        main_combo.grid(row=2, column=1, sticky="ew", pady=10)
        
        manage_btn = tk.Button(content_frame, text="M", font=styles.FONT_SMALL, bg="#6c757d", fg="white",
                               command=lambda: self._manage_descriptions_window(trans_type_str, add_window), takefocus=0)
        manage_btn.grid(row=2, column=2, padx=(5,0), pady=10)
        
        ttk.Label(content_frame, text="Sub-Category:", font=styles.FONT_BODY_BOLD, background=styles.COLOR_BACKGROUND).grid(row=3, column=0, sticky="w", pady=10)
        sub_combo = ttk.Combobox(content_frame, textvariable=sub_desc_var, font=styles.FONT_BODY, state="readonly")
        sub_combo.grid(row=3, column=1, columnspan=2, sticky="ew", pady=10)

        # Logic for sub categories
        def update_sub_list(event=None):
            selected_main = main_desc_var.get()
            sub_combo.set("") 
            if selected_main:
                subs = self._get_sub_descriptions(trans_type_str, selected_main)
                sub_combo['values'] = subs
                if subs: sub_combo.current(0)
            else:
                sub_combo['values'] = []
        
        main_combo.bind("<<ComboboxSelected>>", update_sub_list)
        if main_combo['values']:
            main_combo.current(0)
            update_sub_list()
        
        amount_entry.focus_set()

        # --- Save Action ---
        def save_missing_action():
            try:
                amount_val = float(amount.get())
                main_val = main_desc_var.get().strip()
                sub_val = sub_desc_var.get().strip()

                if amount_val <= 0: 
                    messagebox.showerror("Invalid Input", "Amount must be greater than zero.", parent=add_window)
                    return
                if not main_val: 
                    messagebox.showerror("Input Error", "Main Category cannot be empty.", parent=add_window)
                    return
                
                # Format description: Main - Sub - TALLY MISSING - Current Date
                current_date_str = self.selected_date.get()
                base_desc = f"{main_val} - {sub_val}" if sub_val else main_val
                final_description = f"{base_desc} - TALLY MISSING - {current_date_str}"

                if is_gpay:
                    self._save_missing_gpay_transaction(trans_type_var.get(), amount_val, final_description)
                else:
                    self._save_missing_cash_transaction(trans_type_var.get(), amount_val, final_description)

                self.parent.after(100, self.fetch_and_display_transactions)
                
                add_window.destroy()
                messagebox.showinfo("Success", "Missing transaction added successfully and table updated.")

            except ValueError: 
                messagebox.showerror("Invalid Input", "Please enter a valid number for the amount.", parent=add_window)

        # --- Button Frame Buttons ---
        tk.Button(button_frame, text="Save", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", command=save_missing_action, width=10, relief="flat").pack(side="right", padx=10)
        tk.Button(button_frame, text="Close", font=styles.FONT_BODY_BOLD, command=add_window.destroy, width=10, relief="flat").pack(side="right", padx=5)

    def _save_missing_cash_transaction(self, t_type, amount, description):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                current_date = self.selected_date.get()
                current_time = datetime.datetime.now().strftime("%H:%M:%S")
                
                # Insert into capital_transactions so it appears in the Cash Table
                cursor.execute(
                    "INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, t_type, amount, description)
                )
                # Insert into MainCapitalAccount for complete system accuracy
                cursor.execute(
                    "INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, t_type, amount, description)
                )
                conn.commit()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save missing cash transaction: {e}")

    def _save_missing_gpay_transaction(self, t_type, amount, description):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                current_date = self.selected_date.get()
                current_time = datetime.datetime.now().strftime("%H:%M:%S")
                
                # Insert into GpayAccount so it appears in the GPay Table
                cursor.execute(
                    "INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, t_type, amount, description)
                )
                # Insert into GpayCapitalAccount for complete system accuracy
                capital_type = 'Credit' if t_type == 'Incoming' else 'Debit'
                cursor.execute(
                    "INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, capital_type, amount, description)
                )
                conn.commit()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save missing GPay transaction: {e}")

    def _save_capital_transaction(self, t_type, amount, description):
        try:
            conn = sqlite3.connect(styles.DB_PATH); cursor = conn.cursor()
            current_date = self.selected_date.get(); current_time = datetime.datetime.now().strftime("%H:%M:%S")
            cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))
            cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))
            conn.commit(); conn.close()
            self.fetch_and_display_transactions()
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to save transaction: {e}")

    def _save_gpay_transaction(self, t_type, amount, description):
        try:
            conn = sqlite3.connect(styles.DB_PATH); cursor = conn.cursor()
            current_date = self.selected_date.get(); current_time = datetime.datetime.now().strftime("%H:%M:%S")
            cursor.execute("INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))
            capital_type = 'Credit' if t_type == 'Incoming' else 'Debit'
            cursor.execute("INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, capital_type, amount, description))
            conn.commit(); conn.close()
            self.fetch_and_display_transactions()
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to save GPay transaction: {e}")

    def _check_denominations_exist(self, date_str):
        """Checks if a denomination tally exists for a given date."""
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1 FROM DenominationTally WHERE tally_date = ? LIMIT 1", (date_str,))
                return cursor.fetchone() is not None
        except sqlite3.Error as e:
            print(f"Database error checking denominations: {e}")
            return False

    def _save_or_update_denominations(self):
        """Handles the click of the new save/update denominations button."""
        date_str = self.selected_date.get()
        is_update = self._check_denominations_exist(date_str)
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                self._save_denomination_tally(conn, date_str)
            
            if is_update:
                messagebox.showinfo("Success", f"Denomination tally for {date_str} has been updated.")
            else:
                messagebox.showinfo("Success", f"Denomination tally for {date_str} has been saved.")
            
            self.save_denominations_button.config(text="Update Denominations")

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save denomination tally: {e}")