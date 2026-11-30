# File: pages/settings_page.py
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser
from tkinter import font as tkFont  # <--- Added for pixel-accurate text measurement
import json
import os
import sqlite3
import datetime
import re
import tempfile
import webbrowser
from tkcalendar import DateEntry
import app_styles as styles
import subprocess
import time
try:
    import win32print
    import win32ui
    import win32con
except ImportError:
    win32print = None
    win32ui = None
    win32con = None

# --- Import the Printer Manager ---
from printer_manager import PrinterManager

# Force all JSONs to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
OUTER_PRINT_SETTINGS_FILE = os.path.join(BASE_DIR, 'outer_print_settings.json')
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')
CARD_PRINT_SETTINGS_FILE = os.path.join(BASE_DIR, 'card_print_settings.json')
CARD_LAYOUT_FILE = os.path.join(BASE_DIR, 'card_layout.json')
BOND_LAYOUT_FILE = os.path.join(BASE_DIR, 'bond_layout.json')

class SettingsPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#e6edee")
        self.parent = parent
        
        # --- FIX 5 SECOND LAG: Query available printers exactly ONCE ---
        self.available_printers = ["None"]
        try:
            self.available_printers.extend(PrinterManager.get_available_printers())
        except Exception as e:
            print(f"Printer query issue: {e}")

        self._ensure_history_table_exists()
        self._load_latest_settings()
        self._load_card_print_settings()
        self._create_widgets()
        
        # --- FIX 5 SECOND LAG: Load history table in the background after UI opens ---
        self.after(100, self._refresh_history_table)

    def _ensure_history_table_exists(self):
        """Creates the history table if it doesn't exist yet."""
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS settings_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        effective_date DATE,
                        entry_settings TEXT,
                        due_settings TEXT,
                        close_settings TEXT,
                        created_at TIMESTAMP
                    )
                ''')
                conn.commit()
        except sqlite3.Error as e:
            print(f"DB Setup Error: {e}")

    def _load_latest_settings(self):
        """Loads the TRUE current settings using Historical Aggregation when the page opens."""
        agg_entry, agg_due, agg_close = self._get_aggregate_settings()
        
        self.entry_settings = agg_entry
        self.due_settings = agg_due
        self.close_settings = agg_close
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_settings", json.dumps(agg_entry)))
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_due_settings", json.dumps(agg_due)))
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_close_settings", json.dumps(agg_close)))
                conn.commit()
        except Exception as e:
            print(f"Error syncing global settings on load: {e}")

        self.config_data = {}
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    self.config_data = json.load(f)
                    if hasattr(self, 'receipt_printer_var'):
                        self.receipt_printer_var.set(self.config_data.get("receipt_printer", ""))
                    if hasattr(self, 'card_printer_var'):
                        self.card_printer_var.set(self.config_data.get("card_printer", ""))
        except Exception:
            pass

    def _load_card_print_settings(self):
        """Loads persistent 90mm x 80mm card settings with dynamic font."""
        self.card_print_config = {
            "top": 25.0,
            "left": 15.0,
            "font_size": 22,
            "font_color": "#000000",
            "font_family": "Zector", # Default starting font
            "from_loan": "C-00001",
            "to_loan": "C-00010",
            "printer": self.config_data.get("card_printer", "None")
        }
        if os.path.exists(CARD_PRINT_SETTINGS_FILE):
            try:
                with open(CARD_PRINT_SETTINGS_FILE, 'r') as f:
                    saved = json.load(f)
                    self.card_print_config.update(saved)
            except Exception as e:
                print(f"Error loading card print settings: {e}")


    def _create_widgets(self):
        top_frame = tk.Frame(self, bg="#e6edee")
        top_frame.pack(fill="x", pady=10, padx=10)
        
        tk.Label(top_frame, text="⚙️ Master Settings", font=("Arial", 20, "bold"), bg="#e6edee", fg="#333333").pack(side="left")

        date_frame = tk.Frame(top_frame, bg="#e6edee")
        date_frame.pack(side="left")
        
        tk.Label(date_frame, text="Effective Date:", font=("Arial", 11, "bold"), bg="#e6edee", fg="#b30000").pack(side="left", padx=5)
        self.effective_date_entry = DateEntry(date_frame, date_pattern='dd/mm/y', font=("Arial", 12, "bold"), width=10)
        self.effective_date_entry.pack(side="left")

        tk.Button(
            date_frame,
            text="🖨️ BOTH PAGE RECEPT",
            font=("Arial", 10, "bold"),
            bg="#007bff",
            fg="white",
            activebackground="#0056b3",
            activeforeground="white",
            relief="raised",
            bd=2,
            padx=10,
            pady=2,
            cursor="hand2",
            command=self._open_both_page_receipt
        ).pack(side="left", padx=(12, 0))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)

        self.tab_entry = ttk.Frame(self.notebook)
        self.tab_due = ttk.Frame(self.notebook)
        self.tab_close = ttk.Frame(self.notebook)
        self.tab_history = ttk.Frame(self.notebook)
        self.tab_printers = ttk.Frame(self.notebook) 
        self.tab_card_layout = ttk.Frame(self.notebook)
        self.tab_print_card = ttk.Frame(self.notebook)
        self.tab_outer_print = ttk.Frame(self.notebook)
        self.tab_bond_print = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_entry, text=" 📝 Entry Settings ")
        self.notebook.add(self.tab_due, text=" 📅 Due Settings ")
        self.notebook.add(self.tab_close, text=" 🔒 Close Settings ")
        self.notebook.add(self.tab_printers, text=" 🖨️ Printer Hardware ") 
        self.notebook.add(self.tab_card_layout, text=" 🪪 Card Layout ") 
        self.notebook.add(self.tab_print_card, text=" 💳 Print Card ")
        self.notebook.add(self.tab_outer_print, text=" 🏷️ Outer Print ")
        self.notebook.add(self.tab_bond_print, text=" 📜 Bond Print ")
        self.notebook.add(self.tab_history, text=" 🕰️ Rate History ")

        self._build_entry_tab()
        self._build_due_tab()
        self._build_close_tab()
        self._build_printers_tab() 
        self._build_card_layout_tab() 
        self._build_print_card_tab()
        self._build_outer_print_tab()
        self._build_bond_print_tab()
        self._build_history_tab()

    def _open_both_page_receipt(self):
        """
        Generates a blank 2-page (Front & Back) HTML receipt layout with empty "" data
        using pages/customer_print_full_both_front_back.py and opens it in the browser.
        """
        try:
            import pages.customer_print_full_both_front_back as both_print

            loan_data = {
                "form_no": "",
                "date": "",
                "due_date": "",
                "name": "",
                "father_name": "",
                "phone": "",
                "aadhaar": "",
                "address": "",
                "District": "",
                "post": "",
                "pincode": "",
                "original_amount": 0,
                "value_amount": 0,
                "total_items": ""
            }

            html_content = both_print.generate_html_receipt(
                loan_data=loan_data,
                items_list=[],
                customer_photo_data=None,
                item_photo_data=None
            )

            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html_content)
                temp_path = f.name

            webbrowser.open(f'file://{os.path.realpath(temp_path)}')
        except Exception as e:
            messagebox.showerror("Error", f"Could not open Both Page Receipt in browser: {e}", parent=self)

    def _build_print_card_tab(self):
        main_frame = tk.Frame(self.tab_print_card, bg="#e6edee")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.pc_canvas_scale = 3.8
        self.pc_is_editing = False

        # --- LEFT PANEL: Settings & Ranges ---
        left_panel = tk.Frame(main_frame, bg="#e6edee", width=460)
        left_panel.pack(side="left", fill="y", padx=(0, 10))

        # 1. Printer Configuration Frame
        printer_lf = tk.LabelFrame(left_panel, text=" 🖨️ Card Printer Configuration ", font=("Arial", 10, "bold"), bg="#e6edee", padx=10, pady=8)
        printer_lf.pack(fill="x", pady=(0, 8))

        available_printers = ["None"] + PrinterManager.get_available_printers()
        saved_printer = self.card_print_config.get("printer") or self.config_data.get("card_printer", "None")
        if saved_printer not in available_printers:
            available_printers.append(saved_printer)

        self.pc_printer_var = tk.StringVar(value=saved_printer)

        tk.Label(printer_lf, text="Select Printer:", font=("Arial", 10), bg="#e6edee").grid(row=0, column=0, sticky="w", pady=4)
        cb_printer = ttk.Combobox(printer_lf, textvariable=self.pc_printer_var, values=available_printers, state="readonly", width=25)
        cb_printer.grid(row=0, column=1, padx=6, pady=4, sticky="ew")
        
        tk.Button(printer_lf, text="💾 Save Printer", font=("Arial", 9, "bold"), bg="#28a745", fg="white", command=self._save_pc_printer).grid(row=0, column=2, padx=4, pady=4)

        # 2. Number Range
        range_lf = tk.LabelFrame(left_panel, text=" 🏷️ Loan Number Range Selection ", font=("Arial", 10, "bold"), bg="#e6edee", padx=10, pady=8)
        range_lf.pack(fill="x", pady=(0, 8))

        self.pc_from_loan_var = tk.StringVar(value=self.card_print_config.get("from_loan", "C-00001"))
        self.pc_to_loan_var = tk.StringVar(value=self.card_print_config.get("to_loan", "C-00010"))
        self.pc_count_label_var = tk.StringVar(value="Total: 10 Cards")

        tk.Label(range_lf, text="From Loan No:", font=("Arial", 10), bg="#e6edee").grid(row=0, column=0, sticky="w", pady=4)
        from_entry = tk.Entry(range_lf, textvariable=self.pc_from_loan_var, font=("Arial", 10, "bold"), width=15)
        from_entry.grid(row=0, column=1, sticky="w", padx=6, pady=4)
        from_entry.bind("<KeyRelease>", self._on_card_type_or_range_change)

        tk.Label(range_lf, text="To Loan No:", font=("Arial", 10), bg="#e6edee").grid(row=1, column=0, sticky="w", pady=4)
        to_entry = tk.Entry(range_lf, textvariable=self.pc_to_loan_var, font=("Arial", 10, "bold"), width=15)
        to_entry.grid(row=1, column=1, sticky="w", padx=6, pady=4)
        to_entry.bind("<KeyRelease>", self._on_card_type_or_range_change)

        tk.Label(range_lf, textvariable=self.pc_count_label_var, font=("Arial", 10, "bold"), bg="#e6edee", fg="#0056b3").grid(row=2, column=0, columnspan=2, sticky="w", pady=4)

        # 3. Position, Size, Font & Color Settings
        style_lf = tk.LabelFrame(left_panel, text=" 🎨 Position, Size, Font & Color ", font=("Arial", 10, "bold"), bg="#e6edee", padx=10, pady=8)
        style_lf.pack(fill="x", pady=(0, 8))

        self.pc_top_var = tk.DoubleVar(value=self.card_print_config.get("top", 25.0))
        self.pc_left_var = tk.DoubleVar(value=self.card_print_config.get("left", 15.0))
        self.pc_font_size_var = tk.IntVar(value=self.card_print_config.get("font_size", 22))
        self.pc_font_color_var = tk.StringVar(value=self.card_print_config.get("font_color", "#000000"))
        # --- NEW: Font Family Variable ---
        self.pc_font_family_var = tk.StringVar(value=self.card_print_config.get("font_family", "Zector"))

        tk.Label(style_lf, text="Top (Y mm):", font=("Arial", 9), bg="#e6edee").grid(row=0, column=0, sticky="w", pady=3)
        self.pc_top_entry = tk.Entry(style_lf, textvariable=self.pc_top_var, width=8, state="disabled")
        self.pc_top_entry.grid(row=0, column=1, sticky="w", padx=4, pady=3)
        self.pc_top_entry.bind("<KeyRelease>", self._update_pc_canvas_from_vars)

        tk.Label(style_lf, text="Left (X mm):", font=("Arial", 9), bg="#e6edee").grid(row=0, column=2, sticky="w", pady=3)
        self.pc_left_entry = tk.Entry(style_lf, textvariable=self.pc_left_var, width=8, state="disabled")
        self.pc_left_entry.grid(row=0, column=3, sticky="w", padx=4, pady=3)
        self.pc_left_entry.bind("<KeyRelease>", self._update_pc_canvas_from_vars)

        tk.Label(style_lf, text="Font Size (pt):", font=("Arial", 9), bg="#e6edee").grid(row=1, column=0, sticky="w", pady=3)
        self.pc_font_spin = tk.Spinbox(style_lf, from_=10, to=200, textvariable=self.pc_font_size_var, width=6, state="disabled")
        self.pc_font_spin.grid(row=1, column=1, sticky="w", padx=4, pady=3)
        self.pc_font_spin.bind("<ButtonRelease-1>", self._update_pc_canvas_from_vars)
        self.pc_font_spin.bind("<KeyRelease>", self._update_pc_canvas_from_vars)

        tk.Label(style_lf, text="Text Color:", font=("Arial", 9), bg="#e6edee").grid(row=1, column=2, sticky="w", pady=3)
        self.pc_color_swatch = tk.Button(style_lf, text="   ", bg=self.pc_font_color_var.get(), relief="groove", state="disabled", command=self._choose_font_color)
        self.pc_color_swatch.grid(row=1, column=3, sticky="w", padx=4, pady=3)

        # --- NEW: Font Family UI element (pulls all fonts from your Windows system) ---
        tk.Label(style_lf, text="Font Family:", font=("Arial", 9), bg="#e6edee").grid(row=2, column=0, sticky="w", pady=3)
        system_fonts = list(tkFont.families())
        system_fonts.sort()
        self.pc_font_combo = ttk.Combobox(style_lf, textvariable=self.pc_font_family_var, values=system_fonts, state="disabled", width=25)
        self.pc_font_combo.grid(row=2, column=1, columnspan=3, sticky="w", padx=4, pady=3)
        self.pc_font_combo.bind("<<ComboboxSelected>>", self._update_pc_canvas_from_vars)
        self.pc_font_combo.bind("<KeyRelease>", self._update_pc_canvas_from_vars)

        self.pc_edit_btn = tk.Button(style_lf, text="✏️ Edit Layout & Style", font=("Arial", 10, "bold"), bg="#ffc107", fg="black", command=self._toggle_edit_layout)
        self.pc_edit_btn.grid(row=3, column=0, columnspan=4, pady=(8, 3), sticky="ew")

        self.pc_status_lbl = tk.Label(style_lf, text="🔒 Layout is permanently locked.", font=("Arial", 8, "italic"), bg="#e6edee", fg="#555")
        self.pc_status_lbl.grid(row=4, column=0, columnspan=4)

        # 4. Print Action Buttons
        action_lf = tk.Frame(left_panel, bg="#e6edee")
        action_lf.pack(fill="x", pady=10)

        tk.Button(action_lf, text="🖨️ Direct Print Cards", font=("Arial", 11, "bold"), bg="#28a745", fg="white", command=self._direct_print_cards, height=2).pack(fill="x", pady=5)

        # --- RIGHT PANEL: Interactive Visual 90mm x 80mm Preview ---
        right_panel = tk.LabelFrame(main_frame, text=" 👁️ 90mm x 80mm Card Live Preview ", font=("Arial", 11, "bold"), bg="#e6edee", padx=10, pady=10)
        right_panel.pack(side="right", fill="both", expand=True)

        tk.Label(right_panel, text="Drag text on the card below to place it anywhere (Enabled in Edit Mode)", font=("Arial", 9, "italic"), bg="#e6edee", fg="#444").pack(pady=(0, 6))

        # Size calculated to exactly 90x80
        canvas_w = int(90 * self.pc_canvas_scale)
        canvas_h = int(80 * self.pc_canvas_scale)
        self.pc_canvas = tk.Canvas(right_panel, width=canvas_w, height=canvas_h, bg="white", relief="solid", bd=2, cursor="arrow")
        self.pc_canvas.pack(pady=5)

        for mm in range(10, 90, 10):
            pos = mm * self.pc_canvas_scale
            self.pc_canvas.create_line(pos, 0, pos, canvas_h, fill="#f0f0f0", dash=(2, 2))
        for mm in range(10, 80, 10):
            pos = mm * self.pc_canvas_scale
            self.pc_canvas.create_line(0, pos, canvas_w, pos, fill="#f0f0f0", dash=(2, 2))

        self.pc_canvas.bind("<ButtonPress-1>", self._on_pc_drag_start)
        self.pc_canvas.bind("<B1-Motion>", self._on_pc_drag_motion)
        self.pc_drag_data = {"x": 0, "y": 0}
        
        # Draw the initial text
        self._update_pc_canvas_from_vars()
    # -------------------------------------------------------------
    # 90mm x 80mm Outer Print Sub-Page (Split 40mm / 40mm)
    # -------------------------------------------------------------
    # 02.10.2026
    # -------------------------------------------------------------
    # 90mm x 80mm Outer Print Sub-Page (Split 40mm / 40mm)
    # -------------------------------------------------------------
    def _build_outer_print_tab(self):
        main_frame = tk.Frame(self.tab_outer_print, bg="#e6edee")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.op_canvas_scale = 3.8  
        self.op_is_editing = False  

        self.op_layout = {
            "top_loan": {"top": 4.0, "left": 4.0, "font_size": 10},
            "top_date": {"top": 9.0, "left": 4.0, "font_size": 10},
            "top_item": {"top": 15.0, "left": 4.0, "font_size": 10},
            "top_weight": {"top": 28.0, "left": 4.0, "font_size": 10},
            "top_non_kdm": {"top": 4.0, "left": 55.0, "font_size": 10},
            "top_kdm": {"top": 9.0, "left": 55.0, "font_size": 10},
            "bot_loan": {"top": 44.0, "left": 4.0, "font_size": 10},
            "bot_date": {"top": 49.0, "left": 4.0, "font_size": 10},
            "bot_item": {"top": 55.0, "left": 4.0, "font_size": 10},
            "bot_weight": {"top": 68.0, "left": 4.0, "font_size": 10},
            "bot_non_kdm": {"top": 44.0, "left": 55.0, "font_size": 10},
            "bot_kdm": {"top": 49.0, "left": 55.0, "font_size": 10},
            "midline_y": 40.0,
            "print_midline": True
        }

        if os.path.exists(OUTER_PRINT_SETTINGS_FILE):
            try:
                with open(OUTER_PRINT_SETTINGS_FILE, 'r') as f:
                    self.op_layout.update(json.load(f))
            except Exception: pass

        left_panel = tk.Frame(main_frame, bg="#e6edee", width=460)
        left_panel.pack(side="left", fill="y", padx=(0, 10))

        input_lf = tk.LabelFrame(left_panel, text=" 🏷️ Input Loans (Comma Separated) ", font=("Arial", 10, "bold"), bg="#e6edee", padx=10, pady=8)
        input_lf.pack(fill="x", pady=(0, 8))

        self.op_loans_text = tk.Text(input_lf, height=4, width=40, font=("Arial", 10))
        self.op_loans_text.pack(pady=5)
        
        # Load the auto-saved loans
        last_loans = self.op_layout.get("last_input_loans", "SL-C-01890, GL-C-01965")
        self.op_loans_text.insert("1.0", last_loans)
        
        self.op_loans_text.tag_config("valid", foreground="#28a745", font=("Arial", 10, "bold"))
        self.op_loans_text.tag_config("invalid", foreground="#dc3545", font=("Arial", 10, "bold"))
        self.op_loans_text.bind("<KeyRelease>", self._on_op_loans_changed)

        style_lf = tk.LabelFrame(left_panel, text=" 🎨 Visual Adjustments (Unlock to Drag & Edit) ", font=("Arial", 10, "bold"), bg="#e6edee", padx=10, pady=8)
        style_lf.pack(fill="x", pady=(0, 8))

        self.op_active_field_var = tk.StringVar(value="top_loan")
        field_choices = [
            ("Top Half - Loan No", "top_loan"), ("Top Half - Date", "top_date"), 
            ("Top Half - Item", "top_item"), ("Top Half - Weight", "top_weight"),
            ("Top Half - NON-KDM Count", "top_non_kdm"), ("Top Half - KDM Count", "top_kdm"),
            ("Bottom Half - Loan No", "bot_loan"), ("Bottom Half - Date", "bot_date"), 
            ("Bottom Half - Item", "bot_item"), ("Bottom Half - Weight", "bot_weight"),
            ("Bottom Half - NON-KDM Count", "bot_non_kdm"), ("Bottom Half - KDM Count", "bot_kdm")
        ]
        self.op_field_mapping = {display: key for display, key in field_choices}
        self.op_reverse_mapping = {key: display for display, key in field_choices}

        self.op_top_var = tk.DoubleVar()
        self.op_left_var = tk.DoubleVar()
        self.op_font_var = tk.IntVar()
        
        self.op_midline_y_var = tk.DoubleVar(value=self.op_layout.get("midline_y", 40.0))
        self.op_print_midline_var = tk.BooleanVar(value=self.op_layout.get("print_midline", True))

        tk.Label(style_lf, text="Select Field:", font=("Arial", 9), bg="#e6edee").grid(row=0, column=0, sticky="w", pady=3)
        cb_fields = ttk.Combobox(style_lf, values=list(self.op_field_mapping.keys()), state="readonly", width=20)
        cb_fields.grid(row=0, column=1, columnspan=3, sticky="w", padx=4, pady=3)
        cb_fields.set(self.op_reverse_mapping["top_loan"])

        def on_field_select(event):
            self.op_active_field_var.set(self.op_field_mapping[cb_fields.get()])
            self._load_active_field_to_entries()

        cb_fields.bind("<<ComboboxSelected>>", on_field_select)

        tk.Label(style_lf, text="Top (mm):", font=("Arial", 9), bg="#e6edee").grid(row=1, column=0, sticky="w", pady=3)
        self.op_top_entry = tk.Entry(style_lf, textvariable=self.op_top_var, width=8, state="disabled")
        self.op_top_entry.grid(row=1, column=1, sticky="w", padx=4, pady=3)
        self.op_top_entry.bind("<KeyRelease>", self._apply_op_entries_to_canvas)

        tk.Label(style_lf, text="Left (mm):", font=("Arial", 9), bg="#e6edee").grid(row=1, column=2, sticky="w", pady=3)
        self.op_left_entry = tk.Entry(style_lf, textvariable=self.op_left_var, width=8, state="disabled")
        self.op_left_entry.grid(row=1, column=3, sticky="w", padx=4, pady=3)
        self.op_left_entry.bind("<KeyRelease>", self._apply_op_entries_to_canvas)

        tk.Label(style_lf, text="Font Size:", font=("Arial", 9), bg="#e6edee").grid(row=2, column=0, sticky="w", pady=3)
        self.op_font_spin = tk.Spinbox(style_lf, from_=7, to=30, textvariable=self.op_font_var, width=6, state="disabled")
        self.op_font_spin.grid(row=2, column=1, sticky="w", padx=4, pady=3)
        self.op_font_spin.bind("<ButtonRelease-1>", self._apply_op_entries_to_canvas)
        self.op_font_spin.bind("<KeyRelease>", self._apply_op_entries_to_canvas)

        tk.Label(style_lf, text="Center Line Y (mm):", font=("Arial", 9), bg="#e6edee").grid(row=3, column=0, sticky="w", pady=3)
        self.op_midline_entry = tk.Entry(style_lf, textvariable=self.op_midline_y_var, width=8, state="disabled")
        self.op_midline_entry.grid(row=3, column=1, sticky="w", padx=4, pady=3)
        self.op_midline_entry.bind("<KeyRelease>", lambda e: self._update_op_preview(keep_page=True))
        
        self.op_midline_check = tk.Checkbutton(style_lf, text="Print Center Line", variable=self.op_print_midline_var, bg="#e6edee", font=("Arial", 9, "bold"), fg="#333", state="disabled", command=lambda: self._update_op_preview(keep_page=True))
        self.op_midline_check.grid(row=3, column=2, columnspan=2, sticky="w", padx=4, pady=3)

        self.op_edit_btn = tk.Button(style_lf, text="✏️ Unlock Layout", font=("Arial", 10, "bold"), bg="#ffc107", fg="black", command=self._toggle_op_edit_layout)
        self.op_edit_btn.grid(row=4, column=0, columnspan=4, pady=(8, 3), sticky="ew")

        action_lf = tk.Frame(left_panel, bg="#e6edee")
        action_lf.pack(fill="x", pady=10)
        tk.Button(action_lf, text="🖨️ Direct Print All Cards", font=("Arial", 11, "bold"), bg="#28a745", fg="white", command=self._direct_outer_print, height=2).pack(fill="x", pady=5)

        # --- RIGHT PANEL: Single Paged View Preview (90x80mm) ---
        right_panel = tk.LabelFrame(main_frame, text=" 👁️ Live Split Card Preview (90x80mm) ", font=("Arial", 11, "bold"), bg="#e6edee", padx=10, pady=10)
        right_panel.pack(side="right", fill="both", expand=True)

        tk.Label(right_panel, text="Top half: Loan 1. Bottom half: Loan 2.\n(Unlock to Drag & Drop layout elements)", font=("Arial", 9, "italic"), bg="#e6edee", fg="#444").pack(pady=(0, 6))

        canvas_w = int(90 * self.op_canvas_scale)
        canvas_h = int(80 * self.op_canvas_scale)
        
        # Zero border/margins inside the UI preview
        self.op_canvas = tk.Canvas(right_panel, width=canvas_w, height=canvas_h, bg="white", relief="solid", bd=2, cursor="arrow", highlightthickness=0)
        self.op_canvas.pack(pady=5)

        # Pagination controls replacing the scroll bar
        self.current_preview_card_idx = 0
        self.preview_chunks_cache = []

        page_ctrl_frame = tk.Frame(right_panel, bg="#e6edee")
        page_ctrl_frame.pack(fill="x", pady=10)
        
        self.btn_prev_card = tk.Button(page_ctrl_frame, text="< Previous Card", font=("Arial", 10, "bold"), command=self._prev_card, state="disabled", bg="#6c757d", fg="white", relief="flat")
        self.btn_prev_card.pack(side="left", padx=20)
        
        self.lbl_card_page = tk.Label(page_ctrl_frame, text="Card 1 of 1", font=("Arial", 10, "bold"), bg="#e6edee", fg="#2c3e50")
        self.lbl_card_page.pack(side="left", expand=True)

        self.btn_next_card = tk.Button(page_ctrl_frame, text="Next Card >", font=("Arial", 10, "bold"), command=self._next_card, state="disabled", bg="#3498db", fg="white", relief="flat")
        self.btn_next_card.pack(side="right", padx=20)

        self.op_canvas_items = {}
        self.op_drag_data = {"item_key": None, "x": 0, "y": 0}

        self.op_canvas.bind("<ButtonPress-1>", self._on_op_drag_start)
        self.op_canvas.bind("<B1-Motion>", self._on_op_drag_motion)
        self.op_canvas.bind("<ButtonRelease-1>", lambda e: self.op_field_cb_updater(cb_fields))

        self.op_field_cb_updater = lambda cb: cb.set(self.op_reverse_mapping.get(self.op_active_field_var.get(), "top_loan"))
        self._load_active_field_to_entries()
        self._on_op_loans_changed()

    def _prev_card(self):
        if self.current_preview_card_idx > 0:
            self.current_preview_card_idx -= 1
            self._update_op_preview(keep_page=True)

    def _next_card(self):
        if self.current_preview_card_idx < len(self.preview_chunks_cache) - 1:
            self.current_preview_card_idx += 1
            self._update_op_preview(keep_page=True)

    def _on_op_loans_changed(self, event=None):
        """Live validates loan numbers, highlights them, and AUTO-SAVES the text."""
        self.op_loans_text.tag_remove("valid", "1.0", tk.END)
        self.op_loans_text.tag_remove("invalid", "1.0", tk.END)

        content = self.op_loans_text.get("1.0", tk.END)
        
        for match in re.finditer(r'[^,\n]+', content):
            raw_str = match.group(0)
            clean_loan = raw_str.strip().upper()
            if not clean_loan:
                continue
            
            data = self._fetch_outer_db_data(clean_loan)
            
            start_idx = f"1.0 + {match.start()} chars"
            end_idx = f"1.0 + {match.end()} chars"
            
            if data["item"] == "Not Found":
                self.op_loans_text.tag_add("invalid", start_idx, end_idx)
            else:
                self.op_loans_text.tag_add("valid", start_idx, end_idx)

        # --- NEW: AUTO-SAVE THE LATEST LOAN NOS IMMEDIATELY (No button required) ---
        current_text = content.strip()
        if self.op_layout.get("last_input_loans") != current_text:
            self.op_layout["last_input_loans"] = current_text
            try:
                with open(OUTER_PRINT_SETTINGS_FILE, 'w') as f:
                    json.dump(self.op_layout, f, indent=4)
            except Exception:
                pass

        # Reset pagination when inputs change
        self.current_preview_card_idx = 0
        self._update_op_preview()

    def _save_last_outer_loans(self, event=None):
        """Silently saves the last entered loans to memory when the user clicks away."""
        current_text = self.op_loans_text.get("1.0", tk.END).strip()
        if self.op_layout.get("last_input_loans") != current_text:
            self.op_layout["last_input_loans"] = current_text
            try:
                with open(OUTER_PRINT_SETTINGS_FILE, 'w') as f:
                    json.dump(self.op_layout, f, indent=4)
            except Exception:
                pass

    def _load_active_field_to_entries(self):
        key = self.op_active_field_var.get()
        data = self.op_layout.get(key, {})
        self.op_top_var.set(data.get("top", 10.0))
        self.op_left_var.set(data.get("left", 10.0))
        self.op_font_var.set(data.get("font_size", 12))

    def _apply_op_entries_to_canvas(self, *args):
        if not self.op_is_editing: return
        try:
            key = self.op_active_field_var.get()
            self.op_layout[key]["top"] = float(self.op_top_var.get())
            self.op_layout[key]["left"] = float(self.op_left_var.get())
            self.op_layout[key]["font_size"] = int(self.op_font_var.get())
            self._update_op_preview(keep_page=True)
        except Exception: pass

    def _toggle_op_edit_layout(self):
        if not self.op_is_editing:
            self.op_is_editing = True
            self.op_top_entry.config(state="normal")
            self.op_left_entry.config(state="normal")
            self.op_font_spin.config(state="normal")
            self.op_midline_entry.config(state="normal") 
            self.op_midline_check.config(state="normal") 
            self.op_canvas.config(cursor="fleur")
            self.op_edit_btn.config(text="💾 Save Layout Permanently", bg="#28a745", fg="white")
        else:
            try:
                self.op_layout["midline_y"] = float(self.op_midline_y_var.get())     
                self.op_layout["print_midline"] = self.op_print_midline_var.get()    
                
                # Note: The 'last_input_loans' saving is now fully decoupled from this button!
                with open(OUTER_PRINT_SETTINGS_FILE, 'w') as f:
                    json.dump(self.op_layout, f, indent=4)
                    
                self.op_is_editing = False
                self.op_top_entry.config(state="disabled")
                self.op_left_entry.config(state="disabled")
                self.op_font_spin.config(state="disabled")
                self.op_midline_entry.config(state="disabled") 
                self.op_midline_check.config(state="disabled") 
                self.op_canvas.config(cursor="arrow")
                self.op_edit_btn.config(text="✏️ Unlock Layout", bg="#ffc107", fg="black")
                messagebox.showinfo("Saved", "Outer print layout saved permanently!", parent=self)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save settings: {e}", parent=self)

    def _on_op_drag_start(self, event):
        if not self.op_is_editing: return
        cx = event.x
        cy = event.y
        items = self.op_canvas.find_overlapping(cx - 2, cy - 2, cx + 2, cy + 2)
        if items:
            for item in reversed(items):
                tags = self.op_canvas.gettags(item)
                if "op_midline" in tags:
                    self.op_drag_data["item_key"] = "midline"
                    self.op_drag_data["item_id"] = item
                    self.op_drag_data["y"] = cy
                    return
                for tag in tags:
                    if tag in self.op_layout:
                        self.op_drag_data["item_key"] = tag
                        self.op_drag_data["x"] = cx
                        self.op_drag_data["y"] = cy
                        self.op_active_field_var.set(tag)
                        self._load_active_field_to_entries()
                        return

    def _on_op_drag_motion(self, event):
        if not self.op_is_editing or not self.op_drag_data.get("item_key"): return
        key = self.op_drag_data["item_key"]
        cx = event.x
        cy = event.y

        if key == "midline":
            dy = cy - self.op_drag_data["y"]
            self.op_drag_data["y"] = cy
            new_top = self.op_layout.get("midline_y", 40.0) + (dy / self.op_canvas_scale)
            new_top = round(max(15.0, min(65.0, new_top)), 1)
            self.op_layout["midline_y"] = new_top
            self.op_midline_y_var.set(new_top)
            self._update_op_preview(keep_page=True)
            return

        dx = cx - self.op_drag_data["x"]
        dy = cy - self.op_drag_data["y"]
        self.op_drag_data["x"] = cx
        self.op_drag_data["y"] = cy

        current_left = float(self.op_layout[key].get("left", 4.0))
        current_top = float(self.op_layout[key].get("top", 4.0))

        new_left_mm = round(current_left + (dx / self.op_canvas_scale), 1)
        new_top_mm = round(current_top + (dy / self.op_canvas_scale), 1)

        # --- FIX: Broadened exception to catch TclError when entry is momentarily empty ---
        try: midline_y_mm = float(self.op_midline_y_var.get())
        except Exception: midline_y_mm = 40.0

        new_left_mm = max(2.0, min(84.0, new_left_mm))
        if key.startswith("top_"):
            new_top_mm = max(2.0, min(midline_y_mm - 4.0, new_top_mm))
        elif key.startswith("bot_"):
            new_top_mm = max(midline_y_mm + 1.0, min(76.0, new_top_mm))

        self.op_layout[key]["left"] = new_left_mm
        self.op_layout[key]["top"] = new_top_mm
        self.op_left_var.set(new_left_mm)
        self.op_top_var.set(new_top_mm)

        self._update_op_preview(keep_page=True)

    def _fetch_outer_db_data(self, loan_no):
        loan_no = loan_no.strip().upper()
        if not loan_no: return None
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                for t in tables:
                    cursor.execute(f"SELECT loan_date, items, total_weight FROM {t} WHERE form_no=?", (loan_no,))
                    row = cursor.fetchone()
                    if row:
                        kdm_weight = 0.0
                        non_kdm_weight = 0.0
                        items_str_list = []
                        
                        try:
                            items_list = json.loads(row['items'])
                            for item in items_list:
                                p = str(item.get('purity', '')).upper().strip()
                                qty = int(item.get('qty', 1))
                                name = str(item.get('name', ''))
                                
                                # Extract actual weight integer/float using Regex
                                w_str = str(item.get('weight', '0'))
                                match = re.search(r'[\d.]+', w_str)
                                w_val = float(match.group()) if match else 0.0
                                
                                items_str_list.append(f"{name} ({qty})")
                                
                                # Sum up mathematical weight, not just quantities
                                if 'NON' in p or 'NON-KDM' in p:
                                    non_kdm_weight += w_val
                                elif 'KDM' in p or '91.6' in p or '916' in p or '22K' in p:
                                    kdm_weight += w_val
                                else:
                                    non_kdm_weight += w_val
                                    
                            items_str = ", ".join(items_str_list)
                        except Exception:
                            items_str = ""
                            
                        return {
                            "loan_no": loan_no,
                            "date": datetime.date.today().strftime("%d/%m/%Y"), 
                            "item": items_str,
                            "weight": f"{row['total_weight']} g",
                            "kdm": f"{kdm_weight:.3f}g",
                            "non_kdm": f"{non_kdm_weight:.3f}g"
                        }
        except: pass
        return {"loan_no": loan_no, "date": datetime.date.today().strftime("%d/%m/%Y"), "item": "Not Found", "weight": "0.000 g", "kdm": "0.000g", "non_kdm": "0.000g"}

    def _compute_card_half_layout(self, loan_data, prefix, midline_y_mm):
        """
        Shared measurement engine ensuringWYSIWYG parity between Preview and Printer.
        Calculates exact line breaks and dynamic font scaling for Tamil & English text.
        """
        item_text = f"ITEM: {loan_data.get('item', '')}"
        item_key = f"{prefix}item"
        item_conf = self.op_layout.get(item_key, {})
        base_fs = int(item_conf.get("font_size", 10))
        item_left_mm = float(item_conf.get("left", 4.0))
        item_top_mm = float(item_conf.get("top", 15.0 if prefix == "top_" else 55.0))
        
        container_bottom_mm = midline_y_mm if prefix == "top_" else 80.0
        max_w_px = max(40, int((86.0 - item_left_mm) * self.op_canvas_scale))

        half_keys = [f"{prefix}{k}" for k in ["loan", "date", "item", "weight", "non_kdm", "kdm"]]
        elements_below = [k for k in half_keys if float(self.op_layout.get(k, {}).get("top", 0)) > item_top_mm + 1.0]
        
        max_below_offset_mm = 0.0
        for k in elements_below:
            t_mm = float(self.op_layout.get(k, {}).get("top", 0))
            fs_val = int(self.op_layout.get(k, {}).get("font_size", 10))
            dist = (t_mm - item_top_mm) + (fs_val * 0.3527 * 1.1) 
            if dist > max_below_offset_mm:
                max_below_offset_mm = dist

        available_item_h_mm = max(6.0, container_bottom_mm - item_top_mm - max_below_offset_mm - 1.0)

        def get_wrapped_lines(text, max_px, f_obj):
            words = text.split(" ")
            lines = []
            curr = ""
            for w in words:
                test = f"{curr} {w}".strip() if curr else w
                if f_obj.measure(test) <= max_px:
                    curr = test
                else:
                    if curr: lines.append(curr)
                    curr = w
            if curr: lines.append(curr)
            return lines if lines else [text]

        actual_fs = base_fs
        final_lines = [item_text]
        while actual_fs >= 7:
            f_obj = tkFont.Font(family="Arial", size=actual_fs, weight="bold")
            lines = get_wrapped_lines(item_text, max_w_px, f_obj)
            # Reduced spacing ratio from 1.25 to 1.1 for tighter wrapping
            line_h_mm = (actual_fs * 1.1) * 0.3527
            total_h_mm = len(lines) * line_h_mm
            if total_h_mm <= available_item_h_mm or actual_fs == 7:
                final_lines = lines
                break
            actual_fs -= 1

        line_h_mm = (actual_fs * 1.1) * 0.3527
        extra_shift_mm = max(0.0, (len(final_lines) - 1) * line_h_mm)

        return {
            "item_lines": final_lines,
            "item_font_size": actual_fs,
            "line_height_mm": line_h_mm,
            "extra_shift_mm": extra_shift_mm,
            "item_top_mm": item_top_mm
        }

    def _update_op_preview(self, keep_page=False):
        """Generates a paginated live preview of cards (One 90x80mm view at a time)."""
        input_text = self.op_loans_text.get("1.0", tk.END).strip()
        loans = [l.strip().upper() for l in input_text.split(",") if l.strip()]

        if len(loans) == 0:
            self.preview_chunks_cache = [[None, None]]
        else:
            self.preview_chunks_cache = [loans[i:i + 2] for i in range(0, len(loans), 2)]
            
        if not keep_page:
            self.current_preview_card_idx = 0

        # Safe bounds check
        if self.current_preview_card_idx >= len(self.preview_chunks_cache):
            self.current_preview_card_idx = max(0, len(self.preview_chunks_cache) - 1)

        total_pages = len(self.preview_chunks_cache)
        self.lbl_card_page.config(text=f"Card {self.current_preview_card_idx + 1} of {total_pages}")
        self.btn_prev_card.config(state="normal" if self.current_preview_card_idx > 0 else "disabled")
        self.btn_next_card.config(state="normal" if self.current_preview_card_idx < total_pages - 1 else "disabled")

        chunk = self.preview_chunks_cache[self.current_preview_card_idx]
        loan_top = chunk[0]
        loan_bot = chunk[1] if len(chunk) > 1 else None

        self.op_canvas.delete("all")
        self.op_canvas_items.clear()
        self.op_shifts = {}

        # --- FIX: Broadened exception to catch TclError when entry is momentarily empty ---
        try: midline_y_mm = float(self.op_midline_y_var.get())
        except Exception: midline_y_mm = 40.0

        card_w_px = int(90 * self.op_canvas_scale)
        card_h_px = int(80 * self.op_canvas_scale)

        # 10mm Background Grid matching exact dimensions
        for mm in range(10, 90, 10):
            gx = (mm * self.op_canvas_scale)
            self.op_canvas.create_line(gx, 0, gx, card_h_px, fill="#f0f0f0", dash=(2, 2))
        for mm in range(10, 80, 10):
            gy = (mm * self.op_canvas_scale)
            self.op_canvas.create_line(0, gy, card_w_px, gy, fill="#f0f0f0", dash=(2, 2))

        # Midline (Center Split Line)
        mid_y_px = (midline_y_mm * self.op_canvas_scale)
        if self.op_print_midline_var.get():
            self.op_canvas.create_line(0, mid_y_px, card_w_px, mid_y_px, fill="#000000", width=2, dash=(4, 4), tags=("op_midline", "draggable"))
        else:
            self.op_canvas.create_line(0, mid_y_px, card_w_px, mid_y_px, fill="#cccccc", width=2, dash=(2, 2), tags=("op_midline", "draggable"))

        # Render Data for Both Halves
        for prefix, loan_no in [("top_", loan_top), ("bot_", loan_bot)]:
            if prefix == "bot_" and loan_no is None and len(loans) > 0:
                continue

            if loan_no:
                data = self._fetch_outer_db_data(loan_no)
            else:
                data = {"loan_no": "LOAN NO", "date": "DD/MM/YYYY", "item": "Items Here", "weight": "0.000 g", "non_kdm": "0.000g", "kdm": "0.000g"}

            layout_res = self._compute_card_half_layout(data, prefix, midline_y_mm)
            item_lines = layout_res["item_lines"]
            item_fs = layout_res["item_font_size"]
            line_h_px = layout_res["line_height_mm"] * self.op_canvas_scale
            extra_shift_px = layout_res["extra_shift_mm"] * self.op_canvas_scale
            item_top_mm = layout_res["item_top_mm"]

            # Use renamed labels for DATE and WEIGHT
            field_values = {
                f"{prefix}loan": f"LOAN NO: {data['loan_no']}",
                f"{prefix}date": f"DATE: {data['date']}",
                f"{prefix}non_kdm": f"NON-KDM: {data['non_kdm']}",
                f"{prefix}kdm": f"KDM: {data['kdm']}",
                f"{prefix}weight": f"WEIGHT: {data['weight']}"
            }

            # Draw standard single-line fields
            for f_key, val in field_values.items():
                conf = self.op_layout.get(f_key, {})
                left_mm = float(conf.get("left", 4.0))
                top_mm = float(conf.get("top", 4.0))
                fs = int(conf.get("font_size", 10))

                shift = extra_shift_px if top_mm > item_top_mm + 1.0 else 0.0
                x = (left_mm * self.op_canvas_scale)
                y = (top_mm * self.op_canvas_scale) + shift

                item_id = self.op_canvas.create_text(
                    x, y, text=val, anchor="nw",
                    font=("Arial", fs, "bold"), fill="black",
                    tags=("op_element", f_key, "draggable")
                )
                self.op_canvas_items[f_key] = item_id
                self.op_shifts[f_key] = shift

            # Draw multiline item text
            item_key = f"{prefix}item"
            conf = self.op_layout.get(item_key, {})
            left_mm = float(conf.get("left", 4.0))
            top_mm = float(conf.get("top", 15.0 if prefix == "top_" else 55.0))
            x = (left_mm * self.op_canvas_scale)
            y = (top_mm * self.op_canvas_scale)

            for l_idx, l_str in enumerate(item_lines):
                line_y = y + (l_idx * line_h_px)
                item_id = self.op_canvas.create_text(
                    x, line_y, text=l_str, anchor="nw",
                    font=("Arial", item_fs, "bold"), fill="black",
                    tags=("op_element", item_key, "draggable")
                )
                if l_idx == 0:
                    self.op_canvas_items[item_key] = item_id
                    self.op_shifts[item_key] = 0

    def _send_outer_card_to_spooler(self, chunk, target_printer):
        """Sends a 90mm x 80mm Split Card to the printer using identical wrapped lines and font sizes."""
        if not (win32print and win32ui and win32con):
            return False

        try:
            hDC = win32ui.CreateDC()
            hDC.CreatePrinterDC(target_printer)
            job_name = f"OuterCard_{chunk[0]}"
            if len(chunk) > 1: job_name += f"_{chunk[1]}"
            
            hDC.StartDoc(job_name)
            hDC.StartPage()

            dpi_x = hDC.GetDeviceCaps(win32con.LOGPIXELSX) if hasattr(win32con, 'LOGPIXELSX') else 300
            dpi_y = hDC.GetDeviceCaps(win32con.LOGPIXELSY) if hasattr(win32con, 'LOGPIXELSY') else 300

            midline_y_mm = float(self.op_layout.get("midline_y", 40.0))

            for prefix, loan_no in [("top_", chunk[0]), ("bot_", chunk[1] if len(chunk) > 1 else None)]:
                if not loan_no: continue
                data = self._fetch_outer_db_data(loan_no)

                layout_res = self._compute_card_half_layout(data, prefix, midline_y_mm)
                item_lines = layout_res["item_lines"]
                item_fs = layout_res["item_font_size"]
                line_h_px = int((layout_res["line_height_mm"] / 25.4) * dpi_y)
                extra_shift_px = int((layout_res["extra_shift_mm"] / 25.4) * dpi_y)
                item_top_mm = layout_res["item_top_mm"]

                field_values = {
                    f"{prefix}loan": f"LOAN NO: {data['loan_no']}",
                    f"{prefix}date": f"DATE: {data['date']}",
                    f"{prefix}non_kdm": f"NON-KDM: {data['non_kdm']}",
                    f"{prefix}kdm": f"KDM: {data['kdm']}",
                    f"{prefix}weight": f"WEIGHT: {data['weight']}"
                }

                # 1. Print single-line fields using TextOut (preserving Tamil)
                for f_key, val in field_values.items():
                    conf = self.op_layout.get(f_key, {})
                    left_mm = float(conf.get("left", 4.0))
                    top_mm = float(conf.get("top", 4.0))
                    fs = int(conf.get("font_size", 10))

                    shift = extra_shift_px if top_mm > item_top_mm + 1.0 else 0
                    x_px = int((left_mm / 25.4) * dpi_x)
                    y_px = int((top_mm / 25.4) * dpi_y) + shift

                    font_height = -int(fs * dpi_y / 72)
                    font = win32ui.CreateFont({"name": "Arial", "height": font_height, "weight": win32con.FW_BOLD, "charset": win32con.DEFAULT_CHARSET})
                    hDC.SelectObject(font)
                    hDC.SetTextColor(0)
                    hDC.TextOut(x_px, y_px, str(val))

                # 2. Print multiline item text using the exact same wrapped lines
                item_key = f"{prefix}item"
                conf = self.op_layout.get(item_key, {})
                left_mm = float(conf.get("left", 4.0))
                top_mm = float(conf.get("top", 15.0 if prefix == "top_" else 55.0))
                x_px = int((left_mm / 25.4) * dpi_x)
                y_px = int((top_mm / 25.4) * dpi_y)

                font_height = -int(item_fs * dpi_y / 72)
                font = win32ui.CreateFont({"name": "Arial", "height": font_height, "weight": win32con.FW_BOLD, "charset": win32con.DEFAULT_CHARSET})
                hDC.SelectObject(font)

                for l_idx, l_str in enumerate(item_lines):
                    hDC.TextOut(x_px, y_px + (l_idx * line_h_px), str(l_str))

            # Print Midline on physical paper if enabled
            if self.op_layout.get("print_midline", True):
                line_y_px = int((midline_y_mm / 25.4) * dpi_y)
                line_x_max = int((90.0 / 25.4) * dpi_x)
                try:
                    pen = win32ui.CreatePen(win32con.PS_DASH, 1, 0)
                    hDC.SelectObject(pen)
                    hDC.MoveTo(0, line_y_px)
                    hDC.LineTo(line_x_max, line_y_px)
                except Exception as e:
                    print(f"Midline spool error: {e}")

            hDC.EndPage()
            hDC.EndDoc()
            hDC.DeleteDC()
            return True
        except Exception as e:
            print(f"Native GDI spool error: {e}")
            try:
                hDC.AbortDoc()
                hDC.DeleteDC()
            except: pass
            return False

        # Fallback HTML Output
        page_html = f"""<div class="page">"""
        midline_y_mm = float(self.op_layout.get("midline_y", 40.0))
        
        for prefix, loan_no in [("top_", chunk[0]), ("bot_", chunk[1] if len(chunk) > 1 else None)]:
            if not loan_no: continue
            data = self._fetch_outer_db_data(loan_no)
            layout_res = self._compute_card_half_layout(data, prefix, midline_y_mm)

            item_fs = layout_res["item_font_size"]
            extra_shift_mm = layout_res["extra_shift_mm"]
            item_top_mm = layout_res["item_top_mm"]

            field_values = {
                f"{prefix}loan": f"LOAN NO: {data['loan_no']}",
                f"{prefix}date": f"DATE: {data['date']}",
                f"{prefix}non_kdm": f"NON-KDM: {data['non_kdm']}",
                f"{prefix}kdm": f"KDM: {data['kdm']}",
                f"{prefix}weight": f"WEIGHT: {data['weight']}"
            }

            for f_key, val in field_values.items():
                conf = self.op_layout.get(f_key, {})
                left_mm = float(conf.get("left", 4.0))
                top_mm = float(conf.get("top", 4.0))
                fs = int(conf.get("font_size", 10))

                shift = extra_shift_mm if top_mm > item_top_mm + 1.0 else 0.0
                max_h_mm = max(6.0, (midline_y_mm if prefix == "top_" else 80.0) - (top_mm + shift))
                
                page_html += f'<div style="position: absolute; top: {top_mm + shift}mm; left: {left_mm}mm; font-size: {fs}pt; font-weight: bold; color: black; max-width: {86.0 - left_mm}mm; max-height: {max_h_mm}mm; overflow: hidden;">{val}</div>\n'

            item_key = f"{prefix}item"
            item_conf = self.op_layout.get(item_key, {})
            item_left_mm = float(item_conf.get("left", 4.0))
            line_h_mm = (item_fs * 1.1) * 0.3527
            
            for l_idx, l_str in enumerate(layout_res["item_lines"]):
                page_html += f'<div style="position: absolute; top: {item_top_mm + (l_idx * line_h_mm)}mm; left: {item_left_mm}mm; font-size: {item_fs}pt; font-weight: bold; color: black; max-width: {86.0 - item_left_mm}mm; white-space: nowrap;">{l_str}</div>\n'

        if self.op_layout.get("print_midline", True):
            page_html += f'<div style="position: absolute; top: {midline_y_mm}mm; left: 0; width: 90mm; border-top: 1px dashed black; z-index: -1;"></div>\n'
            
        page_html += "</div>"
        
        full_html = f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>@page {{ size: 90mm 80mm; margin: 0; }} body {{ margin: 0; padding: 0; font-family: Arial, sans-serif; }} .page {{ width: 90mm; height: 80mm; position: relative; background: #ffffff; overflow: hidden; }}</style></head><body>{page_html}</body></html>"
        
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                path = f.name
                f.write(full_html)

            possible_browsers = [
                os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            ]
            browser_exe = next((p for p in possible_browsers if os.path.exists(p)), None)

            if browser_exe:
                cmd = [browser_exe, "--headless", "--disable-gpu", f"--print-to-printer={target_printer}", path]
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
                p = subprocess.Popen(cmd, startupinfo=startupinfo, creationflags=subprocess.CREATE_NO_WINDOW)
                p.wait(timeout=10)
                return True
        except Exception as e:
            print(f"Fallback spool error: {e}")
            
        return False

    def _direct_outer_print(self):
        target_printer = self.outer_printer_var.get()
        if not target_printer or target_printer == "None":
            messagebox.showwarning("Printer Required", "Please assign the Outer Print Card Printer in the Hardware Settings above.", parent=self)
            return

        input_text = self.op_loans_text.get("1.0", tk.END).strip()
        loans = [l.strip().upper() for l in input_text.split(",") if l.strip()]
        if not loans:
            messagebox.showerror("Error", "No loan numbers provided.", parent=self)
            return
            
        # --- Strict Validation - Check all loans before printing ---
        invalid_loans = []
        for loan in loans:
            data = self._fetch_outer_db_data(loan)
            if data["item"] == "Not Found":
                invalid_loans.append(loan)
                
        if invalid_loans:
            messagebox.showerror("Invalid Loans Detected", f"Cannot print. The following loan numbers are invalid or not found:\n\n{', '.join(invalid_loans)}\n\nPlease correct or remove them (marked in RED) before printing.", parent=self)
            return
            
        # Group into lists of 2 loans per card
        chunks = [loans[i:i + 2] for i in range(0, len(loans), 2)]
        
        if not messagebox.askyesno("Confirm Print", f"Ready to send {len(loans)} valid loan(s) across {len(chunks)} split card(s) to:\n'{target_printer}'?", parent=self):
            return

        printed_count = 0
        for chunk in chunks:
            success = self._send_outer_card_to_spooler(chunk, target_printer)
            if success:
                printed_count += 1

        messagebox.showinfo("Success", f"Successfully added {printed_count} card(s) to the printer queue!", parent=self)

    def _on_card_type_or_range_change(self, *args):
        """Updates preview text and calculates total card quantity."""
        from_str = self.pc_from_loan_var.get().strip().upper()
        self.pc_canvas.itemconfig(self.pc_text_item, text=from_str)

        cards = self._get_loan_range_list(silent=True)
        if cards:
            self.pc_count_label_var.set(f"Total: {len(cards)} Cards ({cards[0]} to {cards[-1]})")
        else:
            self.pc_count_label_var.set("Invalid Range / Format")

    def _toggle_edit_layout(self):
        """Toggles between locked permanent state and edit mode."""
        if not self.pc_is_editing:
            self.pc_is_editing = True
            self.pc_top_entry.config(state="normal")
            self.pc_left_entry.config(state="normal")
            self.pc_font_spin.config(state="normal")
            self.pc_color_swatch.config(state="normal")
            self.pc_font_combo.config(state="normal") # <--- Unlock Font Selection
            self.pc_canvas.config(cursor="fleur")
            self.pc_edit_btn.config(text="💾 Save Layout Permanently", bg="#28a745", fg="white")
            self.pc_status_lbl.config(text="✏️ Edit Mode Active - Drag text or edit numbers above.", fg="#b30000")
        else:
            try:
                self.card_print_config["top"] = float(self.pc_top_var.get())
                self.card_print_config["left"] = float(self.pc_left_var.get())
                self.card_print_config["font_size"] = int(self.pc_font_size_var.get())
                self.card_print_config["font_color"] = self.pc_font_color_var.get()
                self.card_print_config["font_family"] = self.pc_font_family_var.get() # <--- Save Font
                self.card_print_config["from_loan"] = self.pc_from_loan_var.get()
                self.card_print_config["to_loan"] = self.pc_to_loan_var.get()

                with open(CARD_PRINT_SETTINGS_FILE, 'w') as f:
                    json.dump(self.card_print_config, f, indent=4)

                self.pc_is_editing = False
                self.pc_top_entry.config(state="disabled")
                self.pc_left_entry.config(state="disabled")
                self.pc_font_spin.config(state="disabled")
                self.pc_color_swatch.config(state="disabled")
                self.pc_font_combo.config(state="disabled") # <--- Lock Font Selection
                self.pc_canvas.config(cursor="arrow")
                self.pc_edit_btn.config(text="✏️ Edit Layout & Style", bg="#ffc107", fg="black")
                self.pc_status_lbl.config(text="🔒 Layout is permanently locked.", fg="#555")

                messagebox.showinfo("Saved", "90mm x 80mm card layout and styles saved permanently!", parent=self)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save settings: {e}", parent=self)


    def _choose_font_color(self):
        """Picks a color and updates the card preview."""
        color = colorchooser.askcolor(initialcolor=self.pc_font_color_var.get(), parent=self)[1]
        if color:
            self.pc_font_color_var.set(color)
            self.pc_color_swatch.config(bg=color)
            self._update_pc_canvas_from_vars()

    def _save_pc_printer(self):
        """Saves selected printer for cards."""
        chosen = self.pc_printer_var.get()
        self.card_print_config["printer"] = chosen
        
        file_config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    file_config = json.load(f)
            except Exception:
                pass
        file_config["card_printer"] = chosen

        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(file_config, f, indent=4)
            with open(CARD_PRINT_SETTINGS_FILE, 'w') as f:
                json.dump(self.card_print_config, f, indent=4)
            messagebox.showinfo("Printer Saved", f"Printer '{chosen}' saved permanently for cards!", parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save printer: {e}", parent=self)

    def _update_pc_canvas_from_vars(self, *args):
        """Updates canvas text position, size, font family, and color natively."""
        try:
            x_px = float(self.pc_left_var.get()) * self.pc_canvas_scale
            y_px = float(self.pc_top_var.get()) * self.pc_canvas_scale
            f_size = int(self.pc_font_size_var.get())
            f_color = self.pc_font_color_var.get()
            f_family = self.pc_font_family_var.get() or "Arial" # Dynamic Font
            sample_txt = self.pc_from_loan_var.get()

            self.pc_canvas.delete("pc_text")
            
            # Draw standard crisp text natively using selected font
            self.pc_text_item = self.pc_canvas.create_text(
                x_px, y_px, 
                text=sample_txt, anchor="nw", 
                font=(f_family, f_size, "normal"), 
                fill=f_color, 
                tags=("pc_text", "pc_inner")
            )
        except Exception:
            pass

    def _on_pc_drag_start(self, event):
        if self.pc_is_editing:
            self.pc_drag_data["x"] = event.x
            self.pc_drag_data["y"] = event.y

    def _on_pc_drag_motion(self, event):
        if self.pc_is_editing:
            dx = event.x - self.pc_drag_data["x"]
            dy = event.y - self.pc_drag_data["y"]
            
            self.pc_drag_data["x"] = event.x
            self.pc_drag_data["y"] = event.y

            # Instantly move all parts of the hollow text
            self.pc_canvas.move("pc_text", dx, dy)

            coords = self.pc_canvas.coords(self.pc_text_item)
            new_left_mm = round(coords[0] / self.pc_canvas_scale, 1)
            new_top_mm = round(coords[1] / self.pc_canvas_scale, 1)
            
            # Constrain strictly to 90mm width and 80mm height
            new_left_mm = max(0.0, min(90.0, new_left_mm))
            new_top_mm = max(0.0, min(80.0, new_top_mm))
            
            self.pc_left_var.set(round(new_left_mm, 1))
            self.pc_top_var.set(round(new_top_mm, 1))
            
            # If the user drags too fast past the bounds, snap it back inside immediately
            if new_left_mm <= 0.0 or new_left_mm >= 90.0 or new_top_mm <= 0.0 or new_top_mm >= 80.0:
                self._update_pc_canvas_from_vars()

    def _get_loan_range_list(self, silent=False):
        """Generates list of loan numbers from start to end with dynamic padding and cross-series support."""
        from_str = self.pc_from_loan_var.get().strip().upper()
        to_str = self.pc_to_loan_var.get().strip().upper()

        # Parse Series and Number (e.g., C-00001 or C-0001)
        m_from = re.match(r"^([A-Z]+)-(\d+)$", from_str)
        m_to = re.match(r"^([A-Z]+)-(\d+)$", to_str)

        if not m_from or not m_to:
            # Fallback if there is no letter series (e.g., just digits like 0001 to 0100)
            d_from = re.match(r"^(\d+)$", from_str)
            d_to = re.match(r"^(\d+)$", to_str)
            if d_from and d_to:
                start_n, end_n = int(d_from.group(1)), int(d_to.group(1))
                
                # Minimum 4 digits, expands to 5 if explicitly typed or if it hits 10000
                pad = max(4, len(d_from.group(1))) 
                
                if start_n > end_n:
                    if not silent: messagebox.showerror("Range Error", "Starting number cannot be greater than ending number.", parent=self)
                    return []
                return [str(i).zfill(pad) for i in range(start_n, end_n + 1)]
            
            if not silent:
                messagebox.showerror("Invalid Input", "Please use the correct format (e.g., C-0001 or C-00001).", parent=self)
            return []

        series_from = m_from.group(1)
        num_from = int(m_from.group(2))
        pad_from = max(4, len(m_from.group(2)))

        series_to = m_to.group(1)
        num_to = int(m_to.group(2))
        
        cards = []

        # 1. Handle Same Series (e.g., C-00001 to C-00100)
        if series_from == series_to:
            if num_from > num_to:
                if not silent: messagebox.showerror("Range Error", "Starting number cannot be greater than ending number.", parent=self)
                return []
            for i in range(num_from, num_to + 1):
                cards.append(f"{series_from}-{str(i).zfill(pad_from)}")
            return cards

        # 2. Handle Cross-Series (e.g., C-00001 to D-00100)
        if len(series_from) == 1 and len(series_to) == 1 and ord(series_to) > ord(series_from):
            # If they use 5 digits, max is 99999. If 4 digits, max is 9999.
            max_num = 99999 if pad_from >= 5 else 9999
            
            for ascii_val in range(ord(series_from), ord(series_to) + 1):
                current_char = chr(ascii_val)
                start_idx = num_from if current_char == series_from else 1
                end_idx = num_to if current_char == series_to else max_num
                
                for i in range(start_idx, end_idx + 1):
                    cards.append(f"{current_char}-{str(i).zfill(pad_from)}")
            return cards
            
        # 3. If series is incompatible (like entering AB to C, or backwards D to C)
        if not silent:
            messagebox.showerror("Invalid Input", f"Cannot generate sequence from '{series_from}' to '{series_to}'.", parent=self)
        return []
    # 01.10.2026
    def _build_card_html(self, cards_list, auto_print=False):
        top_mm = float(self.pc_top_var.get())
        left_mm = float(self.pc_left_var.get())
        font_size = int(self.pc_font_size_var.get())
        font_color = self.pc_font_color_var.get()
        font_family = self.pc_font_family_var.get() or "Arial" # Dynamic font

        cards_html = ""
        for card_no in cards_list:
            cards_html += f"""
            <div class="card">
                <div class="loan-text">{card_no}</div>
            </div>
            """

        print_script = "<script>window.onload = function() { window.print(); };</script>" if auto_print else ""

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="utf-8">
        <title>90x80mm Card Print</title>
        <style>
            @page {{
                size: 90mm 80mm;
                margin: 0;
            }}
            @media print {{
                body {{ margin: 0; padding: 0; }}
                .card {{ border: none !important; margin: 0 !important; page-break-after: always; break-after: page; }}
            }}
            body {{
                margin: 0;
                padding: 0;
                font-family: '{font_family}', Arial, sans-serif;
                background-color: #ffffff;
            }}
            .card {{
                width: 90mm;
                height: 80mm;
                position: absolute;
                top: 0; left: 0;
                background: #ffffff;
                box-sizing: border-box;
                margin: 0; 
                border: none; 
                overflow: hidden;
            }}
            .loan-text {{
                position: absolute;
                top: {top_mm}mm;
                left: {left_mm}mm;
                font-size: {font_size}pt;
                font-family: '{font_family}', Arial, sans-serif;
                color: {font_color};
                font-weight: normal;
                white-space: nowrap; /* Strictly single line */
                overflow: visible;
            }}
        </style>
        {print_script}
        </head>
        <body>
            {cards_html}
        </body>
        </html>
        """
        return html

    def _send_single_card_to_spooler(self, card_no, target_printer):
        """Dispatches a single 90mm x 80mm card directly to the Windows printer spooler natively."""
        top_mm = float(self.pc_top_var.get())
        left_mm = float(self.pc_left_var.get())
        font_size = int(self.pc_font_size_var.get())
        font_color = self.pc_font_color_var.get()
        font_family = self.pc_font_family_var.get() or "Arial" # Dynamic font

        if win32print and win32ui and win32con:
            try:
                hDC = win32ui.CreateDC()
                hDC.CreatePrinterDC(target_printer)
                hDC.StartDoc(f"Card_{card_no}")
                hDC.StartPage()

                dpi_x = hDC.GetDeviceCaps(win32con.LOGPIXELSX) if hasattr(win32con, 'LOGPIXELSX') else 300
                dpi_y = hDC.GetDeviceCaps(win32con.LOGPIXELSY) if hasattr(win32con, 'LOGPIXELSY') else 300

                x_px = int((left_mm / 25.4) * dpi_x)
                y_px = int((top_mm / 25.4) * dpi_y)

                # Hex to ColorRef conversion
                c_hex = font_color.lstrip("#")
                if len(c_hex) == 6:
                    r, g, b = int(c_hex[0:2], 16), int(c_hex[2:4], 16), int(c_hex[4:6], 16)
                    color_ref = r | (g << 8) | (b << 16)
                else:
                    color_ref = 0

                font_height = -int((font_size * dpi_y) / 72)
                
                # Render using Dynamic user-selected font
                font = win32ui.CreateFont({
                    "name": font_family,
                    "height": font_height,
                    "weight": win32con.FW_NORMAL,
                    "charset": win32con.DEFAULT_CHARSET
                })
                hDC.SelectObject(font)
                
                hDC.SetBkMode(win32con.TRANSPARENT)
                hDC.SetTextColor(color_ref)
                
                # Single line standard draw
                hDC.TextOut(x_px, y_px, str(card_no))
                
                hDC.EndPage()
                hDC.EndDoc()
                hDC.DeleteDC()
                return True
            except Exception as e:
                print(f"Native GDI spool error: {e}")
                try:
                    hDC.AbortDoc()
                    hDC.DeleteDC()
                except:
                    pass

        # Fallback HTML
        single_html = self._build_card_html([card_no], auto_print=False)
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                path = f.name
                f.write(single_html)

            possible_browsers = [
                os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            ]
            browser_exe = next((p for p in possible_browsers if os.path.exists(p)), None)

            if browser_exe:
                cmd = [
                    browser_exe,
                    "--headless",
                    "--disable-gpu",
                    f"--print-to-printer={target_printer}",
                    path
                ]
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
                p = subprocess.Popen(cmd, startupinfo=startupinfo, creationflags=subprocess.CREATE_NO_WINDOW)
                p.wait(timeout=10)
                return True
        except Exception as e:
            print(f"Fallback spool error: {e}")

        return False

    def _direct_print_cards(self):
         cards = self._get_loan_range_list()
         if not cards:
             return

         target_printer = self.pc_printer_var.get()
         if not target_printer or target_printer == "None":
             messagebox.showwarning("Printer Required", "Please select a card printer and click 'Save Printer' first.", parent=self)
             return

         confirm = messagebox.askyesno(
             "Confirm Print", 
             f"Ready to send {len(cards)} card(s) to:\n'{target_printer}'?", 
             parent=self
         )
         if not confirm:
             return

         printed_count = 0
         for card_no in cards:
             success = self._send_single_card_to_spooler(card_no, target_printer)
             if success:
                 printed_count += 1

         messagebox.showinfo("Success", f"Successfully added {printed_count} card(s) to the printer queue!", parent=self)

    # -------------------------------------------------------------
    # Existing Tabs Logic
    # -------------------------------------------------------------
    def _create_field(self, parent, label_text, variable, row):
        parent.columnconfigure(0, weight=1, minsize=160)
        parent.columnconfigure(1, weight=1, minsize=80)
        tk.Label(parent, text=label_text, font=("Arial", 11)).grid(row=row, column=0, sticky="w", pady=5, padx=10)
        tk.Entry(parent, textvariable=variable, font=("Arial", 11, "bold")).grid(row=row, column=1, sticky="ew", pady=5, padx=5)

    def _build_entry_tab(self):
        self.entry_vars = {'regular': {}, 'big': {}, 'box': {}}
        sub_nb = ttk.Notebook(self.tab_entry)
        sub_nb.pack(fill="both", expand=True, padx=5, pady=5)
        
        for prefix, name in [('regular', 'Regular Loan'), ('big', 'Big Loan'), ('box', 'Box Loan')]:
            tab = ttk.Frame(sub_nb)
            sub_nb.add(tab, text=f" {name} ")
            self._build_entry_sub_tab(tab, prefix)

    def _build_entry_sub_tab(self, parent, prefix):
        btn_frame = tk.Frame(parent)
        btn_frame.pack(fill="x", pady=(10, 0), padx=5, side="top")
        
        tk.Button(btn_frame, text=f"🔄 Reset {prefix.title()}", font=("Arial", 10, "bold"), bg="#dc3545", fg="white", command=lambda p=prefix: self._reset_specific_settings('entry', p)).pack(side="right", padx=10)
        tk.Button(btn_frame, text=f"💾 Save {prefix.title()} Entry Settings", font=("Arial", 10, "bold"), bg="green", fg="white", command=lambda p=prefix: self._save_specific_settings('entry', p)).pack(side="right", padx=5)

        content_frame = tk.Frame(parent)
        content_frame.pack(fill="both", expand=True, pady=10, side="top")

        gold_lf = tk.LabelFrame(content_frame, text="🪙 Gold Settings", font=("Arial", 11, "bold"), padx=5, pady=5)
        gold_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        silver_lf = tk.LabelFrame(content_frame, text="🥈 Silver Settings", font=("Arial", 11, "bold"), padx=5, pady=5)
        silver_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        doc_lf = tk.LabelFrame(content_frame, text="📄 Doc Charge Formula", font=("Arial", 11, "bold"), padx=5, pady=5)
        doc_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        v = self.entry_vars[prefix]
        v['g_int'] = tk.DoubleVar(value=self.entry_settings.get(f"{prefix}_gold_interest_rate", self.entry_settings.get("gold_interest_rate", 1.75)))
        v['g_val'] = tk.DoubleVar(value=self.entry_settings.get(f"{prefix}_gold_value_percent", self.entry_settings.get("gold_value_percent", 85)))

        v['s_int'] = tk.DoubleVar(value=self.entry_settings.get(f"{prefix}_silver_interest_rate", self.entry_settings.get("silver_interest_rate", 3.0)))
        v['s_val'] = tk.DoubleVar(value=self.entry_settings.get(f"{prefix}_silver_value_percent", self.entry_settings.get("silver_value_percent", 50)))

        v['div'] = tk.IntVar(value=self.entry_settings.get(f"{prefix}_paper_charge_divisor", self.entry_settings.get("paper_charge_divisor", 10000)))
        v['mul'] = tk.IntVar(value=self.entry_settings.get(f"{prefix}_paper_charge_multiplier", self.entry_settings.get("paper_charge_multiplier", 10)))

        tk.Label(gold_lf, text="Set 0.0 to use daily DB rates", fg="gray", font=("Arial", 9)).grid(row=0, column=0, columnspan=2, pady=2, sticky="ew")
        self._create_field(gold_lf, "Interest Rate (%):", v['g_int'], 1)
        self._create_field(gold_lf, "Value Amount (%):", v['g_val'], 2)

        tk.Label(silver_lf, text="Set 0.0 to use daily DB rates", fg="gray", font=("Arial", 9)).grid(row=0, column=0, columnspan=2, pady=2, sticky="ew")
        self._create_field(silver_lf, "Interest Rate (%):", v['s_int'], 1)
        self._create_field(silver_lf, "Value Amount (%):", v['s_val'], 2)

        tk.Label(doc_lf, text="ceil(Amount / Divisor) * Multiplier", font=("Arial", 9, "italic")).grid(row=0, column=0, columnspan=2, pady=5, sticky="ew")
        self._create_field(doc_lf, "Divisor (e.g., 10000):", v['div'], 1)
        self._create_field(doc_lf, "Multiplier (e.g., 10):", v['mul'], 2)

    def _build_due_tab(self):
        self.due_vars = {'regular': {}, 'big': {}, 'box': {}}
        sub_nb = ttk.Notebook(self.tab_due)
        sub_nb.pack(fill="both", expand=True, padx=5, pady=5)
        
        for prefix, name in [('regular', 'Regular Loan'), ('big', 'Big Loan'), ('box', 'Box Loan')]:
            tab = ttk.Frame(sub_nb)
            sub_nb.add(tab, text=f" {name} ")
            self._build_due_sub_tab(tab, prefix)

    def _build_due_sub_tab(self, parent, prefix):
        btn_frame = tk.Frame(parent)
        btn_frame.pack(fill="x", pady=(10, 0), padx=5, side="top")
        
        tk.Button(btn_frame, text=f"🔄 Reset {prefix.title()}", font=("Arial", 10, "bold"), bg="#dc3545", fg="white", command=lambda p=prefix: self._reset_specific_settings('due', p)).pack(side="right", padx=10)
        tk.Button(btn_frame, text=f"💾 Save {prefix.title()} Due Settings", font=("Arial", 10, "bold"), bg="green", fg="white", command=lambda p=prefix: self._save_specific_settings('due', p)).pack(side="right", padx=5)

        content_frame = tk.Frame(parent)
        content_frame.pack(fill="both", expand=True, pady=10, side="top")

        gold_lf = tk.LabelFrame(content_frame, text="🪙 Gold Due Rates", font=("Arial", 11, "bold"), padx=5, pady=5)
        gold_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        silver_lf = tk.LabelFrame(content_frame, text="🥈 Silver Due Rates", font=("Arial", 11, "bold"), padx=5, pady=5)
        silver_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        rule_lf = tk.LabelFrame(content_frame, text="⚙️ Penalty Rules", font=("Arial", 11, "bold"), padx=5, pady=5)
        rule_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        v = self.due_vars[prefix]
        v['g_n'] = tk.DoubleVar(value=self.due_settings.get(f"{prefix}_due_gold_normal_rate", self.due_settings.get("due_gold_normal_rate", 1.75)))
        v['g_p'] = tk.DoubleVar(value=self.due_settings.get(f"{prefix}_due_gold_penalty_rate", self.due_settings.get("due_gold_penalty_rate", 2.0)))
        v['s_n'] = tk.DoubleVar(value=self.due_settings.get(f"{prefix}_due_silver_normal_rate", self.due_settings.get("due_silver_normal_rate", 3.0)))
        v['s_p'] = tk.DoubleVar(value=self.due_settings.get(f"{prefix}_due_silver_penalty_rate", self.due_settings.get("due_silver_penalty_rate", 3.5)))
        v['thresh'] = tk.IntVar(value=self.due_settings.get(f"{prefix}_due_penalty_threshold_months", self.due_settings.get("due_penalty_threshold_months", 18)))

        self._create_field(gold_lf, "Normal Int. (%):", v['g_n'], 0)
        self._create_field(gold_lf, "Penalty Rate (%):", v['g_p'], 1)
        
        self._create_field(silver_lf, "Normal Int. (%):", v['s_n'], 0)
        self._create_field(silver_lf, "Penalty Rate (%):", v['s_p'], 1)

        self._create_field(rule_lf, "Threshold (Months):", v['thresh'], 0)
        tk.Label(rule_lf, text="Higher Penalty applies automatically.", fg="gray", justify="left").grid(row=1, column=0, columnspan=2, padx=10, pady=5, sticky="ew")

    def _build_close_tab(self):
        self.close_vars = {'regular': {}, 'big': {}, 'box': {}}
        sub_nb = ttk.Notebook(self.tab_close)
        sub_nb.pack(fill="both", expand=True, padx=5, pady=5)
        
        for prefix, name in [('regular', 'Regular Loan'), ('big', 'Big Loan'), ('box', 'Box Loan')]:
            tab = ttk.Frame(sub_nb)
            sub_nb.add(tab, text=f" {name} ")
            self._build_close_sub_tab(tab, prefix)

    def _build_close_sub_tab(self, parent, prefix):
        btn_frame = tk.Frame(parent)
        btn_frame.pack(fill="x", pady=(10, 0), padx=5, side="top")
        
        tk.Button(btn_frame, text=f"🔄 Reset {prefix.title()}", font=("Arial", 10, "bold"), bg="#dc3545", fg="white", command=lambda p=prefix: self._reset_specific_settings('close', p)).pack(side="right", padx=10)
        tk.Button(btn_frame, text=f"💾 Save {prefix.title()} Close Settings", font=("Arial", 10, "bold"), bg="green", fg="white", command=lambda p=prefix: self._save_specific_settings('close', p)).pack(side="right", padx=5)

        content_frame = tk.Frame(parent)
        content_frame.pack(fill="both", expand=True, pady=10, side="top")

        gold_lf = tk.LabelFrame(content_frame, text="🪙 Gold Close Rates", font=("Arial", 11, "bold"), padx=5, pady=5)
        gold_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        silver_lf = tk.LabelFrame(content_frame, text="🥈 Silver Close Rates", font=("Arial", 11, "bold"), padx=5, pady=5)
        silver_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        rule_lf = tk.LabelFrame(content_frame, text="⚙️ Penalty & Letter Rules", font=("Arial", 11, "bold"), padx=5, pady=5)
        rule_lf.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        v = self.close_vars[prefix]
        v['g_n'] = tk.DoubleVar(value=self.close_settings.get(f"{prefix}_close_gold_normal_rate", self.close_settings.get("close_gold_normal_rate", 1.75)))
        v['g_p'] = tk.DoubleVar(value=self.close_settings.get(f"{prefix}_close_gold_penalty_rate", self.close_settings.get("close_gold_penalty_rate", 2.0)))
        v['s_n'] = tk.DoubleVar(value=self.close_settings.get(f"{prefix}_close_silver_normal_rate", self.close_settings.get("close_silver_normal_rate", 3.0)))
        v['s_p'] = tk.DoubleVar(value=self.close_settings.get(f"{prefix}_close_silver_penalty_rate", self.close_settings.get("close_silver_penalty_rate", 3.5)))
        v['thresh'] = tk.IntVar(value=self.close_settings.get(f"{prefix}_close_penalty_threshold_months", self.close_settings.get("close_penalty_threshold_months", 18)))
        v['letter_extra'] = tk.IntVar(value=int(float(self.close_settings.get(f"{prefix}_close_letter_extra_amount", self.close_settings.get("close_letter_extra_amount", 0)) or 0)))

        self._create_field(gold_lf, "Normal Int. (%):", v['g_n'], 0)
        self._create_field(gold_lf, "Penalty Rate (%):", v['g_p'], 1)
        
        self._create_field(silver_lf, "Normal Int. (%):", v['s_n'], 0)
        self._create_field(silver_lf, "Penalty Rate (%):", v['s_p'], 1)

        self._create_field(rule_lf, "Threshold (Months):", v['thresh'], 0)
        self._create_field(rule_lf, "Letter Sent Extra (₹):", v['letter_extra'], 1)
        tk.Label(rule_lf, text="Auto-fills Extra Closing Amt if Letter Sent.", fg="gray", justify="left").grid(row=2, column=0, columnspan=2, padx=10, pady=5, sticky="ew")

    def _build_printers_tab(self):
        hardware_frame = tk.LabelFrame(self.tab_printers, text=" 🖨️ Printer Hardware Configuration ", font=("Arial", 11, "bold"), padx=15, pady=15)
        hardware_frame.pack(fill="x", padx=20, pady=20)

        # Uses the instantly available cached list
        available_printers = self.available_printers

        if hasattr(styles, "load_json_with_db_fallback"):
            cfg = styles.load_json_with_db_fallback(CONFIG_FILE, self.config_data)
            if isinstance(cfg, dict):
                self.config_data.update(cfg)

        saved_receipt_printer = self.config_data.get("receipt_printer", "None")
        saved_card_printer = self.config_data.get("card_printer", "None")
        saved_denom_printer = self.config_data.get("denom_printer", "None") 
        saved_outer_printer = self.config_data.get("outer_printer", "None")
        saved_letter_printer = self.config_data.get("letter_printer", "None")
        saved_bond_printer = self.config_data.get("bond_printer", "None")

        self.receipt_printer_var = tk.StringVar(value=saved_receipt_printer)
        self.card_printer_var = tk.StringVar(value=saved_card_printer)
        self.denom_printer_var = tk.StringVar(value=saved_denom_printer) 
        self.outer_printer_var = tk.StringVar(value=saved_outer_printer)
        self.letter_printer_var = tk.StringVar(value=saved_letter_printer)
        self.bond_printer_var = tk.StringVar(value=saved_bond_printer)

        tk.Label(hardware_frame, text="Receipt Printer (A4):", font=("Arial", 11)).grid(row=0, column=0, sticky="w", pady=10)
        cb_receipt = ttk.Combobox(hardware_frame, textvariable=self.receipt_printer_var, values=available_printers, state="readonly", width=40)
        cb_receipt.grid(row=0, column=1, padx=15, pady=10)
        cb_receipt.set(saved_receipt_printer)

        tk.Label(hardware_frame, text="Customer Card Printer (10x10):", font=("Arial", 11)).grid(row=1, column=0, sticky="w", pady=10)
        cb_card = ttk.Combobox(hardware_frame, textvariable=self.card_printer_var, values=available_printers, state="readonly", width=40)
        cb_card.grid(row=1, column=1, padx=15, pady=10)
        cb_card.set(saved_card_printer)

        tk.Label(hardware_frame, text="Denomination Printer:", font=("Arial", 11)).grid(row=2, column=0, sticky="w", pady=10)
        cb_denom = ttk.Combobox(hardware_frame, textvariable=self.denom_printer_var, values=available_printers, state="readonly", width=40)
        cb_denom.grid(row=2, column=1, padx=15, pady=10)
        cb_denom.set(saved_denom_printer)

        tk.Label(hardware_frame, text="Outer Print Card Printer (10x10):", font=("Arial", 11)).grid(row=3, column=0, sticky="w", pady=10)
        cb_outer = ttk.Combobox(hardware_frame, textvariable=self.outer_printer_var, values=available_printers, state="readonly", width=40)
        cb_outer.grid(row=3, column=1, padx=15, pady=10)
        cb_outer.set(saved_outer_printer)

        tk.Label(hardware_frame, text="Letter Printer (215.9 x 355.6 mm):", font=("Arial", 11)).grid(row=4, column=0, sticky="w", pady=10)
        cb_letter = ttk.Combobox(hardware_frame, textvariable=self.letter_printer_var, values=available_printers, state="readonly", width=40)
        cb_letter.grid(row=4, column=1, padx=15, pady=10)
        cb_letter.set(saved_letter_printer)

        tk.Label(hardware_frame, text="Bond Printer (A4):", font=("Arial", 11, "bold"), fg="#3d0a91").grid(row=5, column=0, sticky="w", pady=10)
        cb_bond = ttk.Combobox(hardware_frame, textvariable=self.bond_printer_var, values=available_printers, state="readonly", width=40)
        cb_bond.grid(row=5, column=1, padx=15, pady=10)
        cb_bond.set(saved_bond_printer)

        btn_frame = tk.Frame(hardware_frame)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=20)
        
        tk.Button(btn_frame, text="💾 Save Printer Setup", font=("Arial", 11, "bold"), bg="#28a745", fg="white", command=self._save_printer_settings, padx=10).pack(side="left", padx=10)
        tk.Button(btn_frame, text="🔄 Reset to None", font=("Arial", 11, "bold"), bg="#dc3545", fg="white", command=self._reset_printer_settings, padx=10).pack(side="left", padx=10)

    def _save_printer_settings(self):
        if hasattr(styles, "load_json_with_db_fallback"):
            file_config = styles.load_json_with_db_fallback(CONFIG_FILE, {})
        else:
            file_config = {}
            if os.path.exists(CONFIG_FILE):
                try:
                    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                        file_config = json.load(f)
                except Exception:
                    pass
                
        file_config["receipt_printer"] = self.receipt_printer_var.get()
        file_config["card_printer"] = self.card_printer_var.get()
        file_config["denom_printer"] = self.denom_printer_var.get()
        file_config["outer_printer"] = self.outer_printer_var.get()
        file_config["letter_printer"] = self.letter_printer_var.get()
        file_config["bond_printer"] = self.bond_printer_var.get()
        
        try:
            if hasattr(styles, "save_json_and_db"):
                styles.save_json_and_db(CONFIG_FILE, file_config)
            else:
                with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                    json.dump(file_config, f, indent=4)
            self.config_data.update(file_config)
            messagebox.showinfo("Hardware Saved", "Printer routing configuration saved successfully!", parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save printer settings: {e}", parent=self)

    def _reset_printer_settings(self):
        self.receipt_printer_var.set("None")
        self.card_printer_var.set("None")
        self.denom_printer_var.set("None")
        self.outer_printer_var.set("None")
        self.letter_printer_var.set("None")
        self.bond_printer_var.set("None")
        self._save_printer_settings()


    def _build_card_layout_tab(self):
        from pages.customer_card_print import get_card_layout, DEFAULT_CARD_LAYOUT
        
        main_frame = tk.Frame(self.tab_card_layout, bg="#e6edee")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        left_panel = tk.LabelFrame(main_frame, text=" 🎛️ Field Settings ", font=("Arial", 11, "bold"), bg="#e6edee", padx=10, pady=10)
        left_panel.pack(side="left", fill="y", padx=(0, 10))

        right_panel = tk.LabelFrame(main_frame, text=" 👁️ Live Drag-and-Drop Preview (100x100mm Card) ", font=("Arial", 11, "bold"), bg="#e6edee", padx=10, pady=10)
        right_panel.pack(side="right", fill="both", expand=True)

        current_layout = get_card_layout()
        self.card_layout_vars = {}
        self.canvas_items = {}
        self.card_bg_image_path = current_layout.get("bg_image_path", "")
        self.print_due_date_var = tk.BooleanVar(value=current_layout.get("print_due_date", False))
        self.canvas_scale = 4 

        img_btn_frame = tk.Frame(right_panel, bg="#e6edee")
        img_btn_frame.pack(fill="x", pady=5)
        tk.Button(img_btn_frame, text="🖼️ Upload Background Image", font=("Arial", 10, "bold"), bg="#ffc107", fg="black", command=self._upload_bg_image).pack(side="left", padx=10)
        tk.Button(img_btn_frame, text="❌ Remove Image", font=("Arial", 10, "bold"), bg="#6c757d", fg="white", command=self._remove_bg_image).pack(side="left")

        self.preview_canvas = tk.Canvas(right_panel, width=100 * self.canvas_scale, height=100 * self.canvas_scale, bg="white", relief="sunken", bd=2, cursor="hand2")
        self.preview_canvas.pack(pady=10)
        self._load_bg_image()

        tk.Label(left_panel, text="Field Name", font=("Arial", 10, "bold"), bg="#e6edee").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        tk.Label(left_panel, text="Top (Y)", font=("Arial", 10, "bold"), bg="#e6edee").grid(row=0, column=1, padx=5, pady=5)
        tk.Label(left_panel, text="Left (X)", font=("Arial", 10, "bold"), bg="#e6edee").grid(row=0, column=2, padx=5, pady=5)
        tk.Label(left_panel, text="Font Size", font=("Arial", 10, "bold"), bg="#e6edee").grid(row=0, column=3, padx=5, pady=5)

        fields = [
            ("form_no", "GL-A-00001"), ("date", "25/05/2026"), ("amount", "Rs. 40,000/-"), 
            ("name", "Customer Name"), ("address", "123 Main Street..."), ("items", "GOLD RING (1)-4.5G"),
            ("due_date", "25/05/2027") # --- NEW FIELD ---
        ]

        row = 1
        for key, sample_text in fields:
            coords = current_layout.get(key, DEFAULT_CARD_LAYOUT[key])
            self.card_layout_vars[key] = {
                "top": tk.DoubleVar(value=coords.get("top", DEFAULT_CARD_LAYOUT[key]["top"])),
                "left": tk.DoubleVar(value=coords.get("left", DEFAULT_CARD_LAYOUT[key]["left"])),
                "font_size": tk.IntVar(value=coords.get("font_size", DEFAULT_CARD_LAYOUT[key]["font_size"]))
            }
            
            lbl_text = key.replace('_', ' ').title()
            tk.Label(left_panel, text=lbl_text, font=("Arial", 10), bg="#e6edee").grid(row=row, column=0, sticky="w", padx=5, pady=5)
            tk.Entry(left_panel, textvariable=self.card_layout_vars[key]["top"], width=6).grid(row=row, column=1, padx=5, pady=5)
            tk.Entry(left_panel, textvariable=self.card_layout_vars[key]["left"], width=6).grid(row=row, column=2, padx=5, pady=5)
            
            font_spinner = tk.Spinbox(left_panel, from_=8, to=30, textvariable=self.card_layout_vars[key]["font_size"], width=5, font=("Arial", 10, "bold"))
            font_spinner.grid(row=row, column=3, padx=5, pady=5)
            
            font_spinner.bind("<ButtonRelease-1>", lambda e, k=key: self._update_canvas_from_vars(k))
            font_spinner.bind("<KeyRelease>", lambda e, k=key: self._update_canvas_from_vars(k))
            
            x_pixel = self.card_layout_vars[key]["left"].get() * self.canvas_scale
            y_pixel = self.card_layout_vars[key]["top"].get() * self.canvas_scale
            font_px = self.card_layout_vars[key]["font_size"].get()
            
            bg_id = self.preview_canvas.create_rectangle(x_pixel, y_pixel, x_pixel+10, y_pixel+10, fill="#f0f8ff", outline="lightblue", tags=("draggable", f"bg_{key}"))
            text_id = self.preview_canvas.create_text(x_pixel, y_pixel, text=sample_text, anchor="nw", font=("Arial", font_px, "bold"), fill="black", tags=("draggable", key))
            
            self.canvas_items[key] = {"text_id": text_id, "bg_id": bg_id, "sample": sample_text}
            self._update_canvas_from_vars(key)
            row += 1

        # --- NEW: Due Date Toggle ---
        due_date_toggle_frame = tk.Frame(left_panel, bg="#e6edee")
        due_date_toggle_frame.grid(row=row, column=0, columnspan=4, sticky="w", pady=(10, 5), padx=5)
        
        def toggle_due_date_preview():
            if self.print_due_date_var.get():
                self.preview_canvas.itemconfig(self.canvas_items["due_date"]["text_id"], state="normal")
                self.preview_canvas.itemconfig(self.canvas_items["due_date"]["bg_id"], state="normal")
            else:
                self.preview_canvas.itemconfig(self.canvas_items["due_date"]["text_id"], state="hidden")
                self.preview_canvas.itemconfig(self.canvas_items["due_date"]["bg_id"], state="hidden")

        tk.Checkbutton(
            due_date_toggle_frame, 
            text="Print Due Date (Calculates exactly 1 year from Loan Date)", 
            variable=self.print_due_date_var, 
            font=("Arial", 10, "bold"), 
            bg="#e6edee", fg="#004085",
            command=toggle_due_date_preview
        ).pack(side="left")
        
        # Call initially to set preview state
        toggle_due_date_preview()

        btn_frame = tk.Frame(left_panel, bg="#e6edee")
        btn_frame.grid(row=row+1, column=0, columnspan=4, pady=20)
        tk.Button(btn_frame, text="💾 Save Layout", font=("Arial", 11, "bold"), bg="#28a745", fg="white", command=self._save_card_layout, padx=10).pack(side="left", padx=5)
        tk.Button(btn_frame, text="🔄 Reset", font=("Arial", 11, "bold"), bg="#dc3545", fg="white", command=self._reset_card_layout, padx=10).pack(side="left", padx=5)

        self.preview_canvas.bind("<ButtonPress-1>", self._on_drag_start)
        self.preview_canvas.bind("<B1-Motion>", self._on_drag_motion)
        self._drag_data = {"item": None, "key": None, "x": 0, "y": 0}

    def _upload_bg_image(self):
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(title="Select Scanned Card Image", filetypes=[("Image Files", "*.png *.jpg *.jpeg")])
        if file_path:
            self.card_bg_image_path = file_path
            self._load_bg_image()
            
    def _remove_bg_image(self):
        self.card_bg_image_path = ""
        self.preview_canvas.delete("bg_img")
        
    def _load_bg_image(self):
        from PIL import Image, ImageTk
        self.preview_canvas.delete("bg_img")
        if self.card_bg_image_path and os.path.exists(self.card_bg_image_path):
            try:
                img = Image.open(self.card_bg_image_path)
                img = img.resize((100 * self.canvas_scale, 100 * self.canvas_scale), Image.Resampling.LANCZOS)
                self.bg_photo = ImageTk.PhotoImage(img)
                self.preview_canvas.create_image(0, 0, anchor="nw", image=self.bg_photo, tags="bg_img")
                self.preview_canvas.tag_lower("bg_img")
            except Exception as e:
                print(f"Could not load background image: {e}")

    def _update_canvas_from_vars(self, key):
        try:
            x_px = self.card_layout_vars[key]["left"].get() * self.canvas_scale
            y_px = self.card_layout_vars[key]["top"].get() * self.canvas_scale
            f_size = self.card_layout_vars[key]["font_size"].get()
            
            item_data = self.canvas_items[key]
            self.preview_canvas.coords(item_data["text_id"], x_px, y_px)
            self.preview_canvas.itemconfig(item_data["text_id"], font=("Arial", f_size, "bold"))
            
            bbox = self.preview_canvas.bbox(item_data["text_id"])
            if bbox:
                self.preview_canvas.coords(item_data["bg_id"], bbox[0]-2, bbox[1]-2, bbox[2]+2, bbox[3]+2)
        except Exception:
            pass 

    def _on_drag_start(self, event):
        items = self.preview_canvas.find_withtag("current")
        if not items: return
        item = items[0]
        tags = self.preview_canvas.gettags(item)
        if "draggable" in tags:
            key = next((t for t in tags if t != "current" and t != "draggable" and not t.startswith("bg_")), None)
            if not key:
                bg_key = next((t for t in tags if t.startswith("bg_")), None)
                if bg_key: key = bg_key.replace("bg_", "")
            if key:
                self._drag_data["item"] = self.canvas_items[key]["text_id"]
                self._drag_data["bg_item"] = self.canvas_items[key]["bg_id"]
                self._drag_data["key"] = key
                self._drag_data["x"] = event.x
                self._drag_data["y"] = event.y

    def _on_drag_motion(self, event):
        if self._drag_data["item"]:
            delta_x = event.x - self._drag_data["x"]
            delta_y = event.y - self._drag_data["y"]
            self.preview_canvas.move(self._drag_data["item"], delta_x, delta_y)
            self.preview_canvas.move(self._drag_data["bg_item"], delta_x, delta_y)
            self._drag_data["x"] = event.x
            self._drag_data["y"] = event.y
            coords = self.preview_canvas.coords(self._drag_data["item"])
            key = self._drag_data["key"]
            self.card_layout_vars[key]["left"].set(round(coords[0] / self.canvas_scale, 1))
            self.card_layout_vars[key]["top"].set(round(coords[1] / self.canvas_scale, 1))

    def _save_card_layout(self):
        layout_to_save = {
            "bg_image_path": self.card_bg_image_path,
            "print_due_date": self.print_due_date_var.get()
        }
        try:
            for key, vars_dict in self.card_layout_vars.items():
                layout_to_save[key] = {
                    "top": float(vars_dict["top"].get()),
                    "left": float(vars_dict["left"].get()),
                    "font_size": int(vars_dict["font_size"].get())
                }
            
            # --- FIX: ALWAYS Save to both JSON and Database to persist changes ---
            if hasattr(styles, "save_json_and_db"):
                styles.save_json_and_db(CARD_LAYOUT_FILE, layout_to_save)
            else:
                with open(CARD_LAYOUT_FILE, 'w') as f:
                    json.dump(layout_to_save, f, indent=4)
                    
            messagebox.showinfo("Layout Saved", "Card layout saved successfully!", parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save layout: {e}", parent=self)

    def _reset_card_layout(self):
        if messagebox.askyesno("Confirm Reset", "Reset layout to factory defaults?", parent=self):
            from pages.customer_card_print import DEFAULT_CARD_LAYOUT
            self._remove_bg_image()
            for key, defaults in DEFAULT_CARD_LAYOUT.items():
                if key != "bg_image_path" and key != "font_size":
                    self.card_layout_vars[key]["top"].set(defaults["top"])
                    self.card_layout_vars[key]["left"].set(defaults["left"])
                    self.card_layout_vars[key]["font_size"].set(defaults["font_size"])
                    self._update_canvas_from_vars(key)
            self._save_card_layout()

    def _build_history_tab(self):
        self.history_trees = {'entry': {}, 'due': {}, 'close': {}}
        self.hist_nb = ttk.Notebook(self.tab_history)
        self.hist_nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        self.loan_nbs = {}

        for page in ['entry', 'due', 'close']:
            page_tab = ttk.Frame(self.hist_nb)
            self.hist_nb.add(page_tab, text=f" {page.title()} History ")
            loan_nb = ttk.Notebook(page_tab)
            loan_nb.pack(fill="both", expand=True, padx=5, pady=5)
            self.loan_nbs[page] = loan_nb

            for l_type in ['regular', 'big', 'box']:
                loan_tab = ttk.Frame(loan_nb)
                loan_nb.add(loan_tab, text=f" {l_type.title()} Loans ")

                if page == 'entry':
                    cols = ("ID", "EffectiveDate", "GoldInt", "GoldVal", "SilvInt", "SilvVal", "DocDiv", "DocMul", "SavedOn")
                    heads = ["ID", "Effective Date", "Gold Int (%)", "Gold Value (%)", "Silver Int (%)", "Silver Value (%)", "Doc Divisor", "Doc Multiplier", "Saved On"]
                else: 
                    cols = ("ID", "EffectiveDate", "GoldNorm", "GoldPen", "SilvNorm", "SilvPen", "Thresh", "SavedOn")
                    heads = ["ID", "Effective Date", "Gold Normal (%)", "Gold Penalty (%)", "Silver Normal (%)", "Silver Penalty (%)", "Threshold (Months)", "Saved On"]

                tree = ttk.Treeview(loan_tab, columns=cols, show="headings", height=10)
                for col, head in zip(cols, heads):
                    tree.heading(col, text=head)
                    if col == "ID": tree.column(col, width=0, stretch=tk.NO)
                    elif col in ["EffectiveDate", "SavedOn"]: tree.column(col, anchor="center", width=120)
                    else: tree.column(col, anchor="center", width=130)

                v_scroll = ttk.Scrollbar(loan_tab, orient="vertical", command=tree.yview)
                h_scroll = ttk.Scrollbar(loan_tab, orient="horizontal", command=tree.xview)
                tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
                tree.grid(row=0, column=0, sticky="nsew")
                v_scroll.grid(row=0, column=1, sticky="ns")
                h_scroll.grid(row=1, column=0, sticky="ew")
                loan_tab.rowconfigure(0, weight=1)
                loan_tab.columnconfigure(0, weight=1)
                self.history_trees[page][l_type] = tree

        btn_frame = tk.Frame(self.tab_history)
        btn_frame.pack(fill="x", pady=10)
        tk.Button(btn_frame, text="✏️ Edit Selected Record", font=("Arial", 11, "bold"), bg="#ffc107", fg="black", command=self._edit_history_record, padx=10).pack(side="left", padx=20)
        tk.Button(btn_frame, text="🗑️ Delete Selected Record", font=("Arial", 11, "bold"), bg="#dc3545", fg="white", command=self._delete_history_record, padx=10).pack(side="left", padx=10)

    def _get_active_history_tree(self):
        page_idx = self.hist_nb.index(self.hist_nb.select())
        page_key = ['entry', 'due', 'close'][page_idx]
        loan_nb = self.loan_nbs[page_key]
        loan_idx = loan_nb.index(loan_nb.select())
        loan_key = ['regular', 'big', 'box'][loan_idx]
        return self.history_trees[page_key][loan_key]

    def _refresh_history_table(self):
        for page in self.history_trees:
            for l_type in self.history_trees[page]:
                tree = self.history_trees[page][l_type]
                for item in tree.get_children():
                    tree.delete(item)
                    
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, effective_date, entry_settings, due_settings, close_settings, created_at 
                    FROM settings_history 
                    ORDER BY effective_date DESC, id DESC
                """)
                for row in cursor.fetchall():
                    rec_id, eff_date = row[0], row[1]
                    e_data = json.loads(row[2]) if row[2] else {}
                    d_data = json.loads(row[3]) if row[3] else {}
                    c_data = json.loads(row[4]) if row[4] else {}
                    saved_on = row[5]

                    try: disp_eff_date = datetime.datetime.strptime(eff_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except: disp_eff_date = eff_date

                    for pfx in ['regular', 'big', 'box']:
                        def has_data(d, prefix):
                            if not d: return False
                            for k in d.keys():
                                if k.startswith(f"{prefix}_"): return True
                                if prefix == 'regular' and not (k.startswith("big_") or k.startswith("box_")): return True
                            return False

                        def get_val(d, key, fallback=None):
                            v = d.get(f'{pfx}_{key}')
                            if v is None and pfx == 'regular' and fallback: v = d.get(fallback)
                            return v if v is not None else '-'

                        if has_data(e_data, pfx):
                            self.history_trees['entry'][pfx].insert("", "end", values=(
                                rec_id, disp_eff_date, 
                                get_val(e_data, 'gold_interest_rate', 'gold_interest_rate'), get_val(e_data, 'gold_value_percent', 'gold_value_percent'),
                                get_val(e_data, 'silver_interest_rate', 'silver_interest_rate'), get_val(e_data, 'silver_value_percent', 'silver_value_percent'),
                                get_val(e_data, 'paper_charge_divisor', 'paper_charge_divisor'), get_val(e_data, 'paper_charge_multiplier', 'paper_charge_multiplier'),
                                saved_on
                            ))

                        if has_data(d_data, pfx):
                            self.history_trees['due'][pfx].insert("", "end", values=(
                                rec_id, disp_eff_date,
                                get_val(d_data, 'due_gold_normal_rate', 'due_gold_normal_rate'), get_val(d_data, 'due_gold_penalty_rate', 'due_gold_penalty_rate'),
                                get_val(d_data, 'due_silver_normal_rate', 'due_silver_normal_rate'), get_val(d_data, 'due_silver_penalty_rate', 'due_silver_penalty_rate'),
                                get_val(d_data, 'due_penalty_threshold_months', 'due_penalty_threshold_months'),
                                saved_on
                            ))

                        if has_data(c_data, pfx):
                            self.history_trees['close'][pfx].insert("", "end", values=(
                                rec_id, disp_eff_date,
                                get_val(c_data, 'close_gold_normal_rate', 'close_gold_normal_rate'), get_val(c_data, 'close_gold_penalty_rate', 'close_gold_penalty_rate'),
                                get_val(c_data, 'close_silver_normal_rate', 'close_silver_normal_rate'), get_val(c_data, 'close_silver_penalty_rate', 'close_silver_penalty_rate'),
                                get_val(c_data, 'close_penalty_threshold_months', 'close_penalty_threshold_months'),
                                saved_on
                            ))
        except sqlite3.Error as e:
            print(f"Error loading history: {e}")

    def _edit_history_record(self):
        active_tree = self._get_active_history_tree()
        selected = active_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a record from the active history table to edit.", parent=self)
            return

        item = active_tree.item(selected[0])
        rec_id = item['values'][0]

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT effective_date, entry_settings, due_settings, close_settings FROM settings_history WHERE id = ?", (rec_id,))
                row = cursor.fetchone()
                if row:
                    eff_date = row[0]
                    entry_data = json.loads(row[1]) if row[1] else {}
                    due_data = json.loads(row[2]) if row[2] else {}
                    close_data = json.loads(row[3]) if row[3] else {}

                    try:
                        self.effective_date_entry.set_date(datetime.datetime.strptime(eff_date, "%Y-%m-%d").date())
                    except Exception: pass

                    for prefix in ['regular', 'big', 'box']:
                        def get_e(key, fallback=None):
                            v = entry_data.get(f'{prefix}_{key}')
                            if v is None and prefix == 'regular' and fallback: v = entry_data.get(fallback)
                            return v if v is not None else 1.75

                        self.entry_vars[prefix]['g_int'].set(get_e('gold_interest_rate', 'gold_interest_rate'))
                        self.entry_vars[prefix]['g_val'].set(get_e('gold_value_percent', 'gold_value_percent'))
                        self.entry_vars[prefix]['s_int'].set(get_e('silver_interest_rate', 'silver_interest_rate'))
                        self.entry_vars[prefix]['s_val'].set(get_e('silver_value_percent', 'silver_value_percent'))
                        self.entry_vars[prefix]['div'].set(get_e('paper_charge_divisor', 'paper_charge_divisor'))
                        self.entry_vars[prefix]['mul'].set(get_e('paper_charge_multiplier', 'paper_charge_multiplier'))

                        self.due_vars[prefix]['g_n'].set(due_data.get(f"{prefix}_due_gold_normal_rate", 1.75))
                        self.due_vars[prefix]['g_p'].set(due_data.get(f"{prefix}_due_gold_penalty_rate", 2.0))
                        self.due_vars[prefix]['s_n'].set(due_data.get(f"{prefix}_due_silver_normal_rate", 3.0))
                        self.due_vars[prefix]['s_p'].set(due_data.get(f"{prefix}_due_silver_penalty_rate", 3.5))
                        self.due_vars[prefix]['thresh'].set(due_data.get(f"{prefix}_due_penalty_threshold_months", 18))

                        self.close_vars[prefix]['g_n'].set(close_data.get(f"{prefix}_close_gold_normal_rate", 1.75))
                        self.close_vars[prefix]['g_p'].set(close_data.get(f"{prefix}_close_gold_penalty_rate", 2.0))
                        self.close_vars[prefix]['s_n'].set(close_data.get(f"{prefix}_close_silver_normal_rate", 3.0))
                        self.close_vars[prefix]['s_p'].set(close_data.get(f"{prefix}_close_silver_penalty_rate", 3.5))
                        self.close_vars[prefix]['thresh'].set(close_data.get(f"{prefix}_close_penalty_threshold_months", 18))

                    page_idx = self.hist_nb.index(self.hist_nb.select())
                    self.notebook.select([self.tab_entry, self.tab_due, self.tab_close][page_idx])
                    messagebox.showinfo("Record Loaded", f"Successfully loaded rate settings for {eff_date}.", parent=self)
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Failed to load record: {e}", parent=self)

    def _get_aggregate_settings(self, up_to_date=None):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                if up_to_date:
                    cursor.execute("SELECT entry_settings, due_settings, close_settings FROM settings_history WHERE effective_date <= ? ORDER BY effective_date ASC, id ASC", (up_to_date,))
                else:
                    cursor.execute("SELECT entry_settings, due_settings, close_settings FROM settings_history ORDER BY effective_date ASC, id ASC")
                agg_entry, agg_due, agg_close = {}, {}, {}
                for r in cursor.fetchall():
                    if r[0]: agg_entry.update(json.loads(r[0]))
                    if r[1]: agg_due.update(json.loads(r[1]))
                    if r[2]: agg_close.update(json.loads(r[2]))
                return agg_entry, agg_due, agg_close
        except sqlite3.Error:
            return {}, {}, {}

    def _rebuild_and_apply_global_settings(self):
        agg_entry, agg_due, agg_close = self._get_aggregate_settings()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_settings", json.dumps(agg_entry)))
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_due_settings", json.dumps(agg_due)))
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", ("loan_close_settings", json.dumps(agg_close)))
                conn.commit()
        except sqlite3.Error: pass
            
        self.entry_settings = agg_entry
        self.due_settings = agg_due
        self.close_settings = agg_close
        self._refresh_history_table()

    def _save_specific_settings(self, tab_type, prefix):
        selected_date_str = self.effective_date_entry.get()
        try:
            eff_date_sql = datetime.datetime.strptime(selected_date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Date Error", "Invalid date format.", parent=self)
            return

        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT entry_settings, due_settings, close_settings FROM settings_history WHERE effective_date = ?", (eff_date_sql,))
                row = cursor.fetchone()
                
                if row:
                    entry_data = json.loads(row[0]) if row[0] else {}
                    due_data = json.loads(row[1]) if row[1] else {}
                    close_data = json.loads(row[2]) if row[2] else {}
                    is_update = True
                else:
                    entry_data, due_data, close_data = {}, {}, {}
                    is_update = False

                if tab_type == 'entry':
                    ev = self.entry_vars[prefix]
                    entry_data.update({
                        f"{prefix}_gold_interest_rate": ev['g_int'].get(), f"{prefix}_silver_interest_rate": ev['s_int'].get(),
                        f"{prefix}_gold_value_percent": ev['g_val'].get(), f"{prefix}_silver_value_percent": ev['s_val'].get(),
                        f"{prefix}_paper_charge_divisor": ev['div'].get(), f"{prefix}_paper_charge_multiplier": ev['mul'].get()
                    })
                elif tab_type == 'due':
                    dv = self.due_vars[prefix]
                    due_data.update({
                        f"{prefix}_due_gold_normal_rate": dv['g_n'].get(), f"{prefix}_due_gold_penalty_rate": dv['g_p'].get(),
                        f"{prefix}_due_silver_normal_rate": dv['s_n'].get(), f"{prefix}_due_silver_penalty_rate": dv['s_p'].get(),
                        f"{prefix}_due_penalty_threshold_months": dv['thresh'].get()
                    })
                elif tab_type == 'close':
                    cv = self.close_vars[prefix]
                    close_data.update({
                        f"{prefix}_close_gold_normal_rate": cv['g_n'].get(), f"{prefix}_close_gold_penalty_rate": cv['g_p'].get(),
                        f"{prefix}_close_silver_normal_rate": cv['s_n'].get(), f"{prefix}_close_silver_penalty_rate": cv['s_p'].get(),
                        f"{prefix}_close_penalty_threshold_months": cv['thresh'].get(),
                        f"{prefix}_close_letter_extra_amount": cv['letter_extra'].get(),
                        "close_letter_extra_amount": cv['letter_extra'].get()
                    })

                if is_update:
                    cursor.execute("""
                        UPDATE settings_history 
                        SET entry_settings=?, due_settings=?, close_settings=?, created_at=? 
                        WHERE effective_date=?
                    """, (json.dumps(entry_data), json.dumps(due_data), json.dumps(close_data), timestamp, eff_date_sql))
                else:
                    cursor.execute("""
                        INSERT INTO settings_history (effective_date, entry_settings, due_settings, close_settings, created_at) 
                        VALUES (?, ?, ?, ?, ?)
                    """, (eff_date_sql, json.dumps(entry_data), json.dumps(due_data), json.dumps(close_data), timestamp))
                conn.commit()

            self._rebuild_and_apply_global_settings()
            messagebox.showinfo("Success", f"{prefix.title()} {tab_type.title()} Settings saved successfully for {selected_date_str}!", parent=self)
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Failed to save settings: {e}", parent=self)

    def _reset_specific_settings(self, tab_type, prefix):
        if not messagebox.askyesno("Confirm Reset", f"Are you sure you want to reset ONLY {prefix.title()} {tab_type.title()} settings to default values?", parent=self):
            return
        if tab_type == 'entry':
            self.entry_vars[prefix]['g_int'].set(1.75)
            self.entry_vars[prefix]['g_val'].set(85)
            self.entry_vars[prefix]['s_int'].set(3.0)
            self.entry_vars[prefix]['s_val'].set(50)
            self.entry_vars[prefix]['div'].set(10000)
            self.entry_vars[prefix]['mul'].set(10)
        elif tab_type == 'due':
            self.due_vars[prefix]['g_n'].set(1.75)
            self.due_vars[prefix]['g_p'].set(2.0)
            self.due_vars[prefix]['s_n'].set(3.0)
            self.due_vars[prefix]['s_p'].set(3.5)
            self.due_vars[prefix]['thresh'].set(18)
        elif tab_type == 'close':
            self.close_vars[prefix]['g_n'].set(1.75)
            self.close_vars[prefix]['g_p'].set(2.0)
            self.close_vars[prefix]['s_n'].set(3.0)
            self.close_vars[prefix]['s_p'].set(3.5)
            self.close_vars[prefix]['thresh'].set(18)
            self.close_vars[prefix]['letter_extra'].set(0)
        self._save_specific_settings(tab_type, prefix)

    def _delete_history_record(self):
        page_idx = self.hist_nb.index(self.hist_nb.select())
        page_key = ['entry', 'due', 'close'][page_idx]
        loan_nb = self.loan_nbs[page_key]
        loan_idx = loan_nb.index(loan_nb.select())
        loan_key = ['regular', 'big', 'box'][loan_idx]
        active_tree = self.history_trees[page_key][loan_key]
        selected = active_tree.selection()
        if not selected: return

        item = active_tree.item(selected[0])
        rec_id = item['values'][0]
        eff_date = item['values'][1]

        if not messagebox.askyesno("Confirm Clear", f"Are you sure you want to clear '{loan_key.title()}' rates for '{page_key.title()}' on {eff_date}?", parent=self):
            return

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT entry_settings, due_settings, close_settings FROM settings_history WHERE id = ?", (rec_id,))
                row = cursor.fetchone()
                if row:
                    entry_data = json.loads(row[0]) if row[0] else {}
                    due_data = json.loads(row[1]) if row[1] else {}
                    close_data = json.loads(row[2]) if row[2] else {}
                    target_data = entry_data if page_key == 'entry' else (due_data if page_key == 'due' else close_data)
                    keys_to_delete = [k for k in target_data.keys() if k.startswith(f"{loan_key}_") or (loan_key == 'regular' and not (k.startswith("big_") or k.startswith("box_")))]
                    for k in keys_to_delete: del target_data[k]
                    if not entry_data and not due_data and not close_data:
                        cursor.execute("DELETE FROM settings_history WHERE id = ?", (rec_id,))
                    else:
                        cursor.execute("UPDATE settings_history SET entry_settings=?, due_settings=?, close_settings=? WHERE id=?", 
                                       (json.dumps(entry_data), json.dumps(due_data), json.dumps(close_data), rec_id))
                    conn.commit()
            self._rebuild_and_apply_global_settings()
            messagebox.showinfo("Cleared", f"Cleared {loan_key.title()} {page_key.title()} settings for {eff_date}.", parent=self)
        except sqlite3.Error as e:
            messagebox.showerror("DB Error", f"Failed to clear record: {e}", parent=self)

    def _build_bond_print_tab(self):
        """Builds the A4 Bond Print Layout Editor tab inside Master Settings."""
        self.bond_editor_panel = BondLayoutEditor(
            self.tab_bond_print,
            is_preview_dialog=False
        )
        self.bond_editor_panel.pack(fill="both", expand=True)


# ==============================================================================
#  A4 BOND LAYOUT EDITOR & LIVE PREVIEW / PRINT ENGINE (210.0 x 297.0 mm)
# ==============================================================================

def get_default_bond_layout():
    """Default A4 (210.0 x 297.0 mm) Lost Receipt Bond layout matching 100 BOND.docx."""
    return {
        "shop_header": {
            "top": 22.0, "left": 105.0, "width": 176.0, "height": 14.0,
            "font_size": 12, "color": "#000000",
            "justify": "center", "border": False,
            "text": "நியூ  ஜீவா அடகு கடை 9 மலையாண்டிதெரு மணப்பாறை  அடகுவைத்த ரசீது தொலைந்து விட்டது"
        },
        "intro_line": {
            "top": 40.0, "left": 18.0, "width": 174.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "விவரம்     நான் மேற் கண்ட விலாசத்தில் நகை அடகு வைத்தேன்"
        },
        "loan_meta_line": {
            "top": 52.0, "left": 18.0, "width": 174.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "அடகு எண்:    {loan_no}        தேதி:  {loan_date}        எடை:   {total_weight}   கிராம்"
        },
        "metal_and_name": {
            "top": 64.0, "left": 18.0, "width": 174.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "நகை விவரம் ({loan_metal_tamil})          பெயர்:  {name}"
        },
        "item_table": {
            "top": 76.0, "left": 18.0, "width": 174.0, "height": 48.0,
            "font_size": 10, "color": "#000000",
            "header_font_size": 10, "header_color": "#000000",
            "justify": "left", "border": True,
            "text": "[ ITEM TABLE ]"
        },
        "declaration_1": {
            "top": 130.0, "left": 18.0, "width": 174.0, "height": 26.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": (
                "மேற்கண்ட நகைகளை அடகு வைத்து இருந்தேன். நான் அடகு வைத்த ரசீதை தொலைத்து விட்டேன்."
                "எனவே மேற்கண்ட ரூ.100/ பத்திரத்தை ஆதாரமாக வைத்து கொண்டு.எனது நகையை திருப்பி தருமாறு  "
                "பணிவுடன்கேட்டுக்கொள்கிறேன்."
            )
        },
        "sign_1": {
            "top": 162.0, "left": 152.0, "width": 40.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "இப்படிக்கு"
        },
        "declaration_2": {
            "top": 176.0, "left": 18.0, "width": 135.0, "height": 14.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "மேலும் என்னுடைய நகையை நல்ல நிலையில் சரிபார்த்து பொற்றுக்கொண்டேன்."
        },
        "aadhaar_line": {
            "top": 196.0, "left": 18.0, "width": 115.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "AADHAR: {aadhaar}"
        },
        "sign_2": {
            "top": 196.0, "left": 152.0, "width": 40.0, "height": 10.0,
            "font_size": 11, "color": "#000000",
            "justify": "left", "border": False,
            "text": "இப்படிக்கு"
        }
    }


def load_saved_bond_layout():
    """Loads bond_layout.json (Primary) with SQLite DB fallback."""
    defaults = get_default_bond_layout()
    layout = {k: v.copy() for k, v in defaults.items()}

    if hasattr(styles, "load_json_with_db_fallback"):
        saved_data = styles.load_json_with_db_fallback(BOND_LAYOUT_FILE, {})
    else:
        saved_data = {}
        if os.path.exists(BOND_LAYOUT_FILE):
            try:
                with open(BOND_LAYOUT_FILE, "r", encoding="utf-8") as f:
                    saved_data = json.load(f)
            except Exception:
                pass

    if isinstance(saved_data, dict) and saved_data.get("_layout_version") == 1:
        elements = saved_data.get("elements", {})
        if elements:
            layout = {}
            for k, v in elements.items():
                base_def = defaults.get(
                    k,
                    {"width": 120.0, "height": 12.0, "header_font_size": 10, "header_color": "#000000"}
                ).copy()
                base_def.update(v)
                layout[k] = base_def
    return layout


def save_bond_layout_data(layout_dict):
    """Saves the A4 Bond layout to both bond_layout.json and SQLite DB."""
    payload = {
        "_layout_version": 1,
        "elements": layout_dict
    }
    if hasattr(styles, "save_json_and_db"):
        return styles.save_json_and_db(BOND_LAYOUT_FILE, payload)
    else:
        with open(BOND_LAYOUT_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
        return True


class BondLayoutEditor(tk.Frame):
    """
    Full WYSIWYG A4 (210.0 x 297.0 mm) Bond Layout Editor & Live Print Preview.
    - Used in Master Settings -> '📜 Bond Print' tab for template editing.
    - Used in LoanClosePage -> '🖨️ PL' popup window for live customer preview, editing, and Ctrl+P printing.
    """
    PAPER_W_MM = 210.0
    PAPER_H_MM = 297.0

    def __init__(self, parent, loan_context=None, is_preview_dialog=False, on_print_success=None):
        super().__init__(parent, bg="#e6edee")
        self.parent = parent
        self.loan_context = loan_context or {}
        self.is_preview_dialog = is_preview_dialog
        self.on_print_success = on_print_success
        self.ll_scale = 2.8

        self.ll_layout = load_saved_bond_layout()
        self.ph_map, self.items_list = self._build_placeholder_map()

        # When opened from Loan Closing Page ("PL"), pre-resolve placeholders into editable text
        # so the user can directly edit any text for this customer before printing!
        if self.is_preview_dialog and self.loan_context:
            for k, conf in self.ll_layout.items():
                if k != "item_table":
                    conf["text"] = self._resolve_text(conf.get("text", ""))

        self.ll_drag_data = {"mode": None, "key": None, "x": 0, "y": 0}
        self.ll_element_bboxes = {}
        self._is_updating = False

        self._build_ui()
        self.load_element_data()

    def _build_placeholder_map(self):
        ctx = self.loan_context
        if ctx:
            l_no = str(ctx.get("form_no") or "")
            l_date = str(ctx.get("loan_date") or "")
            t_weight = str(ctx.get("total_weight") or "0.000")
            l_type = str(ctx.get("loan_type") or "Gold")
            metal_tamil = "வெள்ளி" if "silver" in l_type.lower() or l_no.upper().startswith(("SL", "BS", "BXS")) else "தங்கம்"
            c_name = str(ctx.get("name") or "")
            f_name = str(ctx.get("father_name") or "")
            addr = str(ctx.get("address") or "").replace("\n", ", ")
            phone = str(ctx.get("phone") or "")
            aadhaar_val = str(ctx.get("aadhaar") or "")
            raw_items = ctx.get("items", [])
            if isinstance(raw_items, str):
                try:
                    items_list = json.loads(raw_items)
                except Exception:
                    items_list = []
            else:
                items_list = list(raw_items)
        else:
            l_no = "GL-A-00105"
            l_date = "10/01/2025"
            t_weight = "12.500"
            metal_tamil = "தங்கம்"
            c_name = "மாதிரி வாடிக்கையாளர்"
            f_name = "தந்தை பெயர்"
            addr = "12, மெயின் ரோடு, மணப்பாறை"
            phone = "9876543210"
            aadhaar_val = "[Aadhaar Redacted]"
            items_list = [
                {"name": "செயின்", "qty": 1, "weight": "8.500"},
                {"name": "மோதிரம்", "qty": 2, "weight": "4.000"}
            ]

        formatted_items = []
        for it in items_list:
            nm = str(it.get("name", "")).strip()
            qty = it.get("qty", 1)
            wt = it.get("weight", "0.000")
            if nm:
                formatted_items.append(f"{nm} ({qty}) - {wt}g")

        ph_map = {
            "{loan_no}": l_no,
            "{form_no}": l_no,
            "{loan_date}": l_date,
            "{total_weight}": t_weight,
            "{loan_metal_tamil}": metal_tamil,
            "{name}": c_name,
            "{father_name}": f_name,
            "{address}": addr,
            "{phone}": phone,
            "{aadhaar}": aadhaar_val,
            "{items}": ", ".join(formatted_items),
            "{current_date}": datetime.datetime.now().strftime("%d/%m/%Y")
        }
        return ph_map, items_list

    def _resolve_text(self, raw_text):
        content = str(raw_text or "")
        for k_ph, v_ph in self.ph_map.items():
            content = content.replace(k_ph, str(v_ph))
        return content

    def _build_ui(self):
        # Top Action Bar when opened as Print Preview Dialog from Closing Page
        if self.is_preview_dialog:
            top_bar = tk.Frame(self, bg="#2c3e50", pady=8, padx=15)
            top_bar.pack(fill="x", side="top")

            tk.Label(
                top_bar,
                text=f"📜 Lost Bond Print Preview & Editor — Loan: {self.ph_map.get('{loan_no}', '')} ({self.ph_map.get('{name}', '')})",
                font=("Arial", 12, "bold"), bg="#2c3e50", fg="white"
            ).pack(side="left")

            tk.Button(
                top_bar,
                text="🖨️ PRINT BOND (Ctrl+P)",
                font=("Arial", 11, "bold"),
                bg="#28a745", fg="white",
                activebackground="#218838", activeforeground="white",
                padx=16, pady=4, cursor="hand2",
                command=self.print_bond_now
            ).pack(side="right", padx=6)

            tk.Label(
                top_bar,
                text="Shortcut: Press Ctrl+P to Print",
                font=("Arial", 10, "bold", "italic"),
                bg="#2c3e50", fg="#f1c40f"
            ).pack(side="right", padx=12)

        body_frame = tk.Frame(self, bg="#e6edee")
        body_frame.pack(fill="both", expand=True, padx=10, pady=8)

        left_outer = tk.Frame(body_frame, bg="#e6edee", width=445)
        left_outer.pack(side="left", fill="y", padx=(0, 10))
        left_outer.pack_propagate(False)

        right_panel = tk.LabelFrame(
            body_frame,
            text=" 👁️ Live WYSIWYG A4 Bond Preview (210.0 × 297.0 mm) — Drag Inside to Move | Drag Red Dotted Edge to Resize ",
            font=("Arial", 10, "bold"), bg="#d0d7de", padx=5, pady=5
        )
        right_panel.pack(side="right", fill="both", expand=True)

        self.ll_canvas = tk.Canvas(right_panel, bg="#8c959f", relief="sunken", bd=2, cursor="arrow")
        cvs_y_scroll = ttk.Scrollbar(right_panel, orient="vertical", command=self.ll_canvas.yview)
        cvs_x_scroll = ttk.Scrollbar(right_panel, orient="horizontal", command=self.ll_canvas.xview)
        self.ll_canvas.configure(yscrollcommand=cvs_y_scroll.set, xscrollcommand=cvs_x_scroll.set)

        self.ll_canvas.grid(row=0, column=0, sticky="nsew")
        cvs_y_scroll.grid(row=0, column=1, sticky="ns")
        cvs_x_scroll.grid(row=1, column=0, sticky="ew")
        right_panel.rowconfigure(0, weight=1)
        right_panel.columnconfigure(0, weight=1)

        def _on_canvas_wheel(event):
            self.ll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.ll_canvas.bind("<MouseWheel>", _on_canvas_wheel)

        # 1. Selected Layout Element
        sel_lf = tk.LabelFrame(left_outer, text=" 1. Selected Bond Element ", font=("Arial", 10, "bold"), bg="#e6edee", padx=8, pady=5)
        sel_lf.pack(fill="x", pady=(0, 6))

        self.ll_active_item = tk.StringVar(value=next(iter(self.ll_layout.keys()), "shop_header"))
        self.ll_combo = ttk.Combobox(sel_lf, textvariable=self.ll_active_item, values=list(self.ll_layout.keys()), state="readonly", font=("Arial", 10, "bold"), width=26)
        self.ll_combo.pack(side="left", padx=(0, 6), fill="x", expand=True)

        tk.Button(sel_lf, text="🗑️ Delete", font=("Arial", 9, "bold"), bg="#dc3545", fg="white", relief="flat", command=self.delete_selected_element).pack(side="right")

        # 2. Position, Box Size, Font, Color & Table Header Options
        controls_lf = tk.LabelFrame(left_outer, text=" 2. Position, Box Size, Font & Table Style ", font=("Arial", 10, "bold"), bg="#e6edee", padx=8, pady=5)
        controls_lf.pack(fill="x", pady=(0, 6))

        self.ll_top = tk.DoubleVar()
        self.ll_left = tk.DoubleVar()
        self.ll_width = tk.DoubleVar()
        self.ll_height = tk.DoubleVar()
        self.ll_font_size = tk.IntVar()
        self.ll_color = tk.StringVar()
        self.ll_hdr_font_size = tk.IntVar()
        self.ll_hdr_color = tk.StringVar()
        self.ll_justify = tk.StringVar()
        self.ll_border = tk.BooleanVar()

        tk.Label(controls_lf, text="Top (Y mm):", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=0.0, to=290.0, increment=1.0, textvariable=self.ll_top, width=7, font=("Arial", 9)).grid(row=0, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Left (X mm):", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=0, column=2, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=0.0, to=205.0, increment=1.0, textvariable=self.ll_left, width=7, font=("Arial", 9)).grid(row=0, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Width (mm):", bg="#e6edee", font=("Arial", 9, "bold"), fg="#b30000").grid(row=1, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=15.0, to=200.0, increment=1.0, textvariable=self.ll_width, width=7, font=("Arial", 9)).grid(row=1, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Height (mm):", bg="#e6edee", font=("Arial", 9, "bold"), fg="#b30000").grid(row=1, column=2, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=5.0, to=240.0, increment=1.0, textvariable=self.ll_height, width=7, font=("Arial", 9)).grid(row=1, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Font Size:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=6, to=42, textvariable=self.ll_font_size, width=7, font=("Arial", 9)).grid(row=2, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Font Color:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=2, column=2, sticky="w", pady=3)
        def _pick_color():
            color = colorchooser.askcolor(initialcolor=self.ll_color.get(), parent=self.winfo_toplevel())[1]
            if color:
                self.ll_color.set(color)
                self.color_btn.config(bg=color)
                self.update_canvas()
        self.color_btn = tk.Button(controls_lf, text="      ", command=_pick_color, relief="solid", bd=1, cursor="hand2")
        self.color_btn.grid(row=2, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Tbl Hdr Font:", bg="#e6edee", font=("Arial", 9, "bold"), fg="#004085").grid(row=3, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=6, to=36, textvariable=self.ll_hdr_font_size, width=7, font=("Arial", 9)).grid(row=3, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Tbl Hdr Color:", bg="#e6edee", font=("Arial", 9, "bold"), fg="#004085").grid(row=3, column=2, sticky="w", pady=3)
        def _pick_hdr_color():
            color = colorchooser.askcolor(initialcolor=self.ll_hdr_color.get(), parent=self.winfo_toplevel())[1]
            if color:
                self.ll_hdr_color.set(color)
                self.hdr_color_btn.config(bg=color)
                self.update_canvas()
        self.hdr_color_btn = tk.Button(controls_lf, text="      ", command=_pick_hdr_color, relief="solid", bd=1, cursor="hand2")
        self.hdr_color_btn.grid(row=3, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Alignment:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=4, column=0, sticky="w", pady=3)
        self.align_cb = ttk.Combobox(controls_lf, textvariable=self.ll_justify, values=["left", "center", "right"], state="readonly", width=8, font=("Arial", 9))
        self.align_cb.grid(row=4, column=1, sticky="w", padx=4)

        tk.Checkbutton(controls_lf, text="Draw Box Border", variable=self.ll_border, bg="#e6edee", font=("Arial", 9, "bold"), command=self.update_canvas).grid(row=4, column=2, columnspan=2, sticky="w", padx=4)

        # 3. Clickable Bond Placeholders
        ph_lf = tk.LabelFrame(left_outer, text=" 3. Bond Fields (Click to Add or Insert) ", font=("Arial", 10, "bold"), bg="#e6edee", padx=6, pady=5)
        ph_lf.pack(fill="x", pady=(0, 6))

        self.ph_mode_var = tk.StringVar(value="new")
        mode_row = tk.Frame(ph_lf, bg="#e6edee")
        mode_row.pack(fill="x", pady=(0, 4))
        tk.Radiobutton(mode_row, text="➕ Create New Draggable Label", variable=self.ph_mode_var, value="new", bg="#e6edee", font=("Arial", 8, "bold"), fg="#0d6efd").pack(side="left")
        tk.Radiobutton(mode_row, text="📎 Insert into Text Box", variable=self.ph_mode_var, value="insert", bg="#e6edee", font=("Arial", 8, "bold"), fg="#198754").pack(side="left", padx=8)

        placeholder_columns = [
            ("🔢 Loan No", "loan_no", "{loan_no}"),
            ("📅 Loan Date", "loan_date", "{loan_date}"),
            ("⚖️ Weight", "total_weight", "{total_weight}"),
            ("🪙 தங்கம்/வெள்ளி", "metal", "{loan_metal_tamil}"),
            ("👤 Name", "name", "{name}"),
            ("👨 Father", "father_name", "{father_name}"),
            ("🏠 Address", "address", "{address}"),
            ("📞 Phone", "phone", "{phone}"),
            ("🆔 Aadhaar", "aadhaar", "{aadhaar}"),
            ("💍 Items Text", "items", "{items}"),
            ("📆 Current Date", "current_date", "{current_date}"),
            ("📝 Custom Text", "custom_text", "புதிய வாசகம்"),
        ]

        btn_grid = tk.Frame(ph_lf, bg="#e6edee")
        btn_grid.pack(fill="x")

        for i, (btn_lbl, col_key, tag_txt) in enumerate(placeholder_columns):
            r_idx, c_idx = divmod(i, 4)
            btn_grid.columnconfigure(c_idx, weight=1)
            b = tk.Button(
                btn_grid, text=btn_lbl, font=("Arial", 8, "bold"),
                bg="#ffffff", fg="#004085", activebackground="#cce5ff",
                relief="groove", bd=1, pady=2, cursor="hand2",
                command=lambda ck=col_key, tt=tag_txt: self.on_placeholder_click(ck, tt)
            )
            b.grid(row=r_idx, column=c_idx, sticky="ew", padx=2, pady=2)

        # 4. Text Content Editor
        txt_lf = tk.LabelFrame(left_outer, text=" 4. Edit Selected Element Text ", font=("Arial", 10, "bold"), bg="#e6edee", padx=6, pady=5)
        txt_lf.pack(fill="both", expand=True, pady=(0, 6))

        self.ll_text_box = tk.Text(txt_lf, font=("Arial", 10), height=5, wrap="word")
        self.ll_text_box.pack(fill="both", expand=True)

        # 5. Bottom Buttons (Inside BondLayoutEditor._build_ui)
        btn_frame = tk.Frame(left_outer, bg="#e6edee")
        btn_frame.pack(fill="x", pady=4)

        if self.is_preview_dialog:
            # In PL Preview Mode: Changes are temporary for this print only!
            tk.Button(
                btn_frame, text="➕ Add Temp Text", font=("Arial", 10, "bold"),
                bg="#0d6efd", fg="white", pady=6,
                command=lambda: self.on_placeholder_click("custom_text", "புதிய வாசகம்")
            ).pack(side="left", padx=(0, 4))

            tk.Button(
                btn_frame, text="🖨️ Print Bond (Ctrl+P)", font=("Arial", 11, "bold"),
                bg="#28a745", fg="white", pady=6, command=self.print_bond_now
            ).pack(side="left", fill="x", expand=True, padx=4)

            tk.Button(
                btn_frame, text="🔄 Reload Saved Layout", font=("Arial", 9, "bold"),
                bg="#dc3545", fg="white", pady=6, command=self.reset_defaults
            ).pack(side="right", padx=(4, 0))
        else:
            # In Master Settings -> Bond Print Tab: Saves permanently
            tk.Button(
                btn_frame, text="💾 Save Bond Layout", font=("Arial", 11, "bold"),
                bg="#28a745", fg="white", pady=6, command=self.save_layout
            ).pack(side="left", fill="x", expand=True, padx=(0, 4))

            tk.Button(
                btn_frame, text="🔄 Reset Defaults", font=("Arial", 10, "bold"),
                bg="#dc3545", fg="white", pady=6, command=self.reset_defaults
            ).pack(side="right", padx=(4, 0))

        self.ll_canvas.bind("<Motion>", self.on_canvas_hover)
        self.ll_canvas.bind("<ButtonPress-1>", self.on_drag_start)
        self.ll_canvas.bind("<B1-Motion>", self.on_drag_motion)

        self.ll_combo.bind("<<ComboboxSelected>>", self.load_element_data)
        self.align_cb.bind("<<ComboboxSelected>>", self.update_canvas)
        self.ll_text_box.bind("<KeyRelease>", self.update_canvas)
        for var in [self.ll_top, self.ll_left, self.ll_width, self.ll_height, self.ll_font_size, self.ll_hdr_font_size]:
            var.trace_add("write", self.update_canvas)

    def delete_selected_element(self):
        key = self.ll_active_item.get()
        if not key or key not in self.ll_layout:
            return
        if len(self.ll_layout) <= 1:
            messagebox.showwarning("Cannot Delete", "At least one element must remain on the layout.", parent=self.winfo_toplevel())
            return
        if messagebox.askyesno("Delete Element", f"Remove '{key}' from the bond layout?", parent=self.winfo_toplevel()):
            del self.ll_layout[key]
            remaining = list(self.ll_layout.keys())
            self.ll_combo['values'] = remaining
            self.ll_active_item.set(remaining[0])
            self.load_element_data()

    def on_placeholder_click(self, col_key, tag_text):
        insert_val = self._resolve_text(tag_text) if self.is_preview_dialog else tag_text
        if self.ph_mode_var.get() == "insert":
            self.ll_text_box.insert(tk.INSERT, insert_val)
            self.update_canvas()
        else:
            idx = 1
            new_key = f"bond_{col_key}_{idx}"
            while new_key in self.ll_layout:
                idx += 1
                new_key = f"bond_{col_key}_{idx}"

            y_frac = self.ll_canvas.yview()[0]
            spawn_top = round(max(15.0, min(275.0, (y_frac * self.PAPER_H_MM) + 40.0)), 1)
            self.ll_layout[new_key] = {
                "top": spawn_top,
                "left": 25.0,
                "width": 85.0,
                "height": 12.0,
                "font_size": 11,
                "color": "#000000",
                "header_font_size": 10,
                "header_color": "#000000",
                "justify": "left",
                "border": False,
                "text": insert_val
            }
            self.ll_combo['values'] = list(self.ll_layout.keys())
            self.ll_active_item.set(new_key)
            self.load_element_data()

    def load_element_data(self, *args):
        key = self.ll_active_item.get()
        if key not in self.ll_layout:
            return
        self._is_updating = True
        data = self.ll_layout[key]
        self.ll_top.set(round(float(data.get("top", 20.0)), 1))
        self.ll_left.set(round(float(data.get("left", 18.0)), 1))
        self.ll_width.set(round(float(data.get("width", 174.0 if key == "item_table" else 120.0)), 1))
        self.ll_height.set(round(float(data.get("height", 48.0 if key == "item_table" else 12.0)), 1))
        self.ll_font_size.set(int(data.get("font_size", 11)))
        self.ll_color.set(data.get("color", "#000000"))
        self.ll_hdr_font_size.set(int(data.get("header_font_size", data.get("font_size", 10))))
        self.ll_hdr_color.set(data.get("header_color", data.get("color", "#000000")))
        self.ll_justify.set(data.get("justify", "left"))
        self.ll_border.set(bool(data.get("border", False)))
        self.color_btn.config(bg=data.get("color", "#000000"))
        self.hdr_color_btn.config(bg=data.get("header_color", data.get("color", "#000000")))

        self.ll_text_box.delete("1.0", tk.END)
        self.ll_text_box.insert("1.0", data.get("text", ""))
        self._is_updating = False
        self.render_all()

    def update_canvas(self, *args):
        if self._is_updating:
            return
        key = self.ll_active_item.get()
        if key not in self.ll_layout:
            return
        try:
            self.ll_layout[key]["top"] = float(self.ll_top.get())
            self.ll_layout[key]["left"] = float(self.ll_left.get())
            self.ll_layout[key]["width"] = max(15.0, float(self.ll_width.get()))
            self.ll_layout[key]["height"] = max(5.0, float(self.ll_height.get()))
            self.ll_layout[key]["font_size"] = int(self.ll_font_size.get())
            self.ll_layout[key]["color"] = self.ll_color.get()
            self.ll_layout[key]["header_font_size"] = int(self.ll_hdr_font_size.get())
            self.ll_layout[key]["header_color"] = self.ll_hdr_color.get()
            self.ll_layout[key]["justify"] = self.ll_justify.get()
            self.ll_layout[key]["border"] = bool(self.ll_border.get())
            self.ll_layout[key]["text"] = self.ll_text_box.get("1.0", "end-1c")
        except Exception:
            pass
        self.render_all()

    def render_all(self):
        SCALE = self.ll_scale
        pad_x, pad_y = 20, 20
        pw = int(self.PAPER_W_MM * SCALE)
        ph = int(self.PAPER_H_MM * SCALE)

        self.ll_canvas.delete("all")
        self.ll_element_bboxes.clear()
        self.ll_canvas.configure(scrollregion=(0, 0, pw + pad_x * 2, ph + pad_y * 2))

        self.ll_canvas.create_rectangle(pad_x + 5, pad_y + 5, pad_x + pw + 5, pad_y + ph + 5, fill="#555e68", outline="")
        self.ll_canvas.create_rectangle(pad_x, pad_y, pad_x + pw, pad_y + ph, fill="#ffffff", outline="#222222", width=2)

        for mm in range(10, int(self.PAPER_W_MM), 10):
            gx = pad_x + mm * SCALE
            self.ll_canvas.create_line(gx, pad_y, gx, pad_y + ph, fill="#f1f5f9", dash=(2, 2))
        for mm in range(10, int(self.PAPER_H_MM), 10):
            gy = pad_y + mm * SCALE
            self.ll_canvas.create_line(pad_x, gy, pad_x + pw, gy, fill="#f1f5f9", dash=(2, 2))

        active_key = self.ll_active_item.get()

        for key, conf in self.ll_layout.items():
            x = pad_x + float(conf.get("left", 18.0)) * SCALE
            y = pad_y + float(conf.get("top", 20.0)) * SCALE
            w_mm = float(conf.get("width", 174.0 if key == "item_table" else 120.0))
            h_mm = float(conf.get("height", 48.0 if key == "item_table" else 12.0))
            pt_size = int(conf.get("font_size", 11))
            px_font = max(8, int(round(pt_size * 0.3528 * SCALE)))
            c = conf.get("color", "#000000")
            just = conf.get("justify", "left")
            has_border = bool(conf.get("border", False))
            tag_group = f"el_{key}"

            if key == "item_table" and conf.get("text", "").strip() == "[ ITEM TABLE ]":
                tw = w_mm * SCALE
                th = h_mm * SCALE
                hdr_pt = int(conf.get("header_font_size", pt_size))
                hdr_px_font = max(8, int(round(hdr_pt * 0.3528 * SCALE)))
                hdr_c = conf.get("header_color", c)
                header_h = max(9.0 * SCALE, hdr_px_font * 1.8)
                col_splits = [0.0, 0.58, 0.78, 1.0]

                self.ll_canvas.create_rectangle(x, y, x + tw, y + th, outline=c, width=2, fill="#ffffff", tags=("draggable", tag_group))
                self.ll_canvas.create_line(x, y + header_h, x + tw, y + header_h, fill=c, width=2, tags=("draggable", tag_group))

                for sp in col_splits[1:-1]:
                    cx = x + tw * sp
                    self.ll_canvas.create_line(cx, y, cx, y + th, fill=c, width=1, tags=("draggable", tag_group))

                headers = [
                    (0.02, "நகை விபரம் (Item Name)"),
                    (0.60, "எண்ணிக்கை (Qty)"),
                    (0.80, "எடை (Weight g)")
                ]
                for h_off, h_txt in headers:
                    self.ll_canvas.create_text(
                        x + tw * h_off, y + 4, text=h_txt, anchor="nw",
                        font=("Arial", -hdr_px_font, "bold"), fill=hdr_c,
                        tags=("draggable", tag_group)
                    )

                ry = y + header_h + 6
                item_col_w = max(30, int(tw * 0.54))
                for it in self.items_list:
                    nm = str(it.get("name", ""))
                    qty = str(it.get("qty", 1))
                    wt = str(it.get("weight", "0.000"))
                    it_id = self.ll_canvas.create_text(x + tw * 0.02, ry, text=nm, anchor="nw", font=("Arial", -px_font, "bold"), fill=c, width=item_col_w, tags=("draggable", tag_group))
                    self.ll_canvas.create_text(x + tw * 0.68, ry, text=qty, anchor="n", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                    self.ll_canvas.create_text(x + tw * 0.89, ry, text=f"{wt} g", anchor="n", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                    it_bbox = self.ll_canvas.bbox(it_id)
                    row_step = max(px_font + 6, (it_bbox[3] - it_bbox[1]) + 4 if it_bbox else px_font + 6)
                    ry += row_step

                self.ll_element_bboxes[key] = (x, y, x + tw, y + th)
            else:
                disp_txt = self._resolve_text(conf.get("text", ""))
                wrap_px = max(30, int(w_mm * SCALE))
                anchor_map = {"left": "nw", "center": "n", "right": "ne"}
                anchor = anchor_map.get(just, "nw")

                item_id = self.ll_canvas.create_text(
                    x, y, text=disp_txt, anchor=anchor, justify=just,
                    font=("Arial", -px_font, "bold"), fill=c, width=wrap_px,
                    tags=("draggable", tag_group)
                )
                t_bbox = self.ll_canvas.bbox(item_id) or (x, y, x + wrap_px, y + int(h_mm * SCALE))

                if just == "center":
                    bx1 = x - (wrap_px / 2.0)
                    bx2 = x + (wrap_px / 2.0)
                elif just == "right":
                    bx1 = x - wrap_px
                    bx2 = x
                else:
                    bx1 = x
                    bx2 = x + wrap_px

                by1 = y
                by2 = max(t_bbox[3], y + (h_mm * SCALE))

                if has_border:
                    rect_id = self.ll_canvas.create_rectangle(
                        bx1 - 6, by1 - 4, bx2 + 6, by2 + 4, outline=c, width=2, fill="#ffffff",
                        tags=("draggable", tag_group)
                    )
                    self.ll_canvas.tag_lower(rect_id, item_id)

                self.ll_element_bboxes[key] = (bx1, by1, bx2, by2)

        if active_key in self.ll_element_bboxes:
            bx1, by1, bx2, by2 = self.ll_element_bboxes[active_key]
            self.ll_canvas.create_rectangle(
                bx1, by1, bx2, by2,
                outline="#FF0000", width=2, dash=(4, 2), tags="selection_box"
            )
            h_sz = 4
            for hx, hy in [
                (bx2, (by1 + by2) / 2),
                (bx1, (by1 + by2) / 2),
                ((bx1 + bx2) / 2, by2),
                (bx2, by2)
            ]:
                self.ll_canvas.create_rectangle(
                    hx - h_sz, hy - h_sz, hx + h_sz, hy + h_sz,
                    fill="#FF0000", outline="#FFFFFF", width=1, tags="selection_box"
                )

    def _detect_resize_zone(self, cx, cy, key):
        if key not in self.ll_element_bboxes:
            return None
        bx1, by1, bx2, by2 = self.ll_element_bboxes[key]
        tol = 7
        near_right = abs(cx - bx2) <= tol and (by1 - tol <= cy <= by2 + tol)
        near_left = abs(cx - bx1) <= tol and (by1 - tol <= cy <= by2 + tol)
        near_bottom = abs(cy - by2) <= tol and (bx1 - tol <= cx <= bx2 + tol)

        if near_right and near_bottom:
            return "resize_se"
        if near_right:
            return "resize_e"
        if near_left:
            return "resize_w"
        if near_bottom:
            return "resize_s"
        return None

    def on_canvas_hover(self, event):
        cx = self.ll_canvas.canvasx(event.x)
        cy = self.ll_canvas.canvasy(event.y)
        active_key = self.ll_active_item.get()
        zone = self._detect_resize_zone(cx, cy, active_key)
        if zone == "resize_se":
            self.ll_canvas.config(cursor="bottom_right_corner")
        elif zone in ("resize_e", "resize_w"):
            self.ll_canvas.config(cursor="sb_h_double_arrow")
        elif zone == "resize_s":
            self.ll_canvas.config(cursor="sb_v_double_arrow")
        else:
            items = self.ll_canvas.find_overlapping(cx - 2, cy - 2, cx + 2, cy + 2)
            is_over_item = any("draggable" in self.ll_canvas.gettags(it) for it in items)
            self.ll_canvas.config(cursor="fleur" if is_over_item else "arrow")

    def on_drag_start(self, event):
        cx = self.ll_canvas.canvasx(event.x)
        cy = self.ll_canvas.canvasy(event.y)
        active_key = self.ll_active_item.get()

        zone = self._detect_resize_zone(cx, cy, active_key)
        if zone:
            self.ll_drag_data = {"mode": zone, "key": active_key, "x": cx, "y": cy}
            return

        items = self.ll_canvas.find_overlapping(cx - 3, cy - 3, cx + 3, cy + 3)
        for item in reversed(items):
            tags = self.ll_canvas.gettags(item)
            if "draggable" in tags:
                el_tag = next((t for t in tags if t.startswith("el_")), None)
                if el_tag:
                    key = el_tag[3:]
                    self.ll_drag_data = {"mode": "move", "key": key, "x": cx, "y": cy}
                    if self.ll_active_item.get() != key:
                        self.ll_active_item.set(key)
                        self.load_element_data()
                    return
        self.ll_drag_data = {"mode": None, "key": None, "x": 0, "y": 0}

    def on_drag_motion(self, event):
        key = self.ll_drag_data.get("key")
        mode = self.ll_drag_data.get("mode")
        if not key or key not in self.ll_layout or not mode:
            return

        cx = self.ll_canvas.canvasx(event.x)
        cy = self.ll_canvas.canvasy(event.y)
        dx = cx - self.ll_drag_data["x"]
        dy = cy - self.ll_drag_data["y"]
        self.ll_drag_data["x"] = cx
        self.ll_drag_data["y"] = cy

        SCALE = self.ll_scale
        conf = self.ll_layout[key]

        if mode == "move":
            new_left = round(max(2.0, min(204.0, float(conf.get("left", 18.0)) + (dx / SCALE))), 1)
            new_top = round(max(2.0, min(290.0, float(conf.get("top", 20.0)) + (dy / SCALE))), 1)
            conf["left"] = new_left
            conf["top"] = new_top

            self._is_updating = True
            self.ll_left.set(new_left)
            self.ll_top.set(new_top)
            self._is_updating = False

            self.ll_canvas.move(f"el_{key}", dx, dy)
            self.ll_canvas.move("selection_box", dx, dy)
            if key in self.ll_element_bboxes:
                bx1, by1, bx2, by2 = self.ll_element_bboxes[key]
                self.ll_element_bboxes[key] = (bx1 + dx, by1 + dy, bx2 + dx, by2 + dy)
        else:
            curr_w = float(conf.get("width", 120.0))
            curr_h = float(conf.get("height", 12.0))
            just = conf.get("justify", "left")

            if "e" in mode:
                delta_w = (dx * 2.0 / SCALE) if just == "center" else (dx / SCALE)
                curr_w = round(max(15.0, min(200.0, curr_w + delta_w)), 1)
            elif "w" in mode:
                delta_w = (-dx * 2.0 / SCALE) if just == "center" else (-dx / SCALE)
                new_w = round(max(15.0, min(200.0, curr_w + delta_w)), 1)
                if just == "left":
                    conf["left"] = round(max(2.0, float(conf.get("left", 18.0)) + (dx / SCALE)), 1)
                curr_w = new_w

            if "s" in mode:
                curr_h = round(max(6.0, min(240.0, curr_h + (dy / SCALE))), 1)

            conf["width"] = curr_w
            conf["height"] = curr_h

            self._is_updating = True
            self.ll_width.set(curr_w)
            self.ll_height.set(curr_h)
            self.ll_left.set(conf["left"])
            self._is_updating = False
            self.render_all()

    def save_layout(self):
        if self.is_preview_dialog:
            # Save only coordinates/dimensions/styles back to master template so placeholders stay intact
            master_layout = load_saved_bond_layout()
            for k, v in self.ll_layout.items():
                if k in master_layout:
                    for style_k in ("top", "left", "width", "height", "font_size", "color", "header_font_size", "header_color", "justify", "border"):
                        if style_k in v:
                            master_layout[k][style_k] = v[style_k]
                else:
                    master_layout[k] = v.copy()
            save_bond_layout_data(master_layout)
        else:
            save_bond_layout_data(self.ll_layout)
        messagebox.showinfo("Saved", "Bond Layout (A4 - 210 × 297 mm) saved to JSON & Database!", parent=self.winfo_toplevel())

    def reset_defaults(self):
        if self.is_preview_dialog:
            # In PL Preview mode, reload the exact layout saved in Master Settings
            self.ll_layout = load_saved_bond_layout()
            if self.loan_context:
                for k, conf in self.ll_layout.items():
                    if k != "item_table":
                        conf["text"] = self._resolve_text(conf.get("text", ""))
            self.ll_combo['values'] = list(self.ll_layout.keys())
            self.ll_active_item.set(next(iter(self.ll_layout.keys()), "shop_header"))
            self.load_element_data()
            return

        if messagebox.askyesno("Reset Bond Layout", "Restore default A4 Rs.100 Bond layout?", parent=self.winfo_toplevel()):
            self.ll_layout = {k: v.copy() for k, v in get_default_bond_layout().items()}
            self.ll_combo['values'] = list(self.ll_layout.keys())
            self.ll_active_item.set("shop_header")
            self.load_element_data()

    def _wrap_gdi_lines(self, hDC, text, max_width_px):
        wrapped = []
        for raw_line in str(text).split('\n'):
            clean_ln = raw_line.strip('\r')
            if not clean_ln:
                wrapped.append("")
                continue
            if max_width_px <= 0 or hDC.GetTextExtent(clean_ln)[0] <= max_width_px:
                wrapped.append(clean_ln)
                continue

            words = clean_ln.split(' ')
            curr = ""
            for w in words:
                test_str = f"{curr} {w}".strip() if curr else w
                if hDC.GetTextExtent(test_str)[0] <= max_width_px:
                    curr = test_str
                else:
                    if curr:
                        wrapped.append(curr)
                    if hDC.GetTextExtent(w)[0] > max_width_px:
                        sub = ""
                        for ch in w:
                            if hDC.GetTextExtent(sub + ch)[0] <= max_width_px:
                                sub += ch
                            else:
                                if sub:
                                    wrapped.append(sub)
                                sub = ch
                        curr = sub
                    else:
                        curr = w
            if curr:
                wrapped.append(curr)
        return wrapped if wrapped else [""]

    def _spool_bond_a4(self, target_printer):
        """Spools the current A4 (210 x 297 mm) Bond layout to target_printer."""
        if win32print and win32ui and win32con:
            hDC = None
            try:
                try:
                    import win32gui
                    hPrinter = win32print.OpenPrinter(target_printer)
                    try:
                        prn_info = win32print.GetPrinter(hPrinter, 2)
                        devmode = prn_info.get("pDevMode")
                        if devmode:
                            devmode.PaperSize = win32con.DMPAPER_A4
                            devmode.Orientation = win32con.DMORIENT_PORTRAIT
                            devmode.Fields |= (win32con.DM_PAPERSIZE | win32con.DM_ORIENTATION)
                            hdc_handle = win32gui.CreateDC("WINSPOOL", target_printer, devmode)
                            hDC = win32ui.CreateDCFromHandle(hdc_handle)
                    finally:
                        win32print.ClosePrinter(hPrinter)
                except Exception:
                    hDC = None

                if hDC is None:
                    hDC = win32ui.CreateDC()
                    hDC.CreatePrinterDC(target_printer)

                loan_no_str = self.ph_map.get("{loan_no}", "Loan")
                hDC.StartDoc(f"LostBond_{loan_no_str}")
                hDC.StartPage()

                dpi_x = hDC.GetDeviceCaps(win32con.LOGPIXELSX) or 300
                dpi_y = hDC.GetDeviceCaps(win32con.LOGPIXELSY) or 300
                phys_w_px = hDC.GetDeviceCaps(win32con.HORZRES) or int((210.0 / 25.4) * dpi_x)
                phys_h_px = hDC.GetDeviceCaps(win32con.VERTRES) or int((297.0 / 25.4) * dpi_y)

                printable_w_mm = (phys_w_px / dpi_x) * 25.4
                printable_h_mm = (phys_h_px / dpi_y) * 25.4

                scale_x = min(1.0, (printable_w_mm - 4.0) / 210.0) if printable_w_mm < 210.0 else 1.0
                scale_y = min(1.0, (printable_h_mm - 4.0) / 297.0) if printable_h_mm < 297.0 else 1.0

                hDC.SetBkMode(win32con.TRANSPARENT)
                gdi_objects = []

                def mm_x(mm_val):
                    return int((float(mm_val) * scale_x / 25.4) * dpi_x)

                def mm_y(mm_val):
                    return int((float(mm_val) * scale_y / 25.4) * dpi_y)

                def hex_to_colorref(hex_str):
                    h = str(hex_str).lstrip("#")
                    if len(h) == 6:
                        r_c, g_c, b_c = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                        return r_c | (g_c << 8) | (b_c << 16)
                    return 0

                for key, conf in self.ll_layout.items():
                    t_mm = float(conf.get("top", 0.0))
                    l_mm = float(conf.get("left", 0.0))
                    w_mm = float(conf.get("width", 174.0 if key == "item_table" else 120.0))
                    h_mm = float(conf.get("height", 48.0 if key == "item_table" else 12.0))
                    fs = int(conf.get("font_size", 11))
                    color_ref = hex_to_colorref(conf.get("color", "#000000"))
                    just = conf.get("justify", "left")
                    has_border = bool(conf.get("border", False))
                    raw_text = conf.get("text", "")

                    scaled_fs = max(7, int(round(fs * min(scale_x, scale_y))))
                    font_height = -int((scaled_fs * dpi_y) / 72)
                    font = win32ui.CreateFont({
                        "name": "Nirmala UI",
                        "height": font_height,
                        "weight": win32con.FW_BOLD,
                        "charset": win32con.DEFAULT_CHARSET
                    })
                    gdi_objects.append(font)
                    hDC.SelectObject(font)
                    hDC.SetTextColor(color_ref)

                    x_px = mm_x(l_mm)
                    y_px = mm_y(t_mm)

                    if key == "item_table" and raw_text.strip() == "[ ITEM TABLE ]":
                        tw_px = mm_x(w_mm)
                        hdr_fs = int(conf.get("header_font_size", fs))
                        hdr_color_ref = hex_to_colorref(conf.get("header_color", conf.get("color", "#000000")))
                        scaled_hdr_fs = max(7, int(round(hdr_fs * min(scale_x, scale_y))))
                        hdr_font_height = -int((scaled_hdr_fs * dpi_y) / 72)

                        hdr_font = win32ui.CreateFont({
                            "name": "Nirmala UI",
                            "height": hdr_font_height,
                            "weight": win32con.FW_BOLD,
                            "charset": win32con.DEFAULT_CHARSET
                        })
                        gdi_objects.append(hdr_font)

                        header_h_px = max(mm_y(9.0), int(abs(hdr_font_height) * 1.9))
                        base_row_h_px = max(mm_y(7.0), int(abs(font_height) * 1.5))
                        min_table_h_px = mm_y(h_mm)
                        pad_px = mm_x(2.0)
                        col_splits = [0.0, 0.58, 0.78, 1.0]
                        max_item_w = int(tw_px * (col_splits[1] - col_splits[0])) - (pad_px * 2)

                        hDC.SelectObject(font)
                        prepared_rows = []
                        total_rows_h = 0
                        for it in self.items_list:
                            nm = str(it.get("name", ""))
                            qty = str(it.get("qty", 1))
                            wt = f"{it.get('weight', '0.000')} g"
                            wrapped_nm = self._wrap_gdi_lines(hDC, nm, max_item_w)
                            r_h = max(base_row_h_px, len(wrapped_nm) * int(abs(font_height) * 1.35) + mm_y(1.5))
                            total_rows_h += r_h
                            prepared_rows.append((wrapped_nm, qty, wt, r_h))

                        th_px = max(min_table_h_px, header_h_px + total_rows_h + mm_y(3.0))

                        pen_thick = win32ui.CreatePen(win32con.PS_SOLID, max(2, int(dpi_x / 100)), color_ref)
                        pen_thin = win32ui.CreatePen(win32con.PS_SOLID, max(1, int(dpi_x / 180)), color_ref)
                        gdi_objects.extend([pen_thick, pen_thin])

                        hDC.SelectObject(pen_thick)
                        hDC.MoveTo(x_px, y_px)
                        hDC.LineTo(x_px + tw_px, y_px)
                        hDC.LineTo(x_px + tw_px, y_px + th_px)
                        hDC.LineTo(x_px, y_px + th_px)
                        hDC.LineTo(x_px, y_px)

                        hDC.MoveTo(x_px, y_px + header_h_px)
                        hDC.LineTo(x_px + tw_px, y_px + header_h_px)

                        hDC.SelectObject(pen_thin)
                        for sp in col_splits[1:-1]:
                            cx = x_px + int(tw_px * sp)
                            hDC.MoveTo(cx, y_px)
                            hDC.LineTo(cx, y_px + th_px)

                        hDC.SelectObject(hdr_font)
                        hDC.SetTextColor(hdr_color_ref)
                        hDC.TextOut(x_px + int(tw_px * col_splits[0]) + pad_px, y_px + mm_y(1.8), "நகை விபரம் (Item Name)")
                        hDC.TextOut(x_px + int(tw_px * col_splits[1]) + pad_px, y_px + mm_y(1.8), "எண்ணிக்கை (Qty)")
                        hDC.TextOut(x_px + int(tw_px * col_splits[2]) + pad_px, y_px + mm_y(1.8), "எடை (Weight)")

                        hDC.SelectObject(font)
                        hDC.SetTextColor(color_ref)
                        curr_row_y = y_px + header_h_px + mm_y(1.8)
                        for wrapped_nm, qty, wt, r_h in prepared_rows:
                            iy = curr_row_y
                            for iln in wrapped_nm:
                                hDC.TextOut(x_px + int(tw_px * col_splits[0]) + pad_px, iy, iln)
                                iy += int(abs(font_height) * 1.3)
                            hDC.TextOut(x_px + int(tw_px * 0.65), curr_row_y, qty)
                            hDC.TextOut(x_px + int(tw_px * 0.84), curr_row_y, wt)
                            curr_row_y += r_h
                    else:
                        content = self._resolve_text(raw_text)
                        wrap_w_px = mm_x(w_mm)
                        wrapped_lines = self._wrap_gdi_lines(hDC, content, wrap_w_px)
                        line_step = int(abs(font_height) * 1.45)

                        line_dims = []
                        for clean_ln in wrapped_lines:
                            lw, lh = hDC.GetTextExtent(clean_ln if clean_ln else " ")
                            line_dims.append((clean_ln, lw, lh))

                        total_h = max(mm_y(h_mm), len(wrapped_lines) * line_step)

                        if has_border and line_dims:
                            pad_bx = mm_x(2.5)
                            pad_by = mm_y(1.5)
                            if just == "center":
                                bx1 = x_px - (wrap_w_px // 2) - pad_bx
                                bx2 = x_px + (wrap_w_px // 2) + pad_bx
                            elif just == "right":
                                bx1 = x_px - wrap_w_px - pad_bx
                                bx2 = x_px + pad_bx
                            else:
                                bx1 = x_px - pad_bx
                                bx2 = x_px + wrap_w_px + pad_bx
                            by1 = y_px - pad_by
                            by2 = y_px + total_h + pad_by

                            pen_box = win32ui.CreatePen(win32con.PS_SOLID, max(2, int(dpi_x / 100)), color_ref)
                            gdi_objects.append(pen_box)
                            hDC.SelectObject(pen_box)
                            hDC.MoveTo(bx1, by1)
                            hDC.LineTo(bx2, by1)
                            hDC.LineTo(bx2, by2)
                            hDC.LineTo(bx1, by2)
                            hDC.LineTo(bx1, by1)

                        curr_y = y_px
                        for clean_ln, lw, lh in line_dims:
                            if just == "center":
                                draw_x = x_px - (lw // 2)
                            elif just == "right":
                                draw_x = x_px - lw
                            else:
                                draw_x = x_px
                            if clean_ln:
                                hDC.TextOut(max(0, draw_x), curr_y, clean_ln)
                            curr_y += line_step

                hDC.EndPage()
                hDC.EndDoc()
                hDC.DeleteDC()
                return True
            except Exception as e:
                print(f"Native GDI Bond Print Error: {e}")
                if hDC:
                    try:
                        hDC.AbortDoc()
                        hDC.DeleteDC()
                    except Exception:
                        pass

        # Fallback: Headless Browser A4 Print
        page_html = '<div class="page">\n'
        for key, conf in self.ll_layout.items():
            t_mm = float(conf.get("top", 0))
            l_mm = float(conf.get("left", 0))
            w_mm = float(conf.get("width", 174.0 if key == "item_table" else 120.0))
            h_mm = float(conf.get("height", 48.0 if key == "item_table" else 12.0))
            fs = int(conf.get("font_size", 11))
            color = conf.get("color", "#000000")
            just = conf.get("justify", "left")
            has_border = bool(conf.get("border", False))
            raw_text = conf.get("text", "")

            if key == "item_table" and raw_text.strip() == "[ ITEM TABLE ]":
                hdr_fs = int(conf.get("header_font_size", fs))
                hdr_color = conf.get("header_color", color)
                rows_html = ""
                for it in self.items_list:
                    rows_html += (
                        f"<tr>"
                        f"<td style='border-right:1.5px solid {color}; padding:4px 6px;'>{it.get('name', '')}</td>"
                        f"<td style='border-right:1.5px solid {color}; padding:4px 6px; text-align:center;'>{it.get('qty', 1)}</td>"
                        f"<td style='padding:4px 6px; text-align:center;'>{it.get('weight', '0.000')} g</td>"
                        f"</tr>"
                    )
                content = f"""
                <table style="width:{w_mm}mm; min-height:{h_mm}mm; border:2px solid {color}; border-collapse:collapse; font-size:{fs}pt; color:{color}; font-weight:bold; table-layout:fixed;">
                    <thead>
                        <tr style="border-bottom:2px solid {color}; height:9mm; font-size:{hdr_fs}pt; color:{hdr_color};">
                            <th style="width:58%; border-right:1.5px solid {color}; padding:4px 6px; text-align:left;">நகை விபரம் (Item Name)</th>
                            <th style="width:20%; border-right:1.5px solid {color}; padding:4px 6px; text-align:center;">எண்ணிக்கை</th>
                            <th style="width:22%; padding:4px 6px; text-align:center;">எடை (g)</th>
                        </tr>
                    </thead>
                    <tbody style="vertical-align:top;">{rows_html}</tbody>
                </table>
                """
                page_html += f'<div style="position:absolute; top:{t_mm}mm; left:{l_mm}mm;">{content}</div>\n'
            else:
                content = self._resolve_text(raw_text).replace("\n", "<br>")
                transform_css = "transform: translateX(-50%);" if just == "center" else ("transform: translateX(-100%);" if just == "right" else "")
                border_css = f"border: 2px solid {color}; padding: 4px 8px;" if has_border else ""
                page_html += (
                    f'<div style="position:absolute; top:{t_mm}mm; left:{l_mm}mm; width:{w_mm}mm; min-height:{h_mm}mm; '
                    f'font-size:{fs}pt; font-weight:bold; color:{color}; text-align:{just}; {transform_css} {border_css} '
                    f'line-height:1.45; white-space:pre-wrap; word-wrap:break-word; box-sizing:border-box;">{content}</div>\n'
                )
        page_html += '</div>\n'

        full_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
    @page {{ size: A4 portrait; margin: 0; }}
    body {{ font-family: 'Nirmala UI', Arial, sans-serif; margin: 0; padding: 0; background: #fff; }}
    .page {{ width: 210mm; height: 297mm; position: relative; box-sizing: border-box; }}
</style></head><body>{page_html}</body></html>"""

        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                path = f.name
                f.write(full_html)
            possible_browsers = [
                os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
                os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            ]
            browser_exe = next((p for p in possible_browsers if os.path.exists(p)), None)
            if browser_exe:
                cmd = [browser_exe, "--headless", "--disable-gpu", f"--print-to-printer={target_printer}", path]
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
                p = subprocess.Popen(cmd, startupinfo=startupinfo, creationflags=subprocess.CREATE_NO_WINDOW)
                p.wait(timeout=12)
                return True
        except Exception as e:
            print(f"Fallback A4 bond print error: {e}")
        return False

    def print_bond_now(self, event=None):
        """Prints the A4 Bond to the configured Bond Printer and triggers the auto-tick callback."""
        if hasattr(styles, "load_json_with_db_fallback"):
            cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
        else:
            cfg = {}
            if os.path.exists(CONFIG_FILE):
                try:
                    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                except Exception:
                    pass

        target_printer = cfg.get("bond_printer", "None") if isinstance(cfg, dict) else "None"
        if not target_printer or target_printer == "None":
            # Fallback to receipt_printer if bond_printer is not set yet
            target_printer = cfg.get("receipt_printer", "None") if isinstance(cfg, dict) else "None"

        if not target_printer or target_printer == "None":
            messagebox.showerror(
                "Printer Setup Required",
                "Please assign the 'Bond Printer (A4)' in Master Settings -> Printer Hardware first.",
                parent=self.winfo_toplevel()
            )
            return "break"

        if not messagebox.askyesno(
            "Confirm Bond Print",
            f"Send Lost Receipt Bond (A4) for Loan '{self.ph_map.get('{loan_no}', '')}' to printer:\n\n🖨️ '{target_printer}'?",
            parent=self.winfo_toplevel()
        ):
            return "break"

        success = self._spool_bond_a4(target_printer)
        if success:
            if callable(self.on_print_success):
                self.on_print_success()
            messagebox.showinfo(
                "Bond Printed",
                f"Lost Bond sent to '{target_printer}' successfully!\n\n'Card Lost' and 'Lost Bond Attached' have been ticked automatically.",
                parent=self.winfo_toplevel()
            )
            if self.is_preview_dialog:
                self.winfo_toplevel().destroy()
        else:
            messagebox.showerror("Print Failed", "Could not send the Bond to the printer queue.", parent=self.winfo_toplevel())
        return "break"
