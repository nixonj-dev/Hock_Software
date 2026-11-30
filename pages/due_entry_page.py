# File: pages/due_entry_page.py

import math
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
import json
import os
import csv
from calendar import monthrange
import traceback
from PIL import Image, ImageTk
import io
import app_styles as styles
import sys

BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

class DueEntryPage(tk.Frame):
    def __init__(self, parent, form_no=None):
        super().__init__(parent, bg="#e6edee")
        self.parent = parent
        
        self.db_data = {}
        self.edit_mode = tk.BooleanVar(value=False)
        self.existing_due_details = []
        self.new_due_details = []

        self.loan_type = tk.StringVar(value="Gold")
        self.table_name = None 
        self.csv_folder = None
        self.interest_rate = 0.0175

        self._initialize_variables()
        self._create_widgets()
        
        self._set_loan_type("Gold")
        
        self._bind_mousewheel_to_children(self)

        self.bind_all("<Control-D>", lambda e: self._set_loan_type("Gold"))
        self.bind_all("<Control-F>", lambda e: self._set_loan_type("Silver"))
        self.bind_all("<Control-Z>", self._handle_update_shortcut)
        # --- FIX: Bind Ctrl+X to Add Due Transaction ---
        self.bind_all("<Control-x>", lambda e: self._add_due_detail())
        self.bind_all("<Control-X>", lambda e: self._add_due_detail())
        self.bind_all("<Up>", self._scroll_up)
        self.bind_all("<Down>", self._scroll_down)

        if form_no:
            form_prefix = form_no.upper().split('-')[0]
            if form_prefix in ("SL", "BS", "BXS"):
                self._set_loan_type("Silver")
            else:
                self._set_loan_type("Gold")
                
            self.search_form_no.set(form_no)
            self._fetch_loan_data()

    def _load_loan_settings(self):
        default_settings = {
            "due_gold_normal_rate": 1.75, "due_gold_penalty_rate": 2.0,
            "due_silver_normal_rate": 3.0, "due_silver_penalty_rate": 3.5,
            "due_penalty_threshold_months": 18
        }
        self.full_global_settings = {}
        try:
            import sqlite3, json
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='global_settings'")
                if cursor.fetchone():
                    cursor.execute("SELECT setting_key, setting_value FROM global_settings")
                    for key, val in cursor.fetchall():
                        try:
                            self.full_global_settings[key] = json.loads(val)
                        except:
                            pass
            db_settings = self.full_global_settings.get("loan_due_settings")
            if isinstance(db_settings, dict):
                default_settings.update(db_settings)
        except Exception:
            pass

        self.loan_settings = default_settings
        return default_settings

    def _save_loan_settings(self, settings):
        import sqlite3, json
        self.loan_settings = settings
        self.full_global_settings["loan_due_settings"] = settings
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", 
                               ("loan_due_settings", json.dumps(settings)))
                conn.commit()
        except Exception:
            pass
        
        try:
            full_config = {}
            if os.path.exists('config.json'):
                with open('config.json', 'r') as f:
                    full_config = json.load(f)
            full_config["loan_due_settings"] = settings
            with open('config.json', 'w') as f:
                json.dump(full_config, f, indent=4)
            messagebox.showinfo("Success", "Due Settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")

    def _save_loan_settings(self, settings):
        """Saves customized percentages and thresholds to config.json."""
        full_config = {}
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    full_config = json.load(f)
        except Exception:
            pass
        
        full_config["loan_due_settings"] = settings
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(full_config, f, indent=4)
            self.loan_settings = settings
            messagebox.showinfo("Success", "Due Settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")

    def _on_mousewheel(self, event):
        if isinstance(event.widget, (tk.Text, ttk.Treeview)):
            return

        if sys.platform.startswith('linux'):
            if event.num == 4:
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.canvas.yview_scroll(1, "units")
        else: 
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _scroll_up(self, event):
        try:
            focused_widget = self.focus_get()
            if isinstance(focused_widget, (tk.Text, tk.Listbox, ttk.Treeview, ttk.Combobox)):
                return 
        except KeyError:
            return

        if hasattr(self, 'suggestion_popup') and self.suggestion_popup.winfo_viewable():
            return

        self.canvas.yview_scroll(-8, "units")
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

        self.canvas.yview_scroll(8, "units")
        return "break"

    def _bind_mousewheel_to_children(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel) 
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel_to_children(child)

    def _initialize_variables(self):
        self._load_loan_settings()
        # --- NEW: Initialize read-only Card Status ---
        self.card_given = tk.BooleanVar(value=True)

        self.search_form_no = tk.StringVar()
        
        self.loan_status = tk.StringVar()
        self.closing_date_display = tk.StringVar()
        
        self.loan_date = tk.StringVar()
        self.due_date = tk.StringVar()
        self.name = tk.StringVar()
        self.father_name = tk.StringVar()
        self.phone = tk.StringVar()
        self.pincode = tk.StringVar()
        self.post = tk.StringVar()
        self.aadhaar = tk.StringVar()
        
        self.total_items = tk.IntVar(value=0)
        self.one_month_interest = tk.IntVar(value=0)
        self.total_weight = tk.DoubleVar(value=0.0)
        self.original_amount = tk.IntVar(value=0)
        self.present_amount = tk.IntVar(value=0)
        self.value_amount = tk.IntVar(value=0)
        self.total_month_display = tk.StringVar(value="0")
        self.total_interest = tk.IntVar(value=0)
        
        # Due Entry Variables
        self.due_status = tk.StringVar(value="Due")
        self.due_no_month = tk.DoubleVar(value=0.0)
        self.due_amount_of_month = tk.IntVar(value=0)
        self.due_reduced_amount = tk.IntVar(value=0)
        self.due_extra_amount = tk.IntVar(value=0)
        self.due_extra_interest = tk.IntVar(value=0)
        self.due_total_interest = tk.IntVar(value=0)
        self.due_remaining_months = tk.StringVar(value="0")
        self.due_updated_original_amount = tk.IntVar(value=0)
        self.due_new_due_date = tk.StringVar()
        self.due_total_in = tk.IntVar(value=0)
        self.due_total_out = tk.IntVar(value=0)
        
        # Payment Variables
        self.due_payment_type = tk.StringVar(value="Cash")
        self.due_gpay_amount = tk.DoubleVar(value=0.0)
        self.due_cash_amount_display = tk.StringVar(value="₹ 0.00")
        
        self.customer_photo_data = None
        self.item_photo_data = None
        
        # Add traces
        self.due_no_month.trace_add("write", self._calculate_amount_of_month)
        self.due_extra_amount.trace_add("write", self._calculate_extra_interest)
        self.due_status.trace_add("write", self._on_status_selected)
        self.due_reduced_amount.trace_add("write", self._calculate_due_entry)
        self.due_amount_of_month.trace_add("write", self._calculate_due_entry)
        self.due_extra_interest.trace_add("write", self._calculate_due_entry)
        self.due_gpay_amount.trace_add("write", self._update_cash_display)
        self.due_total_in.trace_add("write", self._update_cash_display)
        self.due_total_out.trace_add("write", self._update_cash_display)

    def _open_settings_dialog(self):
        settings_win = tk.Toplevel(self)
        settings_win.title("Due Settings (Read-Only)")
        settings_win.geometry("600x450")
        settings_win.transient(self)
        settings_win.grab_set()

        tk.Label(settings_win, text="ℹ️ Settings are Read-Only here. Modify them in the Main Settings Page.", fg="blue", font=("Arial", 10, "italic")).pack(pady=5)

        notebook = ttk.Notebook(settings_win)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        gold_frame = ttk.Frame(notebook)
        silver_frame = ttk.Frame(notebook)
        general_frame = ttk.Frame(notebook)
        history_frame = ttk.Frame(notebook)

        notebook.add(gold_frame, text="🪙 Gold Rates")
        notebook.add(silver_frame, text="🥈 Silver Rates")
        notebook.add(general_frame, text="⚙️ Rules")
        notebook.add(history_frame, text="🕰️ History")

        # Determine prefix based on the loaded table
        pfx = "regular"
        if getattr(self, 'table_name', None) in ["BigLoanGold", "BigLoanSilver", "big_loan_gold", "big_loan_silver"]: pfx = "big"
        elif getattr(self, 'table_name', None) in ["BoxLoanGold", "BoxLoanSilver", "box_loan_gold", "box_loan_silver"]: pfx = "box"

        def get_setting(key, fallback):
            val = self.loan_settings.get(f"{pfx}_{key}")
            if val is None and pfx == "regular": val = self.loan_settings.get(key)
            return val if val is not None else fallback

        # Configuration Variables
        g_n_var = tk.DoubleVar(value=get_setting("due_gold_normal_rate", 1.75))
        g_p_var = tk.DoubleVar(value=get_setting("due_gold_penalty_rate", 2.0))
        s_n_var = tk.DoubleVar(value=get_setting("due_silver_normal_rate", 3.0))
        s_p_var = tk.DoubleVar(value=get_setting("due_silver_penalty_rate", 3.5))
        thresh_var = tk.IntVar(value=get_setting("due_penalty_threshold_months", 18))

        def create_readonly_field(parent, label, var, row):
            tk.Label(parent, text=label, font=("Arial", 11)).grid(row=row, column=0, sticky="w", pady=15, padx=15)
            tk.Entry(parent, textvariable=var, font=("Arial", 11, "bold"), width=15, state="readonly").grid(row=row, column=1, pady=15, padx=15)

        create_readonly_field(gold_frame, "Normal Interest Rate (%):", g_n_var, 0)
        create_readonly_field(gold_frame, "Penalty/Overdue Rate (%):", g_p_var, 1)
        create_readonly_field(silver_frame, "Normal Interest Rate (%):", s_n_var, 0)
        create_readonly_field(silver_frame, "Penalty/Overdue Rate (%):", s_p_var, 1)
        create_readonly_field(general_frame, "Penalty Threshold (Months):", thresh_var, 0)

        # --- BUILD HISTORY TAB ---
        tree = ttk.Treeview(history_frame, columns=("Date", "Gold", "Silver"), show="headings", height=10)
        tree.heading("Date", text="Effective Date")
        tree.heading("Gold", text="Gold (Norm / Pen)")
        tree.heading("Silver", text="Silver (Norm / Pen)")
        tree.column("Date", width=120, anchor="center")
        tree.column("Gold", width=160, anchor="center")
        tree.column("Silver", width=160, anchor="center")
        
        scr = ttk.Scrollbar(history_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scr.set)
        tree.pack(side="left", fill="both", expand=True)
        scr.pack(side="right", fill="y")

        try:
            import sqlite3, json, datetime
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT effective_date, due_settings FROM settings_history ORDER BY effective_date DESC")
                for row in cursor.fetchall():
                    eff_date = row[0]
                    try:
                        disp_date = datetime.datetime.strptime(eff_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except Exception:
                        disp_date = eff_date
                    st = json.loads(row[1]) if row[1] else {}
                    
                    def get_hist(key, fallback='-'):
                        val = st.get(f"{pfx}_{key}")
                        if val is None and pfx == "regular": val = st.get(key)
                        return val if val is not None else fallback

                    g_str = f"{get_hist('due_gold_normal_rate')}% / {get_hist('due_gold_penalty_rate')}%"
                    s_str = f"{get_hist('due_silver_normal_rate')}% / {get_hist('due_silver_penalty_rate')}%"
                    tree.insert("", "end", values=(disp_date, g_str, s_str))
        except Exception:
            pass

        btn_frame = tk.Frame(settings_win)
        btn_frame.pack(fill="x", pady=10)
        tk.Button(btn_frame, text="Close Window", font=("Arial", 12, "bold"), bg="gray", fg="white", command=settings_win.destroy, width=20, pady=5).pack()

    def _create_widgets(self):
        self.canvas = tk.Canvas(self, bg="#e6edee", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        scrollable_frame = tk.Frame(self.canvas, bg="#e6edee")
        canvas_window = self.canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(canvas_window, width=e.width))
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.placeholder_image = Image.new('RGB', (150, 112), '#FFFFFF')
        self.placeholder_photo = ImageTk.PhotoImage(self.placeholder_image)

        type_lf = tk.LabelFrame(scrollable_frame, text="Select Loan Type", font=styles.FONT_BODY_BOLD, bg="#e6edee", bd=2, relief="groove", padx=10, pady=10)
        type_lf.pack(pady=(10,0), padx=20, fill="x")

        self.gold_button = tk.Button(type_lf, text="GOLD LOAN (CTRL+D)", font=styles.FONT_HEADER, relief="raised", bd=2, command=lambda: self._set_loan_type("Gold"))
        self.gold_button.pack(side="left", fill="x", expand=True, padx=5, ipady=10)
        self.silver_button = tk.Button(type_lf, text="SILVER LOAN (CTRL+F)", font=styles.FONT_HEADER, relief="raised", bd=2, command=lambda: self._set_loan_type("Silver"))
        self.silver_button.pack(side="left", fill="x", expand=True, padx=5, ipady=10)

        top_container = tk.Frame(scrollable_frame, bg="#e6edee")
        top_container.pack(fill="x", padx=10, pady=(10,0))
        
        photo_display_frame = tk.Frame(top_container, bg="#e6edee")
        photo_display_frame.pack(side="right", padx=(10, 20), anchor="n")

        self.customer_photo_label = tk.Label(photo_display_frame, text="Customer Photo", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.customer_photo_label.pack(side="left", padx=5, pady=5)
        self.customer_photo_label.bind("<Button-1>", lambda e: self._show_full_image(self.customer_photo_data, "Customer Photo"))

        self.item_photo_label = tk.Label(photo_display_frame, text="Item Photo", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.item_photo_label.pack(side="left", padx=5, pady=5)
        self.item_photo_label.bind("<Button-1>", lambda e: self._show_full_image(self.item_photo_data, "Item Photo"))

        left_header_panel = tk.Frame(top_container, bg="#e6edee")
        left_header_panel.pack(side="left", fill="x", expand=True)

        title_frame = tk.Frame(left_header_panel, bg="#e6edee"); title_frame.pack(fill="x", pady=10, padx=10)
        self.title_label = tk.Label(title_frame, text="", font=("Arial", 24, "bold"), bg="#e6edee")
        self.title_label.pack(side="left")
        
        settings_btn = tk.Button(title_frame, text="⚙️ Settings", font=styles.FONT_BODY_BOLD, bg="#17a2b8", fg="white", command=self._open_settings_dialog)
        settings_btn.pack(side="left", padx=20)
        
        search_frame = tk.Frame(left_header_panel, bg="#e6edee"); search_frame.pack(fill="x", pady=10, padx=10)
        tk.Label(search_frame, text="Search Customer:", font=("Arial", 12, "bold"), bg="#e6edee").pack(side="left", padx=(0, 5))
        search_entry = tk.Entry(search_frame, textvariable=self.search_form_no, font=("Arial", 12), width=20)
        search_entry.pack(side="left", padx=5)
        search_entry.bind("<Return>", lambda event: self._fetch_loan_data())
        
        self.search_entry = search_entry
        self.after(100, lambda: self.search_entry.focus_set())

        tk.Button(search_frame, text="Search", font=("Arial", 10, "bold"), bg="#007bff", fg="white", command=self._fetch_loan_data).pack(side="left", padx=5)
        self.edit_button = tk.Button(search_frame, text="Edit", font=("Arial", 10, "bold"), bg="#ffc107", fg="black", command=self._toggle_edit_mode)
        self.edit_button.pack(side="left", padx=5)
        # --- NEW: Read-Only Card Status Checkbox placed near Edit button ---
        self.card_checkbox = tk.Checkbutton(
            search_frame,  # Note: Attached to search_frame now
            text="Card Given", 
            variable=self.card_given, 
            font=("Arial", 11, "bold"), 
            bg="#e6edee", 
            fg="#6c757d", # Grayed out to show it's read-only
            state="disabled", # READ-ONLY!
            disabledforeground="#6c757d"
        )
        self.card_checkbox.pack(side="left", padx=(15, 5))

        status_frame = tk.Frame(left_header_panel, bg="#e6edee")
        status_frame.pack(fill="x", pady=5, padx=10)
        tk.Label(status_frame, text="Loan Status:", font=("Arial", 12, "bold"), bg="#e6edee").pack(side="left")
        tk.Entry(status_frame, textvariable=self.loan_status, font=("Arial", 12, "bold"), state='readonly', fg="orange red").pack(side="left", padx=5)
        tk.Label(status_frame, text="Closing Date:", font=("Arial", 12, "bold"), bg="#e6edee").pack(side="left", padx=20)
        tk.Entry(status_frame, textvariable=self.closing_date_display, font=("Arial", 12, "bold"), state='readonly').pack(side="left", padx=5)
        
        cust_frame = tk.LabelFrame(scrollable_frame, text="Customer Information", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        cust_frame.pack(fill="x", pady=10, padx=20)
        cust_frame.columnconfigure((1, 3), weight=1, uniform="group1")
        self.customer_widgets = []
        
        tk.Label(cust_frame, text="Loan Date:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        loan_date_entry = tk.Entry(cust_frame, textvariable=self.loan_date, font=("Arial", 12, "bold"), state='readonly', fg="blue"); loan_date_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=2)
        
        tk.Label(cust_frame, text="Due Date:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=2)
        due_date_entry = tk.Entry(cust_frame, textvariable=self.due_date, font=("Arial", 12, "bold"), state='readonly', fg="red"); due_date_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=2)
        
        tk.Label(cust_frame, text="Name:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        name_entry = tk.Entry(cust_frame, textvariable=self.name, font=("Arial", 12), state='readonly'); name_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        
        tk.Label(cust_frame, text="Father's Name:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="w", padx=5, pady=2)
        fname_entry = tk.Entry(cust_frame, textvariable=self.father_name, font=("Arial", 12), state='readonly'); fname_entry.grid(row=1, column=3, sticky="ew", padx=5, pady=2)
        
        tk.Label(cust_frame, text="Address:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=0, sticky="nw", padx=5, pady=2)
        address_frame = tk.Frame(cust_frame); address_frame.grid(row=2, column=1, rowspan=2, sticky="nsew", padx=5, pady=2)
        address_scrollbar = ttk.Scrollbar(address_frame)
        self.address_text = tk.Text(address_frame, font=("Arial", 12), height=5, state='disabled', yscrollcommand=address_scrollbar.set, relief='flat')
        address_scrollbar.config(command=self.address_text.yview); address_scrollbar.pack(side=tk.RIGHT, fill=tk.Y); self.address_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        tk.Label(cust_frame, text="Notes:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=2, sticky="nw", padx=5, pady=2)
        notes_frame = tk.Frame(cust_frame); notes_frame.grid(row=2, column=3, rowspan=2, sticky="nsew", padx=5, pady=2)
        notes_scrollbar = ttk.Scrollbar(notes_frame)
        self.notes_text = tk.Text(notes_frame, font=("Arial", 12), height=5, state='disabled', yscrollcommand=notes_scrollbar.set, relief='flat')
        notes_scrollbar.config(command=self.notes_text.yview); notes_scrollbar.pack(side=tk.RIGHT, fill=tk.Y); self.notes_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(cust_frame, text="Phone:", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=0, sticky="w", padx=5, pady=2)
        phone_entry = tk.Entry(cust_frame, textvariable=self.phone, font=("Arial", 12), state='readonly'); phone_entry.grid(row=4, column=1, sticky="ew", padx=5, pady=2)

        tk.Label(cust_frame, text="Aadhaar:", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=2, sticky="w", padx=5, pady=2)
        aadhaar_entry = tk.Entry(cust_frame, textvariable=self.aadhaar, font=("Arial", 12), state='readonly'); aadhaar_entry.grid(row=4, column=3, sticky="ew", padx=5, pady=2)

        tk.Label(cust_frame, text="Post:", font=("Arial", 12), bg="#f5f5f5").grid(row=5, column=0, sticky="w", padx=5, pady=2)
        post_entry = tk.Entry(cust_frame, textvariable=self.post, font=("Arial", 12), state='readonly'); post_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=2)

        tk.Label(cust_frame, text="Pincode:", font=("Arial", 12), bg="#f5f5f5").grid(row=5, column=2, sticky="w", padx=5, pady=2)
        pincode_entry = tk.Entry(cust_frame, textvariable=self.pincode, font=("Arial", 12), state='readonly'); pincode_entry.grid(row=5, column=3, sticky="ew", padx=5, pady=2)
        
        self.customer_widgets.extend([loan_date_entry, due_date_entry, name_entry, fname_entry, phone_entry, pincode_entry, post_entry, aadhaar_entry, self.address_text, self.notes_text])
        
        self.items_frame = tk.LabelFrame(scrollable_frame, text="Items Information", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        self.items_frame.pack(fill="x", pady=10, padx=20)
        self.items_tree = ttk.Treeview(self.items_frame, columns=("Item", "Purity", "Qty", "Weight"), show="headings", height=4)
        self.items_tree.heading("Item", text="Item"); self.items_tree.heading("Purity", text="Purity"); self.items_tree.heading("Qty", text="Qty"); self.items_tree.heading("Weight", text="Weight (g)")
        self.items_tree.column("Item", width=300); self.items_tree.column("Purity", width=100); self.items_tree.column("Qty", width=80); self.items_tree.column("Weight", width=100)
        self.items_tree.pack(fill="x", expand=True)
        
        calc_frame = tk.LabelFrame(scrollable_frame, text="Loan Calculation", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        calc_frame.pack(fill="x", pady=10, padx=20)
        for i in [1, 3]: calc_frame.columnconfigure(i, weight=1)
        tk.Label(calc_frame, text="Total Weight:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.total_weight, font=("Arial", 12), state="readonly").grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Value Amount:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.value_amount, font=("Arial", 12), state="readonly").grid(row=0, column=3, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Total Items:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.total_items, font=("Arial", 12), state="readonly").grid(row=1, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Original Amount:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.original_amount, font=("Arial", 12), state="readonly").grid(row=1, column=3, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Present Amount:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=2, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.present_amount, font=("Arial", 12, "bold"), state="readonly", readonlybackground="#d4e6f1", fg="#0056b3", relief="solid", bd=1).grid(row=2, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="One Month Interest:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.one_month_interest, font=("Arial", 12), state="readonly").grid(row=2, column=3, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Total Month:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=3, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.total_month_display, font=("Arial", 12, "bold"), state="readonly", fg="blue").grid(row=3, column=1, sticky="ew", padx=5, pady=3)
        self.interest_label_var = tk.StringVar(value="Total Interest:")
        tk.Label(calc_frame, textvariable=self.interest_label_var, font=("Arial", 12, "bold"), fg="blue", bg="#f5f5f5").grid(row=3, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.total_interest, font=("Arial", 12, "bold"), state="readonly", fg="red").grid(row=3, column=3, sticky="ew", padx=5, pady=3)

        due_frame = tk.LabelFrame(scrollable_frame, text="Due & Extra Entry", font=("Arial", 12, "bold"), bg="#f0faff", padx=10, pady=10)
        due_frame.pack(fill="x", pady=10, padx=20)
        due_frame.columnconfigure(0, weight=1)
        due_frame.columnconfigure(1, weight=0, minsize=10) 
        due_frame.columnconfigure(2, weight=1)

        input_frame = tk.Frame(due_frame, bg="#f0faff")
        input_frame.grid(row=0, column=0, sticky="nsew", padx=5)
        input_frame.columnconfigure(1, weight=1)

        tk.Label(input_frame, text="Select Status:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        status_combo = ttk.Combobox(input_frame, textvariable=self.due_status, font=("Arial", 12), values=["Due", "Extra"], state="readonly")
        status_combo.grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        
        tk.Label(input_frame, text="No. Month:", font=("Arial", 12), bg="#f0faff").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        
        # --- MODIFIED: Assigned the tk.Entry to self.no_month_entry so we can control its focus ---
        self.no_month_entry = tk.Entry(input_frame, textvariable=self.due_no_month, font=("Arial", 12))
        self.no_month_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=3)
        
        tk.Label(input_frame, text="Amt of Month Int:", font=("Arial", 12), bg="#f0faff").grid(row=2, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(input_frame, textvariable=self.due_amount_of_month, font=("Arial", 12)).grid(row=2, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(input_frame, text="Reduced Org. Amt:", font=("Arial", 12), bg="#f0faff").grid(row=3, column=0, sticky="w", padx=5, pady=3)
        self.reduced_amount_entry = tk.Entry(input_frame, textvariable=self.due_reduced_amount, font=("Arial", 12))
        self.reduced_amount_entry.grid(row=3, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(input_frame, text="Extra Amount:", font=("Arial", 12), bg="#f0faff").grid(row=4, column=0, sticky="w", padx=5, pady=3)
        self.extra_amount_entry = tk.Entry(input_frame, textvariable=self.due_extra_amount, font=("Arial", 12))
        self.extra_amount_entry.grid(row=4, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(input_frame, text="Extra Amt Interest:", font=("Arial", 12), bg="#f0faff").grid(row=5, column=0, sticky="w", padx=5, pady=3)
        self.extra_interest_entry = tk.Entry(input_frame, textvariable=self.due_extra_interest, font=("Arial", 12))
        self.extra_interest_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=3)

        ttk.Separator(due_frame, orient='vertical').grid(row=0, column=1, sticky='ns', padx=10, pady=5)
        
        summary_frame = tk.Frame(due_frame, bg="#f0faff")
        summary_frame.grid(row=0, column=2, sticky="nsew", padx=5)
        summary_frame.columnconfigure(1, weight=1)

        tk.Label(summary_frame, text="Remaining Months:", font=("Arial", 12), bg="#f0faff").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_remaining_months, font=("Arial", 12, "bold"), state="readonly").grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(summary_frame, text="Updated Org. Amt:", font=("Arial", 12), bg="#f0faff").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_updated_original_amount, font=("Arial", 12, "bold"), state="readonly").grid(row=1, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(summary_frame, text="New Due Date:", font=("Arial", 12, "bold"), bg="#f0faff", fg="red").grid(row=2, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_new_due_date, font=("Arial", 12, "bold"), state="readonly", fg="red").grid(row=2, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(summary_frame, text="Total Interest:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=3, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_total_interest, font=("Arial", 12, "bold"), state="readonly").grid(row=3, column=1, sticky="ew", padx=5, pady=3)

        tk.Label(summary_frame, text="Payment Type:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=4, column=0, sticky="w", padx=5, pady=5)
        payment_btn_frame = tk.Frame(summary_frame, bg="#f0faff")
        payment_btn_frame.grid(row=4, column=1, sticky="ew", padx=5, pady=5)
        self.cash_radio_btn = tk.Radiobutton(payment_btn_frame, text="Cash", variable=self.due_payment_type, value="Cash", indicatoron=0, width=10, font=styles.FONT_BODY_BOLD, command=self._update_payment_fields)
        self.cash_radio_btn.pack(side="left", padx=5, ipady=5, expand=True, fill='x')
        self.gpay_radio_btn = tk.Radiobutton(payment_btn_frame, text="GPay", variable=self.due_payment_type, value="GPay", indicatoron=0, width=10, font=styles.FONT_BODY_BOLD, command=self._update_payment_fields)
        self.gpay_radio_btn.pack(side="left", padx=5, ipady=5, expand=True, fill='x')
        
        tk.Label(summary_frame, text="GPay Amount:", font=("Arial", 12), bg="#f0faff").grid(row=5, column=0, sticky="w", padx=5, pady=3)
        self.gpay_amount_entry = tk.Entry(summary_frame, textvariable=self.due_gpay_amount, font=("Arial", 12))
        self.gpay_amount_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=5)
        tk.Label(summary_frame, text="Cash Amount:", font=("Arial", 12), bg="#f0faff").grid(row=6, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_cash_amount_display, font=("Arial", 12, "bold"), state="readonly").grid(row=6, column=1, sticky="ew", padx=5, pady=5)

        tk.Label(summary_frame, text="Total IN:", font=("Arial", 12, "bold"), bg="#f0faff", fg="green").grid(row=7, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_total_in, font=("Arial", 12, "bold"), state="readonly", fg="green").grid(row=7, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(summary_frame, text="Total OUT:", font=("Arial", 12, "bold"), bg="#f0faff", fg="red").grid(row=8, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(summary_frame, textvariable=self.due_total_out, font=("Arial", 12, "bold"), state="readonly", fg="red").grid(row=8, column=1, sticky="ew", padx=5, pady=3)
        
        # --- MODIFIED: Added (Ctrl+X) to the button text ---
        tk.Button(summary_frame, text="Add Transaction (Ctrl+X)", font=("Arial", 12, "bold"), bg="cyan", command=self._add_due_detail).grid(row=9, column=1, sticky="e", padx=5, pady=10)

        due_details_frame = tk.LabelFrame(scrollable_frame, text="Due & Extra Entry Details", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        due_details_frame.pack(fill="x", pady=10, padx=20)
        due_tree_frame = tk.Frame(due_details_frame)
        due_tree_frame.pack(fill="both", expand=True)
        self.due_tree = ttk.Treeview(due_tree_frame, columns=("Date", "NoMonth", "AmtMonthInt", "Reduced.Org", "Extra", "ExtraInt", "In", "Out", "TotalInt", "Status"), show="headings", height=4)
        due_y_scrollbar = ttk.Scrollbar(due_tree_frame, orient="vertical", command=self.due_tree.yview)
        self.due_tree.configure(yscrollcommand=due_y_scrollbar.set)
        self.due_tree.pack(side="left", fill="both", expand=True)
        due_y_scrollbar.pack(side="right", fill="y")
        self.due_tree.heading("Date", text="Date"); self.due_tree.column("Date", width=100, anchor='center')
        self.due_tree.heading("NoMonth", text="No.Month"); self.due_tree.column("NoMonth", width=80, anchor='center')
        self.due_tree.heading("AmtMonthInt", text="Amt of Month Int"); self.due_tree.column("AmtMonthInt", width=120, anchor='center')
        self.due_tree.heading("Reduced.Org", text="Reduced.Org"); self.due_tree.column("Reduced.Org", width=100, anchor='center')
        self.due_tree.heading("Extra", text="Extra"); self.due_tree.column("Extra", width=100, anchor='center')
        self.due_tree.heading("ExtraInt", text="Extra Int."); self.due_tree.column("ExtraInt", width=100, anchor='center')
        self.due_tree.heading("In", text="IN"); self.due_tree.column("In", width=100, anchor='center')
        self.due_tree.heading("Out", text="OUT"); self.due_tree.column("Out", width=100, anchor='center')
        self.due_tree.heading("TotalInt", text="Total Int Amt"); self.due_tree.column("TotalInt", width=120, anchor='center')
        self.due_tree.heading("Status", text="Status"); self.due_tree.column("Status", width=80, anchor='center')

        payments_frame = tk.LabelFrame(scrollable_frame, text="Payments Log", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        payments_frame.pack(fill="x", pady=10, padx=20)
        payments_tree_frame = tk.Frame(payments_frame)
        payments_tree_frame.pack(fill="both", expand=True)
        self.payments_tree = ttk.Treeview(payments_tree_frame, columns=("Date", "Description", "Cash", "GPay", "TotalAmount"), show="headings", height=5)
        payments_y_scrollbar = ttk.Scrollbar(payments_tree_frame, orient="vertical", command=self.payments_tree.yview)
        self.payments_tree.configure(yscrollcommand=payments_y_scrollbar.set)
        self.payments_tree.pack(side="left", fill="both", expand=True)
        payments_y_scrollbar.pack(side="right", fill="y")
        self.payments_tree.heading("Date", text="Date"); self.payments_tree.column("Date", width=100, anchor="center")
        self.payments_tree.heading("Description", text="Description"); self.payments_tree.column("Description", width=350)
        self.payments_tree.heading("Cash", text="Cash (₹)"); self.payments_tree.column("Cash", width=120, anchor="center")
        self.payments_tree.heading("GPay", text="GPay (₹)"); self.payments_tree.column("GPay", width=120, anchor="center")
        self.payments_tree.heading("TotalAmount", text="Total Amount (₹)"); self.payments_tree.column("TotalAmount", width=150, anchor="center")

        final_btn_frame = tk.Frame(scrollable_frame, bg="#e6edee"); 
        final_btn_frame.pack(pady=20)
        
        
        self.update_button = tk.Button(final_btn_frame, text="UPDATE DATABASE(CTRL+Z)", font=("Arial", 14, "bold"), bg="green", fg="white", command=self._update_database)
        self.update_button.pack(side="left", padx=10, ipady=5)
        tk.Button(final_btn_frame, text="RESET ENTRIES", font=("Arial", 14, "bold"), bg="red", fg="white", command=self._reset_due_section).pack(side="left", padx=10, ipady=5)


    def _handle_update_shortcut(self, event=None):
        if self.update_button.cget('state') == 'normal':
            self._update_database()
        return "break" 
    
    def _set_loan_type(self, loan_type_str):
        self.loan_type.set(loan_type_str)
        
        if loan_type_str == "Gold":
            self.gold_button.config(relief="sunken", bg=styles.COLOR_ACCENT_BLUE, fg="white")
            self.silver_button.config(relief="raised", bg="SystemButtonFace", fg="black")
            self.title_label.config(text="Gold Due & Extra Entry", fg="#DAA520")
            self.search_form_no.set("GL-")
            self.items_frame.config(text="Gold Items Information")
        else: 
            self.silver_button.config(relief="sunken", bg=styles.COLOR_ACCENT_GRAY, fg="white")
            self.gold_button.config(relief="raised", bg="SystemButtonFace", fg="black")
            self.title_label.config(text="Silver Due & Extra Entry", fg="#7f8c8d")
            self.search_form_no.set("SL-")
            self.items_frame.config(text="Silver Items Information")
        
        self._clear_form()
        self._update_payment_fields()
        self._on_status_selected()

    def _update_payment_fields(self, *args):
        payment_type = self.due_payment_type.get()
        SELECTED_BG_COLOR = "#43B736"  
        SELECTED_FG_COLOR = "black"
        UNSELECTED_BG_COLOR = "#B50D0D" 
        UNSELECTED_FG_COLOR = "black"

        if payment_type == "GPay":
            self.gpay_amount_entry.config(state="normal")
            self.gpay_amount_entry.focus_set()
            self.gpay_radio_btn.config(relief="sunken", bg=SELECTED_BG_COLOR, fg=SELECTED_FG_COLOR, selectcolor=SELECTED_BG_COLOR)
            self.cash_radio_btn.config(relief="raised", bg=UNSELECTED_BG_COLOR, fg=UNSELECTED_FG_COLOR, selectcolor=UNSELECTED_BG_COLOR)
        else: 
            self.due_gpay_amount.set(0.0)
            self.gpay_amount_entry.config(state="disabled")
            self.cash_radio_btn.config(relief="sunken", bg=SELECTED_BG_COLOR, fg=SELECTED_FG_COLOR, selectcolor=SELECTED_BG_COLOR)
            self.gpay_radio_btn.config(relief="raised", bg=UNSELECTED_BG_COLOR, fg=UNSELECTED_FG_COLOR, selectcolor=UNSELECTED_BG_COLOR)
        
        self._calculate_due_entry()
        
    def _update_cash_display(self, *args):
        try:
            total = self.due_total_in.get() if self.due_status.get() == "Due" else self.due_total_out.get()
            gpay = self.due_gpay_amount.get()
            cash = total - gpay
            self.due_cash_amount_display.set(f"₹ {cash:,.2f}")
        except (tk.TclError, ValueError):
            self.due_cash_amount_display.set("₹ 0.00")
    
    def _calculate_months(self, loan_date_str):
        try:
            loan_date = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
            today = datetime.date.today()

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
            elif days_into_current_month >= 1:
                fraction = 0.5
            
            return months + fraction
        except (ValueError, TypeError):
            return 0.0

    def _on_status_selected(self, *args):
        status = self.due_status.get()
        if status == "Due":
            self.extra_amount_entry.config(state='disabled')
            self.extra_interest_entry.config(state='disabled')
            self.due_extra_amount.set(0)
            self.reduced_amount_entry.config(state='normal')
        elif status == "Extra":
            self.reduced_amount_entry.config(state='disabled')
            self.due_reduced_amount.set(0)
            self.extra_amount_entry.config(state='normal')
            self.extra_interest_entry.config(state='normal')
            try:
                self.due_no_month.set(float(self.total_month_display.get() or 0.0))
            except (tk.TclError, ValueError):
                pass
        self._calculate_due_entry()

    def _calculate_due_entry(self, *args):
        if not self.db_data: return False
        try:
            form_no_month = self.due_no_month.get()
            form_reduced_amt = self.due_reduced_amount.get()
            form_extra_amt = self.due_extra_amount.get()
            form_amount_of_month = self.due_amount_of_month.get()
            form_extra_int = self.due_extra_interest.get()
            form_status = self.due_status.get()

            current_total_interest = form_amount_of_month + form_extra_int
            self.due_total_interest.set(current_total_interest) 

            if form_status == "Due":
                self.due_total_in.set(form_amount_of_month + form_reduced_amt)
                self.due_total_out.set(0)
            elif form_status == "Extra":
                self.due_total_in.set(0)
                total_out_calc = form_extra_amt - form_extra_int - form_amount_of_month
                self.due_total_out.set(max(0, total_out_calc))

            self._update_cash_display() 

            base_present_amount = self.present_amount.get() 
            base_due_date_str = self.db_data.get('due_date', self.due_date.get()) 
            base_due_date = datetime.datetime.strptime(base_due_date_str, "%d/%m/%Y").date()
            available_months_str = self.total_month_display.get()
            available_months = float(available_months_str) if available_months_str else 0.0

            cumulative_months_paid = 0.0
            cumulative_reduced = 0
            cumulative_extra = 0
            cumulative_new_due_date = base_due_date

            for detail in self.new_due_details:
                cumulative_months_paid += detail['no_month']
                if detail['status'] == 'Due':
                    cumulative_reduced += detail['reduced_amount']
                elif detail['status'] == 'Extra':
                    cumulative_extra += detail['extra_amount']

                months_to_add = detail['no_month']
                if months_to_add > 0:
                    full_months = int(months_to_add)
                    has_half_month = (months_to_add - full_months) >= 0.5
                    if full_months > 0: cumulative_new_due_date = self._add_months(cumulative_new_due_date, full_months)
                    if has_half_month: cumulative_new_due_date += datetime.timedelta(days=15)

            cumulative_months_paid += form_no_month
            if form_status == "Due":
                cumulative_reduced += form_reduced_amt
            elif form_status == "Extra":
                cumulative_extra += form_extra_amt

            if form_no_month > 0:
                full_months = int(form_no_month)
                has_half_month = (form_no_month - full_months) >= 0.5
                if full_months > 0: cumulative_new_due_date = self._add_months(cumulative_new_due_date, full_months)
                if has_half_month: cumulative_new_due_date += datetime.timedelta(days=15)

            final_remaining_months = available_months - cumulative_months_paid
            self.due_remaining_months.set(f"{max(0.0, final_remaining_months):.1f}".replace('.0', ''))

            final_updated_amount = base_present_amount - cumulative_reduced + cumulative_extra
            self.due_updated_original_amount.set(final_updated_amount)

            self.due_new_due_date.set(cumulative_new_due_date.strftime("%d/%m/%Y"))

            return True 

        except (tk.TclError, ValueError, ZeroDivisionError, TypeError) as e:
            self.due_remaining_months.set("Error")
            self.due_updated_original_amount.set(0)
            self.due_new_due_date.set("Error")
            self.due_total_in.set(0)
            self.due_total_out.set(0)
            self._update_cash_display()
            return False 

    def _add_due_detail(self):
        status = self.due_status.get()
        is_empty = (status == "Due" and self.due_amount_of_month.get() == 0 and self.due_reduced_amount.get() == 0) or \
                   (status == "Extra" and self.due_extra_amount.get() == 0)
        
        if is_empty:
            messagebox.showerror("Validation Error", "Cannot add an empty transaction.")
            return

        if not self._calculate_due_entry():
            messagebox.showerror("Calculation Error", "Please check entered values.")
            return
        
        total_transaction_amount = self.due_total_in.get() if status == "Due" else self.due_total_out.get()
        gpay_amount = self.due_gpay_amount.get()

        if gpay_amount > total_transaction_amount:
            messagebox.showerror("Validation Error", "GPay amount cannot be greater than the total transaction amount.")
            return

        if self.due_payment_type.get() == "GPay" and status == "Extra" and gpay_amount > self._get_gpay_balance():
            messagebox.showerror("Insufficient GPay Balance", f"GPay amount exceeds available balance of ₹{self._get_gpay_balance():,.2f}.")
            return

        detail = {
            "date": datetime.date.today().strftime("%d/%m/%Y"),
            "no_month": self.due_no_month.get(),
            "amount_of_month": self.due_amount_of_month.get(),
            "reduced_amount": self.due_reduced_amount.get(),
            "extra_amount": self.due_extra_amount.get(),
            "extra_interest": self.due_extra_interest.get(),
            "total_in": self.due_total_in.get(),
            "total_out": self.due_total_out.get(),
            "total_int_amt": self.due_amount_of_month.get() + self.due_extra_interest.get(),
            "status": status,
            "paymentType": self.due_payment_type.get(),
            "gpayAmount": gpay_amount,
            "cashAmount": total_transaction_amount - gpay_amount
        }
        self.new_due_details.append(detail)
        self._refresh_due_details_tree()
        self._refresh_payments_tree()

        self.due_no_month.set(0.0)
        self.due_reduced_amount.set(0)
        self.due_extra_amount.set(0)

        self._calculate_due_entry()
        
        # --- NEW: Set focus back to No. Month and select all text automatically ---
        self.no_month_entry.focus_set()
        self.no_month_entry.select_range(0, tk.END)
        self.no_month_entry.icursor(tk.END)

    def _fetch_loan_data(self):
        form_no = self.search_form_no.get()
        if not form_no:
            messagebox.showerror("Error", "Please enter a Form Number.")
            return

        if self.loan_type.get() == "Gold":
            tables = [
                ("gold_loan", "gold_loan"), 
                ("BigLoanGold", "big_loan_gold"),
                ("BoxLoanGold", "box_loan_gold")
            ]
        else: 
            tables = [
                ("silver_loan", "silver_loan"), 
                ("BigLoanSilver", "big_loan_silver"),
                ("BoxLoanSilver", "box_loan_silver")
            ]
        
        data = None
        conn = sqlite3.connect(styles.DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        for table, csv_folder in tables:
            cursor.execute(f"SELECT * FROM {table} WHERE form_no = ?", (form_no,))
            data = cursor.fetchone()
            if data:
                self.table_name, self.csv_folder = table, csv_folder
                break 

        if data:
            self.db_data = dict(data)
            if datetime.date.today() > datetime.datetime.strptime(self.db_data['due_date'], "%d/%m/%Y").date() and self.db_data['status'] == 'Active':
                cursor.execute(f"UPDATE {self.table_name} SET status = 'OverDue' WHERE id = ?", (self.db_data['id'],))
                conn.commit()
                data = cursor.execute(f"SELECT * FROM {self.table_name} WHERE id = ?", (self.db_data['id'],)).fetchone()
                self.db_data = dict(data)
            self._populate_form()
        else:
            messagebox.showinfo("Not Found", f"No record found for Form '{form_no}'.")
            self._clear_form()
        conn.close()

    def _get_historical_settings(self, loan_date_str, setting_type):
        """Acts as a time machine to fetch the active rate on a specific date."""
        try:
            l_date = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(f"SELECT {setting_type} FROM settings_history WHERE effective_date <= ? ORDER BY effective_date DESC LIMIT 1", (l_date,))
                row = cursor.fetchone()
                if row and row[0]:
                    return json.loads(row[0])
        except Exception:
            pass
        return None

    def _populate_form(self):
        data = self.db_data
        status = data.get('status', '')
        self.loan_status.set(status)
        self.closing_date_display.set(data.get('closing_date') or "Not Closed")

        if status in ['Closed', 'Sold']:
            self.update_button.config(state='disabled')
        else:
            self.update_button.config(state='normal')

        self.customer_photo_data, self.item_photo_data = data.get('CusPhoto'), data.get('ItemPhoto')
        self._update_photo_label(self.customer_photo_label, self.customer_photo_data, "Customer")
        self._update_photo_label(self.item_photo_label, self.item_photo_data, "Item")

        self.loan_date.set(data.get('loan_date', '')); self.due_date.set(data.get('due_date', ''))
        self.name.set(data.get('name', '')); self.father_name.set(data.get('father_name', ''))
        # --- NEW: Load Card Status from Database ---
        self.card_given.set(bool(data.get('card_given', 1)))
        self.phone.set(data.get('phone', '')); self.pincode.set(data.get('pincode', ''))
        self.post.set(data.get('post', '')); self.aadhaar.set(data.get('aadhaar', ''))
        
        self.address_text.config(state='normal'); self.address_text.delete('1.0', tk.END); self.address_text.insert('1.0', data.get('address', '')); self.address_text.config(state='disabled')
        self.notes_text.config(state='normal'); self.notes_text.delete('1.0', tk.END); self.notes_text.insert('1.0', data.get('notes', '')); self.notes_text.config(state='disabled')
        
        for i in self.items_tree.get_children(): self.items_tree.delete(i)
        try:
            for item in json.loads(data.get('items', '[]')):
                self.items_tree.insert("", "end", values=(item.get('name'), item.get('purity'), item.get('qty'), item.get('weight')))
        except json.JSONDecodeError: pass
        
        self.total_weight.set(data.get('total_weight', 0.0))
        self.original_amount.set(data.get('original_amount', 0))
        self.present_amount.set(data.get('present_amount', 0))
        self.value_amount.set(data.get('value_amount', 0))
        self.total_items.set(data.get('total_items', 0))
        self.one_month_interest.set(data.get('one_month_interest', 0))
        
        actual_total_months = self._calculate_months(data.get('loan_date'))
        
        # --- 🕰️ TIME MACHINE: GET RATES FROM SNAPSHOT OR HISTORY ---
        applied_rates_json = data.get('applied_rates')
        active_settings = None
        
        if applied_rates_json:
            try:
                snapshot = json.loads(applied_rates_json)
                active_settings = snapshot.get("due_settings")
            except Exception:
                pass
                
        if not active_settings:
            loan_date_str = data.get('loan_date', '')
            if loan_date_str:
                active_settings = self._get_historical_settings(loan_date_str, "due_settings")

        if not active_settings:
            active_settings = self.loan_settings

        # --- NEW: Determine prefix based on the loaded table ---
        pfx = "regular"
        if getattr(self, 'table_name', None) in ["BigLoanGold", "BigLoanSilver", "big_loan_gold", "big_loan_silver"]: 
            pfx = "big"
        elif getattr(self, 'table_name', None) in ["BoxLoanGold", "BoxLoanSilver", "box_loan_gold", "box_loan_silver"]: 
            pfx = "box"

        def get_setting(key, fallback):
            val = active_settings.get(f"{pfx}_{key}")
            if val is None and pfx == "regular": val = active_settings.get(key)
            return val if val is not None else fallback

        threshold = int(get_setting("due_penalty_threshold_months", 18))
        
        # --- FIX: Calculate present (unpaid) months FIRST ---
        due_month_count = data.get('due_month_count') or 0
        present_month_count = (actual_total_months - 1) - due_month_count
        if present_month_count < 0: present_month_count = 0
        self.total_month_display.set(f"{present_month_count:.1f}".replace('.0', ''))

        # --- FIX: Check threshold and apply specific prefixed rates ---
        if self.loan_type.get() == "Gold":
            normal_rate = float(get_setting("due_gold_normal_rate", 1.75)) / 100.0
            penalty_rate = float(get_setting("due_gold_penalty_rate", 2.0)) / 100.0
            self.interest_rate = penalty_rate if present_month_count > threshold else normal_rate
        else:
            normal_rate = float(get_setting("due_silver_normal_rate", 3.0)) / 100.0
            penalty_rate = float(get_setting("due_silver_penalty_rate", 3.5)) / 100.0
            self.interest_rate = penalty_rate if present_month_count > threshold else normal_rate
            
        # --- Keep the dynamic label you added earlier ---
        self.interest_label_var.set(f"Total Interest ({self.interest_rate * 100:g}%):")
        
        # Calculate Total Interest Raw
        total_interest_raw = (data.get('present_amount', 0) * self.interest_rate) * present_month_count
        
        if total_interest_raw > 0:
            rounded_total_interest = math.ceil(total_interest_raw / 10) * 10
        else:
            rounded_total_interest = 0
            
        self.total_interest.set(rounded_total_interest)
        
        self._update_month_counts(actual_total_months, present_month_count)
        self.due_status.set("Due")
        self.due_payment_type.set("Cash")
        for var in [self.due_no_month, self.due_amount_of_month, self.due_reduced_amount, 
                    self.due_extra_amount, self.due_extra_interest, self.due_gpay_amount]:
            var.set(0)
        self.new_due_details.clear() 
        self._calculate_due_entry()  
        self._update_payment_fields() 
        self._reset_due_section(silent=True)
        
        try: self.existing_due_details = json.loads(self.db_data.get('due_details_all') or '[]')
        except (json.JSONDecodeError, TypeError): self.existing_due_details = []
        self._refresh_due_details_tree()
        self._refresh_payments_tree()
        
        # --- NEW: Automatically focus and select the No. Month box after search ---
        if hasattr(self, 'no_month_entry'):
            self.no_month_entry.focus_set()
            self.no_month_entry.select_range(0, tk.END)
            self.no_month_entry.icursor(tk.END)

    def _update_month_counts(self, total_months, present_months):
        if not self.db_data or not self.table_name: return
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.execute(f"UPDATE {self.table_name} SET total_month_count = ?, present_month_count = ? WHERE id = ?", (total_months, present_months, self.db_data['id']))
            self.db_data.update({'total_month_count': total_months, 'present_month_count': present_months})

    def _calculate_extra_interest(self, *args):
        try:
            interest = self.due_extra_amount.get() * self.interest_rate
            
            if interest > 0:
                rounded_interest = math.ceil(interest / 10) * 10
            else:
                rounded_interest = 0

            self.due_extra_interest.set(rounded_interest)
        except (tk.TclError, ValueError): 
            pass

    def _calculate_amount_of_month(self, *args):
        try: 
            interest = (self.present_amount.get() * self.interest_rate) * self.due_no_month.get()
            
            if interest > 0:
                rounded_interest = math.ceil(interest / 10) * 10
            else:
                rounded_interest = 0

            self.due_amount_of_month.set(rounded_interest)
        except (tk.TclError, ValueError): 
            pass
            
    def _update_database(self):
        if not self.db_data or not self.table_name:
            messagebox.showerror("Error", "Please search for a customer first.")
            return

        if self.loan_status.get() == 'Closed':
            messagebox.showwarning("Update Denied", "This loan is already closed and cannot be updated.")
            return
        if not self.new_due_details:
            messagebox.showerror("Error", "Please add at least one new transaction to update.")
            return

        new_due_month_count = self.db_data.get('due_month_count') or 0.0
        new_present_amount = self.db_data.get('present_amount') or 0.0
        new_due_amount_month = self.db_data.get('due_amount_month') or 0.0

        current_due_date = datetime.datetime.strptime(self.db_data.get('due_date'), "%d/%m/%Y").date()

        for detail in self.new_due_details:
            new_due_month_count += detail['no_month']
            new_due_amount_month += detail.get('total_int_amt', 0) 
            if detail['status'] == 'Due':
                new_present_amount -= detail['reduced_amount']
            elif detail['status'] == 'Extra':
                new_present_amount += detail['extra_amount']

            months_to_add = detail['no_month']
            if months_to_add > 0:
                full_months = int(months_to_add)
                has_half_month = (months_to_add - full_months) >= 0.5
                if full_months > 0:
                    current_due_date = self._add_months(current_due_date, full_months)
                if has_half_month:
                    current_due_date += datetime.timedelta(days=15)

        try:
            final_remaining_months_str = self.due_remaining_months.get()
            new_present_month_count = max(0.0, float(final_remaining_months_str)) if final_remaining_months_str else 0.0
        except ValueError:
            new_present_month_count = 0.0 

        today_date = datetime.date.today()
        new_status = 'Active' 
        if current_due_date < today_date:
            new_status = 'OverDue'

        all_details_json = json.dumps(self.existing_due_details + self.new_due_details, ensure_ascii=False)

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()
                sql = f"""UPDATE {self.table_name} SET
                            due_month_count = ?,
                            present_amount = ?,
                            original_amount = ?,
                            due_amount_month = ?,
                            present_month_count = ?,
                            due_details_all = ?,
                            due_date = ?,
                            status = ?,
                            updated_at = ?
                          WHERE id = ?"""
                params = (
                    new_due_month_count,
                    new_present_amount,
                    self.db_data.get('original_amount', 0),  # <--- Correctly saves the original amount
                    new_due_amount_month,
                    new_present_month_count,
                    all_details_json,
                    current_due_date.strftime("%d/%m/%Y"),
                    new_status, 
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    self.db_data['id']
                )
                cursor.execute(sql, params)

                for detail in self.new_due_details:
                    desc_prefix = "Due Payment" if detail['status'] == 'Due' else "Extra Amount"
                    form_no = self.db_data['form_no']
                    cust_name = self.db_data.get('name', '') 
                    
                    cash_amount = detail.get('cashAmount', 0)
                    gpay_amount = detail.get('gpayAmount', 0)

                    if detail['status'] == 'Due':
                        if cash_amount > 0:
                            self._log_capital_transaction(conn, 'Credit', cash_amount, f"{desc_prefix} (Cash): {cust_name} - {form_no}")
                        if gpay_amount > 0:
                            self._log_gpay_capital_transaction(conn, 'Credit', gpay_amount, f"{desc_prefix} (GPay): {cust_name} - {form_no}")
                    elif detail['status'] == 'Extra':
                        if cash_amount > 0:
                            self._log_capital_transaction(conn, 'Debit', cash_amount, f"{desc_prefix} (Cash): {cust_name} - {form_no}")
                        if gpay_amount > 0:
                            self._log_gpay_capital_transaction(conn, 'Debit', gpay_amount, f"{desc_prefix} (GPay): {cust_name} - {form_no}")

                interest_added_this_session = sum(d.get('total_int_amt', 0) for d in self.new_due_details)
                if interest_added_this_session > 0:
                     log_date = self.new_due_details[0]['date'] if self.new_due_details else datetime.date.today().strftime("%d/%m/%Y")
                     cursor.execute("""
                         INSERT INTO interest_log (log_date, log_time, related_form_no, source, amount)
                         VALUES (?, ?, ?, ?, ?)
                     """, (log_date, datetime.datetime.now().strftime("%H:%M:%S"), self.db_data['form_no'], "Due/Extra Payment", interest_added_this_session))

            self._update_csv_record() 
            messagebox.showinfo("Success", "Database updated successfully!")
            self._fetch_loan_data() 

        except Exception as e:
            conn.rollback() 
            messagebox.showerror("Database Error", f"Failed to update database: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close() 
            self.new_due_details.clear()
            self._refresh_due_details_tree() 
            self._refresh_payments_tree() 
            self._calculate_due_entry()
            
    def _save_changes(self):
        if not self.table_name: return
        with sqlite3.connect(styles.DB_PATH) as conn:
            try:
                # --- FIX: Retrieve the 1/0 value from the checkbox ---
                card_val = 1 if self.card_given.get() else 0
                
                # --- FIX: Add card_val to the updated_data tuple ---
                updated_data = (self.name.get(), self.father_name.get(), self.address_text.get("1.0", "end-1c"), self.post.get(), self.pincode.get(), self.phone.get(), self.aadhaar.get(), self.notes_text.get("1.0", "end-1c"), card_val, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.db_data['id'])
                
                # --- FIX: Add card_given to the SQL UPDATE query ---
                sql = f"UPDATE {self.table_name} SET name = ?, father_name = ?, address = ?, post = ?, pincode = ?, phone = ?, aadhaar = ?, notes = ?, card_given = ?, updated_at = ? WHERE id = ?"
                
                conn.execute(sql, updated_data)
                conn.commit()
                messagebox.showinfo("Success", "Customer details and Card Status updated.")
                self._update_csv_record()
            except Exception as e: messagebox.showerror("Error", f"Failed to save changes: {e}")
        self.edit_button.config(text="Edit", bg="#ffc107", fg="black")

    def _update_csv_record(self):
        form_no = self.db_data.get('form_no')
        if not form_no or not self.table_name or not self.csv_folder: return
        csv_path = os.path.join("CSV", self.csv_folder, "records.csv")
        try:
            csv.field_size_limit(1000000000)

            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                result = conn.execute(f"SELECT * FROM {self.table_name} WHERE form_no = ?", (form_no,)).fetchone()
                if not result: return
                updated_row_dict = dict(result)

            with open(csv_path, 'r', newline='', encoding='utf-8-sig') as file:
                all_rows = list(csv.reader(file))
            
            header = [h.lower().strip() for h in all_rows[0]]
            if (form_no_index := header.index('form_no') if 'form_no' in header else -1) == -1: return
            
            new_row, found = [updated_row_dict.get(h, '') for h in header], False
            for i, row in enumerate(all_rows):
                if i > 0 and len(row) > form_no_index and row[form_no_index] == form_no:
                    all_rows[i], found = new_row, True; break
            if not found: all_rows.append(new_row)
            
            with open(csv_path, 'w', newline='', encoding='utf-8-sig') as file:
                csv.writer(file).writerows(all_rows)
        except Exception as e:
            messagebox.showwarning("CSV Update Warning", f"Could not update CSV record: {e}\n{traceback.format_exc()}")
        finally:
            csv.field_size_limit(131072)

    def _refresh_payments_tree(self):
        for i in self.payments_tree.get_children(): self.payments_tree.delete(i)
        if not self.db_data: return
        try:
            loan_payment_data = json.loads(self.db_data.get('LoanPaymentType', '{}') or '{}')
            date, cash, gpay = loan_payment_data.get("date", self.db_data.get('loan_date', '')), float(loan_payment_data.get("cashamount", 0)), float(loan_payment_data.get("Gpayamount", 0))
            self.payments_tree.insert("", "end", values=(date, "Loan Disbursed", f"₹ {cash:,.2f}" if cash > 0 else "", f"₹ {gpay:,.2f}" if gpay > 0 else "", f"₹ {cash + gpay:,.2f}"))
        except (json.JSONDecodeError, TypeError, ValueError):
            amount = float(self.db_data.get('total_given_amount', 0))
            self.payments_tree.insert("", "end", values=(self.db_data.get('loan_date', ''), "Loan Disbursed", f"₹ {amount:,.2f}" if amount > 0 else "", "", f"₹ {amount:,.2f}"))

        for detail in self.existing_due_details + self.new_due_details:
            desc = f"{detail.get('status', '')} Payment Received" if detail.get('status') == "Due" else f"{detail.get('status', '')} Amount Given"
            cash, gpay = float(detail.get("cashAmount", 0)), float(detail.get("gpayAmount", 0))
            self.payments_tree.insert("", "end", values=(detail.get("date", ""), desc, f"₹ {cash:,.2f}" if cash > 0 else "", f"₹ {gpay:,.2f}" if gpay > 0 else "", f"₹ {cash + gpay:,.2f}"))
        
        if self.loan_status.get() == 'Closed':
            try:
                closing_data = json.loads(self.db_data.get('ClosingPaymentDetails', '{}') or '{}')
                cash, gpay = float(closing_data.get("cashAmount", 0)), float(closing_data.get("gpayAmount", 0))
                if (total := cash + gpay) > 0:
                    self.payments_tree.insert("", "end", values=(closing_data.get("date", ""), "Final Loan Closure Payment", f"₹ {cash:,.2f}" if cash > 0 else "", f"₹ {gpay:,.2f}" if gpay > 0 else "", f"₹ {total:,.2f}"))
            except (json.JSONDecodeError, TypeError, ValueError) as e: print(f"Could not parse closing details: {e}")
                
    def _refresh_due_details_tree(self):
        for i in self.due_tree.get_children(): self.due_tree.delete(i)
        self.due_tree.tag_configure('existing', background='#EAEAEA')
        all_details = self.existing_due_details + self.new_due_details
        for i, detail in enumerate(all_details):
            total_int = detail.get('amount_of_month', 0) + detail.get('extra_interest', 0)
            tag = ('existing',) if i < len(self.existing_due_details) else ()
            self.due_tree.insert("", "end", iid=f"item_{i}", values=(detail.get('date'), detail.get('no_month'), detail.get('amount_of_month'), detail.get('reduced_amount'), detail.get('extra_amount'), detail.get('extra_interest'), detail.get('total_in'), detail.get('total_out'), total_int, detail.get('status')), tags=tag)
            
    def _add_months(self, source_date, months):
        month = source_date.month - 1 + int(months)
        year, month = source_date.year + month // 12, month % 12 + 1
        day = min(source_date.day, monthrange(year, month)[1])
        return datetime.date(year, month, day)

    def _log_capital_transaction(self, conn, t_type, amount, description):
        if amount <= 0: return
        cursor = conn.cursor()
        date, time = datetime.date.today().strftime("%d/%m/%Y"), datetime.datetime.now().strftime("%H:%M:%S")
        cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (date, time, t_type, amount, description))
        cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (date, time, t_type, amount, description))
    
    def _get_gpay_balance(self):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                result = conn.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM GpayCapitalAccount").fetchone()
                return result[0] if result and result[0] is not None else 0.0
        except sqlite3.Error: return 0.0

    def _log_gpay_capital_transaction(self, conn, t_type, amount, description):
        if amount <= 0: return
        cursor, date, time = conn.cursor(), datetime.date.today().strftime("%d/%m/%Y"), datetime.datetime.now().strftime("%H:%M:%S")
        daily_log_type = 'Incoming' if t_type == 'Credit' else 'Outgoing'
        cursor.execute("INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (date, time, daily_log_type, amount, description))
        cursor.execute("INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (date, time, t_type, amount, description))

    def _reset_due_section(self, silent=False):
        has_unsaved_data = False
        if self.new_due_details:
            for item in self.new_due_details:
                total = item.get('total_int_amt', 0) + item.get('reduced_amount', 0) + item.get('extra_amount', 0)
                if total > 0:
                    has_unsaved_data = True
                    break

        if has_unsaved_data:
            self.new_due_details.clear()
            self._refresh_due_details_tree()
            self._refresh_payments_tree()
            for var in [self.due_no_month, self.due_reduced_amount, self.due_extra_amount, self.due_gpay_amount]: 
                var.set(0.0)
            self.due_status.set("Due")
            self._calculate_due_entry()
            self._update_payment_fields()
            return

        if self.existing_due_details and not silent:
            last_item = self.existing_due_details[-1]
            date = last_item.get('date', 'Unknown')
            
            cash_paid = float(last_item.get('cashAmount', 0) or 0)
            gpay_paid = float(last_item.get('gpayAmount', 0) or 0)
            total_amt = cash_paid + gpay_paid
            
            msg = (f"Do you want to PERMANENTLY DELETE the last SAVED transaction?\n\n"
                   f"Date: {date}\n"
                   f"Total Amount: ₹ {total_amt:,.2f}\n\n"
                   f"This will revert the loan amount.")
            
            if messagebox.askyesno("Delete Last Transaction", msg, icon='warning'):
                self._delete_last_saved_transaction()
        
        else:
            if not silent:
                messagebox.showinfo("Info", "No entries to reset.")

    def _delete_last_saved_transaction(self):
        import json
        import datetime as dt
        import sqlite3
        import app_styles as styles
        from tkinter import messagebox
        import tkinter as tk

        if not hasattr(self, 'db_data') or not self.db_data:
            messagebox.showerror("Error", "No loan data loaded.")
            return

        if not self.existing_due_details:
            messagebox.showinfo("Info", "No due entries to delete.")
            return

        confirm = messagebox.askyesno("Confirm Delete", "Are you sure you want to delete the LAST saved due entry?\n\nThis will safely remove the payment from Daily Payments and your Cash/GPay Capital Accounts.")
        if not confirm:
            return

        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()

            # 1. Remove the last saved entry from the list
            last_entry = self.existing_due_details.pop()

            # --- EXTRACT DATA TO REVERSE FINANCIAL TRANSACTIONS ---
            del_date = last_entry.get('date')
            form_no = self.db_data.get('form_no')
            
            del_total_int = float(last_entry.get('total_int_amt', 0))
            del_cash = float(last_entry.get('cashAmount', 0))
            del_gpay = float(last_entry.get('gpayAmount', 0))

            # 2. Recalculate everything from the remaining history
            total_due_months = 0.0
            total_due_amt_month = 0.0
            cumulative_reduced = 0.0
            cumulative_extra = 0.0

            for detail in self.existing_due_details:
                total_due_months += float(detail.get('no_month', 0))
                total_due_amt_month += float(detail.get('total_int_amt', 0))
                if detail.get('status') == 'Due':
                    cumulative_reduced += float(detail.get('reduced_amount', 0))
                elif detail.get('status') == 'Extra':
                    cumulative_extra += float(detail.get('extra_amount', 0))

            # --- FIX 1: RESTORE PREVIOUS DUE DATE (INCLUDING 15 DAYS) ---
            # Safely parse the original loan date from the database to a datetime object
            loan_date_str = self.db_data.get('loan_date', '')
            base_loan_date = dt.datetime.strptime(loan_date_str, "%d/%m/%Y").date()

            # The initial base due date of the loan is exactly 1 year (12 months) from the loan date.
            original_due_date = self._add_months(base_loan_date, 12)

            full_months = int(total_due_months)
            has_half_month = (total_due_months - full_months) >= 0.5
            
            # Recalculate from the original due date instead of the loan date
            recalc_due_date = self._add_months(original_due_date, full_months)
            if has_half_month:
                recalc_due_date += dt.timedelta(days=15)

            # 3. Recalculate present amounts based on past transactions
            reverted_present = float(self.db_data.get('original_amount', 0)) - cumulative_reduced + cumulative_extra

            # Check if status needs to change back to Active based on the restored due date
            today = dt.datetime.now().date()
            new_status = 'Active'
            if today > recalc_due_date:
                new_status = 'OverDue'
                
            new_present_month_count = self.db_data.get('present_month_count', 0)

            # --- FIX 2: REVERSE FROM DAILY PAYMENTS (interest_log) ---
            if del_total_int > 0:
                cursor.execute("""DELETE FROM interest_log WHERE id = (
                                  SELECT id FROM interest_log 
                                  WHERE log_date = ? AND related_form_no = ? AND amount = ? 
                                  ORDER BY id DESC LIMIT 1)""", (del_date, form_no, del_total_int))

            # --- FIX 3: REVERSE FROM CASH / GPAY CAPITAL ACCOUNTS ---
            # Remove exact Cash amount from Cash Accounts
            if del_cash > 0:
                cursor.execute("""DELETE FROM MainCapitalAccount WHERE id = (
                                  SELECT id FROM MainCapitalAccount 
                                  WHERE transaction_date = ? AND amount = ? AND description LIKE ?
                                  ORDER BY id DESC LIMIT 1)""", (del_date, del_cash, f"%{form_no}%"))
                cursor.execute("""DELETE FROM capital_transactions WHERE id = (
                                  SELECT id FROM capital_transactions 
                                  WHERE transaction_date = ? AND amount = ? AND description LIKE ?
                                  ORDER BY id DESC LIMIT 1)""", (del_date, del_cash, f"%{form_no}%"))
                
            # Remove exact GPay amount from GPay Accounts
            if del_gpay > 0:
                cursor.execute("""DELETE FROM GpayCapitalAccount WHERE id = (
                                  SELECT id FROM GpayCapitalAccount 
                                  WHERE transaction_date = ? AND amount = ? AND description LIKE ?
                                  ORDER BY id DESC LIMIT 1)""", (del_date, del_gpay, f"%{form_no}%"))
                cursor.execute("""DELETE FROM GpayAccount WHERE id = (
                                  SELECT id FROM GpayAccount 
                                  WHERE transaction_date = ? AND amount = ? AND description LIKE ?
                                  ORDER BY id DESC LIMIT 1)""", (del_date, del_gpay, f"%{form_no}%"))

            # --- 4. UPDATE LOAN TABLE ---
            cursor.execute(f"""UPDATE {self.table_name} SET
                                due_month_count = ?, present_amount = ?, original_amount = ?,
                                due_amount_month = ?, present_month_count = ?,
                                due_details_all = ?, due_date = ?, status = ?,
                                updated_at = ? WHERE id = ?""", 
                           (total_due_months, reverted_present, self.db_data.get('original_amount', 0), total_due_amt_month, 
                            new_present_month_count,
                            json.dumps(self.existing_due_details, ensure_ascii=False),
                            recalc_due_date.strftime("%d/%m/%Y"), new_status,
                            dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            self.db_data['id']))

            conn.commit()
            messagebox.showinfo("Success", "Last due transaction reversed. Accounts & Daily Payments have been updated.")

            # Refresh UI
            self.search_entry.delete(0, tk.END)
            self.search_entry.insert(0, form_no)
            self._fetch_loan_data() 

        except Exception as e:
            messagebox.showerror("Error", f"Failed to reset transaction:\n{e}")
        finally:
            if 'conn' in locals() and conn:
                conn.close()

    def _clear_form(self):
        # --- FIX: Reset Card Status and forcibly end Edit Mode ---
        self.card_given.set(True)
        if hasattr(self, 'edit_mode') and self.edit_mode.get():
            self.edit_mode.set(False)
            if hasattr(self, 'edit_button'):
                self.edit_button.config(text="Edit", bg="#ffc107", fg="black")
            if hasattr(self, 'card_checkbox'):
                self.card_checkbox.config(state="disabled", disabledforeground="#6c757d")
                
        self.db_data = {}; self.existing_due_details.clear()
        prefix = "GL-" if self.loan_type.get() == "Gold" else "SL-"
        self.search_form_no.set(prefix)
        for var in [self.loan_date, self.due_date, self.name, self.father_name, self.phone, self.pincode, self.post, self.aadhaar, self.loan_status, self.closing_date_display]: var.set("")
        for widget in [self.address_text, self.notes_text]: widget.config(state='normal'); widget.delete('1.0', tk.END); widget.config(state='disabled')
        for tree in [self.items_tree, self.due_tree]:
            for i in tree.get_children(): tree.delete(i)
        self.total_weight.set(0.0)
        for var in [self.original_amount, self.present_amount, self.value_amount, self.total_items, self.one_month_interest, self.total_interest]: var.set(0)
        self.total_month_display.set("0")
        self.update_button.config(state='normal')
        self.customer_photo_data = None; self.item_photo_data = None
        self._update_photo_label(self.customer_photo_label, None, "Customer")
        self._update_photo_label(self.item_photo_label, None, "Item")
        self._reset_due_section(silent=True)
        
    def _toggle_edit_mode(self):
        if not self.db_data: messagebox.showerror("Error", "Please search for a customer first."); return
        self.edit_mode.set(not self.edit_mode.get())
        new_state, text_state = ('normal', 'normal') if self.edit_mode.get() else ('readonly', 'disabled')
        
        for widget in self.customer_widgets:
            widget.config(state=text_state if isinstance(widget, tk.Text) else new_state)
            
        if self.edit_mode.get(): 
            self.edit_button.config(text="Save Changes", bg="#28a745", fg="white")
            # --- FIX: Unlock the Card Checkbox during Edit Mode ---
            if hasattr(self, 'card_checkbox'):
                self.card_checkbox.config(state="normal", fg="#0056b3")
        else: 
            # --- FIX: Lock it back to Read-Only when leaving Edit Mode ---
            if hasattr(self, 'card_checkbox'):
                self.card_checkbox.config(state="disabled", disabledforeground="#6c757d")
            self._save_changes()

    def _update_photo_label(self, label, photo_data, description):
        try:
            if photo_data:
                img = Image.open(io.BytesIO(photo_data)).resize((150, 112), Image.Resampling.LANCZOS)
                img_tk = ImageTk.PhotoImage(img)
                label.config(image=img_tk, text=""); label.image = img_tk
            else:
                label.config(image=self.placeholder_photo, text=f"{description} Photo"); label.image = self.placeholder_photo
        except Exception:
            label.config(image=self.placeholder_photo, text=f"Error loading\n{description} photo"); label.image = self.placeholder_photo

    def _show_full_image(self, photo_data, title):
        if not photo_data:
            messagebox.showinfo("No Image", f"No {title.lower()} is available."); return
        try:
            win = tk.Toplevel(self); win.title(f"{title} - Full View"); win.attributes('-fullscreen', True)
            win.bind("<Escape>", lambda e: win.destroy())
            canvas = tk.Canvas(win, bg="black", highlightthickness=0); canvas.pack(fill=tk.BOTH, expand=True)
            img_pil = Image.open(io.BytesIO(photo_data))
            state = {'zoom': 1.0, 'img_tk': ImageTk.PhotoImage(img_pil)}
            img_id = canvas.create_image(self.winfo_screenwidth()/2, self.winfo_screenheight()/2, image=state['img_tk'], anchor="center")
            def zoom(e):
                if not (e.state & 4): return
                state['zoom'] *= 1.1 if e.delta > 0 else 0.9; state['zoom'] = max(0.1, min(state['zoom'], 5.0))
                new_size = (int(img_pil.width * state['zoom']), int(img_pil.height * state['zoom']))
                state['img_tk'] = ImageTk.PhotoImage(img_pil.resize(new_size, Image.Resampling.LANCZOS))
                canvas.itemconfig(img_id, image=state['img_tk'])
            def start_pan(e): canvas.scan_mark(e.x, e.y)
            def pan(e): canvas.scan_dragto(e.x, e.y, gain=1)
            canvas.bind("<MouseWheel>", zoom); canvas.bind("<ButtonPress-1>", start_pan); canvas.bind("<B1-Motion>", pan)
            win.transient(self); win.grab_set()
        except Exception as e:
            messagebox.showerror("Image Error", f"Could not open the full image: {e}")