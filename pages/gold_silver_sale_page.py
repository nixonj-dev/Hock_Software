# File: pages/gold_silver_sale_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
import os
import csv
import json
import traceback
import io
import sys
import re
import app_styles as styles
from tkcalendar import DateEntry
import tempfile
import webbrowser

try:
    original_stderr = sys.stderr
    sys.stderr = open(os.devnull, 'w')
    import cv2
    sys.stderr.close()
    sys.stderr = original_stderr
except ImportError:
    cv2 = None

from PIL import Image, ImageTk

CONFIG_FILE = 'config.json'

class GoldSilverSalePage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#e6edee")
        
        # This allows the frame to receive keyboard focus for shortcuts
        self.takefocus = 1

        self.config_key = "gold_silver_sale"
        self.table_name = "sales_log"
        self.csv_folder = "sales_log"
        self.form_prefix = "SB" # Sale Bill
        
        self.all_customer_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "sales_log"]
        
        self.edit_mode = False
        self.db_data = {}
        self._hide_id = None
        
        config = self._load_config(self.config_key)
        if config is None:
            if not self._perform_first_time_setup(self.config_key, "First-Time Sale Setup"):
                parent.winfo_toplevel().destroy()
                return
            config = self._load_config(self.config_key)
        
        self.series_prefix = config.get("series_prefix", "-A-")
        
        self._load_location_data()
        self._load_helper_data() 
        
        self.canvas = tk.Canvas(self, bg="#e6edee", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#e6edee")
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # Bind events for focus and scrolling
        self.canvas.bind("<Button-1>", self._focus_on_click)
        self.scrollable_frame.bind("<Button-1>", self._focus_on_click)
        
        # Bind keyboard shortcuts locally to this frame
        self.bind_all("<Control-S>", lambda event: self._save_data())
        self.bind_all("<Control-X>", lambda event: self._next_form())
        self.bind_all("<Control-D>", lambda e: self._set_sale_type("Gold"))
        self.bind_all("<Control-F>", lambda e: self._set_sale_type("Silver"))
        self.bind_all("<Control-Q>", lambda e: self._capture_photo("customer"))
        self.bind_all("<Control-W>", lambda e: self._capture_photo("item"))
        self.bind_all("<Up>", self._scroll_up)
        self.bind_all("<Down>", self._scroll_down)

        self._initialize_variables()
        self._create_widgets()
        self._create_suggestion_popup()
        self._set_sale_type("Gold")
        self._update_payment_fields()
        self._bind_mousewheel_to_children(self)
        self._reset_form()
        
        self._on_district_change()
        # --- AUTO LOAD LAST DATE GOLD/SILVER SALE RATES ---
        self._load_last_sale_rate()

        # Set initial focus to the page
        self.focus_set()

    def _on_mousewheel(self, event):
        if isinstance(event.widget, (tk.Text, tk.Listbox, ttk.Treeview)):
            return
        if sys.platform.startswith('linux'):
            if event.num == 4: self.canvas.yview_scroll(-1, "units")
            elif event.num == 5: self.canvas.yview_scroll(1, "units")
        else: self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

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

    def _bind_mousewheel_to_children(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel)
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children(): self._bind_mousewheel_to_children(child)
            
    def _create_widgets(self):
        parent_frame = self.scrollable_frame
        self.placeholder_image = Image.new('RGBA', (200, 150), (0,0,0,0))
        self.placeholder_photo = ImageTk.PhotoImage(self.placeholder_image)

        title_frame = tk.Frame(parent_frame, bg="#e6edee", pady=5)
        title_frame.pack(fill="x", padx=10)
        
        type_lf = tk.LabelFrame(title_frame, text="Sale Type", font=styles.FONT_BODY_BOLD, bg="#e6edee", bd=2, relief="groove")
        type_lf.pack(side="left", padx=(0, 20), ipady=5)
        
        self.gold_button = tk.Button(type_lf, text="GOLD SALE (Ctrl+D)", font=styles.FONT_BODY_BOLD, relief="raised", bd=2, command=lambda: self._set_sale_type("Gold"), width=20)
        self.gold_button.pack(side="left", fill="x", expand=True, padx=5, ipady=5)
        self.silver_button = tk.Button(type_lf, text="SILVER SALE (Ctrl+F)", font=styles.FONT_BODY_BOLD, relief="raised", bd=2, command=lambda: self._set_sale_type("Silver"), width=20)
        self.silver_button.pack(side="left", fill="x", expand=True, padx=5, ipady=5)
        
        self.title_label = tk.Label(title_frame, text="", font=("Arial", 28, "bold"), bg="#e6edee")
        self.title_label.pack(side="left", expand=True)
        
        date_frame = tk.Frame(title_frame, bg="#e6edee")
        tk.Label(date_frame, text="Date:", font=("Arial", 12), bg="#e6edee").pack(side="left")
        tk.Entry(date_frame, textvariable=self.date, font=("Arial", 14, "bold"), width=15, fg="darkblue").pack(side="left", padx=5)
        date_frame.pack(side="right")
        
        search_edit_frame = tk.LabelFrame(parent_frame, text="Search & Summary", font=styles.FONT_BODY_BOLD, bg="#e6edee", padx=10, pady=10)
        search_edit_frame.pack(fill="x", padx=10, pady=5)
        
        tk.Label(search_edit_frame, text="Receipt No:", font=("Arial", 12), bg="#e6edee").pack(side="left")
        self.form_no_entry = tk.Entry(search_edit_frame, textvariable=self.form_no, font=("Arial", 14, "bold"), width=20)
        self.form_no_entry.pack(side="left", padx=5)
        self.form_no_entry.bind("<Return>", lambda e: self._search_and_load_sale())

        tk.Label(search_edit_frame, text="From:", font=styles.FONT_BODY, bg="#e6edee").pack(side="left", padx=(20, 5))
        from_cal = DateEntry(search_edit_frame, textvariable=self.summary_from_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        from_cal.pack(side="left")

        tk.Label(search_edit_frame, text="To:", font=styles.FONT_BODY, bg="#e6edee").pack(side="left", padx=(10, 5))
        to_cal = DateEntry(search_edit_frame, textvariable=self.summary_to_date, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY)
        to_cal.pack(side="left")

        tk.Button(search_edit_frame, text="Generate Summary", font=("Arial", 10, "bold"), bg="#5D6D7E", fg="white", command=self._generate_summary_report).pack(side="left", padx=10)
        
        top_container = tk.Frame(parent_frame, bg="#e6edee")
        top_container.pack(fill="x", padx=20, pady=10)
        photo_frame = tk.Frame(top_container, bg="#e6edee")
        photo_frame.pack(side="right", padx=(20, 0), anchor='n')
        self.customer_photo_label = tk.Label(photo_frame, text="Customer Photo (Ctrl+Q)", font=("Arial", 10), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER)
        self.customer_photo_label.pack(pady=5); self.customer_photo_label.bind("<Button-1>", lambda e: self._capture_photo("customer"))
        self.item_photo_label = tk.Label(photo_frame, text="Item Photo (Ctrl+W)", font=("Arial", 10), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER)
        self.item_photo_label.pack(pady=5); self.item_photo_label.bind("<Button-1>", lambda e: self._capture_photo("item"))
        
        cust_frame = tk.LabelFrame(top_container, text="Customer Information (* Compulsory)", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        cust_frame.pack(side="left", fill="both", expand=True)
        
        cust_frame.columnconfigure((1, 3), weight=1, uniform="group1")
        cust_frame.rowconfigure(4, weight=1)

        vcmd_phone = (self.register(self._validate_digit_input), '%P', '10')
        vcmd_aadhaar = (self.register(self._validate_digit_input), '%P', '12')
        vcmd_pincode = (self.register(self._validate_digit_input), '%P', '6')
        
        tk.Label(cust_frame, text="Name*:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.name_entry = tk.Entry(cust_frame, textvariable=self.name, font=("Arial", 12))
        self.name_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        # --- AUTO FOCUS TO NAME ENTRY WHEN PAGE OPENS OR REFRESHES ---
        self.after(200, lambda: self.name_entry.focus_set())

        
        tk.Label(cust_frame, text="Father's/Husband's Name*:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.father_name_entry = tk.Entry(cust_frame, textvariable=self.father_name, font=("Arial", 12))
        self.father_name_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=5)

        tk.Label(cust_frame, text="Phone:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.phone_entry = tk.Entry(cust_frame, textvariable=self.phone, font=("Arial", 12), validate="key", validatecommand=vcmd_phone)
        self.phone_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Aadhaar:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        self.aadhaar_entry = tk.Entry(cust_frame, textvariable=self.aadhaar, font=("Arial", 12), validate="key", validatecommand=vcmd_aadhaar)
        self.aadhaar_entry.grid(row=1, column=3, sticky="ew", padx=5, pady=5)

        tk.Label(cust_frame, text="District:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.district_combobox = ttk.Combobox(cust_frame, textvariable=self.district, font=("Arial", 12), state="readonly", values=self.district_list)
        self.district_combobox.grid(row=2, column=1, sticky="ew", padx=5, pady=5)
        self.district_combobox.bind("<<ComboboxSelected>>", self._on_district_change)
        
        tk.Label(cust_frame, text="Post:", font=("Arial", 12), bg="#f5f5f5").grid(row=3, column=0, sticky="w", padx=5, pady=5)
        self.post_entry = tk.Entry(cust_frame, textvariable=self.post, font=("Arial", 12))
        self.post_entry.grid(row=3, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Pincode:", font=("Arial", 12), bg="#f5f5f5").grid(row=3, column=2, sticky="w", padx=5, pady=5)
        self.pincode_entry = tk.Entry(cust_frame, textvariable=self.pincode, font=("Arial", 12), validate="key", validatecommand=vcmd_pincode)
        self.pincode_entry.grid(row=3, column=3, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Address*:", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=0, sticky="nw", padx=5, pady=5)
        self.address_entry = tk.Text(cust_frame, font=("Arial", 13), height=4, width=30)
        self.address_entry.grid(row=4, column=1, sticky="nsew", padx=5, pady=5)

        tk.Label(cust_frame, text="Note:", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=2, sticky="nw", padx=5, pady=5)
        self.note_entry = tk.Text(cust_frame, font=("Arial", 13), height=4, width=30)
        self.note_entry.grid(row=4, column=3, sticky="nsew", padx=5, pady=5)
        
        for widget in [self.name_entry, self.father_name_entry, self.address_entry, self.phone_entry, self.post_entry]:
            widget.bind('<KeyRelease>', self._on_key_release_suggestion)
            widget.bind('<Down>', self._handle_arrow_down)
            widget.bind('<Up>', self._handle_arrow_up)
            widget.bind('<FocusOut>', self._hide_suggestion_popup)
            widget.bind('<Return>', self._handle_enter_key)

        self.items_frame = tk.LabelFrame(parent_frame, text="", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        self.items_frame.pack(fill="x", pady=10, padx=20)
        self.items_frame.grid_columnconfigure(1, weight=1)
        
        tk.Label(self.items_frame, text="Item*:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.item_entry = tk.Entry(self.items_frame, textvariable=self.item_name, font=("Arial", 12))
        self.item_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        self.item_entry.bind('<KeyRelease>', self._on_key_release_suggestion)
        self.item_entry.bind('<Down>', self._handle_arrow_down)
        self.item_entry.bind('<Up>', self._handle_arrow_up)
        self.item_entry.bind('<Return>', self._handle_enter_key)
        self.item_entry.bind('<FocusOut>', self._hide_suggestion_popup)
        
        tk.Label(self.items_frame, text="Purity:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.purity_combobox = ttk.Combobox(self.items_frame, textvariable=self.purity, font=("Arial", 12), width=10, state="readonly")
        self.purity_combobox.grid(row=0, column=3, sticky="w", padx=5, pady=5)
        tk.Label(self.items_frame, text="Qty:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=4, sticky="w", padx=5, pady=5)
        tk.Entry(self.items_frame, textvariable=self.qty, font=("Arial", 12), width=5).grid(row=0, column=5, sticky="w", padx=5, pady=5)
        tk.Label(self.items_frame, text="Weight (g):", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=6, sticky="w", padx=5, pady=5)
        tk.Entry(self.items_frame, textvariable=self.weight, font=("Arial", 12), width=10).grid(row=0, column=7, sticky="w", padx=5, pady=5)
        self.add_item_btn = tk.Button(self.items_frame, text="Add Item", font=("Arial", 12, "bold"), command=self._add_item)
        self.add_item_btn.grid(row=0, column=8, sticky="e", padx=10, pady=5)
        
        display_frame = tk.Frame(parent_frame); display_frame.pack(fill="x", padx=20)
        self.items_tree = ttk.Treeview(display_frame, columns=("S.No", "Item", "Purity", "Qty", "Weight"), show="headings", height=4)
        item_scroll = ttk.Scrollbar(display_frame, orient="vertical", command=self.items_tree.yview)
        self.items_tree.configure(yscrollcommand=item_scroll.set)
        self.items_tree.heading("S.No", text="S.No"); self.items_tree.column("S.No", width=40, anchor='center')
        self.items_tree.heading("Item", text="Item"); self.items_tree.column("Item", width=250)
        self.items_tree.heading("Purity", text="Purity"); self.items_tree.column("Purity", width=80, anchor='center')
        self.items_tree.heading("Qty", text="Qty"); self.items_tree.column("Qty", width=50, anchor='center')
        self.items_tree.heading("Weight", text="Weight (g)"); self.items_tree.column("Weight", width=100, anchor='e')
        self.items_tree.pack(side="left", fill="x", expand=True)
        item_scroll.pack(side="right", fill="y")
        
        tk.Button(parent_frame, text="Delete Selected Item", font=("Arial", 10, "bold"), bg="orange", command=self._delete_item).pack(pady=5, padx=20, anchor="e")
        
        calc_frame = tk.LabelFrame(parent_frame, text="Sale Calculation", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        calc_frame.pack(fill="x", pady=10, padx=20)
        for i in range(4): calc_frame.columnconfigure(i, weight=1)
        
        tk.Label(calc_frame, text="Total Weight (g):", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.total_weight, font=("Arial", 12, "bold"), state="readonly", justify='right').grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(calc_frame, text="Total Items:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.total_items, font=("Arial", 12, "bold"), state="readonly", justify='center').grid(row=0, column=3, sticky="ew", padx=5, pady=5)
        
        tk.Label(calc_frame, text="Sale Price (₹)*:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.sale_price, font=("Arial", 12, "bold"), state="normal", justify='right').grid(row=1, column=1, sticky="ew", padx=5, pady=5)

        tk.Label(calc_frame, text="Sale Charge (₹):", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.sale_charge, font=("Arial", 12)).grid(row=1, column=3, sticky="ew", padx=5, pady=5)
        
        payment_lf = tk.LabelFrame(calc_frame, text="Payment Type", font=("Arial", 10, "bold"), bg="#f5f5f5", bd=2, relief="groove")
        payment_lf.grid(row=2, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
        self.cash_payment_button = tk.Radiobutton(payment_lf, text="Cash", variable=self.payment_type, value="Cash", indicatoron=0, font=styles.FONT_BODY_BOLD, width=12)
        self.cash_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)
        self.gpay_payment_button = tk.Radiobutton(payment_lf, text="GPay", variable=self.payment_type, value="GPay", indicatoron=0, font=styles.FONT_BODY_BOLD, width=12)
        self.gpay_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)

        tk.Label(calc_frame, text="GPay Amount (₹):", font=("Arial", 12), bg="#f5f5f5").grid(row=3, column=0, sticky="e", padx=5, pady=5)
        self.gpay_amount_entry = tk.Entry(calc_frame, textvariable=self.gpay_amount, font=("Arial", 12))
        self.gpay_amount_entry.grid(row=3, column=1, sticky="ew", padx=5, pady=5)
        
        total_frame = tk.Frame(calc_frame, bg="#d4e6f1", bd=2, relief="groove")
        total_frame.grid(row=4, column=0, columnspan=4, sticky="ew", padx=5, pady=10, ipady=5)
        total_frame.columnconfigure((0,1), weight=1)
        tk.Label(total_frame, text="Total Received:", font=("Arial", 14, "bold"), bg="#d4e6f1").grid(row=0, column=0, padx=10)
        tk.Entry(total_frame, textvariable=self.total_received_amount, font=("Arial", 14, "bold"), fg="#0056b3", state="readonly", justify='center').grid(row=1, column=0, padx=10)
        tk.Label(total_frame, text="Cash Received:", font=("Arial", 14, "bold"), bg="#d4e6f1").grid(row=0, column=1, padx=10)
        tk.Entry(total_frame, textvariable=self.cash_received_amount, font=("Arial", 14, "bold"), fg="green", state="readonly", justify='center').grid(row=1, column=1, padx=10)

        btn_frame = tk.Frame(parent_frame, bg="#e6edee"); btn_frame.pack(pady=20)
        self.save_button = tk.Button(btn_frame, text="Save (Ctrl+S)", font=("Arial", 12, "bold"), bg="green", fg="white", width=12, command=self._save_data)
        self.save_button.pack(side="left", padx=10)
        tk.Button(btn_frame, text="Next Form (Ctrl+X)", font=("Arial", 12, "bold"), bg="orange", fg="black", width=15, command=self._next_form).pack(side="left", padx=10)

    def _on_key_release_suggestion(self, event):
        """Single handler to dispatch to the correct suggestion function."""
        widget = event.widget
        if widget == self.name_entry: self._update_suggestions(event, self.customer_names_list)
        elif widget == self.father_name_entry: self._update_suggestions(event, self.relation_names_list)
        elif widget == self.phone_entry: self._update_suggestions(event, self.phone_numbers_list)
        elif widget == self.post_entry: self._update_suggestions(event, self.filtered_post_list)
        elif widget == self.address_entry: self._update_address_suggestions(event)
        elif widget == self.item_entry: self._update_multi_item_suggestions(event)

    def _update_suggestions(self, event, source_list):
        if event.keysym in ("Up", "Down", "Return", "Escape"): return
        entry = event.widget; self.active_entry_for_suggestion = entry
        typed_text = entry.get().lower()
        self.suggestion_listbox.delete(0, tk.END)
        if not typed_text: self.suggestion_popup.withdraw(); return
        suggestions = [item for item in source_list if str(item).lower().startswith(typed_text)]
        if suggestions:
            for item in suggestions: self.suggestion_listbox.insert(tk.END, item)
            x, y, w = entry.winfo_rootx(), entry.winfo_rooty() + entry.winfo_height(), entry.winfo_width()
            self.suggestion_popup.geometry(f'{w}x100+{x}+{y}')
            self.suggestion_popup.deiconify()
        else: self.suggestion_popup.withdraw()

    def _update_multi_item_suggestions(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape"): return
        entry = event.widget; self.active_entry_for_suggestion = entry
        full_text = entry.get(); cursor_pos = entry.index(tk.INSERT)
        start_index = full_text.rfind(' ', 0, cursor_pos) + 1
        current_word = full_text[start_index:cursor_pos].lower()
        self.suggestion_listbox.delete(0, tk.END)
        if not current_word: self.suggestion_popup.withdraw(); return
        source_list = self.gold_item_list if self.sale_type.get() == "Gold" else self.silver_item_list
        suggestions = [item for item in source_list if item.lower().startswith(current_word)]
        if suggestions:
            for item in suggestions: self.suggestion_listbox.insert(tk.END, item)
            x, y, w = entry.winfo_rootx(), entry.winfo_rooty() + entry.winfo_height(), entry.winfo_width()
            self.suggestion_popup.geometry(f'{w}x100+{x}+{y}'); self.suggestion_popup.deiconify()
        else: self.suggestion_popup.withdraw()

    def _update_address_suggestions(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape"): return
        self.active_entry_for_suggestion = self.address_entry
        text_up_to_cursor = self.address_entry.get("insert linestart", "insert")
        if not text_up_to_cursor or not text_up_to_cursor.strip(): self.suggestion_popup.withdraw(); return
        match = re.search(r'(\S+)$', text_up_to_cursor)
        if not match: self.suggestion_popup.withdraw(); return
        typed_word = match.group(1).lower()
        self.suggestion_listbox.delete(0, tk.END)
        suggestions = [s for s in self.street_names_list if s.lower().startswith(typed_word)]
        if suggestions:
            for item in suggestions: self.suggestion_listbox.insert(tk.END, item)
            try:
                cursor_bbox = self.address_entry.bbox(tk.INSERT)
                if cursor_bbox:
                    x = self.address_entry.winfo_rootx() + cursor_bbox[0]
                    y = self.address_entry.winfo_rooty() + cursor_bbox[1] + cursor_bbox[3]
                    self.suggestion_popup.geometry(f'250x130+{x}+{y}')
                    self.suggestion_popup.deiconify()
                else: self.suggestion_popup.withdraw()
            except tk.TclError: self.suggestion_popup.withdraw()
        else: self.suggestion_popup.withdraw()
    
    def _initialize_variables(self):
        today_str = datetime.date.today().strftime("%d/%m/%Y")
        self.summary_from_date = tk.StringVar(value=today_str)
        self.summary_to_date = tk.StringVar(value=today_str)
        self.sale_type = tk.StringVar(value="Gold")
        self.form_no = tk.StringVar()
        self.date = tk.StringVar(value=today_str)
        self.name = tk.StringVar(); self.father_name = tk.StringVar()
        self.phone = tk.StringVar(); self.aadhaar = tk.StringVar()
        self.district = tk.StringVar(value="திருச்சிராப்பள்ளி")
        self.state = tk.StringVar()
        self.post = tk.StringVar(); self.pincode = tk.StringVar()
        self.filtered_post_list = []
        self.item_name = tk.StringVar(); self.purity = tk.StringVar()
        self.qty = tk.IntVar(value=1); self.weight = tk.DoubleVar(value=0.0)
        self.item_list = []
        self.total_items = tk.IntVar(value=0); self.total_weight = tk.StringVar(value="0.000")
        self.sale_price = tk.IntVar(value=0)
        self.total_received_amount = tk.IntVar(value=0)
        self.cash_received_amount = tk.StringVar(value="₹ 0.00")
        self.sale_charge = tk.IntVar(value=0)
        self.payment_type = tk.StringVar(value="Cash")
        self.gpay_amount = tk.DoubleVar(value=0.0)
        self.customer_photo_data = None; self.item_photo_data = None
        self.sale_price.trace_add("write", self._calculate_total)
        self.sale_charge.trace_add("write", self._calculate_total)
        self.total_received_amount.trace_add("write", self._update_cash_received_amount)
        self.gpay_amount.trace_add("write", self._update_cash_received_amount)
        self.payment_type.trace_add("write", self._update_payment_fields)

    def _on_district_change(self, event=None):
        selected_district = self.district.get()
        self.filtered_post_list = sorted([loc['post'] for loc in self.locations_data if loc['district'] == selected_district])
        self.post.set(''); self.pincode.set('')
        state_found = next((loc['state'] for loc in self.locations_data if loc['district'] == selected_district), None)
        if state_found: self.state.set(state_found)

    def _save_data(self):
        if not self._validate_data(): return
        if self.edit_mode: self._update_existing_sale()
        else: self._insert_new_sale()

    def _update_existing_sale(self):
        receipt_no_to_update = self.form_no.get()
        total_received = self.total_received_amount.get()
        gpay_paid = self.gpay_amount.get()
        cash_paid = total_received - gpay_paid
        payment_details = {"date": self.date.get(), "paymentType": self.payment_type.get(), "Gpayamount": gpay_paid, "cashamount": cash_paid}
        
        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()
                if self.db_data.get('affect_capital'):
                    old_payment = json.loads(self.db_data.get('payment_details', '{}'))
                    old_cash = old_payment.get('cashamount', 0); old_gpay = old_payment.get('Gpayamount', 0)
                    if old_cash > 0: self._log_capital_transaction(conn, 'Debit', old_cash, f"REVERSAL for Edit Sale: {receipt_no_to_update}")
                    if old_gpay > 0: self._log_gpay_capital_transaction(conn, 'Debit', old_gpay, f"REVERSAL for Edit Sale (GPay): {receipt_no_to_update}")
                if cash_paid > 0: self._log_capital_transaction(conn, 'Credit', cash_paid, f"Item Sale (Cash) - UPDATED: {receipt_no_to_update}")
                if gpay_paid > 0: self._log_gpay_capital_transaction(conn, 'Credit', gpay_paid, f"Item Sale (GPay) - UPDATED: {receipt_no_to_update}")
                sql = f"""UPDATE {self.table_name} SET sale_date=?, name=?, father_name=?, address=?, District=?, StateName=?, Post=?, Pincode=?, phone=?, aadhaar=?, items=?, total_items=?, total_weight=?, sale_price=?, paper_charge=?, total_received_amount=?, payment_details=?, CusPhoto=?, ItemPhoto=?, updated_at=?, note=? WHERE receipt_no=?"""
                params = (self.date.get(), self.name.get(), self.father_name.get(), self.address_entry.get("1.0", "end-1c"), self.district.get(), self.state.get(), self.post.get(), self.pincode.get(), self.phone.get(), self.aadhaar.get(), json.dumps(self.item_list), self.total_items.get(), self.total_weight.get(), self.sale_price.get(), self.sale_charge.get(), total_received, json.dumps(payment_details), self.customer_photo_data, self.item_photo_data, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.note_entry.get("1.0", "end-1c"), receipt_no_to_update)
                cursor.execute(sql, params)
            self._save_to_csv(receipt_no_to_update)
            messagebox.showinfo("Success", f"Sale #{receipt_no_to_update} updated successfully!")
            self._search_and_load_sale()
        except Exception as e: messagebox.showerror("Database Error", f"An error occurred during update: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()
    
    def _insert_new_sale(self):
        receipt_no_to_save = self.form_no.get()
        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()
                cursor.execute(f"SELECT id FROM {self.table_name} WHERE receipt_no = ?", (receipt_no_to_save,))
                if cursor.fetchone():
                    messagebox.showerror("Error", f"Receipt number '{receipt_no_to_save}' already exists.")
                    return
                total_received = self.total_received_amount.get()
                gpay_paid = self.gpay_amount.get()
                cash_paid = total_received - gpay_paid
                payment_details = {"date": self.date.get(), "paymentType": self.payment_type.get(), "Gpayamount": gpay_paid, "cashamount": cash_paid}
                sql = f"""INSERT INTO {self.table_name} (receipt_no, sale_date, name, father_name, address, District, StateName, Post, Pincode, phone, aadhaar, items, total_items, total_weight, sale_price, paper_charge, total_received_amount, payment_details, CusPhoto, ItemPhoto, created_at, note, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
                params = (receipt_no_to_save, self.date.get(), self.name.get(), self.father_name.get(), self.address_entry.get("1.0", "end-1c"), self.district.get(), self.state.get(), self.post.get(), self.pincode.get(), self.phone.get(), self.aadhaar.get(), json.dumps(self.item_list), self.total_items.get(), self.total_weight.get(), self.sale_price.get(), self.sale_charge.get(), total_received, json.dumps(payment_details), self.customer_photo_data, self.item_photo_data, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.note_entry.get("1.0", "end-1c"), datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                cursor.execute(sql, params)
                if gpay_paid > 0: self._log_gpay_capital_transaction(conn, 'Credit', gpay_paid, f"Item Sale (GPay): {receipt_no_to_save}")
                if cash_paid > 0: self._log_capital_transaction(conn, 'Credit', cash_paid, f"Item Sale (Cash): {receipt_no_to_save}")
                config = self._load_config(self.config_key)
                if config:
                    _, series, num, _ = self._parse_form_no(receipt_no_to_save)
                    config["series_prefix"] = series
                    config["last_number"] = num
                    if num >= 10000:
                        config["series_prefix"] = self._increment_series(series)
                        config["last_number"] = 0
                    self._save_config(self.config_key, config, conn=conn)
            self._save_to_csv(receipt_no_to_save)
            messagebox.showinfo("Success", f"Sale #{receipt_no_to_save} saved successfully!")
            self._next_form()
        except sqlite3.IntegrityError: messagebox.showerror("Error", f"Receipt number '{receipt_no_to_save}' already exists.")
        except Exception as e: messagebox.showerror("Database Error", f"An error occurred: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()

    def _load_last_sale_rate(self):
        """Automatically sets sale_price to last available Gold/Silver sale rate."""
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            today = datetime.date.today().strftime("%Y-%m-%d")
            
            # Get the most recent sale rates before or on today
            cursor.execute("""
                SELECT rate_key, rate_value 
                FROM gold_rates
                WHERE rate_date = (
                    SELECT MAX(rate_date)
                    FROM gold_rates
                    WHERE rate_date <= ?
                )
            """, (today,))
            rates = dict(cursor.fetchall())
            conn.close()
    
            # Apply rates to sale_price based on sale type
            if self.sale_type.get() == "Gold":
                rate = rates.get("gold_sale_kdm", 0.0)
            else:
                rate = rates.get("silver_sale_925", 0.0)
            
            if rate > 0:
                self.sale_price.set(int(rate))
        except Exception as e:
            print(f"Error loading last sale rate: {e}")
    

    def _search_and_load_sale(self):
        receipt_no_to_search = self.form_no.get()
        if not receipt_no_to_search:
            messagebox.showwarning("Input Error", "Please enter a Receipt Number to search.")
            return
        conn = sqlite3.connect(styles.DB_PATH)
        conn.row_factory = sqlite3.Row
        data = conn.cursor().execute(f"SELECT * FROM {self.table_name} WHERE receipt_no = ?", (receipt_no_to_search,)).fetchone()
        conn.close()
        if data:
            self.db_data = dict(data)
            self.edit_mode = True
            self.save_button.config(text="Update (Ctrl+S)")
            self._populate_form_for_edit(self.db_data)
        else:
            messagebox.showinfo("Not Found", f"No sale found with Receipt No '{receipt_no_to_search}'.")
    
    def _populate_form_for_edit(self, data):
        self.date.set(data.get('sale_date', ''))
        self.name.set(data.get('name', '')); self.father_name.set(data.get('father_name', ''))
        self.address_entry.delete("1.0", tk.END); self.address_entry.insert("1.0", data.get('address', ''))
        self.district.set(data.get('District', '')); self.state.set(data.get('StateName', ''))
        self.post.set(data.get('Post', '')); self.pincode.set(data.get('Pincode', ''))
        self._on_district_change()
        self.phone.set(data.get('phone', '')); self.aadhaar.set(data.get('aadhaar', ''))
        self.note_entry.delete("1.0", tk.END); self.note_entry.insert("1.0", data.get('note', ''))
        try: self.item_list = json.loads(data.get('items', '[]'))
        except (json.JSONDecodeError, TypeError): self.item_list = []
        self._refresh_items_display()
        self.sale_price.set(data.get('sale_price', 0)); self.sale_charge.set(data.get('paper_charge', 0))
        try:
            payment_details = json.loads(data.get('payment_details', '{}'))
            self.payment_type.set(payment_details.get('paymentType', 'Cash'))
            self.gpay_amount.set(payment_details.get('Gpayamount', 0.0))
        except (json.JSONDecodeError, TypeError):
            self.payment_type.set('Cash'); self.gpay_amount.set(0.0)
        self.customer_photo_data = data.get('CusPhoto'); self.item_photo_data = data.get('ItemPhoto')
        self._update_photo_label(self.customer_photo_label, self.customer_photo_data, "customer")
        self._update_photo_label(self.item_photo_label, self.item_photo_data, "item")
        
    def _reset_form(self, get_new_number=True):
        self.edit_mode = False; self.db_data = {}
        self.save_button.config(text="Save (Ctrl+S)")
        if get_new_number: self.form_no.set(self._get_next_form_number())
        else: self.form_no.set("")
        self.date.set(datetime.date.today().strftime("%d/%m/%Y"))
        for var in [self.name, self.father_name, self.phone, self.aadhaar, self.item_name, self.post, self.pincode, self.state]: var.set("")
        self.district.set("திருச்சிராப்பள்ளி")
        for var_int in [self.sale_price, self.total_received_amount, self.total_items, self.sale_charge, self.qty, self.gpay_amount]:
            var_int.set(1 if var_int == self.qty else 0)
        self.payment_type.set("Cash")
        self.address_entry.delete("1.0", tk.END)
        self.note_entry.delete("1.0", tk.END)
        self.weight.set(0.0); self.total_weight.set("0.000")
        self.item_list.clear(); self._refresh_items_display()
        self.customer_photo_data = None; self.item_photo_data = None
        self._update_photo_label(self.customer_photo_label, None, "customer")
        self._update_photo_label(self.item_photo_label, None, "item")
        self._set_sale_type(self.sale_type.get())
        self.canvas.yview_moveto(0)
        self.name_entry.focus_set()
        
    def _confirm_suggestion(self):
        if not self.suggestion_listbox.curselection(): return
        selected_value = self.suggestion_listbox.get(self.suggestion_listbox.curselection())
        active_widget = self.active_entry_for_suggestion
        if active_widget == self.item_entry:
            full_text = self.item_entry.get(); cursor_pos = self.item_entry.index(tk.INSERT)
            start_index = full_text.rfind(' ', 0, cursor_pos) + 1
            end_index = full_text.find(' ', cursor_pos); end_index = end_index if end_index != -1 else len(full_text)
            self.item_entry.delete(start_index, end_index); self.item_entry.insert(start_index, selected_value + " ")
        elif isinstance(active_widget, tk.Entry):
            if active_widget == self.phone_entry: self.phone.set(selected_value); self.after(50, self._on_phone_change)
            elif active_widget == self.name_entry: self.name.set(selected_value)
            elif active_widget == self.father_name_entry: self.father_name.set(selected_value)
            elif active_widget == self.post_entry:
                location_info = next((loc for loc in self.locations_data if str(loc['post']) == str(selected_value)), None)
                if location_info:
                    self.post.set(location_info['post'])
                    self.pincode.set(location_info['pincode'])
                    self.state.set(location_info['state'])
                else: self.post.set(selected_value)
        elif isinstance(active_widget, tk.Text) and active_widget == self.address_entry:
            text_up_to_cursor = self.address_entry.get("insert linestart", "insert")
            match = re.search(r'(\S+)$', text_up_to_cursor)
            if match:
                start_index = f"{self.address_entry.index('insert').split('.')[0]}.{match.start(1)}"
                self.address_entry.delete(start_index, "insert"); self.address_entry.insert("insert", selected_value)
        self.suggestion_popup.withdraw()
        if active_widget == self.name_entry: self.father_name_entry.focus_set()
        elif active_widget == self.father_name_entry: self.phone_entry.focus_set()
        elif active_widget == self.phone_entry: self.aadhaar_entry.focus_set()
        elif active_widget == self.address_entry: self.note_entry.focus_set()
        elif active_widget == self.item_entry: self.purity_combobox.focus_set()
        else: active_widget.focus_set()

    def _generate_summary_report(self):
        from_date_str = self.summary_from_date.get()
        to_date_str = self.summary_to_date.get()
        try:
            from_sql_date = datetime.datetime.strptime(from_date_str, "%d/%m/%Y").strftime("%Y%m%d")
            to_sql_date = datetime.datetime.strptime(to_date_str, "%d/%m/%Y").strftime("%Y%m%d")
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            query = f"""SELECT receipt_no, name, father_name, phone, items, sale_price FROM {self.table_name} WHERE (substr(sale_date, 7, 4) || substr(sale_date, 4, 2) || substr(sale_date, 1, 2)) BETWEEN ? AND ? ORDER BY id"""
            cursor.execute(query, (from_sql_date, to_sql_date))
            results = cursor.fetchall(); conn.close()
            if not results:
                messagebox.showinfo("No Data", "No sales records found in the selected date range.")
                return
            html_content = self._generate_summary_html(results, from_date_str, to_date_str)
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html_content)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except (sqlite3.Error, ValueError) as e:
            messagebox.showerror("Error", f"Could not generate summary: {e}")

    def _generate_summary_html(self, data, from_date, to_date):
        rows_html = ""
        for row in data:
            try:
                items_list = json.loads(row['items'] or '[]')
                item_names = ', '.join([item['name'] for item in items_list])
            except (json.JSONDecodeError, TypeError): item_names = "Error parsing items"
            rows_html += f"""<tr><td>{row['receipt_no']}</td><td>{row['name']}</td><td>{row['father_name']}</td><td>{row['phone']}</td><td>{item_names}</td><td class="amount">₹ {row['sale_price']:,.2f}</td></tr>"""
        html = f"""<!DOCTYPE html><html><head><title>Sales Summary</title><style>body {{ font-family: Arial, sans-serif; font-size: 10pt; }} .header {{ text-align: center; margin-bottom: 20px; }} table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }} th, td {{ border: 1px solid #ccc; text-align: left; padding: 6px; }} thead {{ background-color: #e8e8e8; }} .amount {{ text-align: right; }}</style></head><body><div class="header"><h1>Sales Summary Report</h1><p>Period: {from_date} to {to_date}</p></div><table><thead><tr><th>Receipt No</th><th>Name</th><th>Father's Name</th><th>Phone</th><th>Items</th><th class="amount">Sale Amount</th></tr></thead><tbody>{rows_html}</tbody></table></body></html>"""
        return html

    def _set_sale_type(self, sale_type_str):
        self.sale_type.set(sale_type_str)
        if sale_type_str == "Gold":
            self.gold_button.config(relief="sunken", bg=styles.COLOR_ACCENT_BLUE, fg="white")
            self.silver_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
            self.title_label.config(text="Gold Sale", fg="#DAA520")
            self.items_frame.config(text="Gold Items For Sale")
            self.purity_combobox['values'] = ["KDM", "NON-KDM", "24K", "22K", "18K", "Below 18K"]
            self.purity.set("KDM")
        else:
            self.silver_button.config(relief="sunken", bg=styles.COLOR_ACCENT_GRAY, fg="white")
            self.gold_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
            self.title_label.config(text="Silver Sale", fg="#7f8c8d")
            self.items_frame.config(text="Silver Items For Sale")
            self.purity_combobox['values'] = ["99.9%", "92.5%", "Below 92.5%"]
            self.purity.set("92.5%")
        self._calculate_sale_price()

    def _add_item(self):
        name, purity, qty, weight = self.item_name.get(), self.purity.get(), self.qty.get(), self.weight.get()
        if not name or qty <= 0 or weight <= 0: messagebox.showerror("Error", "Please enter valid item name, quantity, and weight."); return
        self.item_list.append({"name": name, "purity": purity, "qty": qty, "weight": f"{weight:.3f}"})
        self._refresh_items_display(); self._calculate_sale_price()
        self.item_name.set(""); self.qty.set(1); self.weight.set(0.0)
        self.item_entry.focus_set()

    def _delete_item(self):
        selected_items = self.items_tree.selection()
        if not selected_items: messagebox.showwarning("No Selection", "Please select an item to delete."); return
        indices_to_delete = sorted([int(self.items_tree.item(item_id, 'values')[0]) - 1 for item_id in selected_items], reverse=True)
        for index in indices_to_delete:
            if 0 <= index < len(self.item_list): del self.item_list[index]
        self._refresh_items_display(); self._calculate_sale_price()

    def _calculate_sale_price(self, *args):
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        total_value, rates, sale_type = 0.0, {}, self.sale_type.get()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                rate_keys = ('gold_sale_kdm', 'gold_sale_non_kdm') if sale_type == "Gold" else ('silver_sale_925', 'silver_sale_below_925')
                purity_map = {'KDM': 'gold_sale_kdm', 'NON-KDM': 'gold_sale_non_kdm'} if sale_type == "Gold" else {'92.5%': 'silver_sale_925', 'Below 92.5%': 'silver_sale_below_925'}
                warning_msg = f"Today's {sale_type.upper()} SALE rates are not set. Please set them from the dashboard."
                placeholders = ','.join('?' * len(rate_keys))
                cursor.execute(f"SELECT rate_key, rate_value FROM gold_rates WHERE rate_date = ? AND rate_key IN ({placeholders})", (today_str,) + rate_keys)
                for key, value in cursor.fetchall(): rates[key] = value
            if len(rates) < len(rate_keys):
                messagebox.showwarning("Rates Not Set", warning_msg)
                self.sale_price.set(0); return
            for item in self.item_list:
                weight, purity, rate_key = float(item.get('weight', 0.0)), item.get('purity'), purity_map.get(item.get('purity'))
                if rate_key: total_value += weight * rates.get(rate_key, 0.0)
            self.sale_price.set(round(total_value))
        except (sqlite3.Error, ValueError) as e:
            messagebox.showerror("Calculation Error", f"Could not auto-calculate sale price: {e}")
            self.sale_price.set(0)

    def _calculate_total(self, *args):
        try: self.total_received_amount.set(self.sale_price.get() + self.sale_charge.get())
        except (tk.TclError, ValueError): self.total_received_amount.set(0)

    def _update_cash_received_amount(self, *args):
        try:
            self.cash_received_amount.set(f"₹ {self.total_received_amount.get() - self.gpay_amount.get():,.2f}")
        except (tk.TclError, ValueError): self.cash_received_amount.set("₹ 0.00")

    def _validate_data(self):
        if not all(s.strip() for s in [self.name.get(), self.father_name.get(), self.address_entry.get("1.0", "end-1c")]):
            messagebox.showerror("Validation Error", "Name, Father's/Husband's Name, and Address are compulsory fields.")
            return False
        if not self.item_list:
            messagebox.showerror("Validation Error", "At least one item must be added to the sale.")
            return False
        if self.sale_price.get() <= 0:
            messagebox.showerror("Validation Error", "Sale Price must be greater than zero. Check item weights and daily rates.")
            return False
        if self.gpay_amount.get() > self.total_received_amount.get():
            messagebox.showerror("Validation Error", "GPay amount cannot be greater than the Total Received Amount.")
            return False
        return True

    def _refresh_items_display(self):
        for i in self.items_tree.get_children(): self.items_tree.delete(i)
        total_qty, total_w = 0, 0.0
        for i, item in enumerate(self.item_list):
            self.items_tree.insert("", "end", values=(f"{i+1}", item['name'], item['purity'], item['qty'], item['weight']))
            total_qty += int(item['qty']); total_w += float(item['weight'])
        self.total_items.set(total_qty); self.total_weight.set(f"{total_w:.3f}")

    def _log_capital_transaction(self, conn, t_type, amount, description):
        cursor = conn.cursor()
        current_date, current_time = self.date.get(), datetime.datetime.now().strftime("%H:%M:%S")
        cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))
        cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))

    def _log_gpay_capital_transaction(self, conn, t_type, amount, description):
        cursor = conn.cursor()
        current_date, current_time = self.date.get(), datetime.datetime.now().strftime("%H:%M:%S")
        daily_log_type = 'Incoming' if t_type == 'Credit' else 'Outgoing'
        cursor.execute("INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, daily_log_type, amount, description))
        cursor.execute("INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))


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

    def _save_config(self, key, data_to_save, conn=None):
        """
        Saves configuration to BOTH the SQLite database and the JSON file.
        Accepts an optional connection object to avoid new connections.
        """
        
        # --- Internal function to perform the database save ---
        def save_to_db(cursor_or_conn):
            cursor_or_conn.execute(
                "INSERT OR REPLACE INTO app_config (config_key, series_prefix, last_number) VALUES (?, ?, ?)",
                (key, data_to_save["series_prefix"], data_to_save["last_number"])
            )

        try:
            # 1. Save to DB
            if conn:
                # Use the existing connection passed as an argument
                save_to_db(conn)
            else:
                # Create a new connection (for setup or other standalone calls)
                with sqlite3.connect(styles.DB_PATH) as new_conn:
                    save_to_db(new_conn)
                    
        except sqlite3.Error as e:
            messagebox.showerror("DB Save Error", f"Failed to save configuration to database for {key}: {e}")

        # 2. Save to JSON file (always attempt this)
        self._save_config_to_json(key, data_to_save)

    def _save_config_to_json(self, key, data_to_save):
        """Helper function to only handle writing to the JSON file."""
        full_config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    full_config = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        full_config[key] = data_to_save

        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(full_config, f, indent=4)
            return True
        except IOError:
            messagebox.showerror("Config Save Error", f"Could not save configuration to JSON file for {key}.")
            return False

    def _increment_series(self, series_str):
        prefix, suffix, start_idx, end_idx = "", "", -1, -1
        for i, char in enumerate(series_str):
            if char.isalpha():
                if start_idx == -1: start_idx = i
                end_idx = i
        if start_idx == -1: return series_str
        prefix, letters, suffix = series_str[:start_idx], series_str[start_idx:end_idx+1], series_str[end_idx+1:]
        chars = list(letters)
        for i in range(len(chars) - 1, -1, -1):
            if chars[i] < 'Z':
                chars[i] = chr(ord(chars[i]) + 1)
                return f"{prefix}{''.join(chars)}{suffix}"
            else: chars[i] = 'A'
        return f"{prefix}{'A' + ''.join(chars)}{suffix}"
    
    def _perform_first_time_setup(self, key, title):
        prefix_example = f"{self.form_prefix}-A-00001"
        prompt_message = f"This is the first time you are using the sale module.\nPlease enter the starting Receipt Number (e.g., {prefix_example}):"
        while True:
            start_form_no = simpledialog.askstring(title, prompt_message, parent=self)
            if start_form_no is None: return False
            loan_prefix, series, num, _ = self._parse_form_no(start_form_no)
            if loan_prefix and series and num is not None:
                self._save_config(key, { "series_prefix": series, "last_number": num - 1 })
                return True
            else: messagebox.showerror("Invalid Format", f"Please use the format {self.form_prefix}-A-00001.")

    def _parse_form_no(self, form_no_str):
        if not form_no_str: return None, self.series_prefix, 0, 5
        match = re.match(r'^([A-Z]+)(-[A-Z]+-)(\d+)$', form_no_str, re.IGNORECASE)
        if match:
            loan_prefix, series_prefix, num_str = match.group(1).upper(), match.group(2), match.group(3)
            return loan_prefix, series_prefix, int(num_str), len(num_str)
        return None, self.series_prefix, 0, 5
    
    def _get_next_form_number(self):
        config = self._load_config(self.config_key)
        if not config:
            # --- MODIFIED ERROR MESSAGE to reflect dual failure ---
            messagebox.showerror("Error", f"Configuration for '{self.config_key}' is missing in both database and file. Please run setup.") 
            return "CONFIG-ERROR"
        last_num, series = config.get("last_number", 0), config.get("series_prefix", "-A-")
        next_num = last_num + 1
        if next_num > 10000:
            series, next_num = self._increment_series(series), 1
        return f"{self.form_prefix}{series}{str(next_num).zfill(5)}"
        
    def _load_helper_data(self):
        self.gold_item_list, self.silver_item_list, self.customer_names_list, self.relation_names_list, self.phone_numbers_list, self.street_names_list = [], [], [], [], [], []
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM item_name WHERE item_type = 'Gold' ORDER BY name")
                self.gold_item_list = [row[0] for row in cursor.fetchall()]
                cursor.execute("SELECT name FROM item_name WHERE item_type = 'Silver' ORDER BY name")
                self.silver_item_list = [row[0] for row in cursor.fetchall()]
                cursor.execute("SELECT street_name FROM address ORDER BY street_name")
                self.street_names_list = [row[0] for row in cursor.fetchall()]
                all_names, all_relations, all_phones = set(), set(), set()
                for table in self.all_customer_tables:
                    try:
                        cursor.execute(f"SELECT DISTINCT name FROM {table} WHERE name IS NOT NULL AND name != ''")
                        all_names.update(row[0] for row in cursor.fetchall())
                        cursor.execute(f"SELECT DISTINCT father_name FROM {table} WHERE father_name IS NOT NULL AND father_name != ''")
                        all_relations.update(row[0] for row in cursor.fetchall())
                        cursor.execute(f"SELECT DISTINCT phone FROM {table} WHERE phone IS NOT NULL AND phone != ''")
                        all_phones.update(row[0] for row in cursor.fetchall())
                    except sqlite3.OperationalError: pass
                self.customer_names_list = sorted(list(all_names))
                self.relation_names_list = sorted(list(all_relations))
                self.phone_numbers_list = sorted(list(all_phones))
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Could not load helper data: {e}")

    def _is_form_dirty(self):
        if self.edit_mode: return False
        return bool(self.name.get() or self.father_name.get() or self.address_entry.get("1.0", "end-1c").strip() or self.item_list)

    def _next_form(self):
        if self._is_form_dirty():
            response = messagebox.askyesnocancel("Unsaved Changes", "The current form has unsaved data. Do you want to save it before proceeding?")
            if response is True: 
                if self._validate_data(): self._save_data()
                return 
            elif response is None: return
        self._reset_form(True)
    
    def _update_payment_fields(self, *args):
        
        # --- DEFINE YOUR COLORS HERE ---
        
        # Color for the button when it is SELECTED
        SELECTED_BG_COLOR = "#43B736"  # A green color
        SELECTED_FG_COLOR = "black"

        # Color for the button when it is UNSELECTED
        UNSELECTED_BG_COLOR = "#B50D0D" # A light gray color
        UNSELECTED_FG_COLOR = "black"
        
        # --- END OF COLOR DEFINITIONS ---
        
        if self.payment_type.get() == "GPay":
            self.gpay_amount_entry.config(state="normal")
            self.gpay_amount_entry.focus_set()

            # --- Configure Cash Button (Unselected) ---
            self.cash_payment_button.config(
                relief="raised", 
                bg=UNSELECTED_BG_COLOR, 
                fg=UNSELECTED_FG_COLOR,
                selectcolor=UNSELECTED_BG_COLOR  # Force selected background
            )
            
            # --- Configure GPay Button (Selected) ---
            self.gpay_payment_button.config(
                relief="sunken", 
                bg=SELECTED_BG_COLOR, 
                fg=SELECTED_FG_COLOR,
                selectcolor=SELECTED_BG_COLOR  # Force selected background
            )
        else: # Cash
            self.gpay_amount.set(0.0)
            self.gpay_amount_entry.config(state="disabled")
            
            # --- Configure Cash Button (Selected) ---
            self.cash_payment_button.config(
                relief="sunken", 
                bg=SELECTED_BG_COLOR, 
                fg=SELECTED_FG_COLOR,
                selectcolor=SELECTED_BG_COLOR  # Force selected background
            )
            
            # --- Configure GPay Button (Unselected) ---
            self.gpay_payment_button.config(
                relief="raised", 
                bg=UNSELECTED_BG_COLOR, 
                fg=UNSELECTED_FG_COLOR,
                selectcolor=UNSELECTED_BG_COLOR  # Force selected background
            )
    
    def _save_to_csv(self, form_no):
        csv_path = os.path.join("CSV", self.csv_folder, "records.csv")
        try:
            # --- MODIFICATION START: Use a large, fixed number instead of sys.maxsize ---
            csv.field_size_limit(1000000000)
            # --- MODIFICATION END ---

            os.makedirs(os.path.dirname(csv_path), exist_ok=True)
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            result = conn.cursor().execute(f"SELECT * FROM {self.table_name} WHERE receipt_no = ?", (form_no,)).fetchone()
            if not result: return
            row_dict = dict(result)
            
            file_exists = os.path.isfile(csv_path)
            header = list(row_dict.keys())
            if not file_exists:
                with open(csv_path, 'w', newline='', encoding='utf-8-sig') as file: csv.writer(file).writerow(header)
            with open(csv_path, 'r+', newline='', encoding='utf-8-sig') as file:
                reader = csv.reader(file)
                all_rows = list(reader)
                header_from_file = all_rows[0] if all_rows else header
                form_no_index = header_from_file.index('receipt_no')
                new_row = [row_dict.get(h, '') for h in header_from_file]
                found = any(i > 0 and row[form_no_index] == form_no and (all_rows.__setitem__(i, new_row) or True) for i, row in enumerate(all_rows))
                if not found: all_rows.append(new_row)
                file.seek(0); file.truncate()
                csv.writer(file).writerows(all_rows)
        except Exception as e: messagebox.showwarning("CSV Warning", f"Could not save to CSV file: {e}")
        finally:
            if 'conn' in locals() and conn: conn.close()
            csv.field_size_limit(131072)
    
    def _create_suggestion_popup(self):
        self.suggestion_popup = tk.Toplevel(self)
        self.suggestion_popup.wm_overrideredirect(True)
        self.suggestion_listbox = tk.Listbox(self.suggestion_popup, font=("Arial", 11), relief=tk.SOLID, borderwidth=1)
        self.suggestion_listbox.pack(fill=tk.BOTH, expand=True)
        self.suggestion_popup.withdraw()
        self.suggestion_listbox.bind("<ButtonRelease-1>", self._on_suggestion_select)
        self.suggestion_listbox.bind("<FocusIn>", self._cancel_hide_popup)
        self.suggestion_listbox.bind("<FocusOut>", self._hide_suggestion_popup)
        self.active_entry_for_suggestion = None

    def _on_suggestion_select(self, event): self._confirm_suggestion()
    def _handle_arrow_down(self, event): listbox = self.suggestion_listbox; cur = listbox.curselection(); next_idx = (cur[0] + 1) % listbox.size() if cur else 0; listbox.selection_clear(0, tk.END); listbox.selection_set(next_idx); listbox.activate(next_idx); listbox.see(next_idx); return "break"
    def _handle_arrow_up(self, event): listbox = self.suggestion_listbox; cur = listbox.curselection(); next_idx = (cur[0] - 1) % listbox.size() if cur else listbox.size() - 1; listbox.selection_clear(0, tk.END); listbox.selection_set(next_idx); listbox.activate(next_idx); listbox.see(next_idx); return "break"
    def _handle_enter_key(self, event):
        if self.suggestion_popup.winfo_viewable(): self._confirm_suggestion(); return "break"
        if event.widget == self.phone_entry: self._on_phone_change()

    def _cancel_hide_popup(self, event=None):
        if self._hide_id: self.after_cancel(self._hide_id); self._hide_id = None
    def _hide_suggestion_popup(self, event=None):
        if self.suggestion_popup.winfo_viewable(): self._hide_id = self.after(150, self.suggestion_popup.withdraw)
    def _validate_digit_input(self, P, max_len): return P == "" or (P.isdigit() and len(P) <= int(max_len))
    
    def _on_phone_change(self):
        phone_no = self.phone.get()
        if len(phone_no) == 10:
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.row_factory = sqlite3.Row; cursor = conn.cursor()
                    for table in self.all_customer_tables:
                        cursor.execute(f"SELECT * FROM {table} WHERE phone = ? ORDER BY id DESC LIMIT 1", (phone_no,))
                        data = cursor.fetchone()
                        if data:
                            self.name.set(data['name'] or ''); self.father_name.set(data['father_name'] or '')
                            self.address_entry.delete("1.0", tk.END); self.address_entry.insert("1.0", data['address'] or '')
                            self.aadhaar.set(data['aadhaar'] or '')
                            try: self.district.set(data['District'])
                            except KeyError: self.district.set('திருச்சிராப்பள்ளி')
                            try: self.post.set(data['Post'])
                            except KeyError: self.post.set('')
                            try: self.pincode.set(data['Pincode'])
                            except KeyError: self.pincode.set('')
                            self._on_district_change(); return 
            except sqlite3.Error as e:
                messagebox.showwarning("Database Search Warning", f"Could not search for phone number: {e}")

    def _capture_photo(self, photo_type):
        if not cv2: messagebox.showerror("Error", "OpenCV (cv2) library is not installed."); return
        cameras = self._get_available_cameras()
        if not cameras: messagebox.showerror("Camera Error", "No cameras found."); return
        if len(cameras) == 1: self._open_capture_window(cameras[0], photo_type)
        else: self._show_camera_selection_dialog(cameras, photo_type)
    
    def _get_available_cameras(self):
        available_cameras = []
        for i in range(5):
            cap = None
            try:
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if cap and cap.isOpened(): available_cameras.append(i); cap.release()
                else:
                    if cap: cap.release()
            except Exception:
                if cap: cap.release()
        return available_cameras

    def _show_camera_selection_dialog(self, cameras, photo_type):
        dialog = tk.Toplevel(self); dialog.title("Select Camera"); dialog.transient(self); dialog.grab_set(); dialog.geometry("300x150")
        tk.Label(dialog, text="Please select a camera:", pady=10, font=("Arial", 11)).pack()
        cam_var = tk.StringVar(value=f"Camera {cameras[0]}")
        ttk.Combobox(dialog, textvariable=cam_var, state="readonly", values=[f"Camera {i}" for i in cameras], font=("Arial", 10)).pack(pady=5, padx=20, fill="x")
        def on_select():
            try:
                selected_index = int(cam_var.get().split()[-1])
                dialog.destroy(); self._open_capture_window(selected_index, photo_type)
            except (IndexError, ValueError): messagebox.showwarning("Selection Error", "Invalid camera selected.", parent=dialog)
        btn_frame = tk.Frame(dialog); btn_frame.pack(pady=15)
        ttk.Button(btn_frame, text="Start Camera", command=on_select).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=10)
        dialog.wait_window()

    def _open_capture_window(self, camera_index, photo_type):
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened(): messagebox.showerror("Camera Error", f"Could not open Camera {camera_index}."); return
        
        # Request full HD resolution (1920x1080)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

        win = tk.Toplevel(self); win.title(f"Capture - (SPACE to capture, ESC to close)")
        label = tk.Label(win); label.pack()
        captured_image = None
        
        def update_frame():
            nonlocal captured_image; ret, frame = cap.read()
            if ret:
                captured_image = frame

                resized_preview = cv2.resize(frame, (800, 450))
                img = cv2.cvtColor(resized_preview, cv2.COLOR_BGR2RGB)
                img_pil = Image.fromarray(img)
                img_tk = ImageTk.PhotoImage(image=img_pil)

                label.imgtk = img_tk; label.configure(image=img_tk)
                label.after(10, update_frame)
            else: cap.release(); win.destroy()

        def on_key(event):
            if event.keysym == 'space' and captured_image is not None:
                resized_for_saving = cv2.resize(captured_image, (1280, 720))
                
                # --- MODIFICATION START: Lowered JPEG quality to 80 for better compression ---
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                _, img_encoded = cv2.imencode('.jpg', resized_for_saving, encode_param)
                # --- MODIFICATION END ---
                
                photo_binary = img_encoded.tobytes()
                if photo_type == "customer": self.customer_photo_data, lbl, desc = photo_binary, self.customer_photo_label, "Customer"
                else: self.item_photo_data, lbl, desc = photo_binary, self.item_photo_label, "Item"
                self._update_photo_label(lbl, photo_binary, desc)
                cap.release(); win.destroy()
            elif event.keysym == 'Escape': cap.release(); win.destroy()
            
        win.bind("<Key>", on_key); win.protocol("WM_DELETE_WINDOW", lambda: (cap.release(), win.destroy()))
        update_frame(); win.grab_set()

    def _update_photo_label(self, label, photo_data, photo_type):
        default_text = f"{photo_type.capitalize()} Photo\n(Click to Capture)"
        try:
            if photo_data:
                img = Image.open(io.BytesIO(photo_data)).resize((200, 150), Image.Resampling.LANCZOS)
                img_tk = ImageTk.PhotoImage(img)
                label.config(image=img_tk, text=""); label.image = img_tk
            else:
                label.config(image=self.placeholder_photo, text=default_text); label.image = self.placeholder_photo
        except:
            label.config(image=self.placeholder_photo, text=f"Error displaying\n{photo_type} photo"); label.image = self.placeholder_photo
    
    def _load_location_data(self):
        self.locations_data, self.district_list = [], []
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT OfficeName, Pincode, District, StateName FROM post_insert ORDER BY OfficeName")
                rows = cursor.fetchall()
                self.locations_data = [{'post': r[0], 'pincode': r[1], 'district': r[2], 'state': r[3]} for r in rows]
                if self.locations_data: self.district_list = sorted(list(set(loc['district'] for loc in self.locations_data)))
        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Could not load location data: {e}")