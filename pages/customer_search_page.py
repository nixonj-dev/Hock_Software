# File: pages/customer_search_page.py
# ─── CHANGES FROM ORIGINAL ──────────────────────────────────────────────────
#  1. Imports SearchSettingsWindow and load_defaults from search_settings.py
#  2. __init__ calls _apply_saved_defaults() right after variable creation
#  3. A ⚙ Settings button is added to btn_frame (top-right button column)
#  4. _apply_saved_defaults() reads the JSON and pre-sets every filter var
#  5. WhatsApp Desktop Protocol (whatsapp://) integration
#  6. Advanced Print Filters matching active search place
#  7. NEW: Expanded SMS Mode Filters & "Sent Through" Database Logging
#  8. NEW: Dedicated "Sent Through" column in SMS Selection Table
# ────────────────────────────────────────────────────────────────────────────

import tkinter as tk
from tkinter import ttk, font, messagebox
import sqlite3
import datetime
from tkcalendar import DateEntry
from sms_handler import ADB_SMS_Sender
import app_styles as styles
import tempfile
import webbrowser
import os
import json
import re
from gateway_settings_window import GatewaySettingsWindow

# ── Settings helpers (new file) ───────────────────────────────────────────────
from pages.search_settings import SearchSettingsWindow, load_defaults

BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, "treeview_config.json")
SMS_TEMPLATE_FILE = os.path.join(BASE_DIR, "sms_template.json")
SEARCH_DEFAULTS_FILE = os.path.join(BASE_DIR, "search_defaults.json")


class CustomerSearchPage(tk.Frame):
    def __init__(self, parent, user_role='Employee'):
        super().__init__(parent, bg="#e6edee")
        self.parent = parent
        self.user_role = user_role

        self.takefocus = 1

        # ── All filter variables ──────────────────────────────────────────────
        self.search_place_var         = tk.StringVar(value="Default Loan Page")
        self.search_by_var            = tk.StringVar()
        self.search_term_var          = tk.StringVar()
        self.phone_search_var         = tk.StringVar()
        self.date_type_var            = tk.StringVar()
        self.loan_type_filter_var     = tk.StringVar(value="All")
        self.outer_place_filter_var   = tk.StringVar(value="All")
        self.outer_status_filter_var  = tk.StringVar(value="All") 
        self.outer_loan_type_filter_var = tk.StringVar(value="All")
        self.from_date_var            = tk.StringVar(value="01/01/2015")
        self.to_date_var              = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.sort_by_var              = tk.StringVar(value="By Date")
        self.status_filter_var        = tk.StringVar(value="All")

        # ── Advance Filter Variables (Notes & Call) ───────────────────────────
        self.adv_notes_status_var         = tk.StringVar(value="All")
        self.adv_notes_overdue_enable_var = tk.BooleanVar(value=False)
        self.adv_notes_overdue_date_var   = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))

        self.adv_call_status_var          = tk.StringVar(value="All")
        self.adv_call_date_enable_var     = tk.BooleanVar(value=False)
        self.adv_call_from_date_var       = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.adv_call_to_date_var         = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))

        # ── Column Collapse Tracking ──────────────────────────────────────────
        self.collapsed_at_col   = None
        self.full_display_order = []
        self.base_headings      = {}

        # Totals
        self.total_outer_amount_var   = tk.StringVar(value="")
        self.total_loan_amount_var    = tk.StringVar(value="")
        self.total_temp_amount_var    = tk.StringVar(value="")
        self.total_sale_amount_var    = tk.StringVar(value="")
        self.total_doc_charge_var     = tk.StringVar(value="")
        self.total_interest_var       = tk.StringVar(value="")
        self.total_due_interest_var   = tk.StringVar(value="")
        self.total_close_interest_var = tk.StringVar(value="")
        self.total_loan_sale_amount_var = tk.StringVar(value="")
        self.results_count_var        = tk.StringVar(value="")

        self._after_id  = None
        self.drag_data  = {"x": 0, "column": None}

        self._ensure_cl_columns()
        self.sort_by_var.trace_add("write", self._on_sort_change)

        # ── Apply saved defaults BEFORE building widgets ─────────────────
        self._apply_saved_defaults()

        self.bind("<Left>",  self._scroll_left)
        self.bind("<Right>", self._scroll_right)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.rowconfigure(3, weight=0)

        self._create_widgets()
        self._apply_place_settings(self.search_place_var.get())
        self._on_search_place_change()

        self.focus_set()

    def _ensure_cl_columns(self):
        """Ensures call_history and letter_history columns exist in all loan tables."""
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver", "temp_loans"]
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cur = conn.cursor()
                for t in tables:
                    try:
                        cur.execute(f"ALTER TABLE {t} ADD COLUMN call_history TEXT")
                    except sqlite3.OperationalError:
                        pass
                    try:
                        cur.execute(f"ALTER TABLE {t} ADD COLUMN letter_history TEXT")
                    except sqlite3.OperationalError:
                        pass
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    #  Load & apply saved defaults
    # ─────────────────────────────────────────────────────────────────────────

    def _open_gateway_settings(self):
        def on_saved():
            self.sms_sender = ADB_SMS_Sender()  # reload with new saved config

        GatewaySettingsWindow(self, on_saved=on_saved)

    def _apply_saved_defaults(self):
        """Always opens Customer Search on 'Default Loan Page' by default."""
        d = load_defaults()
        active_place = "Default Loan Page"
        self.search_place_var.set(active_place)
        self._apply_place_settings(active_place, d)

    def _apply_place_settings(self, place, config=None):
        """Loads and applies the saved filters specifically for the provided place."""
        if not config:
            config = load_defaults()
            
        p_data = config.get("places", {}).get(place, {})
        if not p_data: return

        self.search_by_var.set(p_data.get("search_by", ""))
        self.sort_by_var.set(p_data.get("sort_by", "By Date"))
        self.status_filter_var.set(p_data.get("status_filter", "All"))
        self.loan_type_filter_var.set(p_data.get("loan_type_filter", "All"))
        
        self.outer_place_filter_var.set(p_data.get("outer_place_filter", "All"))
        self.outer_status_filter_var.set(p_data.get("outer_status_filter", "All"))
        
        self.date_type_var.set(p_data.get("date_type", ""))
        self.from_date_var.set(p_data.get("from_date", "01/01/2015"))
        self.to_date_var.set(p_data.get("to_date", datetime.date.today().strftime("%d/%m/%Y")))
        
        try:
            if hasattr(self, 'from_date_entry'):
                self.from_date_entry.set_date(datetime.datetime.strptime(self.from_date_var.get(), "%d/%m/%Y").date())
            if hasattr(self, 'to_date_entry'):
                self.to_date_entry.set_date(datetime.datetime.strptime(self.to_date_var.get(), "%d/%m/%Y").date())
        except Exception:
            pass

    def _on_sort_change(self, *args):
        """Disables date filtering widgets when arranged by Form No."""
        if hasattr(self, 'date_type_combo') and hasattr(self, 'from_date_entry') and hasattr(self, 'to_date_entry'):
            if self.sort_by_var.get() == "By Form No":
                self.date_type_combo.config(state="disabled")
                self.from_date_entry.config(state="disabled")
                self.to_date_entry.config(state="disabled")
            else:
                self.date_type_combo.config(state="readonly")
                self.from_date_entry.config(state="normal")
                self.to_date_entry.config(state="normal")

    # ─────────────────────────────────────────────────────────────────────────
    #  Widget creation
    # ─────────────────────────────────────────────────────────────────────────

    def _scroll_left(self, event):
        if hasattr(self, 'tree'):
            self.tree.xview_scroll(-1000, "units")
        return "break"

    def _scroll_right(self, event):
        if hasattr(self, 'tree'):
            self.tree.xview_scroll(1000, "units")
        return "break"
        
    def _fast_hscroll(self, event):
        if hasattr(self, 'tree'):
            if event.num == 4:
                self.tree.xview_scroll(-1000, "units")  
            elif event.num == 5:
                self.tree.xview_scroll(1000, "units")   
            else:
                speed_multiplier = 1000 
                scroll_units = int(-1 * (event.delta / 120) * speed_multiplier)
                if scroll_units == 0:
                    scroll_units = -3 if event.delta > 0 else 3
                self.tree.xview_scroll(scroll_units, "units")
        return "break"

    def _create_widgets(self):
        search_frame = tk.Frame(self, bg="#ffffff", bd=1, relief="groove")
        search_frame.pack(side="top", fill="x", padx=0, pady=0)

        search_frame.columnconfigure(0, weight=1)
        filter_controls_frame = tk.Frame(search_frame, bg="#ffffff")
        filter_controls_frame.grid(row=0, column=0, sticky="ew", padx=(10, 5), pady=8)

        for i in range(12):
            filter_controls_frame.columnconfigure(i, weight=0)

        tk.Label(filter_controls_frame, text="Search Place:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=0, column=0, sticky="w")
        search_place_options = ["Default Loan Page", "Box Loan", "Outer Loan", "Temp Loan", "Sale"]
        search_place_combo = ttk.Combobox(
            filter_controls_frame, textvariable=self.search_place_var,
            values=search_place_options, font=("Arial", 11), state="readonly", width=15)
        search_place_combo.grid(row=0, column=1, sticky="w", padx=(5))
        search_place_combo.bind("<<ComboboxSelected>>", self._on_search_place_change)

        tk.Label(filter_controls_frame, text="Search:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=0, column=2, sticky="w")
        self.search_by_combo = ttk.Combobox(
            filter_controls_frame, textvariable=self.search_by_var,
            font=("Arial", 11), state="readonly", width=10)
        self.search_by_combo.grid(row=0, column=3, sticky="w", padx=2)
        self.search_by_combo.bind("<<ComboboxSelected>>", self._schedule_search)

        search_entry = tk.Entry(
            filter_controls_frame, textvariable=self.search_term_var,
            font=("Arial", 11), bg="#c3c8c7", relief="flat", width=15)
        search_entry.grid(row=0, column=4, sticky="w", padx=2)
        search_entry.bind("<KeyRelease>", self._schedule_search)

        phone_entry = tk.Entry(
            filter_controls_frame, textvariable=self.phone_search_var,
            font=("Arial", 11), bg="#c3c8c7", relief="flat", width=15)
        phone_entry.grid(row=0, column=5, sticky="w", padx=2)
        phone_entry.bind("<KeyRelease>", self._schedule_search)

        self.search_entry = search_entry
        self.after(100, lambda: self.search_entry.focus_set())

        tk.Label(filter_controls_frame, text="Filter Date By:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=0, column=6, sticky="w", pady=(10, 0))
        self.date_type_combo = ttk.Combobox(
            filter_controls_frame, textvariable=self.date_type_var,
            font=("Arial", 11), state="readonly", width=12)
        self.date_type_combo.grid(row=0, column=7, sticky="w", padx=(5), pady=(10, 0))
        self.date_type_combo.bind("<<ComboboxSelected>>", self._schedule_search)

        tk.Label(filter_controls_frame, text="From:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.from_date_entry = DateEntry(
            filter_controls_frame, textvariable=self.from_date_var,
            width=12, date_pattern='dd/mm/y', font=("Arial", 11))
        self.from_date_entry.grid(row=1, column=1, sticky="w", padx=(5), pady=(10, 0))
        self.from_date_entry.bind("<<DateEntrySelected>>", self._schedule_search)
        try:
            self.from_date_entry.set_date(
                datetime.datetime.strptime(self.from_date_var.get(), "%d/%m/%Y").date())
        except ValueError:
            self.from_date_entry.set_date("01/01/2015")

        tk.Label(filter_controls_frame, text="To:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=1, column=2, sticky="w", pady=(10, 0))
        self.to_date_entry = DateEntry(
            filter_controls_frame, textvariable=self.to_date_var,
            width=12, date_pattern='dd/mm/y', font=("Arial", 11))
        self.to_date_entry.grid(row=1, column=3, sticky="w", padx=(5), pady=(10, 0))
        self.to_date_entry.bind("<<DateEntrySelected>>", self._schedule_search)
        try:
            self.to_date_entry.set_date(
                datetime.datetime.strptime(self.to_date_var.get(), "%d/%m/%Y").date())
        except ValueError:
            self.to_date_entry.set_date(datetime.date.today())

        tk.Label(filter_controls_frame, text="Status:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=1, column=4, sticky="w", pady=(10, 0))
        self.status_button = tk.Button(
            filter_controls_frame, textvariable=self.status_filter_var,
            font=("Arial", 11), bg="#f0f0f0", relief="groove", anchor="w",
            command=self._open_status_selection_dialog, width=5)
        self.status_button.grid(row=1, column=5, sticky="w", padx=(5), pady=(10, 0))

        tk.Label(filter_controls_frame, text="Arrange:", font=("Arial", 11, "bold"),
                 bg="#ffffff").grid(row=1, column=6, sticky="w", pady=(10, 0))
        self.sort_combo = ttk.Combobox(
            filter_controls_frame, textvariable=self.sort_by_var,
            font=("Arial", 11), state="readonly",
            values=["By Form No", "By Date", "By SMS Date"], width=10)
        self.sort_combo.grid(row=1, column=7, sticky="w", padx=(5), pady=(10, 0))
        self.sort_combo.bind("<<ComboboxSelected>>", self._schedule_search)

        self.contextual_filter_frame = tk.Frame(filter_controls_frame, bg="#ffffff")
        self.contextual_filter_frame.grid(row=2, column=0, columnspan=10,
                                          sticky="w", pady=(10, 0))

        self.loan_type_label = tk.Label(
            self.contextual_filter_frame, text="Loan Type:",
            font=("Arial", 11, "bold"), bg="#ffffff")
        self.loan_type_button = tk.Button(
            self.contextual_filter_frame, textvariable=self.loan_type_filter_var,
            font=("Arial", 11), bg="#f0f0f0", relief="groove", anchor="w",
            command=self._open_loan_type_dialog, width=10)

        self.outer_status_label = tk.Label(
            self.contextual_filter_frame, text="Outer Status:",
            font=("Arial", 11, "bold"), bg="#ffffff")
        self.outer_status_button = tk.Button(
            self.contextual_filter_frame, textvariable=self.outer_status_filter_var,
            font=("Arial", 11), bg="#f0f0f0", relief="groove", anchor="w",
            command=self._open_outer_status_dialog, width=10)

        self.verification_button = tk.Button(
            self.contextual_filter_frame, text="Verification",
            font=("Arial", 11, "bold"), bg="#17a2b8", fg="white",
            relief="flat", command=self._open_verification_page)

        # --- NEW: Advance Filter Button Next to Verification Button ---
        self.advance_filter_button = tk.Button(
            self.contextual_filter_frame, text="🔍 Advance Filter",
            font=("Arial", 11, "bold"), bg="#6f42c1", fg="white",
            relief="flat", command=self._open_advance_filter_dialog)

        self.outer_place_label = tk.Label(
            self.contextual_filter_frame, text="Place:",
            font=("Arial", 11, "bold"), bg="#ffffff")
        self.outer_place_button = tk.Button(
            self.contextual_filter_frame, textvariable=self.outer_place_filter_var,
            font=("Arial", 11), bg="#f0f0f0", relief="groove", anchor="w",
            command=self._open_outer_place_dialog, width=10)

        self.outer_loan_type_label = tk.Label(
            self.contextual_filter_frame, text="Loan Type:",
            font=("Arial", 11, "bold"), bg="#ffffff")
        self.outer_loan_type_button = tk.Button(
            self.contextual_filter_frame, textvariable=self.outer_loan_type_filter_var,
            font=("Arial", 11), bg="#f0f0f0", relief="groove", anchor="w",
            command=self._open_outer_loan_type_dialog, width=10)

        btn_frame = tk.Frame(search_frame, bg="#ffffff")
        btn_frame.grid(row=0, column=1, sticky="ns", padx=(10, 15))

        settings_button = tk.Button(
            btn_frame, text="⚙ Settings",
            font=("Arial", 8, "bold"),
            bg="#6f42c1", fg="white", relief="flat", width=12,
            command=self._open_settings)
        settings_button.grid(row=0, column=0, pady=2)

        save_layout_button = tk.Button(
            btn_frame, text="Save Layout",
            font=("Arial", 8, "bold"),
            bg="#17a2b8", fg="white", relief="flat", width=12,
            command=self._save_current_layout)
        save_layout_button.grid(row=1, column=0, pady=2)

        print_button = tk.Button(
            btn_frame, text="Print",
            font=("Arial", 8, "bold"),
            bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat", width=12,
            command=self._print_results)
        print_button.grid(row=2, column=0, pady=2)

        sms_button = tk.Button(
            btn_frame, text="Send SMS",
            font=("Arial", 8, "bold"),
            bg="#28a745", fg="white", relief="flat", width=12,
            command=self._open_sms_dialog)
        sms_button.grid(row=3, column=0, pady=2)
        # --- NEW: Call & Letter Button ---
        cl_button = tk.Button(
            btn_frame, text="📞 C&L",
            font=("Arial", 8, "bold"),
            bg="#ffc107", fg="black", relief="flat", width=12,
            command=self._open_call_letter_dialog)
        cl_button.grid(row=4, column=0, pady=2)

        self.results_summary_frame = tk.Frame(self, bg="#2c3e50")
        self.results_summary_frame.pack(side="bottom", fill="x", padx=0, pady=(0, 0))

        self.results_info_frame = tk.Frame(self.results_summary_frame, bg="#2c3e50")
        self.results_info_frame.pack(side="left", padx=10, pady=5)

        self.results_count_label = tk.Label(
            self.results_info_frame, textvariable=self.results_count_var,
            font=("Arial", 8, "bold"), bg="#2c3e50", fg="white", anchor="w")
        self.results_count_label.pack(side="top", anchor="w")

        self.status_breakdown_var = tk.StringVar()
        self.status_breakdown_label = tk.Label(
            self.results_info_frame, textvariable=self.status_breakdown_var,
            font=("Arial", 10, "bold"), bg="#2c3e50", fg="#f1c40f", anchor="w")
        self.status_breakdown_label.pack(side="top", anchor="w")

        self.total_frame = tk.Frame(self.results_summary_frame, bg="#2c3e50")
        self.total_frame.pack(side="right", padx=10, pady=5)

        self.results_summary_frame.pack_forget()

        self.tree_container = tk.Frame(self, bg="#e6edee")
        self.tree_container.pack(side="top", fill="both", expand=True, padx=0, pady=(0, 0))

        self.after(100, lambda: self.search_entry.focus_set())

    # ─────────────────────────────────────────────────────────────────────────
    #  Helper functions
    # ─────────────────────────────────────────────────────────────────────────

    def _open_call_letter_dialog(self):
        current_items = self.tree.get_children()
        if not current_items:
            messagebox.showinfo("No Data", "No customers found in current filter to Call.", parent=self)
            return

        columns  = self.tree['columns']
        headings = {col: self.base_headings.get(col, col) for col in columns}

        non_copy_cols = [(i, col_id) for i, col_id in enumerate(columns) if not col_id.startswith("copy")]

        all_recipients = []
        for item_id in current_items:
            values = self.tree.item(item_id, 'values')
            val_len = len(values)
            row_data = {col_id: values[i] for i, col_id in non_copy_cols if i < val_len}
            all_recipients.append(row_data)

        from pages.call_letter_page import CallLetterWindow
        CallLetterWindow(self, all_recipients, columns, headings)

    def _slugify(self, text):
        import re
        s = str(text).strip().lower()
        s = re.sub(r'[^a-z0-9]+', '_', s)
        return s.strip('_')

    def _load_sms_template(self):
        data = styles.load_json_with_db_fallback(SMS_TEMPLATE_FILE, {"template": ""})
        return data.get("template", "") if isinstance(data, dict) else ""

    def _save_sms_template(self, template_text):
        return styles.save_json_and_db(SMS_TEMPLATE_FILE, {"template": template_text})

    def _load_column_config(self, place):
        config = styles.load_json_with_db_fallback(CONFIG_FILE, {})
        return config.get(place) if isinstance(config, dict) else None

    def _save_collapsed_state(self):
        """Automatically saves the collapsed column state to both JSON and DB."""
        place = self.search_place_var.get()
        try:
            full_config = styles.load_json_with_db_fallback(CONFIG_FILE, {})
            if not isinstance(full_config, dict):
                full_config = {}

            if place not in full_config:
                full_config[place] = {}

            full_config[place]["collapsed_at_col"] = self.collapsed_at_col
            if self.full_display_order:
                full_config[place]["order"] = list(self.full_display_order)

            styles.save_json_and_db(CONFIG_FILE, full_config)
        except Exception as e:
            print(f"Could not save collapsed column state: {e}")

    def _save_current_layout(self):
        place = self.search_place_var.get()
        if not hasattr(self, 'tree'):
            messagebox.showwarning("No Table", "There is no table layout to save.", parent=self)
            return
        try:
            current_order  = list(self.full_display_order) if self.full_display_order else list(self.tree['displaycolumns'])
            current_widths = {col: self.tree.column(col, 'width') for col in self.tree['columns']}
            full_config = styles.load_json_with_db_fallback(CONFIG_FILE, {})
            if not isinstance(full_config, dict):
                full_config = {}

            existing_place_cfg = full_config.get(place, {})
            existing_place_cfg["order"] = current_order
            existing_place_cfg["widths"] = current_widths
            existing_place_cfg["collapsed_at_col"] = self.collapsed_at_col
            full_config[place] = existing_place_cfg

            styles.save_json_and_db(CONFIG_FILE, full_config)
            messagebox.showinfo("Layout Saved",
                                f"The column layout for '{place}' has been saved to JSON & Database.",
                                parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save layout: {e}", parent=self)

    def _on_search_place_change(self, event=None):
        place = self.search_place_var.get()
        
        if event is not None:
            self._apply_place_settings(place)

        for widget in self.contextual_filter_frame.winfo_children():
            widget.pack_forget()
        self.results_summary_frame.pack_forget()

        if place in ["Default Loan Page", "Box Loan"]:
            self.date_type_combo['values'] = ["Loan Date", "Closing Date", "Due Date", "Loan & Close Date"]
            self.search_by_combo['values'] = ["Name", "Form No", "Father Name", "Phone", "Aadhaar No"]
            self.available_statuses = ["Active", "Closed", "OverDue", "Sold"]
            
            if place == "Box Loan":
                self.available_loan_types = ["BXG", "BXS"]
            else:
                self.available_loan_types = ["GL", "SL", "BG", "BS"]
            
            self.loan_type_label.pack(side="left", padx=(0, 5))
            self.loan_type_button.pack(side="left", padx=(0, 10))

            self.outer_place_label.pack(side="left", padx=(0, 5))
            self.outer_place_button.pack(side="left", padx=(0, 10))
            self._load_outer_places()
            
            self.outer_status_label.pack(side="left", padx=(0, 5))
            self.outer_status_button.pack(side="left", padx=(0, 10))

            self.verification_button.pack(side="left", padx=(10, 5))
            self.advance_filter_button.pack(side="left", padx=(5, 10))

        elif place == "Outer Loan":
            self.date_type_combo['values'] = ["Transaction Date", "Closing Date", "Loan & Close Date"]
            self.search_by_combo['values'] = ["Loan No", "Place", "Outer Loan No"]
            self.available_statuses = ["Outer Active", "Outer Closed", "Transferred", "Loan Active", "Loan Close", "Loan Overdue"]
            
            self.available_outer_loan_types = ["GL", "SL", "BG", "BS", "BXG", "BXS"]
            self.outer_place_label.pack(side="left", padx=(0, 5))
            self.outer_place_button.pack(side="left", padx=(0, 10))
            self.outer_loan_type_label.pack(side="left", padx=(0, 5))
            self.outer_loan_type_button.pack(side="left", padx=(0, 10))
            self._load_outer_places()

        elif place == "Temp Loan":
            self.date_type_combo['values'] = ["Transaction Date", "Closing Date", "Transaction & Close Date"]
            self.search_by_combo['values'] = ["Serial No", "Name", "Phone", "Linked Loan No"]
            self.available_statuses = ["Active", "Closed"]

        elif place == "Sale":
            self.date_type_combo['values'] = ["Sale Date"]
            self.search_by_combo['values'] = ["Receipt No", "Name", "Father Name", "Phone No", "Aadhaar No"]
            self.available_statuses = []

        if self.search_by_var.get() not in self.search_by_combo['values']:
            self.search_by_var.set(self.search_by_combo['values'][0] if self.search_by_combo['values'] else "")
        if self.date_type_var.get() not in self.date_type_combo['values']:
            self.date_type_var.set(self.date_type_combo['values'][0] if self.date_type_combo['values'] else "")

        current_statuses = self.status_filter_var.get().split(',')
        valid_statuses = [s for s in current_statuses if s in self.available_statuses or s == "All"]
        if not valid_statuses:
            self.status_filter_var.set("All")

        self.status_button.config(state="disabled" if not self.available_statuses else "normal")
        self._update_advance_filter_button_style()
        self._reconfigure_treeview(place)

        try:
            if hasattr(self, "search_entry"):
                self.after(100, lambda: self.search_entry.focus_set())
        except Exception:
            pass

    def _open_verification_page(self):
        current_items = self.tree.get_children()
        if not current_items:
            messagebox.showinfo("No Data", "No customers found in current filter.")
            return

        columns  = self.tree['columns']
        headings = {col: self.base_headings.get(col, self.tree.heading(col)['text']) for col in columns}

        display_columns = [c for c in columns if "copy" not in c.lower()]

        rows = []
        for item_id in current_items:
            values = self.tree.item(item_id, 'values')
            row_data = {}
            for i, col_id in enumerate(columns):
                if i < len(values):
                    row_data[col_id] = values[i]
            rows.append(row_data)

        search_place = self.search_place_var.get()

        dialog = tk.Toplevel(self)
        dialog.title(f"Loan Verification - {search_place}")
        dialog.geometry("1080x600")
        dialog.transient(self)
        dialog.grab_set()

        top_bar = tk.Frame(dialog, bg="#ffffff")
        top_bar.pack(fill="x", padx=15, pady=8)

        tk.Label(top_bar, text="Verification Date:", font=("Arial", 11, "bold"),
                 bg="#ffffff").pack(side="left", padx=(0, 5))
        date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        date_entry = DateEntry(top_bar, textvariable=date_var, width=12,
                               date_pattern='dd/mm/y', font=("Arial", 11))
        date_entry.pack(side="left", padx=(0, 20))

        tk.Label(top_bar, text="Show:", font=("Arial", 11, "bold"), bg="#ffffff").pack(side="left", padx=(0, 5))
        filter_var = tk.StringVar(value="All")
        filter_combo = ttk.Combobox(top_bar, textvariable=filter_var, state="readonly",
                                    values=["All", "Ticked (Verified)", "Unticked (Not Verified)"],
                                    width=20, font=("Arial", 10))
        filter_combo.pack(side="left", padx=(0, 20))

        total_count_var    = tk.StringVar(value="Total: 0")
        verified_count_var = tk.StringVar(value="Verified: 0")
        tk.Label(top_bar, textvariable=total_count_var, font=("Arial", 11, "bold"),
                 fg="#333", bg="#ffffff").pack(side="left", padx=10)
        tk.Label(top_bar, textvariable=verified_count_var, font=("Arial", 11, "bold"),
                 fg="green", bg="#ffffff").pack(side="left", padx=10)

        list_frame = tk.Frame(dialog)
        list_frame.pack(fill="both", expand=True, padx=15, pady=5)

        ver_columns = ["verify"] + display_columns
        ver_tree = ttk.Treeview(list_frame, columns=ver_columns, show="headings")

        def refresh_verify_heading():
            ver_tree.heading("verify", text=f"Verify ({date_var.get()})")

        refresh_verify_heading()
        ver_tree.column("verify", width=140, anchor="center")
        for col in display_columns:
            heading_text = headings.get(col, col)
            ver_tree.heading(col, text=heading_text)
            width = 220 if "address" in col.lower() else (150 if "name" in col.lower() else 110)
            anchor = "w" if ("address" in col.lower() or "name" in col.lower()) else "center"
            ver_tree.column(col, width=width, anchor=anchor)

        vscroll = ttk.Scrollbar(list_frame, orient="vertical", command=ver_tree.yview)
        hscroll = ttk.Scrollbar(list_frame, orient="horizontal", command=ver_tree.xview)
        ver_tree.configure(yscrollcommand=vscroll.set, xscrollcommand=hscroll.set)
        ver_tree.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")
        hscroll.grid(row=1, column=0, sticky="ew")
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        row_store = {}
        checked   = {}

        def get_form_no(r):
            return r.get('form_no', '')

        def update_counts():
            total_count_var.set(f"Total: {len(row_store)}")
            verified_count_var.set(f"Verified: {sum(1 for v in checked.values() if v)}")

        def build_row_values(r, iid):
            vals = ["☑" if checked[iid] else "☐"]
            for col in display_columns:
                vals.append(r.get(col, ''))
            return tuple(vals)

        def apply_display_filter():
            ver_tree.delete(*ver_tree.get_children())
            mode = filter_var.get()
            for iid, r in row_store.items():
                is_checked = checked[iid]
                if mode == "Ticked (Verified)" and not is_checked:
                    continue
                if mode == "Unticked (Not Verified)" and is_checked:
                    continue
                ver_tree.insert("", "end", iid=iid, values=build_row_values(r, iid))

        def load_verification_for_date():
            selected_date = date_var.get()
            verified_set = set()
            try:
                conn = sqlite3.connect(styles.DB_PATH, timeout=30.0)
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT form_no FROM loan_verification WHERE verification_date = ? AND verified = 1",
                    (selected_date,))
                verified_set = {r[0] for r in cursor.fetchall()}
                conn.close()
            except Exception as e:
                print(f"Error loading verification data: {e}")

            row_store.clear()
            checked.clear()
            refresh_verify_heading()

            for idx, r in enumerate(rows):
                iid = str(idx)
                row_store[iid] = r
                checked[iid] = get_form_no(r) in verified_set

            apply_display_filter()
            update_counts()

        def toggle_row(iid):
            checked[iid] = not checked[iid]
            vals = list(ver_tree.item(iid, "values"))
            vals[0] = "☑" if checked[iid] else "☐"
            ver_tree.item(iid, values=vals)
            update_counts()
            if filter_var.get() != "All":
                dialog.after(150, apply_display_filter)

        def on_ver_click(event):
            region = ver_tree.identify("region", event.x, event.y)
            if region != "cell":
                return
            col = ver_tree.identify_column(event.x)
            iid = ver_tree.identify_row(event.y)
            if not iid or col != "#1":
                return
            toggle_row(iid)

        def on_enter_key(event):
            sel = ver_tree.selection()
            if not sel:
                return
            iid = sel[0]
            next_item = ver_tree.next(iid)
            toggle_row(iid)
            if next_item:
                ver_tree.selection_set(next_item)
                ver_tree.focus(next_item)
                ver_tree.see(next_item)

        ver_tree.bind("<Button-1>", on_ver_click)
        ver_tree.bind("<Return>", on_enter_key)
        ver_tree.bind("<Left>", lambda e: ver_tree.xview_scroll(-1000, "units"))
        ver_tree.bind("<Right>", lambda e: ver_tree.xview_scroll(1000, "units"))
        date_entry.bind("<<DateEntrySelected>>", lambda e: load_verification_for_date())
        filter_combo.bind("<<ComboboxSelected>>", lambda e: apply_display_filter())

        def set_all_visible(state):
            for iid in ver_tree.get_children():
                checked[iid] = state
            apply_display_filter()
            update_counts()

        quick_btns = tk.Frame(dialog)
        quick_btns.pack(pady=(0, 5))
        tk.Button(quick_btns, text="✅ Tick All Visible", font=("Arial", 9, "bold"),
                  bg="#28a745", fg="white", command=lambda: set_all_visible(True)).pack(side="left", padx=5)
        tk.Button(quick_btns, text="⬜ Untick All Visible", font=("Arial", 9, "bold"),
                  bg="#6c757d", fg="white", command=lambda: set_all_visible(False)).pack(side="left", padx=5)

        def on_print_click():
            """Opens the Customer Search Print column selection dialog with 'Verification' added."""
            col_dialog = tk.Toplevel(dialog)
            col_dialog.title("Select Columns to Print (Customer Search + Verification)")
            col_dialog.geometry("460x640")
            col_dialog.transient(dialog)
            col_dialog.grab_set()

            tk.Label(col_dialog, text=f"Select columns for '{search_place}':",
                     font=styles.FONT_BODY_BOLD).pack(pady=(10, 5))

            tick_filter_frame = tk.LabelFrame(col_dialog, text="Filter by Verification Tick Mark", font=("Arial", 9, "bold"), padx=10, pady=6)
            tick_filter_frame.pack(fill="x", padx=20, pady=(0, 8))
            print_filter_var = tk.StringVar(value=filter_var.get())
            ttk.Combobox(
                tick_filter_frame,
                textvariable=print_filter_var,
                state="readonly",
                values=["All", "Ticked (Verified)", "Unticked (Not Verified)"],
                font=("Arial", 10)
            ).pack(fill="x")

            scroll_frame = tk.Frame(col_dialog)
            scroll_frame.pack(fill="both", expand=True, padx=20, pady=5)
            canvas2 = tk.Canvas(scroll_frame, highlightthickness=0)
            vsb2 = ttk.Scrollbar(scroll_frame, orient="vertical", command=canvas2.yview)
            inner2 = tk.Frame(canvas2)
            inner2.bind("<Configure>", lambda e: canvas2.configure(scrollregion=canvas2.bbox("all")))
            canvas2.create_window((0, 0), window=inner2, anchor="nw")
            canvas2.configure(yscrollcommand=vsb2.set)
            canvas2.pack(side="left", fill="both", expand=True)
            vsb2.pack(side="right", fill="y")

            def _on_wheel(event):
                canvas2.yview_scroll(int(-1 * (event.delta / 120)), "units")
            canvas2.bind("<Enter>", lambda e: canvas2.bind_all("<MouseWheel>", _on_wheel))
            canvas2.bind("<Leave>", lambda e: canvas2.unbind_all("<MouseWheel>"))

            cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
            saved_print_cols = cfg.get(search_place, {}).get("print_columns", []) if isinstance(cfg, dict) else []

            column_vars = {}

            ver_var = tk.BooleanVar(value=True if not saved_print_cols else ("Verification" in saved_print_cols or True))
            tk.Checkbutton(
                inner2, text="☑ Verification (Tick Status)", variable=ver_var,
                font=("Arial", 10, "bold"), fg="#0056b3"
            ).pack(anchor="w", pady=3)
            column_vars["Verification"] = ver_var
            ttk.Separator(inner2).pack(fill="x", pady=4)

            ordered_cols = list(self.full_display_order) if self.full_display_order else list(display_columns)
            for col_id in ordered_cols:
                if col_id not in display_columns:
                    continue
                heading = headings.get(col_id, col_id)
                if "📋" in heading:
                    continue
                var = tk.BooleanVar()
                if saved_print_cols:
                    var.set(heading in saved_print_cols)
                else:
                    var.set(heading not in ["Father's Name", "Address"])
                tk.Checkbutton(inner2, text=heading, variable=var, font=styles.FONT_BODY).pack(anchor="w", pady=2)
                column_vars[heading] = var

            def on_save_selection():
                selected_headings = [h for h, v in column_vars.items() if v.get()]
                try:
                    full_cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
                    if not isinstance(full_cfg, dict):
                        full_cfg = {}
                    if search_place not in full_cfg:
                        full_cfg[search_place] = {}
                    full_cfg[search_place]["print_columns"] = selected_headings
                    styles.save_json_and_db(CONFIG_FILE, full_cfg)
                    messagebox.showinfo("Saved", f"Print columns saved to JSON & Database for '{search_place}'!", parent=col_dialog)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to save print columns: {e}", parent=col_dialog)

            def do_print():
                selected_headings = [h for h, v in column_vars.items() if v.get()]
                if not selected_headings:
                    messagebox.showwarning("No Selection", "Please select at least one column to print.", parent=col_dialog)
                    return

                mode = print_filter_var.get()
                rows_to_print = []
                for iid, r in row_store.items():
                    is_checked = checked[iid]
                    if mode == "Ticked (Verified)" and not is_checked:
                        continue
                    if mode == "Unticked (Not Verified)" and is_checked:
                        continue
                    rows_to_print.append((is_checked, r))

                if not rows_to_print:
                    messagebox.showinfo("No Matching Rows", f"No rows match the filter '{mode}'.", parent=col_dialog)
                    return

                col_dialog.destroy()
                self._generate_verification_print(
                    rows_to_print, selected_headings, headings, date_var.get(), search_place, mode
                )

            btn_bar = tk.Frame(col_dialog)
            btn_bar.pack(pady=15)
            tk.Button(btn_bar, text="Generate Report", command=do_print,
                      font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=5)
            tk.Button(btn_bar, text="💾 Save Selection", command=on_save_selection,
                      font=styles.FONT_BODY_BOLD, bg="#17a2b8", fg="white").pack(side="left", padx=5)
            tk.Button(btn_bar, text="Cancel", command=col_dialog.destroy,
                      font=styles.FONT_BODY_BOLD).pack(side="left", padx=5)

        def on_save():
            selected_date = date_var.get()
            try:
                conn = sqlite3.connect(styles.DB_PATH, timeout=30.0)
                cursor = conn.cursor()
                for iid, r in row_store.items():
                    loan_no = get_form_no(r)
                    if not loan_no:
                        continue
                    is_checked = 1 if checked[iid] else 0
                    cursor.execute("""
                        INSERT INTO loan_verification (form_no, verification_date, verified)
                        VALUES (?, ?, ?)
                        ON CONFLICT(form_no, verification_date)
                        DO UPDATE SET verified = excluded.verified
                    """, (loan_no, selected_date, is_checked))
                conn.commit()
                conn.close()
                messagebox.showinfo("Saved", f"Verification saved for {selected_date}.", parent=dialog)
                load_verification_for_date()
            except Exception as e:
                messagebox.showerror("Database Error", f"Failed to save verification: {e}", parent=dialog)

        btn_frame = tk.Frame(dialog)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="📄 Print", font=("Arial", 10, "bold"),
                  bg="#17a2b8", fg="white", padx=15, command=on_print_click).pack(side="left", padx=10)
        tk.Button(btn_frame, text="💾 Save Verification", font=("Arial", 10, "bold"),
                  bg=styles.COLOR_ACCENT_GREEN, fg="white", padx=15, command=on_save).pack(side="left", padx=10)

        load_verification_for_date()

    def _open_column_selection_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Columns to Print")
        dialog.geometry("450x600")
        dialog.transient(self)
        dialog.grab_set()

        place = self.search_place_var.get()
        tk.Label(dialog, text=f"Select columns for '{place}':", font=styles.FONT_BODY_BOLD).pack(pady=10)

        scroll_frame = tk.Frame(dialog)
        scroll_frame.pack(fill="both", expand=True, padx=20, pady=5)
        
        canvas = tk.Canvas(scroll_frame, highlightthickness=0)
        vsb = ttk.Scrollbar(scroll_frame, orient="vertical", command=canvas.yview)
        inner_frame = tk.Frame(canvas)
        
        inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner_frame, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
        saved_print_cols = cfg.get(place, {}).get("print_columns", []) if isinstance(cfg, dict) else []

        column_vars = {}
        all_columns = list(self.full_display_order) if self.full_display_order else list(self.tree["columns"])
        
        for col_id in all_columns:
            heading = self.base_headings.get(col_id, self.tree.heading(col_id, "text"))
            if "📋" in heading:
                continue
            
            var = tk.BooleanVar()
            if saved_print_cols:
                var.set(heading in saved_print_cols)
            else:
                var.set(heading not in ["Father's Name", "Address"])
                    
            tk.Checkbutton(inner_frame, text=heading, variable=var, font=styles.FONT_BODY).pack(anchor="w", pady=2)
            column_vars[heading] = var

        def on_save_selection():
            selected_columns = [heading for heading, var in column_vars.items() if var.get()]
            try:
                full_config = styles.load_json_with_db_fallback(CONFIG_FILE, {})
                if not isinstance(full_config, dict):
                    full_config = {}
                    
                if place not in full_config:
                    full_config[place] = {}
                    
                full_config[place]["print_columns"] = selected_columns
                styles.save_json_and_db(CONFIG_FILE, full_config)
                    
                messagebox.showinfo("Saved", f"Print columns saved to JSON & Database for '{place}'!", parent=dialog)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save print columns: {e}", parent=dialog)

        def on_generate():
            selected_columns = [heading for heading, var in column_vars.items() if var.get()]
            if not selected_columns:
                messagebox.showwarning("No Selection", "Please select at least one column to print.", parent=dialog)
                return
            dialog.destroy()
            self._generate_print_html(selected_columns)

        btn_frame = tk.Frame(dialog)
        btn_frame.pack(pady=15)
        
        tk.Button(btn_frame, text="Generate Report", command=on_generate,
                  font=styles.FONT_BODY_BOLD,
                  bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=5)
                  
        tk.Button(btn_frame, text="💾 Save Selection", command=on_save_selection,
                  font=styles.FONT_BODY_BOLD,
                  bg="#17a2b8", fg="white").pack(side="left", padx=5)
                  
        tk.Button(btn_frame, text="Cancel", command=dialog.destroy,
                  font=styles.FONT_BODY_BOLD).pack(side="left", padx=5)


    def _parse_amount(self, raw):
        try:
            if raw is None:
                return None
            s = str(raw).replace("₹", "").replace(",", "").strip()
            if s == "" or s.upper() == "NULL":
                return None
            return float(s)
        except Exception:
            return None

    def _parse_ddmmyyyy(self, raw):
        """Safely parses standard date and split date string if mode is appended."""
        try:
            s = str(raw).strip()
            if not s or s.upper() in ["NULL", "NONE"]:
                return None
            s = s.split(" | ")[0].strip()
            return datetime.datetime.strptime(s, "%d/%m/%Y").date()
        except Exception:
            return None

    def _open_sms_dialog(self):
        current_items = self.tree.get_children()
        if not current_items:
            messagebox.showinfo("No Data", "No customers found in current filter.")
            return

        columns  = self.tree['columns']
        headings = {col: self.tree.heading(col)['text'] for col in columns}

        phone_col_id = None
        for col_id, heading_text in headings.items():
            if "phone" in heading_text.lower():
                phone_col_id = col_id
                break
        if not phone_col_id:
            for col_id in columns:
                if "phone" in col_id.lower():
                    phone_col_id = col_id
                    break
        phone_idx = list(columns).index(phone_col_id) if phone_col_id else -1

        status_col_id = None
        for col_id in columns:
            if "status" in col_id.lower():
                status_col_id = col_id
                break
        status_idx = list(columns).index(status_col_id) if status_col_id else -1

        all_recipients = []
        available_var_keys = set()

        for item_id in current_items:
            values   = self.tree.item(item_id, 'values')
            row_data = {}

            for i, col_id in enumerate(columns):
                if i < len(values):
                    val = values[i]
                    if val == "📋":
                        continue
                        
                    heading_key = self._slugify(headings[col_id])
                    
                    if heading_key == "item_name" and isinstance(val, str):
                        import re
                        val = re.sub(r'-[\d\.]+g', '', val, flags=re.IGNORECASE)
                    
                    row_data[col_id] = val
                    if heading_key:
                        row_data[heading_key] = val
                        available_var_keys.add(heading_key)

            status_valid   = True
            current_status = "Unknown"
            if status_idx != -1 and status_idx < len(values):
                current_status = str(values[status_idx]).strip()
                if current_status.lower() not in ['active', 'overdue']:
                    status_valid = False

            phone_valid = False
            phone       = ""
            if phone_idx != -1 and phone_idx < len(values):
                phone = str(values[phone_idx]).strip()
            else:
                for val in values:
                    clean_val = "".join(filter(str.isdigit, str(val)))
                    if len(clean_val) >= 10:
                        phone = clean_val
                        break

            clean_phone = "".join(filter(str.isdigit, phone))
            if len(clean_phone) >= 10:
                phone_valid = True
                row_data['phone'] = clean_phone
            elif phone:
                row_data['phone'] = phone

            row_data['is_valid'] = status_valid and phone_valid
            if not row_data['is_valid']:
                reasons = []
                if not status_valid: reasons.append(f"Status: {current_status}")
                if not phone_valid:  reasons.append("No/Invalid Phone")
                row_data['invalidation_reason'] = ", ".join(reasons)

            all_recipients.append(row_data)

        if not all_recipients:
            messagebox.showinfo("No Data", "No data available to process.")
            return

        # ── DIALOG WINDOW ────────────────────────────────────────────────
        dialog = tk.Toplevel(self)
        dialog.title("SMS Manager")
        dialog.geometry("1200x650")
        dialog.minsize(900, 550)
        dialog.resizable(True, True)
        # Do NOT call dialog.transient(self) so native OS Minimize [-] and Maximize [□] buttons appear
        dialog.grab_set()

        outer_container = tk.Frame(dialog)
        outer_container.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer_container, highlightthickness=0)
        v_main_scroll = ttk.Scrollbar(outer_container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=v_main_scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        v_main_scroll.pack(side="right", fill="y")

        main_frame = tk.Frame(canvas, padx=12, pady=8)
        main_frame_window = canvas.create_window((0, 0), window=main_frame, anchor="nw")

        def _on_main_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        main_frame.bind("<Configure>", _on_main_frame_configure)

        def _on_canvas_configure(event):
            canvas.itemconfig(main_frame_window, width=event.width)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        # ── MODE SWITCH: SMS Send vs SMS Report ─────────────────────────
        mode_var = tk.StringVar(value="send")
        mode_bar = tk.Frame(main_frame, bg="#2c3e50")
        mode_bar.pack(fill="x", pady=(0, 6))
        tk.Radiobutton(mode_bar, text="📤 SMS Send", variable=mode_var, value="send",
                       font=("Arial", 10, "bold"), bg="#2c3e50", fg="white",
                       selectcolor="#34495e", activebackground="#2c3e50",
                       activeforeground="white", indicatoron=True,
                       command=lambda: on_mode_change()).pack(side="left", padx=15, pady=6)
        tk.Radiobutton(mode_bar, text="📊 SMS Report", variable=mode_var, value="report",
                       font=("Arial", 10, "bold"), bg="#2c3e50", fg="white",
                       selectcolor="#34495e", activebackground="#2c3e50",
                       activeforeground="white", indicatoron=True,
                       command=lambda: on_mode_change()).pack(side="left", padx=15, pady=6)

        # ── HEADER COUNTS (dynamic, based on what's showing) ────────────
        header_frame = tk.Frame(main_frame)
        header_frame.pack(fill="x", pady=(0, 6))
        valid_count_var   = tk.StringVar(value="Valid: 0")
        invalid_count_var = tk.StringVar(value="Invalid: 0")
        showing_count_var = tk.StringVar(value="Showing: 0")
        selected_count_var = tk.StringVar(value="Selected: 0")
        unselected_count_var = tk.StringVar(value="Not Selected: 0")
        
        tk.Label(header_frame, textvariable=valid_count_var, font=("Arial", 10, "bold"), fg="green").pack(side="left", padx=8)
        tk.Label(header_frame, text="|", fg="#ccc").pack(side="left")
        tk.Label(header_frame, textvariable=invalid_count_var, font=("Arial", 10, "bold"), fg="red").pack(side="left", padx=8)
        tk.Label(header_frame, text="|", fg="#ccc").pack(side="left")
        tk.Label(header_frame, textvariable=showing_count_var, font=("Arial", 10, "bold"), fg="#333").pack(side="left", padx=8)
        tk.Label(header_frame, text="|", fg="#ccc").pack(side="left")
        tk.Label(header_frame, textvariable=selected_count_var, font=("Arial", 10, "bold"), fg="#007bff").pack(side="left", padx=8)
        tk.Label(header_frame, text="|", fg="#ccc").pack(side="left")
        tk.Label(header_frame, textvariable=unselected_count_var, font=("Arial", 10, "bold"), fg="#fd7e14").pack(side="left", padx=8)

        def update_selection_counts():
            sel = 0
            unsel = 0
            for iid in sel_tree.get_children():
                if checked.get(iid, False):
                    sel += 1
                else:
                    unsel += 1
            selected_count_var.set(f"Selected: {sel}")
            unselected_count_var.set(f"Not Selected: {unsel}")

        # ── ADVANCED FILTERS ────────────────────────────────────────────
        filter_box = tk.LabelFrame(main_frame, text="Filters", font=("Arial", 9, "bold"), padx=10, pady=6)
        filter_box.pack(fill="x", pady=(0, 6))

        # Row 0: Date Selection
        use_date_var = tk.BooleanVar(value=False)
        tk.Checkbutton(filter_box, text="Filter by Last SMS Date:", variable=use_date_var, font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", padx=3, pady=3)
        
        tk.Label(filter_box, text="From:").grid(row=0, column=1, sticky="e")
        sms_from_entry = DateEntry(filter_box, width=11, date_pattern='dd/mm/y', state='disabled')
        sms_from_entry.grid(row=0, column=2, padx=3)
        
        tk.Label(filter_box, text="To:").grid(row=0, column=3, sticky="e")
        sms_to_entry = DateEntry(filter_box, width=11, date_pattern='dd/mm/y', state='disabled')
        sms_to_entry.grid(row=0, column=4, padx=3)

        include_null_var = tk.BooleanVar(value=False)
        chk_include_null = tk.Checkbutton(filter_box, text="Include Never Sent", variable=include_null_var, state="disabled")
        chk_include_null.grid(row=0, column=5, padx=(15, 3), sticky="w")

        def toggle_date_entries(*args):
            state = 'normal' if use_date_var.get() else 'disabled'
            sms_from_entry.config(state=state)
            sms_to_entry.config(state=state)
            if not use_date_var.get():
                chk_include_null.config(state="disabled")
                include_null_var.set(False)
            else:
                chk_include_null.config(state="normal")
                
        use_date_var.trace("w", toggle_date_entries)

        # Row 1: Advanced Filters (Only visible in SEND mode)
        adv_frame = tk.Frame(filter_box)
        adv_frame.grid(row=1, column=0, columnspan=6, sticky="w")
        
        tk.Label(adv_frame, text="Amount From:").grid(row=0, column=0, sticky="w", padx=3, pady=3)
        amt_from_entry = tk.Entry(adv_frame, width=11)
        amt_from_entry.grid(row=0, column=1, padx=3)
        tk.Label(adv_frame, text="To:").grid(row=0, column=2, sticky="e")
        amt_to_entry = tk.Entry(adv_frame, width=11)
        amt_to_entry.grid(row=0, column=3, padx=3)

        tk.Label(adv_frame, text="Skip if messaged within:").grid(row=0, column=4, sticky="w", padx=(15, 3))
        days_since_entry = tk.Entry(adv_frame, width=6)
        days_since_entry.grid(row=0, column=5, sticky="w")
        tk.Label(adv_frame, text="days", fg="gray", font=("Arial", 8)).grid(row=0, column=6, sticky="w")

        tk.Label(adv_frame, text="Select First:").grid(row=1, column=0, sticky="w", padx=3, pady=3)
        select_first_entry = tk.Entry(adv_frame, width=8)
        select_first_entry.grid(row=1, column=1, sticky="w", padx=3)

        # Row 2: Valid Only & MULTI-SELECT SMS Mode (NEW FILTER)
        row2_frame = tk.Frame(filter_box)
        row2_frame.grid(row=2, column=0, columnspan=6, sticky="w", pady=(5,0))
        
        valid_only_var = tk.BooleanVar(value=True)
        tk.Checkbutton(row2_frame, text="Show Valid Only (untick = show Invalid only)",
                       variable=valid_only_var).pack(side="left", padx=(3, 15))

        tk.Label(row2_frame, text="Filter by Mode:").pack(side="left", padx=3)
        sms_mode_var = tk.StringVar(value="All")

        def open_mode_dialog():
            dlg = tk.Toplevel(dialog)
            dlg.title("Select Modes")
            dlg.geometry("300x320")
            dlg.transient(dialog)
            dlg.grab_set()
            
            options = ["All", "Message Sent WhatsApp", "Message Sent SMS", "Not Sent", "Not Included WhatsApp Sent", "Not Included SMS Sent"]
            
            vars_ = {}
            current_selection = sms_mode_var.get().split(',')
            all_var = tk.BooleanVar(value=("All" in current_selection))
            
            def on_all_toggle():
                if all_var.get():
                    for v in vars_.values(): v.set(False)
            
            tk.Checkbutton(dlg, text="All", variable=all_var, command=on_all_toggle, font=("Arial", 9, "bold")).pack(anchor="w", padx=20, pady=(10, 5))
            ttk.Separator(dlg).pack(fill="x", padx=20, pady=5)
            
            for opt in options:
                if opt == "All": continue
                var = tk.BooleanVar(value=(opt in current_selection))
                def on_item_toggle(v=var):
                    if v.get(): all_var.set(False)
                tk.Checkbutton(dlg, text=opt, variable=var, command=on_item_toggle).pack(anchor="w", padx=20, pady=2)
                vars_[opt] = var
                
            def on_apply():
                if all_var.get():
                    selected = ["All"]
                else:
                    selected = [opt for opt, v in vars_.items() if v.get()]
                sms_mode_var.set(",".join(selected) if selected else "All")
                dlg.destroy()
                apply_filters()
                
            tk.Button(dlg, text="Apply Filters", font=("Arial", 10, "bold"), bg="#007bff", fg="white", width=20, pady=5, command=on_apply).pack(pady=15)

        tk.Button(row2_frame, textvariable=sms_mode_var, width=35, anchor="w", command=open_mode_dialog, bg="#f8f9fa", relief="groove").pack(side="left", padx=3)

        filter_btn_row = tk.Frame(filter_box)
        filter_btn_row.grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))

        # ── UI WRAPPERS FOR EASY TOGGLING ─────────────────────────────
        template_container = tk.Frame(main_frame)
        template_container.pack(fill="x")
        
        list_container = tk.Frame(main_frame)
        list_container.pack(fill="x", pady=2)
        
        summary_container = tk.Frame(main_frame)
        summary_container.pack(fill="x", pady=2)
        
        action_container = tk.Frame(main_frame)
        action_container.pack(fill="x")

        # ── AVAILABLE VARIABLES + TEMPLATE (Inside template_container) ──
        top_controls_frame = tk.Frame(template_container)

        info_frame = tk.LabelFrame(top_controls_frame, text="Available Variables", font=("Arial", 8), padx=5, pady=4)
        info_frame.pack(fill="x")
        vars_text = ", ".join("{" + k + "}" for k in sorted(available_var_keys))
        tk.Label(info_frame, text=vars_text, fg="blue", wraplength=1350, justify="left").pack()

        tmpl_header = tk.Frame(top_controls_frame)
        tmpl_header.pack(fill="x", pady=(4, 0))
        tk.Label(tmpl_header, text="Message Template:", font=styles.FONT_BODY).pack(side="left")

        txt_msg = tk.Text(top_controls_frame, height=4, font=("Arial", 10))
        saved_template = self._load_sms_template()
        default_msg = saved_template or (
            "உயர்திரு {name}, தங்கள் கடன் எண் {form_no} (தேதி: {loan_date}) "
            "நிலுவையில் உள்ளது. தொகை: {amount}. இதை 10 நாட்களுக்குள் "
            "செலுத்துமாறு கேட்டுக்கொள்ளப்படுகிறது. - நியூ ஜீவா அன் கோ "
            "(No. 9, மலையாண்டித் தெரு, மணப்பாறை)")
        txt_msg.insert("1.0", default_msg)

        def on_save_template():
            template_text = txt_msg.get("1.0", "end-1c").strip()
            if not template_text:
                messagebox.showwarning("Empty", "Template is empty, nothing saved.", parent=dialog)
                return
            if self._save_sms_template(template_text):
                messagebox.showinfo("Saved", "Message template saved as default.", parent=dialog)

        tk.Button(tmpl_header, text="💾 Save Template", font=("Arial", 8, "bold"),
                  bg="#6f42c1", fg="white", command=on_save_template).pack(side="right")
        txt_msg.pack(fill="x", pady=4)
        top_controls_frame.pack(fill="x", pady=(0, 4))

        # ── SELECTION TABLE (Inside list_container) ─────────────────────
        recipients_label = tk.Label(list_container, text="Select recipients to send (uncheck to skip):",
                                    font=("Arial", 9, "bold"))
        recipients_label.pack(anchor="w", pady=(2, 2))

        list_frame = tk.Frame(list_container)
        list_frame.pack(fill="x", pady=2)

        sel_columns = ("send", "valid", "loan_no", "name", "father_name", "address",
                       "amount", "loan_date", "phone", "type", "last_sms", "sent_through")
        sel_tree = ttk.Treeview(list_frame, columns=sel_columns, show="headings", height=15)
        
        headers_map = {
            "send": "Send", "valid": "Valid", "loan_no": "Loan No", "name": "Name",
            "father_name": "Father Name", "address": "Address", "amount": "Loan Amount",
            "loan_date": "Loan Date", "phone": "Phone No", "type": "Type of Loan", 
            "last_sms": "Last SMS Date", "sent_through": "Sent Through"
        }
        widths_map = {
            "send": 45, "valid": 50, "loan_no": 95, "name": 140, "father_name": 140,
            "address": 200, "amount": 90, "loan_date": 90, "phone": 100, "type": 95, 
            "last_sms": 90, "sent_through": 125
        }
        for c in sel_columns:
            sel_tree.heading(c, text=headers_map[c])
            anchor = "center" if c in ("send", "valid", "loan_no", "loan_date", "phone", "type", "last_sms") else "w"
            if c == "amount": anchor = "e"
            sel_tree.column(c, width=widths_map[c], anchor=anchor)

        vscroll = ttk.Scrollbar(list_frame, orient="vertical", command=sel_tree.yview)
        hscroll = ttk.Scrollbar(list_frame, orient="horizontal", command=sel_tree.xview)
        sel_tree.configure(yscrollcommand=vscroll.set, xscrollcommand=hscroll.set)
        sel_tree.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")
        hscroll.grid(row=1, column=0, sticky="ew")
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        row_store = {}
        checked   = {}
        current_display_rows = []

        def get_field(row, *keys):
            for k in keys:
                v = row.get(k)
                if v not in (None, ''):
                    return v
            return ''

        def refresh_table(rows_to_show):
            current_display_rows.clear()
            current_display_rows.extend(rows_to_show)
            sel_tree.delete(*sel_tree.get_children())
            row_store.clear()
            checked.clear()
            v_count = i_count = 0
            
            for idx, r in enumerate(rows_to_show):
                iid = str(idx)
                row_store[iid] = r
                default_checked = bool(r.get('is_valid'))
                checked[iid] = default_checked
                if r.get('is_valid'): v_count += 1
                else: i_count += 1
                
                loan_no   = get_field(r, 'form_no')
                name      = get_field(r, 'name')
                father    = get_field(r, 'father_name')
                address   = get_field(r, 'address_full', 'address')
                amount    = get_field(r, 'amount', 'present_amount')
                loan_date = get_field(r, 'loan_date')
                phone_val = get_field(r, 'phone')
                ltype     = get_field(r, 'loan_type')
                
                last_sms_full  = str(r.get('last_sms_date') or 'NULL')
                if " | " in last_sms_full:
                    parts = last_sms_full.split(" | ")
                    last_sms = parts[0].strip()
                    sent_through = parts[1].strip()
                else:
                    last_sms = last_sms_full
                    if last_sms_full.upper() in ["NULL", "NONE", ""]:
                        sent_through = "-"
                    elif "WhatsApp" in last_sms_full:
                        sent_through = "WhatsApp"
                    else:
                        sent_through = "SMS"
                        
                sel_tree.insert("", "end", iid=iid, values=(
                    "☑" if default_checked else "☐",
                    "✅" if r.get('is_valid') else "❌",
                    loan_no, name, father, address, amount, loan_date, phone_val, ltype, last_sms, sent_through
                ))
                
            valid_count_var.set(f"Valid: {v_count}")
            invalid_count_var.set(f"Invalid: {i_count}")
            showing_count_var.set(f"Showing: {len(rows_to_show)}")
            update_selection_counts()

        def on_sel_click(event):
            region = sel_tree.identify("region", event.x, event.y)
            if region != "cell":
                return
            col = sel_tree.identify_column(event.x)
            iid = sel_tree.identify_row(event.y)
            if not iid or col != "#1":
                return
            checked[iid] = not checked[iid]
            vals = list(sel_tree.item(iid, "values"))
            vals[0] = "☑" if checked[iid] else "☐"
            sel_tree.item(iid, values=vals)
            update_selection_counts()
            
        sel_tree.bind("<Button-1>", on_sel_click)

        # ── DAILY SMS SUMMARY TABLE (Inside summary_container) ──────────
        summary_inner_frame = tk.LabelFrame(summary_container, text="Daily SMS Sent Summary", font=("Arial", 9, "bold"))
        summary_tree = ttk.Treeview(summary_inner_frame, columns=("date", "total"), show="headings", height=5)
        summary_tree.heading("date", text="Date")
        summary_tree.heading("total", text="Total SMS Sent")
        summary_tree.column("date", anchor="center", width=200)
        summary_tree.column("total", anchor="center", width=200)
        sum_scroll = ttk.Scrollbar(summary_inner_frame, orient="vertical", command=summary_tree.yview)
        summary_tree.configure(yscrollcommand=sum_scroll.set)
        summary_tree.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        sum_scroll.pack(side="right", fill="y", pady=5)
        summary_inner_frame.pack(fill="x", pady=5)

        # ── ACTIONS (Inside action_container) ───────────────────────────
        check_btns = tk.Frame(action_container)
        check_btns.pack(pady=(4, 4))

        def select_all(state):
            for iid in sel_tree.get_children():
                checked[iid] = state
                vals = list(sel_tree.item(iid, "values"))
                vals[0] = "☑" if state else "☐"
                sel_tree.item(iid, values=vals)
            update_selection_counts()

        tk.Button(check_btns, text="Select All (Visible)", font=("Arial", 8),
                  command=lambda: select_all(True)).pack(side="left", padx=5)
        tk.Button(check_btns, text="Unselect All (Visible)", font=("Arial", 8),
                  command=lambda: select_all(False)).pack(side="left", padx=5)

        lbl_status = tk.Label(action_container, text="Ready", fg="blue", font=("Arial", 10, "bold"))
        lbl_status.pack(pady=4)

        btn_frame2 = tk.Frame(action_container)
        btn_frame2.pack(pady=8)

        # ── PRINT / GENERATE REPORT ─────────────────────────────────────
        def on_print_click():
            visible_valid   = [r for r in current_display_rows if r.get('is_valid')]
            visible_invalid = [r for r in current_display_rows if not r.get('is_valid')]
            self._show_report_type_selector(visible_valid, visible_invalid)

        btn_print = tk.Button(btn_frame2, text="📄 Print Report",
                              font=("Arial", 9, "bold"), bg="#17a2b8", fg="white",
                              padx=10, command=on_print_click)
        btn_print.pack(side="left", padx=10)

        # ── WHATSAPP SENDER ───────────────────────────────────────
        def on_whatsapp_click():
            selected_iids = [iid for iid, is_on in checked.items() if is_on and row_store[iid].get('is_valid')]
            if not selected_iids:
                messagebox.showerror("Error", "No valid recipients selected.", parent=dialog)
                return
                
            template = txt_msg.get("1.0", "end-1c").strip()
            if not template:
                messagebox.showerror("Error", "Message cannot be empty.", parent=dialog)
                return

            wa_win = tk.Toplevel(dialog)
            wa_win.title("WhatsApp Queue Manager")
            wa_win.geometry("500x380")
            wa_win.transient(dialog)
            wa_win.grab_set()
            wa_win.configure(bg="#e8f5e9")

            queue_iids = list(selected_iids)
            current_index = [0]

            tk.Label(wa_win, text="WhatsApp Sending Queue", font=("Arial", 14, "bold"), bg="#e8f5e9", fg="#2e7d32").pack(pady=10)
            lbl_progress = tk.Label(wa_win, text="", font=("Arial", 11), bg="#e8f5e9")
            lbl_progress.pack(pady=5)
            
            lbl_name = tk.Label(wa_win, text="", font=("Arial", 12, "bold"), bg="#e8f5e9", fg="#1565c0")
            lbl_name.pack(pady=10)

            def load_current():
                if current_index[0] >= len(queue_iids):
                    lbl_progress.config(text="All done!")
                    lbl_name.config(text="Queue Finished.")
                    btn_open.config(state="disabled")
                    btn_success.config(state="disabled")
                    btn_fail.config(state="disabled")
                    return

                iid = queue_iids[current_index[0]]
                data = row_store[iid]
                lbl_progress.config(text=f"Customer {current_index[0] + 1} of {len(queue_iids)}")
                lbl_name.config(text=f"Name: {data.get('name')} | Phone: {data.get('phone')}")

            def open_in_wa():
                iid = queue_iids[current_index[0]]
                data = row_store[iid]
                phone = data.get('phone', '').strip()
                if not phone.startswith('+91'): phone = '+91' + phone
                
                import urllib.parse
                msg = template
                for key, value in data.items():
                    if key is not None:
                        msg = msg.replace("{" + str(key) + "}", str(value) if value is not None else "")
                
                encoded_msg = urllib.parse.quote(msg)
                url = f"whatsapp://send?phone={phone}&text={encoded_msg}"
                
                import os
                import webbrowser
                try:
                    os.startfile(url)
                except Exception:
                    webbrowser.open(f"https://api.whatsapp.com/send?phone={phone}&text={encoded_msg}")

            def mark_success():
                iid = queue_iids[current_index[0]]
                data = row_store[iid]
                
                msg = template
                for key, value in data.items():
                    if key is not None:
                        msg = msg.replace("{" + str(key) + "}", str(value) if value is not None else "")
                        
                self._log_sms_to_db(data, f"(WhatsApp) {msg}")
                
                now_str = datetime.datetime.now().strftime('%d/%m/%Y')
                new_full_date = f"{now_str} | WhatsApp"
                data['last_sms_date'] = new_full_date 
                
                checked[iid] = False
                vals = list(sel_tree.item(iid, "values"))
                vals[0] = "☐"
                vals[10] = now_str
                vals[11] = "WhatsApp"
                sel_tree.item(iid, values=vals)
                update_selection_counts()
                
                current_index[0] += 1
                load_current()

            def mark_fail():
                current_index[0] += 1
                load_current()

            btn_open = tk.Button(wa_win, text="1. Open WhatsApp Web / App", font=("Arial", 12, "bold"), bg="#25D366", fg="white", command=open_in_wa, pady=8)
            btn_open.pack(fill="x", padx=40, pady=10)

            action_frame = tk.Frame(wa_win, bg="#e8f5e9")
            action_frame.pack(pady=10)

            btn_success = tk.Button(action_frame, text="2. Mark as Sent\n(Unticks for SMS)", font=("Arial", 10, "bold"), bg="#007bff", fg="white", command=mark_success, width=20, pady=5)
            btn_success.grid(row=0, column=0, padx=10)

            btn_fail = tk.Button(action_frame, text="Skip\n(Keeps Ticked for SMS)", font=("Arial", 10, "bold"), bg="#6c757d", fg="white", command=mark_fail, width=20, pady=5)
            btn_fail.grid(row=0, column=1, padx=10)
            
            tk.Label(wa_win, text="How to use:\n1. Click 'Open WhatsApp Web / App'.\n2. Press Enter in WhatsApp to send.\n3. Return here and click 'Mark as Sent'.", justify="left", bg="#e8f5e9", fg="#555").pack(pady=20)

            load_current()

        state_send = "normal" if any(r.get('is_valid') for r in all_recipients) else "disabled"
        
        btn_whatsapp = tk.Button(btn_frame2, text="📲 Send WhatsApp",
                                 font=("Arial", 9, "bold"), bg="#25D366", fg="white",
                                 padx=10, command=on_whatsapp_click, state=state_send)
        btn_whatsapp.pack(side="left", padx=10)

        # ── START SENDING (Normal SMS) ──────────────────────────────────
        def on_send():
            selected_recipients = [row_store[iid] for iid, is_on in checked.items()
                                    if is_on and row_store[iid].get('is_valid')]
            skipped_invalid_checked = [row_store[iid] for iid, is_on in checked.items()
                                        if is_on and not row_store[iid].get('is_valid')]

            if not selected_recipients:
                messagebox.showerror("Error", "No valid recipients selected to send.", parent=dialog)
                return

            template = txt_msg.get("1.0", "end-1c").strip()
            if not template:
                messagebox.showerror("Error", "Message cannot be empty.", parent=dialog)
                return

            sender = ADB_SMS_Sender()
            if not sender.check_device():
                messagebox.showerror("Connection Error",
                                     "Mobile Gateway Not Reachable! Check Connect Mobile settings.",
                                     parent=dialog)
                return

            warn_msg = f"Start sending to {len(selected_recipients)} people via Normal SMS?"
            if skipped_invalid_checked:
                warn_msg += f"\n\n({len(skipped_invalid_checked)} checked rows are invalid and will be skipped.)"
            if not messagebox.askyesno("Confirm", warn_msg, parent=dialog):
                return

            btn_send.config(state="disabled", text="Sending...")
            btn_print.config(state="disabled")
            btn_whatsapp.config(state="disabled")

            def progress_callback(sent, total):
                lbl_status.after(0, lambda: lbl_status.config(text=f"Sending... {sent}/{total}"))
                if sent == total:
                    messagebox.showinfo("Done", "Bulk SMS process completed.", parent=dialog)
                    self.after(0, self._perform_search)
                    btn_send.config(state="normal", text="🚀 Start SMS")
                    btn_print.config(state="normal")
                    btn_whatsapp.config(state="normal")

            def sms_success_wrapper(customer_data, message):
                self._log_sms_to_db(customer_data, message)
                
                now_str = datetime.datetime.now().strftime('%d/%m/%Y')
                new_full_date = f"{now_str} | SMS"
                
                form_no = customer_data.get('form_no') or customer_data.get('loan_no')
                for iid, r in row_store.items():
                    if r.get('form_no') == form_no or r.get('loan_no') == form_no:
                        r['last_sms_date'] = new_full_date
                        try:
                            vals = list(sel_tree.item(iid, "values"))
                            vals[10] = now_str
                            vals[11] = "SMS"
                            sel_tree.item(iid, values=vals)
                        except Exception:
                            pass

            sender.send_bulk_dynamic(
                selected_recipients, template,
                progress_callback=progress_callback,
                success_callback=sms_success_wrapper)

        btn_send = tk.Button(btn_frame2, text="🚀 Start SMS",
                             font=("Arial", 9, "bold"),
                             bg=styles.COLOR_ACCENT_GREEN, fg="white",
                             padx=10, command=on_send, state=state_send)
        btn_send.pack(side="left", padx=10)
        
        btn_connect = tk.Button(btn_frame2, text="📱 Connect Mobile",
                                font=("Arial", 9, "bold"),
                                bg="#fd7e14", fg="white",
                                padx=10, command=self._open_gateway_settings)
        btn_connect.pack(side="left", padx=10)

        # ── FILTER LOGIC ────────────────────────────────────────────────
        def apply_filters(*args):
            use_date = use_date_var.get()
            sms_from = self._parse_ddmmyyyy(sms_from_entry.get()) if use_date else None
            sms_to   = self._parse_ddmmyyyy(sms_to_entry.get()) if use_date else None
            
            include_null = include_null_var.get()
            show_valid_only = valid_only_var.get()
            is_report_mode = (mode_var.get() == "report")

            amt_from = None
            amt_to = None
            cutoff = None

            if not is_report_mode:
                amt_from = self._parse_amount(amt_from_entry.get())
                amt_to   = self._parse_amount(amt_to_entry.get())
                days_since_raw = days_since_entry.get().strip()
                if days_since_raw:
                    try:
                        days_since = int(days_since_raw)
                        cutoff = datetime.date.today() - datetime.timedelta(days=days_since)
                    except ValueError:
                        messagebox.showerror("Invalid Input", "Days must be a whole number.", parent=dialog)
                        return

            filtered = []
            daily_totals = {} 
            
            mode_filters = sms_mode_var.get().split(',')

            for r in all_recipients:
                last_sms_raw = str(r.get('last_sms_date') or "")
                last_sms_val = self._parse_ddmmyyyy(last_sms_raw)

                is_valid = r.get('is_valid', True)
                is_sent = last_sms_raw.upper() not in ["NULL", "NONE", ""] and last_sms_raw.strip() != ""
                is_wa = "WhatsApp" in last_sms_raw
                is_sms = is_sent and not is_wa

                # Check Multi-Select Mode Filters First
                if "All" not in mode_filters:
                    mode_matched = False
                    for m in mode_filters:
                        if m == "Not Sent" and not is_sent:
                            mode_matched = True
                        elif m == "Message Sent WhatsApp" and is_wa and is_valid:
                            mode_matched = True
                        elif m == "Message Sent SMS" and is_sms and is_valid:
                            mode_matched = True
                        elif m == "Not Included WhatsApp Sent" and is_wa and not is_valid:
                            mode_matched = True
                        elif m == "Not Included SMS Sent" and is_sms and not is_valid:
                            mode_matched = True
                            
                    if not mode_matched:
                        continue
                        
                    has_explicit_invalid = any("Not Included" in m for m in mode_filters)
                    has_explicit_valid = any("Message Sent" in m for m in mode_filters)
                    
                    if not has_explicit_invalid and not has_explicit_valid:
                        if show_valid_only and not is_valid: continue
                        if not show_valid_only and is_valid: continue
                else:
                    if show_valid_only and not is_valid: continue
                    if not show_valid_only and is_valid: continue

                if use_date:
                    if last_sms_val is None:
                        if is_report_mode or not include_null:
                            continue
                    else:
                        if sms_from is not None and last_sms_val < sms_from:
                            continue
                        if sms_to is not None and last_sms_val > sms_to:
                            continue

                if not is_report_mode:
                    amt_val = self._parse_amount(get_field(r, 'amount', 'present_amount'))
                    if amt_from is not None and (amt_val is None or amt_val < amt_from):
                        continue
                    if amt_to is not None and (amt_val is None or amt_val > amt_to):
                        continue
                    if cutoff is not None and last_sms_val is not None and last_sms_val > cutoff:
                        continue

                filtered.append(r)
                
                if is_report_mode and last_sms_val is not None:
                    date_str = last_sms_val.strftime("%d/%m/%Y")
                    daily_totals[date_str] = daily_totals.get(date_str, 0) + 1

            refresh_table(filtered)

            summary_tree.delete(*summary_tree.get_children())
            if is_report_mode:
                sorted_dates = sorted(daily_totals.keys(), key=lambda d: datetime.datetime.strptime(d, "%d/%m/%Y"), reverse=True)
                for d in sorted_dates:
                    summary_tree.insert("", "end", values=(d, daily_totals[d]))

            if not is_report_mode:
                sel_raw = select_first_entry.get().strip()
                if sel_raw:
                    try:
                        n = int(sel_raw)
                        for idx, iid in enumerate(row_store.keys()):
                            state = idx < n
                            checked[iid] = state
                            vals = list(sel_tree.item(iid, "values"))
                            vals[0] = "☑" if state else "☐"
                            sel_tree.item(iid, values=vals)
                        update_selection_counts()
                    except ValueError:
                        messagebox.showerror("Invalid Input", "Select First must be a whole number.", parent=dialog)

        sms_from_entry.bind("<<DateEntrySelected>>", apply_filters)
        sms_to_entry.bind("<<DateEntrySelected>>", apply_filters)

        def clear_filters():
            use_date_var.set(False)
            sms_from_entry.set_date(datetime.date.today())
            sms_to_entry.set_date(datetime.date.today())
            amt_from_entry.delete(0, "end")
            amt_to_entry.delete(0, "end")
            days_since_entry.delete(0, "end")
            select_first_entry.delete(0, "end")
            include_null_var.set(False)
            valid_only_var.set(True)
            sms_mode_var.set("All")
            apply_filters()

        tk.Button(filter_btn_row, text="Apply Filters", font=("Arial", 9, "bold"),
                  bg="#007bff", fg="white", command=apply_filters).pack(side="left", padx=5)
        tk.Button(filter_btn_row, text="Clear Filters", font=("Arial", 9, "bold"),
                  bg="#6c757d", fg="white", command=clear_filters).pack(side="left", padx=5)

        refresh_table(all_recipients)

        def on_mode_change():
            if mode_var.get() == "send":
                filter_box.config(text="Advanced Filters (Send Mode)")
                adv_frame.grid()
                chk_include_null.grid()
                top_controls_frame.pack(fill="x", pady=(0, 4))
                summary_container.pack_forget()
                check_btns.pack(pady=(4, 4))
                btn_send.pack(side="left", padx=10)
                btn_whatsapp.pack(side="left", padx=10)
                btn_connect.pack(side="left", padx=10)
                btn_print.config(text="📄 Print Report")
                recipients_label.config(text="Select recipients to send (uncheck to skip):")
            else:
                filter_box.config(text="Report Filters")
                adv_frame.grid_remove()
                chk_include_null.grid_remove()
                top_controls_frame.pack_forget()
                summary_container.pack(fill="x", pady=2)
                check_btns.pack_forget()
                btn_send.pack_forget()
                btn_whatsapp.pack_forget()
                btn_connect.pack_forget()
                btn_print.config(text="📄 Generate & Print Report")
                recipients_label.config(text="Recipients included in report (based on filters above):")
            
            apply_filters()

        on_mode_change()

    

    def _generate_verification_print(self, rows_to_print, selected_columns, headings, ver_date_str, search_place, ver_mode="All"):
        """Generates the Customer Search Print preview with the extra 'Verification' column and tick-filtered rows."""
        place = search_place
        report_title = f"Search Report: {place}"
        date_line = f"Period: {self.from_date_var.get()} to {self.to_date_var.get()}  |  Verification Date: {ver_date_str}"

        status          = self.status_filter_var.get()
        loan_type       = self.loan_type_filter_var.get()
        outer_place     = self.outer_place_filter_var.get()
        outer_status    = self.outer_status_filter_var.get()
        outer_loan_type = self.outer_loan_type_filter_var.get()
        sort_by         = self.sort_by_var.get()
        search_by       = self.search_by_var.get()
        search_term     = self.search_term_var.get().strip()
        phone_term      = self.phone_search_var.get().strip()
        date_type       = self.date_type_var.get()

        filters = [f"Search Place: {place}"]
        if search_term:
            filters.append(f"Search By {search_by}: '{search_term}'")
        if phone_term:
            filters.append(f"Phone: '{phone_term}'")
        filters.append(f"Date Filter: {date_type}")

        if place in ["Default Loan Page", "Box Loan"]:
            filters.append(f"Status: {status}")
            filters.append(f"Loan Type: {loan_type}")
            filters.append(f"Outer Place: {outer_place}")
            filters.append(f"Outer Status: {outer_status}")
        elif place == "Outer Loan":
            filters.append(f"Status: {status}")
            filters.append(f"Outer Place: {outer_place}")
            filters.append(f"Loan Type: {outer_loan_type}")
        elif place == "Temp Loan":
            filters.append(f"Status: {status}")

        filters.append(f"Verification Filter: {ver_mode} ({len(rows_to_print)} records)")
        filters.append(f"Arranged: {sort_by}")

        filter_string = " | ".join(filters)
        filter_details = f"<p class='filter-details'><b>Filters Applied:</b> {filter_string}</p>"

        if place in ["Default Loan Page", "Box Loan"]:
            loan_type_map = {
                "GL": "Gold Loan", "SL": "Silver Loan",
                "BG": "Big Gold Loan", "BS": "Big Silver Loan",
                "GL & SL": "Gold & Silver Loan",
                "BG & BS": "Big Gold & Big Silver Loan", "All": "All Loans"
            }
            loan_type_text = loan_type_map.get(self.loan_type_filter_var.get(), "Loan")
            report_title   = f"LOAN VERIFICATION REPORT ({loan_type_text})"
            date_line      = f"FROM {self.from_date_var.get()} TO {self.to_date_var.get()} &nbsp;|&nbsp; VERIFICATION DATE: {ver_date_str}"

        html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Verification Search Report</title>
        <style>
            @page {{ size: A4 landscape; margin: 1cm; }}
            body {{ font-family: Arial, sans-serif; font-size: 9pt; }}
            .header {{ text-align: center; margin-bottom: 20px;
                       border-bottom: 1px solid #333; padding-bottom: 10px; }}
            .header h1 {{ margin: 0; color: #2c3e50; font-size: 18pt; }}
            .header p  {{ margin: 2px 0; font-size: 10pt; color: #555; line-height: 1.4; }}
            .filter-details {{ font-size: 8pt; color: #666; text-align: center;
                               margin-top: 5px; border-top: 1px dotted #ccc;
                               padding-top: 5px; }}
            table {{ width:100%; border-collapse:collapse; margin-top: 10px; }}
            th, td {{ border:1px solid #ccc; padding:5px; text-align:left;
                      word-wrap: break-word; }}
            thead {{ background-color: #e8e8e8; font-weight: bold; }}
            tr:nth-child(even) {{ background-color: #f7f7f7; }}
            .amount {{ text-align: right; }}
            .nowrap {{ white-space: nowrap; }}
            .ver-tick {{ text-align: center; font-weight: bold; font-size: 11pt; }}
            .total-container {{ margin-top: 20px; page-break-inside: avoid; }}
            .total-table {{ width: 60%; margin-left: auto; border-collapse: collapse;
                            font-size: 10pt; }}
            .total-table td {{ border: 1px solid #333; padding: 8px; }}
            .total-label {{ font-weight: bold; background-color: #f0f0f0; }}
            .total-value {{ font-weight: bold; text-align: right; }}
        </style></head><body>
        <div class="header">
            <h1>{report_title}</h1>
            <p>{date_line}</p>
            {filter_details}
        </div>"""

        html += "<table><thead><tr>"
        for col_text in selected_columns:
            html += f"<th>{col_text}</th>"
        html += "</tr></thead><tbody>"

        column_map = {v: k for k, v in headings.items()}

        # Calculate dynamic totals for the tick-filtered rows
        tot_loan_amt = tot_doc = tot_int = tot_due_int = tot_close_int = tot_sale = 0.0
        tot_outer_amt = tot_temp_amt = 0.0

        for is_checked, r in rows_to_print:
            if place in ["Default Loan Page", "Box Loan"]:
                tot_loan_amt  += self._parse_amount(r.get('present_amount')) or 0.0
                tot_doc       += self._parse_amount(r.get('doc_charge')) or 0.0
                tot_int       += self._parse_amount(r.get('interest')) or 0.0
                tot_due_int   += self._parse_amount(r.get('total_due_int')) or 0.0
                tot_close_int += self._parse_amount(r.get('total_close_int')) or 0.0
                tot_sale      += self._parse_amount(r.get('sale_amount')) or 0.0
            elif place == "Outer Loan":
                tot_outer_amt += self._parse_amount(r.get('amount')) or 0.0
                tot_loan_amt  += self._parse_amount(r.get('loan_amount')) or 0.0
                tot_int       += self._parse_amount(r.get('interest')) or 0.0
                tot_doc       += self._parse_amount(r.get('doc_charge')) or 0.0
            elif place == "Temp Loan":
                tot_temp_amt  += self._parse_amount(r.get('amount')) or 0.0
            elif place == "Sale":
                tot_sale      += self._parse_amount(r.get('amount')) or 0.0

            html += "<tr>"
            for heading_text in selected_columns:
                if heading_text == "Verification":
                    tick_symbol = "☑ Verified" if is_checked else "☐ Not Verified"
                    html += f"<td class='ver-tick nowrap'>{tick_symbol}</td>"
                    continue

                col_id = column_map.get(heading_text)
                value_to_print = r.get(col_id, "") if col_id else ""
                class_attr_list = []
                if heading_text not in ["Name", "Father Name", "Father's Name", "Address",
                                        "Loan Type", "Item Name"]:
                    class_attr_list.append("nowrap")
                if ("amount" in heading_text.lower() or
                        "charge" in heading_text.lower() or
                        "int" in heading_text.lower()):
                    class_attr_list.append("amount")
                class_attr = f"class='{' '.join(class_attr_list)}'" if class_attr_list else ""
                html += f"<td {class_attr}>{value_to_print}</td>"
            html += "</tr>"

        html += "</tbody></table>"

        if self.user_role == 'Admin':
            html += "<div class='total-container'>"
            if place in ["Default Loan Page", "Box Loan"]:
                html += f"""
                <table class='total-table'>
                    <tr><td class='total-label'>Total Loan Amount</td>
                        <td class='total-value'>₹ {tot_loan_amt:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Doc Charge</td>
                        <td class='total-value'>₹ {tot_doc:,.2f}</td></tr>
                    <tr><td class='total-label'>Total 1M Interest</td>
                        <td class='total-value'>₹ {tot_int:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Due Interest</td>
                        <td class='total-value'>₹ {tot_due_int:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Close Interest</td>
                        <td class='total-value'>₹ {tot_close_int:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Sale Amount</td>
                        <td class='total-value'>₹ {tot_sale:,.2f}</td></tr>
                </table>"""
            elif place == "Outer Loan":
                html += f"""
                <table class='total-table'>
                    <tr><td class='total-label'>Total Outer Amount</td>
                        <td class='total-value'>₹ {tot_outer_amt:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Loan Amount</td>
                        <td class='total-value'>₹ {tot_loan_amt:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Interest</td>
                        <td class='total-value'>₹ {tot_int:,.2f}</td></tr>
                    <tr><td class='total-label'>Total Doc Charge</td>
                        <td class='total-value'>₹ {tot_doc:,.2f}</td></tr>
                </table>"""
            elif place == "Temp Loan":
                html += (f"<table class='total-table'>"
                         f"<tr><td class='total-label'>Total Temp Amount</td>"
                         f"<td class='total-value'>₹ {tot_temp_amt:,.2f}</td></tr>"
                         f"</table>")
            elif place == "Sale":
                html += (f"<table class='total-table'>"
                         f"<tr><td class='total-label'>Total Sale Amount</td>"
                         f"<td class='total-value'>₹ {tot_sale:,.2f}</td></tr>"
                         f"</table>")
            html += "</div>"

        html += "</body></html>"
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Print Error", f"Failed to generate report: {e}")

    def _show_report_type_selector(self, valid_data, invalid_data):
        select_win = tk.Toplevel(self)
        select_win.title("Select Report Type")
        select_win.geometry("350x200")
        select_win.transient(self)
        select_win.grab_set()
        tk.Label(select_win, text="Which report do you want to print?",
                 font=("Arial", 11, "bold")).pack(pady=20)

        def print_valid():
            select_win.destroy()
            self._open_sms_print_column_selection(valid_data, "Valid SMS Recipients")

        def print_invalid():
            select_win.destroy()
            self._open_sms_print_column_selection(invalid_data, "Invalid / Skipped Customers")

        btn_v = tk.Button(select_win, text=f"Valid List ({len(valid_data)})",
                          font=("Arial", 10), bg="#28a745", fg="white",
                          width=25, command=print_valid)
        btn_v.pack(pady=5)
        if not valid_data: btn_v.config(state="disabled")

        btn_i = tk.Button(select_win, text=f"Invalid List ({len(invalid_data)})",
                          font=("Arial", 10), bg="#dc3545", fg="white",
                          width=25, command=print_invalid)
        btn_i.pack(pady=5)
        if not invalid_data: btn_i.config(state="disabled")

        tk.Button(select_win, text="Cancel", command=select_win.destroy).pack(pady=10)

    def _open_sms_print_column_selection(self, recipients_data, report_title):
        if not recipients_data: return
        dialog = tk.Toplevel(self)
        dialog.title(f"Columns: {report_title}")
        dialog.geometry("350x600")
        dialog.transient(self)
        dialog.grab_set()
        tk.Label(dialog, text=f"Select columns for '{report_title}':",
                 font=("Arial", 10, "bold")).pack(pady=10)

        columns  = self.tree['columns']
        headings = {col: self.tree.heading(col)['text'] for col in columns}
        column_vars = {}
        chk_frame = tk.Frame(dialog)
        chk_frame.pack(fill="both", expand=True, padx=20)

        for col_id in columns:
            heading_text = headings.get(col_id, col_id)
            if "📋" in heading_text: continue
            var = tk.BooleanVar(value=True)
            tk.Checkbutton(chk_frame, text=heading_text, variable=var,
                           anchor="w").pack(fill="x")
            column_vars[col_id] = var

        if recipients_data and "invalidation_reason" in recipients_data[0]:
            var_reason = tk.BooleanVar(value=True)
            tk.Checkbutton(chk_frame, text="Invalid Reason", variable=var_reason,
                           anchor="w", fg="red").pack(fill="x")
            column_vars["invalidation_reason"] = var_reason

        def on_generate():
            selected_cols = [col_id for col_id, var in column_vars.items() if var.get()]
            if not selected_cols: return
            dialog.destroy()
            self._generate_sms_print_html(recipients_data, selected_cols, headings, report_title)

        tk.Button(dialog, text="Generate PDF/Print", bg="#17a2b8", fg="white",
                  command=on_generate).pack(pady=10)

    def _generate_sms_print_html(self, data, selected_col_ids, headings_map, title):
        html = """
        <html><head><style>
            body { font-family: Arial, sans-serif; font-size: 10pt; }
            table { width: 100%; border-collapse: collapse; margin-top: 10px; }
            th, td { border: 1px solid #ddd; padding: 6px; text-align: left; }
            th { background-color: #f2f2f2; }
            h2 { text-align: center; color: #333; }
            .reason { color: red; font-style: italic; }
        </style></head><body>
        """
        html += f"<h2>{title}</h2>"
        html += "<table><thead><tr>"
        for col_id in selected_col_ids:
            header_text = "Reason" if col_id == "invalidation_reason" else headings_map.get(col_id, col_id)
            html += f"<th>{header_text}</th>"
        html += "</tr></thead><tbody>"
        for row in data:
            html += "<tr>"
            for col_id in selected_col_ids:
                val       = row.get(col_id, "")
                css_class = "class='reason'" if col_id == "invalidation_reason" else ""
                html += f"<td {css_class}>{val}</td>"
            html += "</tr>"
        html += "</tbody></table></body></html>"
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html',
                                            encoding='utf-8') as f:
                f.write(html)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open print preview: {e}")

    def _log_sms_to_db(self, customer_data, message):
        form_no = customer_data.get('form_no') or customer_data.get('loan_no')
        if not form_no: return
        now = datetime.datetime.now()
        timestamp  = now.strftime("%d/%m/%Y %I:%M %p")
        
        # --- NEW LOGIC: Cleanly Tracks Mode ---
        mode = "WhatsApp" if "(WhatsApp)" in message else "SMS"
        sms_date_only = f"{now.strftime('%d/%m/%Y')} | {mode}"
        
        new_remark = f"-------------\n[{timestamp}] \n{mode.upper()} SENT: {message}\n"
        
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver",
                  "BoxLoanGold", "BoxLoanSilver"]
        try:
            conn   = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            for table in tables:
                cursor.execute(f"SELECT remarks FROM {table} WHERE form_no = ?", (form_no,))
                row = cursor.fetchone()
                if row:
                    current_remarks = row[0] if row[0] else ""
                    updated_remarks = f"{current_remarks}\n{new_remark}" if current_remarks else new_remark
                    cursor.execute(
                        f"UPDATE {table} SET remarks = ?, last_sms_date = ? WHERE form_no = ?",
                        (updated_remarks, sms_date_only, form_no))
                    conn.commit()
                    break
            conn.close()
        except Exception as e:
            print(f"Database Error saving SMS log: {e}")

    def _update_total_display(self, totals_data):
        for widget in self.total_frame.winfo_children():
            widget.destroy()
        if not totals_data: return
        CARD_BG  = "#34495e"
        LABEL_FG = "#bdc3c7"
        VALUE_FG = "#FFD700"
        for label_text, value_text in totals_data:
            card = tk.Frame(self.total_frame, bg=CARD_BG, padx=12, pady=5)
            card.pack(side="left", padx=6, pady=2)
            tk.Label(card, text=label_text.upper(), font=("Arial", 8),
                     fg=LABEL_FG, bg=CARD_BG).pack(side="top", anchor="w")
            tk.Label(card, text=value_text, font=("Arial", 11, "bold"),
                     fg=VALUE_FG, bg=CARD_BG).pack(side="top", anchor="w")




    def _on_header_release(self, event):
        self.drag_data["column"] = None
        self.drag_data["x"]      = 0

    def _on_cell_click(self, event):
        column_id = self.tree.identify_column(event.x)
        item_id   = self.tree.identify_row(event.y)
        if not item_id: return
        item_values = self.tree.item(item_id, "values")
        copy_text, text_type = "", ""
        place = self.search_place_var.get()
        if place in ["Default Loan Page", "Box Loan"]:
            col_index = int(column_id.replace("#", "")) - 1
            if col_index == 1:  copy_text, text_type = item_values[0],  "Form No"
            elif col_index == 3: copy_text, text_type = item_values[2], "Name"
            elif col_index == 5: copy_text, text_type = item_values[4], "Father's Name"
            elif col_index == 8: copy_text, text_type = item_values[7], "Phone No"
            elif col_index == 15: copy_text, text_type = item_values[14], "Aadhaar No"
        elif place == "Outer Loan":
            col_index = int(column_id.replace("#", "")) - 1
            if col_index == 1: copy_text, text_type = item_values[0], "Loan No"
            elif col_index == 6: copy_text, text_type = item_values[5], "Outer No"
        elif place in ["Temp Loan", "Sale"]:
            col_index = int(column_id.replace("#", "")) - 1
            if col_index == 0: copy_text, text_type = item_values[1], "ID"
        if copy_text:
            self.clipboard_clear()
            self.clipboard_append(copy_text)
            messagebox.showinfo("Copied", f"{text_type} '{copy_text}' copied to clipboard.",
                                parent=self)

    def _on_tree_press_handler(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "heading":
            self._on_header_press(event)
        elif region == "cell":
            self._on_cell_click(event)


    def _is_advance_filter_active(self):
        return (
            self.adv_notes_status_var.get() != "All"
            or self.adv_notes_overdue_enable_var.get()
            or self.adv_call_status_var.get() != "All"
            or self.adv_call_date_enable_var.get()
        )

    def _update_advance_filter_button_style(self):
        if not hasattr(self, 'advance_filter_button'):
            return
        if self._is_advance_filter_active():
            self.advance_filter_button.config(text="🔍 Advance Filter (ON)", bg="#e67e22", fg="white")
        else:
            self.advance_filter_button.config(text="🔍 Advance Filter", bg="#6f42c1", fg="white")

    def _open_advance_filter_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Advance Filter — Call & Notes (Letter)")
        dlg.geometry("520x540")
        dlg.transient(self)
        dlg.grab_set()
        dlg.configure(bg="#e6edee")

        dlg.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dlg.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dlg.winfo_height() // 2)
        dlg.geometry(f"+{x}+{y}")

        # ── 1. NOTES (LETTER / NOTICE DATE) FILTER SECTION ────────────────────
        notes_lf = tk.LabelFrame(dlg, text=" ✉ Notes / Letter Filter ", font=("Arial", 11, "bold"), bg="#ffffff", padx=12, pady=10)
        notes_lf.pack(fill="x", padx=15, pady=(12, 8))

        tk.Label(notes_lf, text="Notes Status (Multiple Selection):", font=("Arial", 10, "bold"), bg="#ffffff").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 5))

        curr_notes_sel = self.adv_notes_status_var.get().split(',')
        notes_all_var = tk.BooleanVar(value=("All" in curr_notes_sel))
        notes_active_var = tk.BooleanVar(value=("Notes Active" in curr_notes_sel))
        notes_not_active_var = tk.BooleanVar(value=("Not Active" in curr_notes_sel))

        def on_notes_all():
            if notes_all_var.get():
                notes_active_var.set(False)
                notes_not_active_var.set(False)

        def on_notes_opt():
            if notes_active_var.get() or notes_not_active_var.get():
                notes_all_var.set(False)

        tk.Checkbutton(notes_lf, text="All", variable=notes_all_var, command=on_notes_all, font=("Arial", 10, "bold"), bg="#ffffff").grid(row=1, column=0, sticky="w", padx=5)
        tk.Checkbutton(notes_lf, text="Notes Active", variable=notes_active_var, command=on_notes_opt, font=("Arial", 10), bg="#ffffff").grid(row=1, column=1, sticky="w", padx=5)
        tk.Checkbutton(notes_lf, text="Not Active", variable=notes_not_active_var, command=on_notes_opt, font=("Arial", 10), bg="#ffffff").grid(row=1, column=2, sticky="w", padx=5)

        ttk.Separator(notes_lf).grid(row=2, column=0, columnspan=3, sticky="ew", pady=8)

        overdue_enable_var = tk.BooleanVar(value=self.adv_notes_overdue_enable_var.get())
        tk.Checkbutton(
            notes_lf,
            text="Notes Date Overdue (Crossed Notes Date as of Selected Date):",
            variable=overdue_enable_var,
            font=("Arial", 10, "bold"),
            fg="#dc3545",
            bg="#ffffff"
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 5))

        tk.Label(notes_lf, text="Select Date:", font=("Arial", 10, "bold"), bg="#ffffff").grid(row=4, column=0, sticky="w", padx=5)
        overdue_date_entry = DateEntry(notes_lf, width=12, date_pattern='dd/mm/y', font=("Arial", 10))
        overdue_date_entry.grid(row=4, column=1, sticky="w", padx=5)
        try:
            overdue_date_entry.set_date(datetime.datetime.strptime(self.adv_notes_overdue_date_var.get(), "%d/%m/%Y").date())
        except Exception:
            overdue_date_entry.set_date(datetime.date.today())

        def toggle_overdue_date(*args):
            overdue_date_entry.config(state="normal" if overdue_enable_var.get() else "disabled")
        overdue_enable_var.trace_add("write", toggle_overdue_date)
        toggle_overdue_date()

        # ── 2. CALL FILTER SECTION ────────────────────────────────────────────
        call_lf = tk.LabelFrame(dlg, text=" 📞 Call Filter ", font=("Arial", 11, "bold"), bg="#ffffff", padx=12, pady=10)
        call_lf.pack(fill="x", padx=15, pady=8)

        tk.Label(call_lf, text="Call Status (Multiple Selection):", font=("Arial", 10, "bold"), bg="#ffffff").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 5))

        curr_call_sel = self.adv_call_status_var.get().split(',')
        call_all_var = tk.BooleanVar(value=("All" in curr_call_sel))
        call_opt_vars = {}
        call_options = ["NOT CALLED", "CALL TAKEN", "CALL NOT TAKEN"]

        def on_call_all():
            if call_all_var.get():
                for v in call_opt_vars.values():
                    v.set(False)

        def on_call_opt():
            if any(v.get() for v in call_opt_vars.values()):
                call_all_var.set(False)

        tk.Checkbutton(call_lf, text="All", variable=call_all_var, command=on_call_all, font=("Arial", 10, "bold"), bg="#ffffff").grid(row=1, column=0, sticky="w", padx=4)
        for idx, opt in enumerate(call_options, start=1):
            v = tk.BooleanVar(value=(opt in curr_call_sel))
            tk.Checkbutton(call_lf, text=opt, variable=v, command=on_call_opt, font=("Arial", 9), bg="#ffffff").grid(row=1, column=idx, sticky="w", padx=4)
            call_opt_vars[opt] = v

        ttk.Separator(call_lf).grid(row=2, column=0, columnspan=4, sticky="ew", pady=8)

        call_date_enable_var = tk.BooleanVar(value=self.adv_call_date_enable_var.get())
        tk.Checkbutton(
            call_lf,
            text="Filter by Call Date:",
            variable=call_date_enable_var,
            font=("Arial", 10, "bold"),
            fg="#0d6efd",
            bg="#ffffff"
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(2, 5))

        date_sub = tk.Frame(call_lf, bg="#ffffff")
        date_sub.grid(row=4, column=0, columnspan=4, sticky="w", padx=5)

        tk.Label(date_sub, text="From:", font=("Arial", 10, "bold"), bg="#ffffff").pack(side="left", padx=(0, 5))
        call_from_entry = DateEntry(date_sub, width=12, date_pattern='dd/mm/y', font=("Arial", 10))
        call_from_entry.pack(side="left", padx=(0, 15))

        tk.Label(date_sub, text="To:", font=("Arial", 10, "bold"), bg="#ffffff").pack(side="left", padx=(0, 5))
        call_to_entry = DateEntry(date_sub, width=12, date_pattern='dd/mm/y', font=("Arial", 10))
        call_to_entry.pack(side="left")

        try:
            call_from_entry.set_date(datetime.datetime.strptime(self.adv_call_from_date_var.get(), "%d/%m/%Y").date())
            call_to_entry.set_date(datetime.datetime.strptime(self.adv_call_to_date_var.get(), "%d/%m/%Y").date())
        except Exception:
            call_from_entry.set_date(datetime.date.today())
            call_to_entry.set_date(datetime.date.today())

        def toggle_call_dates(*args):
            st = "normal" if call_date_enable_var.get() else "disabled"
            call_from_entry.config(state=st)
            call_to_entry.config(state=st)
        call_date_enable_var.trace_add("write", toggle_call_dates)
        toggle_call_dates()

        # ── 3. ACTION BUTTONS ─────────────────────────────────────────────────
        def apply_adv_filters():
            if notes_all_var.get():
                self.adv_notes_status_var.set("All")
            else:
                n_sel = []
                if notes_active_var.get():
                    n_sel.append("Notes Active")
                if notes_not_active_var.get():
                    n_sel.append("Not Active")
                self.adv_notes_status_var.set(",".join(n_sel) if n_sel else "All")

            self.adv_notes_overdue_enable_var.set(overdue_enable_var.get())
            self.adv_notes_overdue_date_var.set(overdue_date_entry.get())

            if call_all_var.get():
                self.adv_call_status_var.set("All")
            else:
                c_sel = [opt for opt, v in call_opt_vars.items() if v.get()]
                self.adv_call_status_var.set(",".join(c_sel) if c_sel else "All")

            self.adv_call_date_enable_var.set(call_date_enable_var.get())
            self.adv_call_from_date_var.set(call_from_entry.get())
            self.adv_call_to_date_var.set(call_to_entry.get())

            self._update_advance_filter_button_style()
            dlg.destroy()
            self._perform_search()

        def reset_adv_filters():
            self.adv_notes_status_var.set("All")
            self.adv_notes_overdue_enable_var.set(False)
            self.adv_notes_overdue_date_var.set(datetime.date.today().strftime("%d/%m/%Y"))
            self.adv_call_status_var.set("All")
            self.adv_call_date_enable_var.set(False)
            self.adv_call_from_date_var.set(datetime.date.today().strftime("%d/%m/%Y"))
            self.adv_call_to_date_var.set(datetime.date.today().strftime("%d/%m/%Y"))
            self._update_advance_filter_button_style()
            dlg.destroy()
            self._perform_search()

        btn_bar = tk.Frame(dlg, bg="#e6edee")
        btn_bar.pack(fill="x", padx=15, pady=15)
        tk.Button(btn_bar, text="✅ Apply Advance Filter", font=("Arial", 11, "bold"), bg="#28a745", fg="white", padx=15, pady=6, command=apply_adv_filters).pack(side="left", expand=True, padx=5)
        tk.Button(btn_bar, text="🔄 Reset Filters", font=("Arial", 11, "bold"), bg="#dc3545", fg="white", padx=15, pady=6, command=reset_adv_filters).pack(side="left", expand=True, padx=5)

    def _open_outer_loan_type_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Loan Types")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x300")
        tk.Label(dialog, text="Select one or more types:").pack(pady=10)
        vars_ = {}
        current_selection = self.outer_loan_type_filter_var.get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))
        tk.Checkbutton(
            dialog, text="All", variable=all_var,
            command=lambda: (self.outer_loan_type_filter_var.set("All"),
                             dialog.destroy(), self._perform_search())
        ).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)
        if hasattr(self, 'available_outer_loan_types'):
            for loan_type in self.available_outer_loan_types:
                var = tk.BooleanVar(value=(loan_type in current_selection))
                tk.Checkbutton(dialog, text=loan_type, variable=var).pack(anchor="w", padx=20)
                vars_[loan_type] = var

        def on_apply():
            selected = [lt for lt, v in vars_.items() if v.get()]
            self.outer_loan_type_filter_var.set(",".join(selected) if selected else "All")
            dialog.destroy()
            self._perform_search()

        tk.Button(dialog, text="Apply", command=on_apply,
                  bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=10)

    def _open_loan_type_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Loan Types")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x300")
        
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="Select one or more types:").pack(pady=10)
        vars_ = {}
        current_selection = self.loan_type_filter_var.get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))
        
        tk.Checkbutton(
            dialog, text="All", variable=all_var,
            command=lambda: (self.loan_type_filter_var.set("All"),
                             dialog.destroy(), self._perform_search())
        ).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)
        
        for loan_type in getattr(self, 'available_loan_types', []):
            var = tk.BooleanVar(value=(loan_type in current_selection))
            tk.Checkbutton(dialog, text=loan_type, variable=var).pack(anchor="w", padx=20)
            vars_[loan_type] = var

        def on_apply():
            selected = [lt for lt, v in vars_.items() if v.get()]
            self.loan_type_filter_var.set(",".join(selected) if selected else "All")
            dialog.destroy()
            self._perform_search()

        tk.Button(dialog, text="Apply", command=on_apply, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=10)

    def _open_outer_status_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Outer Status")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x280") 
        
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="Select outer statuses:").pack(pady=10)
        vars_ = {}
        current_selection = getattr(self, 'outer_status_filter_var', tk.StringVar(value="All")).get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))
        
        tk.Checkbutton(
            dialog, text="All", variable=all_var,
            command=lambda: (self.outer_status_filter_var.set("All"), dialog.destroy(), self._perform_search())
        ).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)
        
        for stat in ["Active", "Outer Closed", "Transferred", "Not In Outer"]:
            var = tk.BooleanVar(value=(stat in current_selection))
            tk.Checkbutton(dialog, text=stat, variable=var).pack(anchor="w", padx=20)
            vars_[stat] = var

        def on_apply():
            selected = [s for s, v in vars_.items() if v.get()]
            self.outer_status_filter_var.set(",".join(selected) if selected else "All")
            dialog.destroy()
            self._perform_search()

        tk.Button(dialog, text="Apply", command=on_apply, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=10)

    def _open_outer_place_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Places")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x300")
        
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="Select one or more places:").pack(pady=10)
        vars_ = {}
        current_selection = self.outer_place_filter_var.get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))
        
        tk.Checkbutton(
            dialog, text="All", variable=all_var,
            command=lambda: (self.outer_place_filter_var.set("All"),
                             dialog.destroy(), self._perform_search())
        ).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)
        
        for place in getattr(self, 'available_outer_places', []):
            var = tk.BooleanVar(value=(place in current_selection))
            tk.Checkbutton(dialog, text=place, variable=var).pack(anchor="w", padx=20)
            vars_[place] = var

        def on_apply():
            selected = [p for p, v in vars_.items() if v.get()]
            self.outer_place_filter_var.set(",".join(selected) if selected else "All")
            dialog.destroy()
            self._perform_search()

        tk.Button(dialog, text="Apply", command=on_apply, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=10)

    def _open_status_selection_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Select Status")
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x300")

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="Select one or more statuses:").pack(pady=10)
        vars_ = {}
        current_selection = self.status_filter_var.get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))
        tk.Checkbutton(
            dialog, text="All", variable=all_var,
            command=lambda: (self.status_filter_var.set("All"),
                             dialog.destroy(), self._perform_search())
        ).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)
        for status in self.available_statuses:
            var = tk.BooleanVar(value=(status in current_selection))
            tk.Checkbutton(dialog, text=status, variable=var).pack(anchor="w", padx=20)
            vars_[status] = var

        def on_apply():
            selected = [s for s, v in vars_.items() if v.get()]
            self.status_filter_var.set(",".join(selected) if selected else "All")
            dialog.destroy()
            self._perform_search()

        tk.Button(dialog, text="Apply", command=on_apply,
                  bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=10)

    def _load_outer_places(self):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                places = [row[0] for row in conn.execute(
                    "SELECT DISTINCT place_name FROM outer_loan_places ORDER BY place_name")]
                self.available_outer_places = places
                
                if not self.outer_place_filter_var.get():
                    self.outer_place_filter_var.set("All")
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Could not load outer loan places: {e}")

    

    def _refresh_heading_icons(self):
        """Updates column headings to display the right-side collapse/expand icon (⏭ / ⏮)."""
        if not hasattr(self, 'tree'):
            return
        for col in self.tree['columns']:
            base_txt = self.base_headings.get(col, col)
            if base_txt == "📋":
                self.tree.heading(col, text=base_txt)
            elif self.collapsed_at_col == col:
                self.tree.heading(col, text=f"{base_txt}  ⏮")
            else:
                self.tree.heading(col, text=f"{base_txt}  ⏭")


    def _on_header_press(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "heading":
            col_id_num = self.tree.identify_column(event.x)
            if not col_id_num:
                return
            disp_cols = list(self.tree['displaycolumns'])
            if disp_cols == ['#all']:
                disp_cols = list(self.tree['columns'])
            col_idx = int(col_id_num.replace("#", "")) - 1
            if not (0 <= col_idx < len(disp_cols)):
                return
            col_name = disp_cols[col_idx]

            # Check if the click occurred on the right-side icon area (within 28px of right edge of heading)
            right_probe_col = self.tree.identify_column(event.x + 28)
            if right_probe_col != col_id_num and self.base_headings.get(col_name) != "📋":
                self.drag_data["column"] = None
                self.drag_data["x"] = 0
                self._toggle_right_columns(col_name)
                return

            self.drag_data["column"] = col_name
            self.drag_data["x"] = event.x


    def _toggle_right_columns(self, col_name):
        """Hides all columns to the right of col_name, or restores them if clicked again, and persists state."""
        if not self.full_display_order or col_name not in self.full_display_order:
            return

        if self.collapsed_at_col == col_name:
            self.collapsed_at_col = None
            self.tree['displaycolumns'] = list(self.full_display_order)
        else:
            cut_idx = self.full_display_order.index(col_name)
            self.collapsed_at_col = col_name
            self.tree['displaycolumns'] = list(self.full_display_order[:cut_idx + 1])

        self._refresh_heading_icons()
        self._save_collapsed_state()

    def _on_header_motion(self, event):
        drag_column = self.drag_data["column"]
        if not drag_column:
            return
        columns = list(self.tree['displaycolumns'])
        if columns == ['#all']:
            columns = list(self.tree['columns'])
        target_col_num = self.tree.identify_column(event.x)
        if not target_col_num:
            return
        target_idx = int(target_col_num.replace("#", "")) - 1
        if 0 <= target_idx < len(columns):
            target_column = columns[target_idx]
            if target_column in columns and target_column != drag_column:
                drag_index = columns.index(drag_column)
                columns.pop(drag_index)
                columns.insert(target_idx, drag_column)
                self.tree['displaycolumns'] = columns
                if not self.collapsed_at_col:
                    self.full_display_order = list(columns)
                else:
                    hidden_tail = [c for c in self.full_display_order if c not in columns]
                    self.full_display_order = list(columns) + hidden_tail

    def _setup_tree_tooltip(self):
        """Creates the floating hover popup for Item Name, SMS, Call, and Letter columns."""
        if hasattr(self, 'tree_tooltip') and self.tree_tooltip and self.tree_tooltip.winfo_exists():
            self.tree_tooltip.destroy()

        self.tree_tooltip = tk.Toplevel(self)
        self.tree_tooltip.wm_overrideredirect(True)
        self.tree_tooltip.attributes("-topmost", True)
        self.tree_tooltip_label = tk.Label(
            self.tree_tooltip,
            background="#fff9c4",
            foreground="#1a2c38",
            relief="solid",
            borderwidth=1,
            justify="left",
            font=("Arial", 11, "bold"),
            wraplength=520,
            padx=10,
            pady=6
        )
        self.tree_tooltip_label.pack()
        self.tree_tooltip.withdraw()

        if not hasattr(self, 'tree_tooltip_map'):
            self.tree_tooltip_map = {}

    def _hide_tree_tooltip(self, event=None):
        if hasattr(self, 'tree_tooltip') and self.tree_tooltip and self.tree_tooltip.winfo_exists():
            self.tree_tooltip.withdraw()

    def _on_tree_motion(self, event):
        if not hasattr(self, 'tree'):
            return

        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            self._hide_tree_tooltip()
            return

        item_id = self.tree.identify_row(event.y)
        column_id = self.tree.identify_column(event.x)
        if not item_id or not column_id:
            self._hide_tree_tooltip()
            return

        disp_cols = list(self.tree['displaycolumns'])
        if disp_cols == ['#all']:
            disp_cols = list(self.tree['columns'])

        try:
            col_idx = int(column_id.replace("#", "")) - 1
            col_name = disp_cols[col_idx]
        except (ValueError, IndexError):
            self._hide_tree_tooltip()
            return

        hover_cols = {"item_name", "last_sms_date", "call_info", "letter_info"}
        if col_name in hover_cols:
            popup_text = getattr(self, 'tree_tooltip_map', {}).get((item_id, col_name))
            if not popup_text:
                popup_text = str(self.tree.set(item_id, col_name)).strip()

            if popup_text and popup_text.upper() not in ("", "NULL", "NONE", "-"):
                self.tree_tooltip_label.config(text=popup_text)
                self.tree_tooltip.update_idletasks()
                tip_w = self.tree_tooltip.winfo_reqwidth()
                tip_h = self.tree_tooltip.winfo_reqheight()

                # Position popup to the LEFT of the cursor
                x = max(5, event.x_root - tip_w - 16)
                y = event.y_root + 12
                screen_h = self.winfo_screenheight()
                if y + tip_h > screen_h - 40:
                    y = max(5, event.y_root - tip_h - 12)

                self.tree_tooltip.wm_geometry(f"+{x}+{y}")
                self.tree_tooltip.deiconify()
                return

        self._hide_tree_tooltip()

    def _reconfigure_treeview(self, place):
        for widget in self.tree_container.winfo_children():
            widget.destroy()

        default_configs = {
            "Default Loan Page": {
                "columns": ("form_no", "copy", "name", "copy_name", "father_name", "copy_fname",
                            "address_full", "phone", "copy_phone", "loan_date", "closed_date",
                            "present_amount", "loan_type", "item_name", "aadhaar", "copy_aadhaar",
                            "outer_place", "outer_no", "outer_amount", "outer_date", "status", "card_status", "doc_charge", "interest", "total_due_int",
                            "total_close_int", "sale_amount", "last_sms_date", "call_info", "letter_info"),
                "headings": {"form_no": "Form No", "copy": "📋", "name": "Name",
                             "copy_name": "📋", "father_name": "Father Name",
                             "copy_fname": "📋", "address_full": "Address",
                             "phone": "Phone", "copy_phone": "📋",
                             "loan_date": "Loan Date", "closed_date": "Closed Date",
                             "present_amount": "Amount", "loan_type": "Loan Type",
                             "item_name": "Item Name", "aadhaar": "Aadhaar No",
                             "copy_aadhaar": "📋", "outer_place": "Outer Place", 
                             "outer_no": "Outer No", "outer_amount": "Outer Amt", "outer_date": "Outer Date", 
                             "status": "Status", "card_status": "Card Status", "doc_charge": "Doc Charge", "interest": "1M Int.",
                             "total_due_int": "Total Due Int.",
                             "total_close_int": "Total Close Int.",
                             "sale_amount": "Sale Amt", "last_sms_date": "Last SMS Sent",
                             "call_info": "Call", "letter_info": "Letter"},
                "widths": {"form_no": 120, "copy": 40, "name": 180, "copy_name": 40,
                           "father_name": 180, "copy_fname": 40, "address_full": 300,
                           "phone": 120, "copy_phone": 40, "aadhaar": 120,
                           "copy_aadhaar": 40, "outer_place": 100, "outer_no": 120, 
                           "outer_amount": 100, "outer_date": 100, "loan_date": 100, "closed_date": 100,
                           "present_amount": 120, "loan_type": 100, "item_name": 400,
                           "status": 100, "card_status": 100, "doc_charge": 100, "interest": 100,
                           "total_due_int": 120, "total_close_int": 120, "sale_amount": 120,
                           "last_sms_date": 180, "call_info": 190, "letter_info": 260},
                "anchors": {"copy": "center", "copy_name": "center", "copy_fname": "center",
                            "copy_phone": "center", "copy_aadhaar": "center",
                            "form_no": "center", "phone": "center", "aadhaar": "center",
                            "outer_place": "center", "outer_no": "center", 
                            "outer_amount": "e", "outer_date": "center", 
                            "loan_date": "center", "closed_date": "center",
                            "present_amount": "e", "status": "center", "card_status": "center",
                            "doc_charge": "e", "interest": "e",
                            "total_due_int": "e", "total_close_int": "e", "sale_amount": "e",
                            "last_sms_date": "center", "call_info": "center", "letter_info": "center"}
            },
            "Box Loan": {
                "columns": ("form_no", "copy", "name", "copy_name", "father_name", "copy_fname",
                            "address_full", "phone", "copy_phone", "loan_date", "closed_date",
                            "present_amount", "loan_type", "item_name", "aadhaar", "copy_aadhaar",
                            "outer_place", "outer_no", "outer_amount", "outer_date", "status", "card_status", "doc_charge", "interest", "total_due_int",
                            "total_close_int", "sale_amount", "last_sms_date", "call_info", "letter_info"),
                "headings": {"form_no": "Form No", "copy": "📋", "name": "Name",
                             "copy_name": "📋", "father_name": "Father Name",
                             "copy_fname": "📋", "address_full": "Address",
                             "phone": "Phone", "copy_phone": "📋",
                             "loan_date": "Loan Date", "closed_date": "Closed Date",
                             "present_amount": "Amount", "loan_type": "Loan Type",
                             "item_name": "Item Name", "aadhaar": "Aadhaar No",
                             "copy_aadhaar": "📋", "outer_place": "Outer Place", 
                             "outer_no": "Outer No", "outer_amount": "Outer Amt", "outer_date": "Outer Date", 
                             "status": "Status", "card_status": "Card Status", "doc_charge": "Doc Charge", "interest": "1M Int.",
                             "total_due_int": "Total Due Int.",
                             "total_close_int": "Total Close Int.",
                             "sale_amount": "Sale Amt", "last_sms_date": "Last SMS Sent",
                             "call_info": "Call", "letter_info": "Letter"},
                "widths": {"copy": 40, "form_no": 120, "name": 180, "copy_name": 40,
                           "father_name": 180, "copy_fname": 40, "address_full": 300,
                           "phone": 120, "copy_phone": 40, "aadhaar": 120,
                           "copy_aadhaar": 40, "outer_place": 100, "outer_no": 120, 
                           "outer_amount": 100, "outer_date": 100, "loan_date": 100, "closed_date": 100,
                           "present_amount": 120, "loan_type": 100, "item_name": 400,
                           "status": 100, "card_status": 100, "doc_charge": 100, "interest": 100,
                           "total_due_int": 120, "total_close_int": 120, "sale_amount": 120,
                           "last_sms_date": 180, "call_info": 190, "letter_info": 260},
                "anchors": {"copy": "center", "copy_name": "center", "copy_fname": "center",
                            "copy_phone": "center", "copy_aadhaar": "center",
                            "form_no": "center", "phone": "center", "aadhaar": "center",
                            "outer_place": "center", "outer_no": "center", 
                            "outer_amount": "e", "outer_date": "center", 
                            "loan_date": "center", "closed_date": "center",
                            "present_amount": "e", "status": "center", "card_status": "center",
                            "doc_charge": "e", "interest": "e",
                            "total_due_int": "e", "total_close_int": "e", "sale_amount": "e",
                            "last_sms_date": "center", "call_info": "center", "letter_info": "center"}
            },
            "Outer Loan": {
                "columns": ("loan_no", "copy_loan", "loan_date", "place", "loan_amount",
                            "outer_no", "copy_outer", "outer_date", "type", "amount",
                            "interest", "doc_charge", "name", "address",
                            "loan_status", "outer_status", "closed_date"),
                "headings": {"loan_no": "Loan No", "copy_loan": "📋",
                             "loan_date": "Loan Date", "place": "Place",
                             "loan_amount": "Loan Amount", "outer_no": "Outer No",
                             "copy_outer": "📋", "outer_date": "Outer Date",
                             "type": "Type", "amount": "Outer Amount",
                             "interest": "Interest", "doc_charge": "Doc Charge",
                             "name": "Name", "address": "Address",
                             "loan_status": "Loan Status", "outer_status": "Outer Status",
                             "closed_date": "Closed Date"},
                "widths": {"copy_loan": 40, "copy_outer": 40, "loan_no": 120,
                           "loan_date": 100, "place": 80, "outer_date": 100,
                           "outer_no": 120, "type": 150, "amount": 120,
                           "interest": 100, "doc_charge": 100, "name": 180,
                           "address": 300, "loan_status": 100, "loan_amount": 120,
                           "outer_status": 100, "closed_date": 100},
                "anchors": {"copy_loan": "center", "copy_outer": "center",
                            "outer_no": "center", "amount": "e",
                            "loan_date": "center", "place": "center",
                            "outer_date": "center", "type": "center",
                            "loan_status": "center", "closed_date": "center",
                            "outer_status": "center", "interest": "e",
                            "doc_charge": "e", "loan_amount": "e"}
            },
            "Temp Loan": {
                "columns": ("copy", "serial_no", "date", "time", "closed_date",
                            "linked_no", "name", "phone", "address", "amount", "status"),
                "headings": {"copy": "📋", "serial_no": "Serial No", "date": "Date",
                             "time": "Time", "closed_date": "Closed Date",
                             "linked_no": "Linked No", "name": "Name",
                             "phone": "Phone", "address": "Address",
                             "amount": "Amount", "status": "Status"},
                "widths": {"copy": 40, "serial_no": 100, "date": 100, "time": 100,
                           "closed_date": 100, "linked_no": 120, "name": 200,
                           "phone": 120, "address": 300, "amount": 120, "status": 100},
                "anchors": {"copy": "center", "amount": "e"}
            },
            "Sale": {
                "columns": ("copy", "receipt_no", "date", "name", "father_name",
                            "phone", "amount", "type"),
                "headings": {"copy": "📋", "receipt_no": "Receipt No", "date": "Date",
                             "name": "Name", "father_name": "Father Name",
                             "phone": "Phone", "amount": "Sale Amount", "type": "Sale Type"},
                "widths": {"copy": 40, "receipt_no": 120, "date": 100, "name": 180,
                           "father_name": 180, "phone": 120, "amount": 120, "type": 100},
                "anchors": {"copy": "center", "amount": "e"}
            }
        }

        default_config = default_configs.get(place)
        if not default_config:
            return

        saved_config = self._load_column_config(place)

        columns       = default_config["columns"]
        headings      = default_config["headings"]
        widths        = default_config["widths"]
        anchors       = default_config.get("anchors", {})
        display_order = list(columns)

        saved_collapsed = None
        if saved_config:
            saved_order          = saved_config.get("order", [])
            all_cols_set         = set(columns)
            filtered_saved_order = [col for col in saved_order if col in all_cols_set]
            missing_cols         = [col for col in columns if col not in filtered_saved_order]
            display_order        = filtered_saved_order + missing_cols
            saved_widths         = saved_config.get("widths", {})
            for col_id, width in saved_widths.items():
                if col_id in widths:
                    widths[col_id] = width
            saved_collapsed      = saved_config.get("collapsed_at_col")

        self.base_headings      = dict(headings)
        self.full_display_order = list(display_order)

        if saved_collapsed and saved_collapsed in self.full_display_order:
            self.collapsed_at_col = saved_collapsed
            cut_idx = self.full_display_order.index(saved_collapsed)
            active_display_order = list(self.full_display_order[:cut_idx + 1])
        else:
            self.collapsed_at_col = None
            active_display_order = list(self.full_display_order)

        style = ttk.Style(self)
        style.configure("Treeview.Heading", font=("Arial", 12, "bold"), padding=(5, 5),
                         background="white", foreground="#2c3e50")
        style.map("Treeview.Heading", background=[('active', '#e6edee')])
        style.map("Treeview", background=[('selected', '#5d6d7e')])
        style.configure("Treeview", font=("Arial", 11), rowheight=28)

        self.tree = ttk.Treeview(self.tree_container, columns=columns, show="headings")
        self._setup_tree_tooltip()

        self.tree.bind("<Left>",  self._scroll_left)
        self.tree.bind("<Right>", self._scroll_right)
        self.tree.bind("<Motion>", self._on_tree_motion)
        self.tree.bind("<Leave>",  self._hide_tree_tooltip)
        
        self.tree.bind("<Shift-MouseWheel>", self._fast_hscroll)
        self.tree.bind("<Shift-Button-4>", self._fast_hscroll) 
        self.tree.bind("<Shift-Button-5>", self._fast_hscroll) 
        
        v_scrollbar = ttk.Scrollbar(self.tree_container, orient="vertical",
                                    command=self.tree.yview)
        h_scrollbar = ttk.Scrollbar(self.tree_container, orient="horizontal",
                                    command=self.tree.xview)
        self.tree.configure(yscrollcommand=v_scrollbar.set,
                            xscrollcommand=h_scrollbar.set)

        for col in columns:
            self.tree.column(col, width=widths.get(col, 100),
                             anchor=anchors.get(col, 'w'), stretch=False)

        self.tree['displaycolumns'] = active_display_order
        self._refresh_heading_icons()

        self.tree.tag_configure('oddrow',  background='#ffffff')
        self.tree.tag_configure('evenrow', background='#f2f2f2')
        self.tree.tag_configure('active',  foreground='#28a745')
        self.tree.tag_configure('overdue', foreground='#dc3545')
        self.tree.tag_configure('credit',  foreground='#28a745')
        self.tree.tag_configure('debit',   foreground='#dc3545')
        self.tree.tag_configure('outeractive', foreground='#007bff',
                                font=("Arial", 11, "bold"))
        self.tree.tag_configure('closed',           foreground='#877805')
        self.tree.tag_configure('transferred',      foreground='#f26d07')
        self.tree.tag_configure('main_closed_fg',   foreground='#26a4a6')
        self.tree.tag_configure('outer_closed_only_fg', foreground='#4607f2')
        self.tree.tag_configure('double_closed_fg', foreground='#877805')

        self.tree.bind("<ButtonPress-1>",  self._on_tree_press_handler)
        self.tree.bind("<ButtonRelease-1>", self._on_header_release)
        self.tree.bind("<B1-Motion>",      self._on_header_motion)
        self.tree.bind("<Double-Button-1>", self._on_tree_double_click)

        self.tree_container.grid_rowconfigure(0, weight=1)
        self.tree_container.grid_columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        v_scrollbar.grid(row=0, column=1, sticky="ns")
        h_scrollbar.grid(row=1, column=0, sticky="ew")
        self.after(0, self._perform_search)

    def _schedule_search(self, event=None):
        if self._after_id: self.after_cancel(self._after_id)
        self._after_id = self.after(300, self._perform_search)

    _FORM_NO_RE = re.compile(r'^([A-Za-z]+)-([A-Za-z]+)-(\d+)$')
    _DIGITS_RE  = re.compile(r'\d+')

    def _get_sort_key(self, item, place):
        key_field = (
            'form_no' if place in ("Default Loan Page", "Box Loan")
            else 'loan_nos' if place == "Outer Loan"
            else 'serial_no' if place == "Temp Loan"
            else 'receipt_no'
        )
        id_str = (item.get(key_field) or '').partition(',')[0].strip()

        match = self._FORM_NO_RE.match(id_str)
        if match:
            prefix = match.group(1).upper()
            series = match.group(2).upper()
            num = int(match.group(3))
            # Ascending Order: Series length (A before AA), Series letter (A before B), Number (1 before 2)
            return (0, len(series), series, num, prefix)

        numbers = self._DIGITS_RE.findall(id_str)
        if numbers:
            # Ascending Order for non-standard formats (just numbers)
            return (1, 0, "", int(numbers[-1]), id_str)
        
        return (2, 0, "", 0, id_str)

    def _perform_search(self):
        search_term            = self.search_term_var.get().strip()
        from_date_str          = self.from_date_var.get()
        to_date_str            = self.to_date_var.get()
        status_filter          = self.status_filter_var.get()
        search_by              = self.search_by_var.get()
        search_place           = self.search_place_var.get()
        loan_type_filter       = self.loan_type_filter_var.get()
        outer_place_filter     = self.outer_place_filter_var.get()
        outer_loan_type_filter = self.outer_loan_type_filter_var.get()
        selected_date_type     = self.date_type_var.get()
        phone_term             = self.phone_search_var.get().strip()
        sort_by                = self.sort_by_var.get()

        query, params = "", ()

        try:
            from_sql_date = datetime.datetime.strptime(from_date_str, "%d/%m/%Y").strftime("%Y%m%d")
            to_sql_date   = datetime.datetime.strptime(to_date_str,   "%d/%m/%Y").strftime("%Y%m%d")

            if search_place in ["Default Loan Page", "Box Loan"]:
                db_column = {"Name": "name", "Form No": "form_no",
                             "Father Name": "father_name", "Phone": "phone",
                             "Aadhaar No": "aadhaar"}.get(search_by, "name")
                where_clauses = ["1=1"]
                params_list   = []

                if search_term:
                    where_clauses.append(f"{db_column} LIKE ?")
                    params_list.append(f"{search_term}%")

                if phone_term:
                    where_clauses.append("phone LIKE ?")
                    params_list.append(f"%{phone_term}%")

                if sort_by != "By Form No":
                    if selected_date_type == "Due Date":
                        pass
                    elif selected_date_type == "Loan & Close Date":
                        date_clause = """(
                            (substr(loan_date, 7, 4) || substr(loan_date, 4, 2) || substr(loan_date, 1, 2)) BETWEEN ? AND ?
                            OR
                            (substr(closing_date, 7, 4) || substr(closing_date, 4, 2) || substr(closing_date, 1, 2)) BETWEEN ? AND ?
                        )"""
                        params_list.extend([from_sql_date, to_sql_date, from_sql_date, to_sql_date])
                        where_clauses.append(date_clause)
                    else:
                        date_col = "closing_date" if selected_date_type == "Closing Date" else "loan_date"
                        date_clause = (f"(substr({date_col}, 7, 4) || substr({date_col}, 4, 2) "
                                       f"|| substr({date_col}, 1, 2)) BETWEEN ? AND ?")
                        params_list.extend([from_sql_date, to_sql_date])
                        where_clauses.append(date_clause)

                if status_filter != "All":
                    statuses = status_filter.split(',')
                    placeholders = ','.join('?' for _ in statuses)
                    where_clauses.append(f"status IN ({placeholders})")
                    params_list.extend(statuses)

                if outer_place_filter != "All" or getattr(self, 'outer_status_filter_var', tk.StringVar(value="All")).get() != "All":
                    outer_where = []
                    outer_params_local = []
                    has_not_in_outer = False
                    
                    if outer_place_filter != "All":
                        place_list = outer_place_filter.split(',')
                        phs = ','.join('?' for _ in place_list)
                        outer_where.append(f"place_name IN ({phs})")
                        outer_params_local.extend(place_list)
                        
                    outer_stat = getattr(self, 'outer_status_filter_var', tk.StringVar(value="All")).get()
                    if outer_stat != "All":
                        stat_list = outer_stat.split(',')
                        if "Not In Outer" in stat_list:
                            has_not_in_outer = True
                            stat_list.remove("Not In Outer")
                        if stat_list:
                            phs = ','.join('?' for _ in stat_list)
                            outer_where.append(f"outer_loan_status IN ({phs})")
                            outer_params_local.extend(stat_list)
                    
                    if outer_where:
                        owhere_str = " AND ".join(outer_where)
                        where_clauses.append(f"EXISTS (SELECT 1 FROM outer_transactions WHERE loan_nos LIKE '%' || form_no || '%' AND {owhere_str})")
                        params_list.extend(outer_params_local)
                        
                    if has_not_in_outer:
                        where_clauses.append("NOT EXISTS (SELECT 1 FROM outer_transactions WHERE loan_nos LIKE '%' || form_no || '%' AND outer_loan_status = 'Active')")

                where_sql = " AND ".join(where_clauses)
                union_parts, final_params = [], []

                if search_place == "Box Loan":
                    prefix_map = {"BXG": "BoxLoanGold", "BXS": "BoxLoanSilver"}
                else:
                    prefix_map = {"GL": "gold_loan", "SL": "silver_loan", "BG": "BigLoanGold", "BS": "BigLoanSilver"}
                
                selected_types = loan_type_filter.split(',')
                if "All" in selected_types:
                    loan_types_to_query = list(prefix_map.keys())
                else:
                    loan_types_to_query = [ptype for ptype in selected_types if ptype in prefix_map]
                for prefix in loan_types_to_query:
                    table_name = prefix_map.get(prefix)
                    if table_name:
                        type_name_parts = []
                        if prefix.startswith('B'):  type_name_parts.append("Big")
                        if prefix.startswith('BX'): type_name_parts.append("Box")
                        type_name_parts.append("Gold" if 'G' in prefix else "Silver")
                        type_name = " ".join(type_name_parts)
                        union_parts.append(f"""
                            SELECT id, form_no, name, father_name, phone, aadhaar,
                                   loan_date, closing_date, present_amount, original_amount,
                                   '{type_name}' AS loan_type, status, items, address,
                                   District, post, pincode, paper_amount, one_month_interest,
                                   due_amount_month, close_total_interest, sale_amount,
                                   due_details_all, last_sms_date, card_given,
                                   call_history, letter_history
                            FROM {table_name} WHERE {where_sql}
                        """)
                        final_params.extend(params_list)

                if union_parts:
                    query  = " UNION ALL ".join(union_parts)
                    params = tuple(final_params)

            elif search_place == "Outer Loan":
                table = "outer_transactions"
                db_column = {"Loan No": "loan_nos", "Place": "place_name",
                             "Outer Loan No": "outer_loan_no"}.get(search_by, "loan_nos")
                where_clauses = ["1=1"]
                params_list   = []

                if outer_place_filter != "All":
                    place_list = outer_place_filter.split(',')
                    phs = ','.join('?' for _ in place_list)
                    where_clauses.append(f"place_name IN ({phs})")
                    params_list.extend(place_list)

                if search_term:
                    where_clauses.append(f"{db_column} LIKE ?")
                    params_list.append(f"{search_term}%")

                if sort_by != "By Form No":
                    if selected_date_type == "Loan & Close Date":
                        date_clause = """(
                            (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) BETWEEN ? AND ?
                            OR
                            (substr(outer_loan_closing_date, 7, 4) || substr(outer_loan_closing_date, 4, 2) || substr(outer_loan_closing_date, 1, 2)) BETWEEN ? AND ?
                        )"""
                        params_list.extend([from_sql_date, to_sql_date, from_sql_date, to_sql_date])
                    else:
                        date_col = "outer_loan_closing_date" if selected_date_type == "Closing Date" else "transaction_date"
                        date_clause = (f"(substr({date_col}, 7, 4) || substr({date_col}, 4, 2) "
                                       f"|| substr({date_col}, 1, 2)) BETWEEN ? AND ?")
                        params_list.extend([from_sql_date, to_sql_date])

                    where_clauses.append(date_clause)

                outer_statuses_to_filter = []
                self.loan_statuses_to_filter = []
                if status_filter != "All":
                    selected_statuses = status_filter.split(',')
                    status_map = {
                        "Outer Active": "Active", "Outer Closed": "Outer Closed",
                        "Transferred": "Transferred", "Loan Active": "Active",
                        "Loan Close": "Closed", "Loan Overdue": "OverDue"
                    }
                    for s in selected_statuses:
                        status_key = status_map.get(s)
                        if status_key:
                            if s.startswith("Outer") or s == "Transferred":
                                outer_statuses_to_filter.append(status_key)
                            else:
                                self.loan_statuses_to_filter.append(status_key)

                if outer_statuses_to_filter:
                    placeholders = ','.join('?' for _ in outer_statuses_to_filter)
                    where_clauses.append(f"outer_loan_status IN ({placeholders})")
                    params_list.extend(outer_statuses_to_filter)

                where_sql = " AND ".join(where_clauses)
                params    = tuple(params_list)
                query     = f"SELECT * FROM {table} WHERE {where_sql}"

            else:
                where_clauses = ["1=1"]
                params_list   = []
                table = date_col = ""

                if search_place == "Temp Loan":
                    table     = "temp_loans"
                    db_column = {"Serial No": "serial_no", "Name": "name",
                                 "Phone": "phone_no", "Linked Loan No": "loan_no"
                                 }.get(search_by, "serial_no")
                    status_col = "status"
                elif search_place == "Sale":
                    table     = "sales_log"
                    db_column = {"Receipt No": "receipt_no", "Name": "name",
                                 "Father Name": "father_name", "Phone No": "phone",
                                 "Aadhaar No": "aadhaar"}.get(search_by, "receipt_no")
                    status_col = None

                if search_term:
                    where_clauses.append(f"{db_column} LIKE ?")
                    params_list.append(f"{search_term}%")

                if sort_by != "By Form No":
                    if search_place == "Temp Loan" and selected_date_type == "Transaction & Close Date":
                        date_clause = """(
                            (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) BETWEEN ? AND ?
                            OR
                            (substr(closing_date, 7, 4) || substr(closing_date, 4, 2) || substr(closing_date, 1, 2)) BETWEEN ? AND ?
                        )"""
                        params_list.extend([from_sql_date, to_sql_date, from_sql_date, to_sql_date])
                    else:
                        if search_place == "Temp Loan":
                            date_col = "closing_date" if selected_date_type == "Closing Date" else "transaction_date"
                        elif search_place == "Sale":
                            date_col = "sale_date"
                        date_clause = (f"(substr({date_col}, 7, 4) || substr({date_col}, 4, 2) "
                                       f"|| substr({date_col}, 1, 2)) BETWEEN ? AND ?")
                        params_list.extend([from_sql_date, to_sql_date])

                    where_clauses.append(date_clause)

                if status_col and status_filter != "All":
                    statuses     = status_filter.split(',')
                    placeholders = ','.join('?' for _ in statuses)
                    where_clauses.append(f"{status_col} IN ({placeholders})")
                    params_list.extend(statuses)

                where_sql = " AND ".join(where_clauses)
                params    = tuple(params_list)
                query     = f"SELECT * FROM {table} WHERE {where_sql}"

            results = []
            conn    = sqlite3.connect(styles.DB_PATH, timeout=30.0)
            conn.row_factory = sqlite3.Row
            cursor  = conn.cursor()

            if query:
                results_raw = cursor.execute(query, params).fetchall()
                results     = [dict(row) for row in results_raw]

            if search_place in ["Default Loan Page", "Box Loan"] and results:
                try:
                    cursor.execute("SELECT loan_nos, place_name, outer_loan_no, outer_amount, transaction_date FROM outer_transactions WHERE outer_loan_status IN ('Active', 'Outer Closed', 'Transferred') ORDER BY id ASC")
                    outer_map = {}
                    outer_no_map = {}
                    outer_amt_map = {}
                    outer_date_map = {}
                    
                    for orow in cursor.fetchall():
                        for lno in orow['loan_nos'].split(','):
                            ln_clean = lno.strip()
                            if ln_clean:
                                outer_map[ln_clean] = orow['place_name']
                                outer_no_map[ln_clean] = orow['outer_loan_no'] if orow['outer_loan_no'] else "NULL"
                                outer_amt_map[ln_clean] = orow['outer_amount'] if orow['outer_amount'] else 0.0
                                outer_date_map[ln_clean] = orow['transaction_date'] if orow['transaction_date'] else "NULL"
                    
                    for r in results:
                        r['outer_place'] = outer_map.get(r['form_no'], "-")
                        r['outer_no'] = outer_no_map.get(r['form_no'], "NULL")
                        r['outer_amount'] = outer_amt_map.get(r['form_no'], 0.0)
                        r['outer_date'] = outer_date_map.get(r['form_no'], "NULL")
                except Exception as e:
                    print(f"Error fetching outer info: {e}")

                # ── Parse Call & Letter info + Apply Advance Filters ─────────────
                notes_sel = self.adv_notes_status_var.get().split(',')
                overdue_enabled = self.adv_notes_overdue_enable_var.get()
                try:
                    overdue_ref_date = datetime.datetime.strptime(self.adv_notes_overdue_date_var.get(), "%d/%m/%Y").date()
                except Exception:
                    overdue_ref_date = datetime.date.today()

                call_sel = self.adv_call_status_var.get().split(',')
                call_date_enabled = self.adv_call_date_enable_var.get()
                try:
                    c_from_dt = datetime.datetime.strptime(self.adv_call_from_date_var.get(), "%d/%m/%Y").date()
                    c_to_dt   = datetime.datetime.strptime(self.adv_call_to_date_var.get(), "%d/%m/%Y").date()
                except Exception:
                    c_from_dt = c_to_dt = datetime.date.today()

                adv_filtered_results = []
                for r in results:
                    cl_info = self._parse_cl_info(r)
                    r['_cl_info'] = cl_info

                    if "All" not in notes_sel:
                        matched_notes = False
                        if "Notes Active" in notes_sel and cl_info["notes_active"]:
                            matched_notes = True
                        if "Not Active" in notes_sel and not cl_info["notes_active"]:
                            matched_notes = True
                        if not matched_notes:
                            continue

                    if overdue_enabled:
                        n_dt = cl_info["notice_date_obj"]
                        if n_dt is None or n_dt > overdue_ref_date:
                            continue

                    if "All" not in call_sel:
                        if cl_info["call_status"] not in call_sel:
                            continue

                    if call_date_enabled:
                        c_dt = cl_info["call_date_obj"]
                        if c_dt is None or not (c_from_dt <= c_dt <= c_to_dt):
                            continue

                    adv_filtered_results.append(r)

                results = adv_filtered_results

            if search_place == "Outer Loan":
                all_loan_nos = {no for row in results
                                for no in row['loan_nos'].split(',') if no.strip()}
                if all_loan_nos:
                    placeholders = ','.join('?' for _ in all_loan_nos)
                    loan_table_map = {
                        "gold_loan": "GL", "silver_loan": "SL",
                        "BigLoanGold": "BG", "BigLoanSilver": "BS",
                        "BoxLoanGold": "BXG", "BoxLoanSilver": "BXS"
                    }
                    union_parts = []
                    for tbl, prefix in loan_table_map.items():
                        union_parts.append(f"""
                            SELECT form_no, loan_date, status, original_amount,
                                   name, address, District, post, pincode,
                                   '{prefix}' as loan_type
                            FROM {tbl}
                        """)
                    loan_details_query = f"""
                        SELECT form_no, loan_date, status, original_amount,
                               name, address, District, post, pincode, loan_type
                        FROM ({' UNION ALL '.join(union_parts)})
                        WHERE form_no IN ({placeholders})
                    """
                    loan_details_map = {
                        row['form_no']: {
                            'loan_date': row['loan_date'],
                            'status':   row['status'],
                            'original_amount': row['original_amount'],
                            'name':     row['name'],
                            'address':  row['address'],
                            'District': row['District'],
                            'post':     row['post'],
                            'pincode':  row['pincode'],
                            'loan_type': row['loan_type']
                        }
                        for row in cursor.execute(loan_details_query, list(all_loan_nos))
                    }
                    for row in results:
                        first_loan_no = row['loan_nos'].split(',')[0].strip()
                        details = loan_details_map.get(first_loan_no, {
                            'loan_date': 'N/A', 'status': 'N/A', 'original_amount': 0.0,
                            'name': 'N/A', 'address': 'N/A',
                            'District': '', 'post': '', 'pincode': '', 'loan_type': 'N/A'
                        })
                        row.update({
                            'main_loan_date':   details['loan_date'],
                            'main_loan_status': details['status'],
                            'original_amount':  details['original_amount'],
                            'name':     details['name'],
                            'address':  details['address'],
                            'District': details['District'],
                            'post':     details['post'],
                            'pincode':  details['pincode'],
                            'main_loan_type': details['loan_type']
                        })

                if self.loan_statuses_to_filter:
                    results = [row for row in results
                               if row.get('main_loan_status') in self.loan_statuses_to_filter]
                if outer_loan_type_filter != "All":
                    selected_types = outer_loan_type_filter.split(',')
                    results = [row for row in results
                               if row.get('main_loan_type') in selected_types]

            conn.close()

            # ── Fast Single-Pass Sorting ─────────────────────────────────────
            def fast_ymd(d_str):
                if not d_str or len(d_str) < 10:
                    return "00000000"
                return f"{d_str[6:10]}{d_str[3:5]}{d_str[0:2]}"

            if sort_by == "By Date":
                if selected_date_type in ["Loan & Close Date", "Transaction & Close Date"]:
                    if search_place == "Outer Loan":
                        l_key, c_key = "transaction_date", "outer_loan_closing_date"
                    elif search_place == "Temp Loan":
                        l_key, c_key = "transaction_date", "closing_date"
                    else:
                        l_key, c_key = "loan_date", "closing_date"

                    def priority_date_key(item):
                        l_val = fast_ymd(item.get(l_key, ''))
                        c_val = fast_ymd(item.get(c_key, ''))
                        if from_sql_date <= l_val <= to_sql_date:
                            return l_val
                        if from_sql_date <= c_val <= to_sql_date:
                            return c_val
                        return l_val if l_val != "00000000" else c_val

                    results.sort(key=priority_date_key)
                else:
                    date_key_map = {
                        "Default Loan Page": "closing_date" if selected_date_type == "Closing Date" else "loan_date",
                        "Box Loan":          "closing_date" if selected_date_type == "Closing Date" else "loan_date",
                        "Outer Loan":        "outer_loan_closing_date" if selected_date_type == "Closing Date" else "transaction_date",
                        "Temp Loan":         "closing_date" if selected_date_type == "Closing Date" else "transaction_date",
                        "Sale":              "sale_date"
                    }
                    date_key = date_key_map.get(search_place)
                    if date_key:
                        results.sort(key=lambda item: fast_ymd(item.get(date_key)))
            elif sort_by == "By SMS Date":
                results.sort(key=lambda item: fast_ymd((item.get('last_sms_date') or '').partition(" | ")[0].strip()))
            else:
                results.sort(key=lambda item: self._get_sort_key(item, search_place))

            self._populate_treeview(results)

        except (sqlite3.Error, ValueError, KeyError, IndexError) as e:
            messagebox.showerror("Error",
                                 f"An error occurred while searching: {e}\n"
                                 f"Query: {query}\nParams: {params}")
        except Exception as e:
            messagebox.showerror("Unexpected Error", f"An unexpected error occurred: {e}")

    def _parse_cl_info(self, row):
        """Extracts Call Status/Date, Letter Status/Date/Notice Date, and full history for tooltips."""
        # 1. Call History
        call_raw = row.get('call_history')
        call_status = "NOT CALLED"
        call_date_str = ""
        call_date_obj = None
        call_full_lines = []
        if call_raw:
            try:
                c_list = json.loads(call_raw) if isinstance(call_raw, str) else call_raw
                if isinstance(c_list, list) and c_list:
                    for idx, entry in enumerate(c_list, 1):
                        st = str(entry.get('status', 'NOT CALLED')).strip()
                        tm = str(entry.get('time', '')).strip()
                        call_full_lines.append(f"{idx}. {st} — {tm}")
                    last_c = c_list[-1]
                    call_status = str(last_c.get('status', 'NOT CALLED')).strip()
                    t_str = str(last_c.get('time', '')).strip()
                    if t_str:
                        call_date_str = t_str.split(' ')[0].strip()
                        try:
                            call_date_obj = datetime.datetime.strptime(call_date_str, "%d/%m/%Y").date()
                        except ValueError:
                            call_date_obj = None
            except Exception:
                pass

        if call_status != "NOT CALLED" and call_date_str:
            call_display = f"{call_status} ({call_date_str})"
        else:
            call_display = call_status

        call_tooltip = "📞 Call History:\n" + "\n".join(call_full_lines) if call_full_lines else f"📞 Call Status: {call_display}"

        # 2. Letter & Notice Date History
        letter_raw = row.get('letter_history')
        letter_status = "NOT SEND"
        letter_date_str = ""
        notice_date_str = ""
        notice_date_obj = None
        notes_active = False
        letter_full_lines = []

        if letter_raw:
            try:
                l_list = json.loads(letter_raw) if isinstance(letter_raw, str) else letter_raw
                if isinstance(l_list, list) and l_list:
                    for idx, entry in enumerate(l_list, 1):
                        st = str(entry.get('status', 'SEND')).strip()
                        dt = str(entry.get('date') or (entry.get('time', '').split(' ')[0] if entry.get('time') else '')).strip()
                        ndt = str(entry.get('notice_date', '')).strip()
                        line_str = f"{idx}. {st}"
                        if dt:
                            line_str += f" | Sent: {dt}"
                        if ndt:
                            line_str += f" | Notice Date: {ndt}"
                        letter_full_lines.append(line_str)

                    last_l = l_list[-1]
                    letter_status = str(last_l.get('status', 'SEND')).strip()
                    letter_date_str = str(
                        last_l.get('date') or (last_l.get('time', '').split(' ')[0] if last_l.get('time') else '')
                    ).strip()
                    notice_date_str = str(last_l.get('notice_date', '')).strip()
                    if letter_status == "SEND" or letter_date_str or notice_date_str:
                        notes_active = True
                    if notice_date_str:
                        try:
                            notice_date_obj = datetime.datetime.strptime(notice_date_str, "%d/%m/%Y").date()
                        except ValueError:
                            notice_date_obj = None
            except Exception:
                pass

        if notes_active:
            parts = [letter_status]
            if letter_date_str:
                parts.append(f"Date: {letter_date_str}")
            if notice_date_str:
                parts.append(f"Notes: {notice_date_str}")
            letter_display = " | ".join(parts)
        else:
            letter_display = "NOT SEND"

        letter_tooltip = "✉ Letter History:\n" + "\n".join(letter_full_lines) if letter_full_lines else f"✉ Letter Status: {letter_display}"

        return {
            "call_status": call_status,
            "call_date_str": call_date_str,
            "call_date_obj": call_date_obj,
            "call_display": call_display,
            "call_tooltip": call_tooltip,
            "letter_status": letter_status,
            "letter_date_str": letter_date_str,
            "notice_date_str": notice_date_str,
            "notice_date_obj": notice_date_obj,
            "notes_active": notes_active,
            "letter_display": letter_display,
            "letter_tooltip": letter_tooltip
        }

    def _populate_treeview(self, results):
        place = self.search_place_var.get()
        self.tree.delete(*self.tree.get_children())
        self.results_summary_frame.pack_forget()
        self.tree_tooltip_map = {}

        is_due_date_filter = (self.date_type_var.get() == "Due Date" and
                              place in ["Default Loan Page", "Box Loan"] and
                              self.sort_by_var.get() != "By Form No")
                              
        filter_start_date = filter_end_date = None

        if is_due_date_filter:
            try:
                filter_start_date = datetime.datetime.strptime(
                    self.from_date_var.get(), "%d/%m/%Y").date()
                filter_end_date   = datetime.datetime.strptime(
                    self.to_date_var.get(),   "%d/%m/%Y").date()
            except ValueError:
                pass

        if not results:
            self.results_count_var.set("No records found")
            self.status_breakdown_var.set("")
            self.results_summary_frame.pack(side="bottom", fill="x", padx=20, pady=(0, 10))
            self._update_total_display([])
            return

        self.results_summary_frame.pack(side="bottom", fill="x", padx=20, pady=(0, 10))

        total_present_amount = total_outer_amount = total_loan_amount = 0.0
        total_temp_amount    = total_sale_amount  = 0.0
        total_doc_charge     = total_interest     = total_due_interest = 0.0
        total_close_interest = total_loan_sale_amount = 0.0

        cnt_active = cnt_overdue = cnt_closed = cnt_sold = 0
        cnt_outer_active = cnt_outer_closed = 0
        cnt_temp_active  = cnt_temp_closed  = 0
        amt_temp_active  = amt_temp_closed  = 0.0

        valid_results_count = 0

        for i, row in enumerate(results):
            stripe_tag    = 'evenrow' if i % 2 == 0 else 'oddrow'
            tags_to_apply = [stripe_tag]
            values        = []
            row_tooltips  = {}

            if place in ["Default Loan Page", "Box Loan"]:
                due_interest_val = row.get('due_amount_month') or 0.0

                if is_due_date_filter and filter_start_date and filter_end_date:
                    try:
                        due_details        = json.loads(row.get('due_details_all') or '[]')
                        calculated_due_int = 0.0
                        found_in_range     = False
                        for entry in due_details:
                            entry_date_str = entry.get('date', '')
                            try:
                                entry_date = datetime.datetime.strptime(
                                    entry_date_str, "%d/%m/%Y").date()
                                if filter_start_date <= entry_date <= filter_end_date:
                                    calculated_due_int += (
                                        float(entry.get('amount_of_month', 0)) +
                                        float(entry.get('extra_interest', 0)))
                                    found_in_range = True
                            except (ValueError, TypeError):
                                continue
                        if not found_in_range:
                            continue
                        due_interest_val = calculated_due_int
                    except (json.JSONDecodeError, TypeError):
                        continue

                valid_results_count += 1
                status = row.get('status', '')
                if status in ['Active', 'OverDue', 'Closed', 'Sold']:
                    tags_to_apply.append(status.lower())

                if   status == 'Active':  cnt_active  += 1
                elif status == 'OverDue': cnt_overdue += 1
                elif status == 'Closed':  cnt_closed  += 1
                elif status == 'Sold':    cnt_sold    += 1

                amount = row.get('present_amount') or 0.0
                total_present_amount += amount

                doc_charge_val     = row.get('paper_amount')         or 0.0
                interest_val       = row.get('one_month_interest')    or 0.0
                close_interest_val = row.get('close_total_interest') or 0.0
                sale_val           = row.get('sale_amount')            or 0.0

                total_doc_charge       += doc_charge_val
                total_interest         += interest_val
                total_due_interest     += due_interest_val
                total_close_interest   += close_interest_val
                total_loan_sale_amount += sale_val

                full_address = row.get('address', '').replace('\n', ', ')

                # --- Format Item Name as ITEM NAME(COUNT)-WEIGHT ---
                item_names_str = ""
                item_tooltip_lines = []
                try:
                    items_json = row.get('items', '[]')
                    items_list = json.loads(items_json if items_json else '[]')
                    item_details = []
                    for idx_it, item in enumerate(items_list, 1):
                        name = item.get('name', '')
                        qty = item.get('qty', 1)
                        weight_str = item.get('weight', '0.000')
                        try:
                            weight_float = float(weight_str)
                            formatted_weight = f"{weight_float:.3f}".rstrip('0').rstrip('.')
                            formatted_entry = f"{name}({qty})-{formatted_weight}g"
                        except ValueError:
                            formatted_entry = f"{name}({qty})-{weight_str}g"
                        item_details.append(formatted_entry)
                        item_tooltip_lines.append(f"{idx_it}. {formatted_entry}")
                    item_names_str = ', '.join(item_details)
                except (json.JSONDecodeError, TypeError):
                    item_names_str = "Invalid Item Data"

                last_sms_display = row.get('last_sms_date') or 'NULL'
                
                outer_amount_raw = row.get('outer_amount', 0.0)
                outer_amount_str = f"₹ {outer_amount_raw:,.2f}" if outer_amount_raw > 0 else "0.00"
                outer_date_str = row.get('outer_date', 'NULL')

                cg = row.get('card_given')
                card_status_display = "Given" if (cg is None or cg == 1) else "Not Given"

                cl_info = row.get('_cl_info') or self._parse_cl_info(row)
                call_display = cl_info["call_display"]
                letter_display = cl_info["letter_display"]

                if item_tooltip_lines:
                    row_tooltips["item_name"] = "💍 Items (Name(Count)-Weight):\n" + "\n".join(item_tooltip_lines)
                if last_sms_display and last_sms_display != 'NULL':
                    row_tooltips["last_sms_date"] = f"💬 Last SMS Sent:\n{last_sms_display}"
                row_tooltips["call_info"] = cl_info.get("call_tooltip", call_display)
                row_tooltips["letter_info"] = cl_info.get("letter_tooltip", letter_display)

                values = (
                    row['form_no'], "📋", row['name'], "📋", row['father_name'], "📋",
                    full_address, row['phone'], "📋",
                    row['loan_date'], row.get('closing_date') or '',
                    f"₹ {amount:,.2f}", row['loan_type'], item_names_str,
                    row['aadhaar'], "📋", row.get('outer_place', '-'), row.get('outer_no', 'NULL'), 
                    outer_amount_str, outer_date_str, 
                    status, card_status_display, 
                    f"₹ {doc_charge_val:,.2f}", f"₹ {interest_val:,.2f}",
                    f"₹ {due_interest_val:,.2f}", f"₹ {close_interest_val:,.2f}",
                    f"₹ {sale_val:,.2f}", last_sms_display,
                    call_display, letter_display
                )

            elif place == "Outer Loan":
                valid_results_count += 1
                main_loan_status = row.get('main_loan_status', '')
                outer_status     = row.get('outer_loan_status', '')

                if   outer_status == 'Active':       cnt_outer_active += 1
                elif outer_status == 'Outer Closed': cnt_outer_closed += 1

                is_main_closed  = main_loan_status == 'Closed'
                is_outer_closed = outer_status     == 'Outer Closed'
                if   is_main_closed and is_outer_closed: tags_to_apply.append('double_closed_fg')
                elif is_main_closed:                     tags_to_apply.append('main_closed_fg')
                elif is_outer_closed:                    tags_to_apply.append('outer_closed_only_fg')
                elif outer_status == 'Active':           tags_to_apply.append('outeractive')
                elif outer_status == 'Transferred':      tags_to_apply.append('transferred')

                outer_amt      = row.get('outer_amount') or 0.0
                loan_amt       = row.get('original_amount') or 0.0
                interest_amt   = row.get('interest')     or 0.0
                doc_charge_amt = row.get('doc_charge') or 0.0

                total_outer_amount += outer_amt
                total_loan_amount  += loan_amt
                total_interest     += interest_amt
                total_doc_charge   += doc_charge_amt

                full_address = row.get('address', '').replace('\n', ', ')
                values = (
                    row['loan_nos'], "📋", row.get('main_loan_date', ''),
                    row.get('place_name', ''), f"₹ {loan_amt:,.2f}",
                    row['outer_loan_no'], "📋", row['transaction_date'],
                    row['transaction_type'],
                    f"₹ {outer_amt:,.2f}", f"₹ {interest_amt:,.2f}",
                    f"₹ {doc_charge_amt:,.2f}",
                    row.get('name', ''), full_address,
                    main_loan_status, outer_status,
                    row.get('outer_loan_closing_date') or ""
                )

            elif place == "Temp Loan":
                valid_results_count += 1
                status = row.get('status', '')
                amount = row.get('amount') or 0.0
                if status: tags_to_apply.append(status.lower())
                if   status == 'Active': cnt_temp_active += 1; amt_temp_active += amount
                elif status == 'Closed': cnt_temp_closed += 1; amt_temp_closed += amount
                total_temp_amount += amount
                time_val = datetime.datetime.strptime(
                    row['transaction_time'], "%H:%M:%S").strftime("%I:%M %p")
                values = (
                    "📋", row['serial_no'], row['transaction_date'], time_val,
                    row.get('closing_date') or '', row.get('loan_no') or '',
                    row['name'], row.get('phone_no') or '', row.get('address') or '',
                    f"₹ {amount:,.2f}", status
                )

            elif place == "Sale":
                valid_results_count += 1
                amount = row.get('total_received_amount') or 0.0
                total_sale_amount += amount
                sale_type = 'Unknown'
                try:
                    items = json.loads(row.get('items', '[]') or '[]')
                    if items:
                        first_item_name = items[0].get('name', '').lower()
                        if ('silver' in first_item_name or
                                any(s in first_item_name for s in ['கொலுசு', 'அரணா', 'காப்பு'])):
                            sale_type = 'Silver'
                        else:
                            sale_type = 'Gold'
                except (json.JSONDecodeError, IndexError):
                    pass
                values = (
                    "📋", row['receipt_no'], row['sale_date'],
                    row['name'], row['father_name'], row['phone'],
                    f"₹ {amount:,.2f}", sale_type
                )

            if values:
                iid = self.tree.insert("", "end", values=values, tags=tuple(tags_to_apply))
                for col_k, tip_v in row_tooltips.items():
                    self.tree_tooltip_map[(iid, col_k)] = tip_v

        self.results_count_var.set(f"Records Found: {valid_results_count}")

        # Store totals in StringVars so _generate_print_html prints accurate Admin totals
        self.total_loan_amount_var.set(f"Total: ₹ {total_present_amount if place in ['Default Loan Page', 'Box Loan'] else total_loan_amount:,.2f}")
        self.total_outer_amount_var.set(f"Total: ₹ {total_outer_amount:,.2f}")
        self.total_temp_amount_var.set(f"Total: ₹ {total_temp_amount:,.2f}")
        self.total_sale_amount_var.set(f"Total: ₹ {total_sale_amount:,.2f}")
        self.total_doc_charge_var.set(f"Total: ₹ {total_doc_charge:,.2f}")
        self.total_interest_var.set(f"Total: ₹ {total_interest:,.2f}")
        self.total_due_interest_var.set(f"Total: ₹ {total_due_interest:,.2f}")
        self.total_close_interest_var.set(f"Total: ₹ {total_close_interest:,.2f}")
        self.total_loan_sale_amount_var.set(f"Total: ₹ {total_loan_sale_amount:,.2f}")

        breakdown_text = ""
        if place in ["Default Loan Page", "Box Loan"]:
            breakdown_text = (f"Active: {cnt_active}   |   Overdue: {cnt_overdue}   |   "
                              f"Closed: {cnt_closed}   |   Sold: {cnt_sold}")
        elif place == "Outer Loan":
            breakdown_text = f"Outer Active: {cnt_outer_active}   |   Outer Closed: {cnt_outer_closed}"
        elif place == "Temp Loan":
            breakdown_text = (f"Active: {cnt_temp_active} (₹ {amt_temp_active:,.2f})   |   "
                              f"Closed: {cnt_temp_closed} (₹ {amt_temp_closed:,.2f})")
        self.status_breakdown_var.set(breakdown_text)

        if self.user_role == 'Admin':
            totals_data  = []
            date_filter  = self.date_type_var.get()
            if place in ["Default Loan Page", "Box Loan"]:
                if date_filter == "Loan Date":
                    totals_data = [("Loan Amount",  f"₹ {total_present_amount:,.2f}"),
                                   ("Doc Charge",   f"₹ {total_doc_charge:,.2f}"),
                                   ("1M Interest",  f"₹ {total_interest:,.2f}")]
                elif date_filter == "Closing Date":
                    totals_data = [("Close Interest", f"₹ {total_close_interest:,.2f}"),
                                   ("Sale Amount",    f"₹ {total_loan_sale_amount:,.2f}")]
                elif date_filter == "Due Date" and self.sort_by_var.get() != "By Form No":
                    totals_data = [("Due Interest", f"₹ {total_due_interest:,.2f}")]
                else:
                    totals_data = [
                        ("Loan Amount",    f"₹ {total_present_amount:,.2f}"),
                        ("Doc Charge",     f"₹ {total_doc_charge:,.2f}"),
                        ("1M Interest",    f"₹ {total_interest:,.2f}"),
                        ("Due Interest",   f"₹ {total_due_interest:,.2f}"),
                        ("Close Interest", f"₹ {total_close_interest:,.2f}"),
                        ("Sale Amount",    f"₹ {total_loan_sale_amount:,.2f}"),
                    ]
            elif place == "Outer Loan":
                totals_data = [
                    ("Outer Amount", f"₹ {total_outer_amount:,.2f}"),
                    ("Loan Amount",  f"₹ {total_loan_amount:,.2f}"),
                    ("Total Interest", f"₹ {total_interest:,.2f}"),
                    ("Doc Charge",   f"₹ {total_doc_charge:,.2f}"),
                ]
            elif place == "Temp Loan":
                totals_data = [("Temp Amount", f"₹ {total_temp_amount:,.2f}")]
            elif place == "Sale":
                totals_data = [("Total Sale",  f"₹ {total_sale_amount:,.2f}")]
            self._update_total_display(totals_data)
        else:
            self._update_total_display([])

    def _reset_search(self):
        self.search_term_var.set("")
        self.phone_search_var.set("")
        d = load_defaults()
        self.search_place_var.set(d.get("search_place", "Default Loan Page"))
        self.search_by_var.set(d.get("search_by", "Name"))
        self.sort_by_var.set(d.get("sort_by", "By Date"))
        self.status_filter_var.set(d.get("status_filter", "All"))
        self.loan_type_filter_var.set(d.get("loan_type_filter", "All"))
        
        self.outer_place_filter_var.set(d.get("outer_place_filter", "All"))
        self.outer_status_filter_var.set(d.get("outer_status_filter", "All"))
        
        self.date_type_var.set(d.get("date_type", "Loan Date"))
        self.from_date_var.set(d.get("from_date", "01/01/2015"))
        self.to_date_var.set(d.get("to_date", datetime.date.today().strftime("%d/%m/%Y")))
        try:
            self.from_date_entry.set_date(
                datetime.datetime.strptime(self.from_date_var.get(), "%d/%m/%Y").date())
            self.to_date_entry.set_date(
                datetime.datetime.strptime(self.to_date_var.get(),   "%d/%m/%Y").date())
        except (ValueError, AttributeError):
            pass
        self.outer_loan_type_filter_var.set("All")
        self._on_search_place_change()
        self.after(100, lambda: self.search_entry.focus_set())

    def _print_results(self):
        if not self.tree.get_children():
            messagebox.showinfo("No Data", "There is no data to generate a report.")
            return
        self._open_column_selection_dialog()

    def _open_settings(self):
        settings_window = SearchSettingsWindow(self.winfo_toplevel())
        self.wait_window(settings_window)
        self._apply_saved_defaults()
        self._on_search_place_change()
        self._schedule_search()

    

    def _generate_print_html(self, selected_columns):
        place        = self.search_place_var.get()
        report_title = f"Search Report: {place}"
        date_line    = f"Period: {self.from_date_var.get()} to {self.to_date_var.get()}"

        search_place    = self.search_place_var.get()
        status          = self.status_filter_var.get()
        loan_type       = self.loan_type_filter_var.get()
        outer_place     = self.outer_place_filter_var.get()
        outer_status    = self.outer_status_filter_var.get()
        outer_loan_type = self.outer_loan_type_filter_var.get()
        sort_by         = self.sort_by_var.get()
        search_by       = self.search_by_var.get()
        search_term     = self.search_term_var.get().strip()
        phone_term      = self.phone_search_var.get().strip()
        date_type       = self.date_type_var.get()

        filters = [f"Search Place: {search_place}"]
        if search_term:
            filters.append(f"Search By {search_by}: '{search_term}'")
        if phone_term:
            filters.append(f"Phone: '{phone_term}'")
            
        filters.append(f"Date Filter: {date_type}")
        
        if search_place in ["Default Loan Page", "Box Loan"]:
            filters.append(f"Status: {status}")
            filters.append(f"Loan Type: {loan_type}")
            filters.append(f"Outer Place: {outer_place}")
            filters.append(f"Outer Status: {outer_status}")
        elif search_place == "Outer Loan":
            filters.append(f"Status: {status}")
            filters.append(f"Outer Place: {outer_place}")
            filters.append(f"Loan Type: {outer_loan_type}")
        elif search_place == "Temp Loan":
            filters.append(f"Status: {status}")
            
        filters.append(f"Arranged: {sort_by}")

        filter_string  = " | ".join(filters)
        filter_details = f"<p class='filter-details'><b>Filters Applied:</b> {filter_string}</p>"

        if place in ["Default Loan Page", "Box Loan"]:
            loan_type_map = {
                "GL": "Gold Loan", "SL": "Silver Loan",
                "BG": "Big Gold Loan", "BS": "Big Silver Loan",
                "GL & SL": "Gold & Silver Loan",
                "BG & BS": "Big Gold & Big Silver Loan", "All": "All Loans"
            }
            loan_type_text = loan_type_map.get(self.loan_type_filter_var.get(), "Loan")
            report_title   = f"LOAN REPORT ({loan_type_text})"
            date_line      = f"FROM {self.from_date_var.get()} TO {self.to_date_var.get()}"

        html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Search Report</title>
        <style>
            @page {{ size: A4 portrait; margin: 1cm; }}
            body {{ font-family: Arial, sans-serif; font-size: 9pt; }}
            .header {{ text-align: center; margin-bottom: 20px;
                       border-bottom: 1px solid #333; padding-bottom: 10px; }}
            .header h1 {{ margin: 0; color: #2c3e50; font-size: 18pt; }}
            .header p  {{ margin: 2px 0; font-size: 10pt; color: #555; line-height: 1.4; }}
            .filter-details {{ font-size: 8pt; color: #666; text-align: center;
                               margin-top: 5px; border-top: 1px dotted #ccc;
                               padding-top: 5px; }}
            table {{ width:100%; border-collapse:collapse; margin-top: 10px; }}
            th, td {{ border:1px solid #ccc; padding:5px; text-align:left;
                      word-wrap: break-word; }}
            thead {{ background-color: #e8e8e8; font-weight: bold; }}
            tr:nth-child(even) {{ background-color: #f7f7f7; }}
            .amount {{ text-align: right; }}
            .nowrap {{ white-space: nowrap; }}
            .total-container {{ margin-top: 20px; page-break-inside: avoid; }}
            .total-table {{ width: 60%; margin-left: auto; border-collapse: collapse;
                            font-size: 10pt; }}
            .total-table td {{ border: 1px solid #333; padding: 8px; }}
            .total-label {{ font-weight: bold; background-color: #f0f0f0; }}
            .total-value {{ font-weight: bold; text-align: right; }}
        </style></head><body>
        <div class="header">
            <h1>{report_title}</h1>
            <p>{date_line}</p>
            {filter_details}
        </div>"""

        html += "<table><thead><tr>"
        for col_text in selected_columns:
            html += f"<th>{col_text}</th>"
        html += "</tr></thead><tbody>"

        original_columns = list(self.tree["columns"])
        column_map = {
            self.base_headings.get(col_id, self.tree.heading(col_id, "text")): col_id
            for col_id in original_columns
        }

        for item_id in self.tree.get_children():
            row_vals = self.tree.item(item_id, 'values')
            html += "<tr>"
            for heading_text in selected_columns:
                col_id = column_map.get(heading_text)
                if col_id and col_id in original_columns:
                    col_index      = original_columns.index(col_id)
                    value_to_print = row_vals[col_index] if col_index < len(row_vals) else ""
                else:
                    value_to_print = ""
                class_attr_list = []
                if heading_text not in ["Name", "Father Name", "Father's Name", "Address",
                                        "Loan Type", "Item Name"]:
                    class_attr_list.append("nowrap")
                if ("amount" in heading_text.lower() or
                        "charge" in heading_text.lower() or
                        "int" in heading_text.lower()):
                    class_attr_list.append("amount")
                class_attr = f"class='{' '.join(class_attr_list)}'" if class_attr_list else ""
                html += f"<td {class_attr}>{value_to_print}</td>"
            html += "</tr>"
        html += "</tbody></table>"

        if self.user_role == 'Admin':
            html += "<div class='total-container'>"

            def get_val(var):
                val = var.get()
                return val.split(':')[1].strip() if ':' in val else "₹ 0.00"

            if place in ["Default Loan Page", "Box Loan"]:
                html += f"""
                <table class='total-table'>
                    <tr><td class='total-label'>Total Loan Amount</td>
                        <td class='total-value'>{get_val(self.total_loan_amount_var)}</td></tr>
                    <tr><td class='total-label'>Total Doc Charge</td>
                        <td class='total-value'>{get_val(self.total_doc_charge_var)}</td></tr>
                    <tr><td class='total-label'>Total 1M Interest</td>
                        <td class='total-value'>{get_val(self.total_interest_var)}</td></tr>
                    <tr><td class='total-label'>Total Due Interest</td>
                        <td class='total-value'>{get_val(self.total_due_interest_var)}</td></tr>
                    <tr><td class='total-label'>Total Close Interest</td>
                        <td class='total-value'>{get_val(self.total_close_interest_var)}</td></tr>
                    <tr><td class='total-label'>Total Sale Amount</td>
                        <td class='total-value'>{get_val(self.total_loan_sale_amount_var)}</td></tr>
                </table>"""
            elif place == "Outer Loan":
                html += f"""
                <table class='total-table'>
                    <tr><td class='total-label'>Total Outer Amount</td>
                        <td class='total-value'>{get_val(self.total_outer_amount_var)}</td></tr>
                    <tr><td class='total-label'>Total Loan Amount</td>
                        <td class='total-value'>{get_val(self.total_loan_amount_var)}</td></tr>
                    <tr><td class='total-label'>Total Interest</td>
                        <td class='total-value'>{get_val(self.total_interest_var)}</td></tr>
                    <tr><td class='total-label'>Total Doc Charge</td>
                        <td class='total-value'>{get_val(self.total_doc_charge_var)}</td></tr>
                </table>"""
            elif place == "Temp Loan":
                html += (f"<table class='total-table'>"
                         f"<tr><td class='total-label'>Total Temp Amount</td>"
                         f"<td class='total-value'>{get_val(self.total_temp_amount_var)}</td></tr>"
                         f"</table>")
            elif place == "Sale":
                html += (f"<table class='total-table'>"
                         f"<tr><td class='total-label'>Total Sale Amount</td>"
                         f"<td class='total-value'>{get_val(self.total_sale_amount_var)}</td></tr>"
                         f"</table>")
            html += "</div>"

        html += "</body></html>"
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html',
                                            encoding='utf-8') as f:
                f.write(html)
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open print preview: {e}")

    def _on_tree_double_click(self, event):
        place    = self.search_place_var.get()
        item_id  = self.tree.identify_row(event.y)
        if not item_id: return
        item_values = self.tree.item(item_id, "values")
        if not item_values: return
        if place in ["Default Loan Page", "Box Loan"]:
            form_no = item_values[0]
            if form_no:
                self.redirect_form_no = form_no
                self._show_redirect_dialog(form_no)
        elif place == "Temp Loan":
            serial_no = item_values[1]
            if serial_no:
                self.redirect_serial_no = serial_no
                self.event_generate("<<RedirectTempLoanPage>>")

    def _show_redirect_dialog(self, form_no):
        dialog = tk.Toplevel(self)
        dialog.title("Redirect")
        dialog.configure(bg="#ffffff")
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        msg = f"Where do you want to go for Form No: {form_no}?"
        tk.Label(dialog, text=msg, font=("Arial", 12), bg="#ffffff",
                 pady=20, padx=30).pack()
        btn_frame = tk.Frame(dialog, bg="#ffffff")
        btn_frame.pack(pady=(0, 20), padx=20, fill="x", expand=True)

        def on_close_page():
            self.event_generate("<<RedirectClosePage>>")
            dialog.destroy()

        def on_due_extra_page():
            self.event_generate("<<RedirectDueExtraPage>>")
            dialog.destroy()

        tk.Button(btn_frame, text="Close Page",
                  font=("Arial", 11, "bold"),
                  bg=styles.COLOR_ACCENT_BLUE, fg="white", relief="flat",
                  padx=10, command=on_close_page
                  ).pack(side="left", expand=True, padx=5)
        tk.Button(btn_frame, text="Due & Extra Page",
                  font=("Arial", 11, "bold"),
                  bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat",
                  padx=10, command=on_due_extra_page
                  ).pack(side="left", expand=True, padx=5)
        tk.Button(btn_frame, text="Cancel",
                  font=("Arial", 11),
                  bg="#6c757d", fg="white", relief="flat",
                  padx=10, command=dialog.destroy
                  ).pack(side="left", expand=True, padx=5)

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width()  // 2) - (dialog.winfo_width()  // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        dialog.wait_window()