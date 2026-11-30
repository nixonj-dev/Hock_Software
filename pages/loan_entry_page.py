# File: pages/loan_entry_page.py

import math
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
import tempfile
import webbrowser
from pages.customer_print import generate_html_receipt
from pages.customer_print_full import generate_html_receipt as generate_over_receipt
# --- NEW: Printer Imports ---
from printer_manager import PrinterManager
from pages.customer_card_print import generate_card_html

from PIL import Image, ImageTk
GLOBAL_DRAFT_MEMORY = {}

try:
    import importlib
    try:
        original_stderr = sys.stderr
        sys.stderr = open(os.devnull, 'w')
        cv2 = importlib.import_module('cv2')
    finally:
        try:
            sys.stderr.close()
        except Exception:
            pass
        sys.stderr = original_stderr
except Exception:
    cv2 = None



# Force JSON to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

class LoanEntryPage(tk.Frame):
    shared_draft_customer_data = {}
    def __init__(self, parent, config_key="regular_loan", gold_table="gold_loan", silver_table="silver_loan", gold_csv_folder="gold_loan", silver_csv_folder="silver_loan", gold_prefix="GL", silver_prefix="SL"):
        super().__init__(parent, bg="#e6edee")
        
        self.config_key = config_key
        self.gold_table_name = gold_table
        self.silver_table_name = silver_table
        self.gold_csv_folder = gold_csv_folder
        self.silver_csv_folder = silver_csv_folder
        self.gold_prefix = gold_prefix
        self.silver_prefix = silver_prefix
        
        
        self.all_loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver"]
        
        self.edit_mode = False
        self.original_amount_before_edit = 0
        self.total_given_amount_before_edit = 0
        self.interest_amount_before_edit = 0
        self.db_data = {}
        self._hide_id = None
        
        config = self._load_config(self.config_key)
        if config is None:
            dialog_title = "First-Time Big Loan Setup" if self.config_key == "big_loan" else "First-Time Regular Loan Setup"
            if not self._perform_first_time_setup(self.config_key, dialog_title):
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

        self.canvas.bind("<Button-1>", self._focus_on_click)
        self.scrollable_frame.bind("<Button-1>", self._focus_on_click)

        
        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        
        self.bind_all("<Control-S>", lambda event: self._save_data())
        self.bind_all("<Control-Z>", lambda event: self._next_form())
        # Change this line:
        self.bind_all("<Control-B>", lambda e: self._print_silent_card_only())
        self.bind_all("<Control-D>", lambda e: self._set_loan_type("Gold"))
        self.bind_all("<Control-F>", lambda e: self._set_loan_type("Silver"))
        self.bind_all("<Control-Q>", lambda e: self._capture_photo("customer"))
        self.bind_all("<Control-W>", lambda e: self._capture_photo("item"))
        self.bind_all("<Control-P>", lambda event: self._print_over_receipt())
        self.bind_all("<Control-O>", lambda e: self._print_silent_receipt_and_card())
        self.bind_all("<Control-e>", self._copy_draft_data)
        self.bind_all("<Control-E>", self._copy_draft_data)
        self.bind_all("<Control-r>", self._paste_draft_data)
        self.bind_all("<Control-R>", self._paste_draft_data)
        self.bind_all("<Up>", self._scroll_up)
        self.bind_all("<Down>", self._scroll_down)


        self._initialize_variables()
        self._create_widgets()
        self._create_suggestion_popup()
        self._set_loan_type("Gold")
        self._on_district_change()
        self._update_payment_fields()
        self._bind_mousewheel_to_children(self)
        # --- NEW: Load draft data if switching from another page ---
        self._load_draft_state()
        
        self.phone_entry.focus_set()

    def _copy_draft_data(self, event=None):
        global GLOBAL_DRAFT_MEMORY
        import copy
        GLOBAL_DRAFT_MEMORY = {
            "name": self.name.get(),
            "father_name": self.father_name.get(),
            "address": self.address_entry.get("1.0", "end-1c"),
            "district": self.district.get(),
            "state": self.state.get(),
            "post": self.post.get(),
            "pincode": self.pincode.get(),
            "phone": self.phone.get(),
            "aadhaar": self.aadhaar.get(),
            "items": copy.deepcopy(self.item_list) # --- NEW: Also copy the items array ---
        }
        messagebox.showinfo("Copied", "Customer details and Items copied!\n\nOpen another Loan Entry page and press Ctrl+R to paste.", parent=self)

    def _paste_draft_data(self, event=None):
        global GLOBAL_DRAFT_MEMORY
        if not GLOBAL_DRAFT_MEMORY:
            messagebox.showwarning("Empty", "No copied data found. Please press Ctrl+E or click 'Copy Info' from another page first.", parent=self)
            return
            
        self.name.set(GLOBAL_DRAFT_MEMORY.get("name", ""))
        self.father_name.set(GLOBAL_DRAFT_MEMORY.get("father_name", ""))
        self.district.set(GLOBAL_DRAFT_MEMORY.get("district", "திருச்சிராப்பள்ளி"))
        self.state.set(GLOBAL_DRAFT_MEMORY.get("state", ""))
        self.post.set(GLOBAL_DRAFT_MEMORY.get("post", ""))
        self.pincode.set(GLOBAL_DRAFT_MEMORY.get("pincode", ""))
        self.phone.set(GLOBAL_DRAFT_MEMORY.get("phone", ""))
        self.aadhaar.set(GLOBAL_DRAFT_MEMORY.get("aadhaar", ""))
        
        self.address_entry.delete("1.0", tk.END)
        self.address_entry.insert("1.0", GLOBAL_DRAFT_MEMORY.get("address", ""))
        
        # Paste the full item list and trigger the automatic calculations
        if "items" in GLOBAL_DRAFT_MEMORY and GLOBAL_DRAFT_MEMORY["items"]:
            import copy
            self.item_list = copy.deepcopy(GLOBAL_DRAFT_MEMORY["items"])
            self._refresh_items_display()
            self._calculate_original_amount_from_items()

        # --- NEW: Move cursor directly to Original Amount and highlight it ---
        if hasattr(self, 'original_amount_entry'):
            self.original_amount_entry.focus_set()
            # Slight delay ensures the auto-calculated amount is fully rendered before highlighting
            self.original_amount_entry.after(50, lambda: self.original_amount_entry.select_range(0, tk.END))

    def _load_loan_settings(self):
        """Loads customized percentages and formulas for the specific loan type."""
        # Determine which settings prefix to look for based on the current page
        prefix_map = {
            "regular_loan": "regular",
            "big_loan": "big",
            "box_loan": "box"
        }
        prefix = prefix_map.get(self.config_key, "regular")

        # Define the base keys we use for calculation in the UI
        self.loan_settings = {
            "gold_interest_rate": 1.75, "silver_interest_rate": 3.0,
            "gold_value_percent": 85, "silver_value_percent": 50,
            "paper_charge_divisor": 10000, "paper_charge_multiplier": 10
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
            
            db_settings = self.full_global_settings.get("loan_settings", {})
            
            if isinstance(db_settings, dict):
                # Map the prefixed settings to the standard keys for THIS specific page
                for key in self.loan_settings.keys():
                    prefixed_key = f"{prefix}_{key}"
                    
                    # Try to get the specific loan type setting first
                    if prefixed_key in db_settings:
                        self.loan_settings[key] = float(db_settings[prefixed_key])
                    # Fallback to old generic keys if specific ones don't exist yet
                    elif key in db_settings:
                        self.loan_settings[key] = float(db_settings[key])

        except Exception as e:
            print(f"Error loading settings: {e}")

        return self.loan_settings

    def _save_loan_settings(self, settings):
        """Saves customized percentages and formulas to DB and config.json."""
        import sqlite3, json
        self.loan_settings = settings
        self.full_global_settings["loan_settings"] = settings
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", 
                               ("loan_settings", json.dumps(settings)))
                conn.commit()
        except Exception as e:
            print(f"DB Save Error: {e}")

        try:
            full_config = {}
            if os.path.exists('config.json'):
                with open('config.json', 'r') as f:
                    full_config = json.load(f)
            full_config["loan_settings"] = settings
            with open('config.json', 'w') as f:
                json.dump(full_config, f, indent=4)
            messagebox.showinfo("Success", "Settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")

    def _print_silent_card_only(self, event=None):
        """Prints the Customer Card silently to the assigned Card Printer."""
        if not getattr(self, 'db_data', None):
            messagebox.showwarning("Unsaved Loan", "Please SAVE the new loan or SEARCH for an existing loan before printing the card.", parent=self)
            return
            
        form_no = self.form_no.get().strip()

        due_date_str = ""
        try:
            loan_date_obj = datetime.datetime.strptime(self.date.get(), "%d/%m/%Y").date()
            try:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
            except ValueError:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)
            due_date_str = due_date_obj.strftime("%d/%m/%Y")
        except Exception:
            pass

        data = {
            "form_no": form_no,
            "loan_date": self.date.get(),
            "name": self.name.get(),
            "address": self.address_entry.get("1.0", "end-1c").strip(),
            "original_amount": self.original_amount.get()
        }

        # FIXED: Use styles.load_json_with_db_fallback for robust fetching
        card_printer_name = "None"
        try:
            cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
            if isinstance(cfg, dict):
                card_printer_name = cfg.get("card_printer", "None")
        except Exception:
            pass

        if card_printer_name == "None" or not card_printer_name:
            messagebox.showerror(
                "Hardware Not Assigned", 
                "No Card Printer found!\n\nPlease go to Master Settings -> Printer Hardware and assign a printer for Customer Cards.", 
                parent=self
            )
            return

        from pages.customer_card_print import generate_card_html
        card_html = generate_card_html(data, self.item_list)
        
        # Print silently to the card printer
        success_c, error_c = PrinterManager.print_html_silently(card_html, card_printer_name, job_type="CARD")
        
        if not success_c:
            messagebox.showerror("Card Print Failed", error_c, parent=self)
        else:
            messagebox.showinfo("Success", "Customer Card sent to printer!", parent=self)

    def _print_silent_receipt_and_card(self, event=None):
        """Hybrid Print: Opens A4 Receipt in browser, prints Card silently."""
        import copy # Import copy to prevent data mutation
        
        if not getattr(self, 'db_data', None):
            messagebox.showwarning("Unsaved Loan", "Please SAVE the new loan or SEARCH for an existing loan before printing.", parent=self)
            return
            
        form_no = self.form_no.get().strip()

        due_date_str = ""
        try:
            loan_date_obj = datetime.datetime.strptime(self.date.get(), "%d/%m/%Y").date()
            try:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
            except ValueError:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)
            due_date_str = due_date_obj.strftime("%d/%m/%Y")
        except Exception:
            pass

        # --- DATA FOR A4 RECEIPT ---
        receipt_data = {
            "form_no": form_no,
            "loan_no": form_no,
            "date": self.date.get(),
            "loan_date": self.date.get(),
            "due_date": due_date_str,
            "name": self.name.get(),
            "father_name": self.father_name.get(),
            "phone": self.phone.get(),
            "aadhaar": self.aadhaar.get(),
            "address": self.address_entry.get("1.0", "end-1c").strip(),
            "District": self.district.get(),
            "post": self.post.get(),
            "pincode": self.pincode.get(),
            "original_amount": self.original_amount.get(),
            "value_amount": self.value_amount.get(),
            "total_items": len(self.item_list)
        }

        # --- DATA EXACTLY MATCHING STANDALONE CARD BUTTON ---
        card_data = {
            "form_no": form_no,
            "loan_date": self.date.get(),
            "name": self.name.get(),
            "address": self.address_entry.get("1.0", "end-1c").strip(),
            "original_amount": self.original_amount.get()
        }

        # FIXED: Use styles.load_json_with_db_fallback for robust fetching
        card_printer_name = "None"
        try:
            cfg = styles.load_json_with_db_fallback(CONFIG_FILE, {})
            if isinstance(cfg, dict):
                card_printer_name = cfg.get("card_printer", "None")
        except Exception:
            pass

        # --- JOB 1: RECEIPT (Open in Web Browser) ---
        receipt_html = generate_over_receipt(receipt_data, copy.deepcopy(self.item_list), getattr(self, 'customer_photo_data', None), getattr(self, 'item_photo_data', None))
        
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(receipt_html)
                webbrowser.open(f'file://{os.path.realpath(f.name)}')
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open Receipt in browser: {e}", parent=self)

        # --- JOB 2: CUSTOMER CARD (Print Silently) ---
        if card_printer_name != "None":
            from pages.customer_card_print import generate_card_html
            card_html = generate_card_html(card_data, copy.deepcopy(self.item_list))
            
            # Print silently
            success_c, error_c = PrinterManager.print_html_silently(card_html, card_printer_name, job_type="CARD")
            
            if not success_c:
                messagebox.showerror("Card Print Failed", error_c, parent=self)
        else:
            messagebox.showinfo("Card Not Printed", "Receipt opened in browser, but no Card Printer is assigned in Master Settings.", parent=self)

    def _on_mousewheel(self, event):
        if isinstance(event.widget, (tk.Text, tk.Listbox, ttk.Treeview)):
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
            
        self.canvas.yview_scroll(-1000, "units")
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

        self.canvas.yview_scroll(1000, "units")
        return "break"
    
    def _focus_on_click(self, event):
        self.focus_set()

    def _bind_mousewheel_to_children(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel) 
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel_to_children(child)
            
    def _print_customer_receipt(self):
        if not self.form_no.get():
            messagebox.showerror("Error", "Please save or search for a loan before printing.")
            return
        
        loan_date_obj = datetime.datetime.strptime(self.date.get(), "%d/%m/%Y").date()
        
        try:
            due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
        except ValueError:
            due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)

        data_for_print = {
            "form_no": self.form_no.get(), "date": self.date.get(),
            "due_date": due_date_obj.strftime("%d/%m/%Y"), "name": self.name.get(),
            "father_name": self.father_name.get(), "phone": self.phone.get(),
            "aadhaar": self.aadhaar.get(), "address": self.address_entry.get("1.0", "end-1c").strip(),
            "post": self.post.get(),
            "pincode": self.pincode.get(),
            "District": self.district.get(),
            "original_amount": self.original_amount.get(),
            "value_amount": self.value_amount.get(), "total_items": self.total_items.get(),
            "one_month_interest": self.one_month_interest.get(), "paper_charge": self.paper_charge.get(),
            "total_given_amount": self.total_given_amount.get()
        }
        try:
            html_content = generate_html_receipt(data_for_print, self.item_list, self.customer_photo_data, self.item_photo_data)
            
            size_css = "<style> @page { size: 177mm 215mm; margin: 0; } </style>"
            if "</head>" in html_content:
                html_content = html_content.replace("</head>", f"{size_css}</head>")
            else:
                html_content = size_css + html_content

            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                f.write(html_content)
            
            webbrowser.open(f'file://{os.path.realpath(f.name)}')
            
        except Exception as e:
            messagebox.showerror("Print Error", f"Could not generate print preview: {e}")

    def _create_widgets(self):
        parent_frame = self.scrollable_frame
        self.placeholder_image = Image.new('RGBA', (200, 150), (0,0,0,0))
        self.placeholder_photo = ImageTk.PhotoImage(self.placeholder_image)
        title_frame = tk.Frame(parent_frame, bg="#e6edee", pady=5)
        title_frame.pack(fill="x", padx=10)
        
        type_lf = tk.LabelFrame(title_frame, text="Loan Type", font=styles.FONT_BODY_BOLD, bg="#e6edee", bd=2, relief="groove")
        type_lf.pack(side="left", padx=(0, 20), ipady=5)
        
        self.gold_button = tk.Button(type_lf, text="GOLD LOAN (CTRL+D)", font=styles.FONT_BODY_BOLD, relief="raised", bd=2, command=lambda: self._set_loan_type("Gold"), width=20)
        self.gold_button.pack(side="left", fill="x", expand=True, padx=5, ipady=5)
        self.silver_button = tk.Button(type_lf, text="SILVER LOAN (CTRL+F)", font=styles.FONT_BODY_BOLD, relief="raised", bd=2, command=lambda: self._set_loan_type("Silver"), width=20)
        self.silver_button.pack(side="left", fill="x", expand=True, padx=5, ipady=5)
        
        self.title_label = tk.Label(title_frame, text="", font=("Arial", 28, "bold"), bg="#e6edee")
        self.title_label.pack(side="left", expand=True)
        
        date_frame = tk.Frame(title_frame, bg="#e6edee")
        tk.Label(date_frame, text="Date:", font=("Arial", 12), bg="#e6edee").pack(side="left")
        tk.Entry(date_frame, textvariable=self.date, font=("Arial", 14, "bold"), width=15, fg="darkblue").pack(side="left", padx=5)
        
        settings_btn = tk.Button(date_frame, text="⚙️ Settings", font=styles.FONT_BODY_BOLD, bg="#17a2b8", fg="white", command=self._open_settings_dialog)
        settings_btn.pack(side="left", padx=10)
        
        date_frame.pack(side="right")
        
        search_edit_frame = tk.Frame(parent_frame, bg="#e6edee")
        search_edit_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(search_edit_frame, text="Form No:", font=("Arial", 12), bg="#e6edee").pack(side="left")
        self.form_no_entry = tk.Entry(search_edit_frame, textvariable=self.form_no, font=("Arial", 14, "bold"), width=20)
        self.form_no_entry.pack(side="left", padx=5)
        self.form_no_entry.bind("<Return>", lambda e: self._search_and_load_loan())
        tk.Button(search_edit_frame, text="Search & Edit", font=("Arial", 10, "bold"), bg="#007bff", fg="white", command=self._search_and_load_loan).pack(side="left", padx=5)

        capital_option_frame = tk.LabelFrame(search_edit_frame, text="Transaction Type", font=styles.FONT_SMALL, bg="#e6edee", bd=2, relief="groove")
        capital_option_frame.pack(side="left", padx=(20, 5))
        
        tk.Radiobutton(capital_option_frame, text="Affect Capital", variable=self.affect_capital, value=True, bg="#e6edee", font=styles.FONT_BODY).pack(side="left", padx=5)
        tk.Radiobutton(capital_option_frame, text="Don't Affect Capital", variable=self.affect_capital, value=False, bg="#e6edee", font=styles.FONT_BODY).pack(side="left", padx=5)

        tk.Button(search_edit_frame, text="📋 Copy Info (Ctrl+E)", font=("Arial", 10, "bold"), bg="#6c757d", fg="white", command=self._copy_draft_data).pack(side="left", padx=(30, 5))
        tk.Button(search_edit_frame, text="📋 Paste Info (Ctrl+R)", font=("Arial", 10, "bold"), bg="#28a745", fg="white", command=self._paste_draft_data).pack(side="left", padx=5)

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
        cust_frame.columnconfigure(1, weight=1); cust_frame.columnconfigure(3, weight=1)
        vcmd_pincode = (self.register(self._validate_digit_input), '%P', '6'); vcmd_phone = (self.register(self._validate_digit_input), '%P', '10'); vcmd_aadhaar = (self.register(self._validate_digit_input), '%P', '12')
        
        tk.Label(cust_frame, text="Phone*:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.phone_entry = tk.Entry(cust_frame, textvariable=self.phone, font=("Arial", 12), validate="key", validatecommand=vcmd_phone)
        self.phone_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Name*:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.name_entry = tk.Entry(cust_frame, textvariable=self.name, font=("Arial", 12))
        self.name_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=5)

        tk.Label(cust_frame, text="Fath/Hus*:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.father_name_entry = tk.Entry(cust_frame, textvariable=self.father_name, font=("Arial", 12))
        self.father_name_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Aadhaar:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        self.aadhaar_entry = tk.Entry(cust_frame, textvariable=self.aadhaar, font=("Arial", 12), validate="key", validatecommand=vcmd_aadhaar, takefocus=0)
        self.aadhaar_entry.grid(row=1, column=3, sticky="ew", padx=5, pady=5)

        tk.Label(cust_frame, text="Address*:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=0, sticky="nw", padx=5, pady=5)
        address_frame = tk.Frame(cust_frame); address_frame.grid(row=2, column=1, rowspan=2, sticky="nsew", padx=5, pady=5)
        address_scrollbar = ttk.Scrollbar(address_frame, orient="vertical")
        self.address_entry = tk.Text(address_frame, font=("Arial", 13), height=4, yscrollcommand=address_scrollbar.set)
        address_scrollbar.config(command=self.address_entry.yview); address_scrollbar.pack(side="right", fill="y")
        self.address_entry.pack(side="top", fill="both", expand=True)
        self.address_entry.bind('<KeyRelease>', self._save_draft_state_event, add="+")
        street_button = tk.Button(address_frame, text="Add/Manage Street", font=styles.FONT_SMALL, bg=styles.COLOR_ACCENT_GRAY, fg="white", relief="flat", command=self._open_address_manager)
        street_button.pack(side="top", fill="x", pady=(5,0))
        street_button.config(takefocus=0)

        tk.Label(cust_frame, text="Note:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=2, sticky="nw", padx=5, pady=5)
        note_frame = tk.Frame(cust_frame)
        note_frame.grid(row=2, column=3, rowspan=5, sticky="nsew", padx=5, pady=5) 
        note_scrollbar = ttk.Scrollbar(note_frame, orient="vertical")
        self.note_entry = tk.Text(note_frame, font=("Arial", 13), height=3, yscrollcommand=note_scrollbar.set, takefocus=0)
        note_scrollbar.config(command=self.note_entry.yview)
        note_scrollbar.pack(side="right", fill="y")
        self.note_entry.pack(side="left", fill="both", expand=True)
        self.note_entry.bind('<KeyRelease>', self._save_draft_state_event, add="+")

        tk.Label(cust_frame, text="District:", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=0, sticky="w", padx=5, pady=5)
        district_frame = tk.Frame(cust_frame, bg="#f5f5f5")
        district_frame.grid(row=4, column=1, sticky="ew", padx=5, pady=5)
        self.district_combobox = ttk.Combobox(district_frame, textvariable=self.district, font=("Arial", 12), state="readonly", values=self.district_list)
        self.district_combobox.pack(side="left", fill="x", expand=True)
        self.district_combobox.bind("<<ComboboxSelected>>", self._on_district_change)
        district_button = tk.Button(district_frame, text="Manage", font=styles.FONT_SMALL, bg=styles.COLOR_ACCENT_GRAY, fg="white", relief="flat", command=self._open_district_manager)
        district_button.pack(side="left", padx=5)
        district_button.config(takefocus=0)

        tk.Label(cust_frame, text="Post:", font=("Arial", 12), bg="#f5f5f5").grid(row=5, column=0, sticky="w", padx=5, pady=5)
        self.post_entry = tk.Entry(cust_frame, textvariable=self.post, font=("Arial", 12)); self.post_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=5)
        
        tk.Label(cust_frame, text="Pincode:", font=("Arial", 12), bg="#f5f5f5").grid(row=6, column=0, sticky="w", padx=5, pady=5)
        self.pincode_entry = tk.Entry(cust_frame, textvariable=self.pincode, font=("Arial", 12), validate="key", validatecommand=vcmd_pincode); self.pincode_entry.grid(row=6, column=1, sticky="ew", padx=5, pady=5)
        
        for widget in [self.name_entry, self.father_name_entry, self.address_entry, self.phone_entry, self.post_entry]:
            widget.bind('<KeyRelease>', self._on_key_release_suggestion)
            widget.bind('<Down>', self._handle_arrow_down)
            widget.bind('<Up>', self._handle_arrow_up)
            widget.bind('<Return>', self._handle_enter_key)
            widget.bind('<FocusOut>', self._hide_suggestion_popup)
        
        self.items_frame = tk.LabelFrame(parent_frame, text="", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        self.items_frame.pack(fill="x", pady=10, padx=20); self.items_frame.grid_columnconfigure(1, weight=1)
        
        item_label_frame = tk.Frame(self.items_frame, bg="#f5f5f5")
        item_label_frame.grid(row=0, column=0, sticky="w", padx=5, pady=5)
        tk.Label(item_label_frame, text="Item*:", font=("Arial", 12), bg="#f5f5f5").pack(side="left")
        item_manage_btn = tk.Button(item_label_frame, text="Manage Items", font=styles.FONT_SMALL, bg=styles.COLOR_ACCENT_GRAY, fg="white", relief="flat", command=self._open_item_manager)
        item_manage_btn.pack(side="left", padx=10)
        item_manage_btn.config(takefocus=0)
        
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
        item_scroll = ttk.Scrollbar(display_frame, orient="vertical", command=self.items_tree.yview); self.items_tree.configure(yscrollcommand=item_scroll.set)
        self.items_tree.heading("S.No", text="S.No"); self.items_tree.column("S.No", width=40, anchor='center')
        self.items_tree.heading("Item", text="Item"); self.items_tree.column("Item", width=250)
        self.items_tree.heading("Purity", text="Purity"); self.items_tree.column("Purity", width=80, anchor='center')
        self.items_tree.heading("Qty", text="Qty"); self.items_tree.column("Qty", width=50, anchor='center')
        self.items_tree.heading("Weight", text="Weight (g)"); self.items_tree.column("Weight", width=100, anchor='e')
        self.items_tree.pack(side="left", fill="x", expand=True); item_scroll.pack(side="right", fill="y")
        self.items_tree.config(takefocus=0)
        
        # --- MODIFIED: Frame to hold BOTH Delete and Update Item buttons side by side ---
        item_action_frame = tk.Frame(parent_frame, bg="#e6edee")
        item_action_frame.pack(fill="x", padx=20, pady=5)
        
        delete_button = tk.Button(item_action_frame, text="Delete Selected Item", font=("Arial", 10, "bold"), bg="orange", command=self._delete_item)
        delete_button.pack(side="right", padx=(10, 0))
        delete_button.config(takefocus=0)
        
        update_item_btn = tk.Button(item_action_frame, text="Update Selected Item", font=("Arial", 10, "bold"), bg="#17a2b8", fg="white", command=self._update_selected_item)
        update_item_btn.pack(side="right")
        update_item_btn.config(takefocus=0)
        # --------------------------------------------------------------------------------
        
        calc_frame = tk.LabelFrame(parent_frame, text="Loan Calculation", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        calc_frame.pack(fill="x", pady=10, padx=20)
        for i in range(4): calc_frame.columnconfigure(i, weight=1)
        tk.Label(calc_frame, text="Total Weight (g):", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        total_weight_entry = tk.Entry(calc_frame, textvariable=self.total_weight, font=("Arial", 12, "bold"), state="readonly", justify='right')
        total_weight_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        total_weight_entry.config(takefocus=0)

        tk.Label(calc_frame, text="Total Items:", font=("Arial", 12), bg="#f5f5f5").grid(row=0, column=2, sticky="e", padx=5, pady=5)
        total_items_entry = tk.Entry(calc_frame, textvariable=self.total_items, font=("Arial", 12, "bold"), state="readonly", justify='center')
        total_items_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=5)
        total_items_entry.config(takefocus=0)

        tk.Label(calc_frame, text="Value (₹):", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        value_amount_entry = tk.Entry(calc_frame, textvariable=self.value_amount, font=("Arial", 12))
        value_amount_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=5)
        value_amount_entry.config(takefocus=0)

        tk.Label(calc_frame, text="Original Amount (₹)*:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="e", padx=5, pady=5)
        self.original_amount_entry = tk.Entry(calc_frame, textvariable=self.original_amount, font=("Arial", 12))
        self.original_amount_entry.grid(row=1, column=3, sticky="ew", padx=5, pady=5)
        self.interest_label_var = tk.StringVar(value="One Month Interest (₹):")
        tk.Label(calc_frame, textvariable=self.interest_label_var, font=("Arial", 12, "bold"), fg="blue", bg="#f5f5f5").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.one_month_interest, font=("Arial", 12)).grid(row=2, column=1, sticky="ew", padx=5, pady=5)
        tk.Label(calc_frame, text="Paper Charge (₹):", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=2, sticky="e", padx=5, pady=5)
        tk.Entry(calc_frame, textvariable=self.paper_charge, font=("Arial", 12)).grid(row=2, column=3, sticky="ew", padx=5, pady=5)
        
        payment_row_frame = tk.Frame(calc_frame, bg="#f5f5f5")
        payment_row_frame.grid(row=3, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
        payment_row_frame.columnconfigure(0, weight=1)

        payment_lf = tk.LabelFrame(payment_row_frame, text="Payment Type", font=("Arial", 10, "bold"), bg="#f5f5f5", bd=2, relief="groove")
        payment_lf.grid(row=0, column=0, sticky="ew")

        self.cash_payment_button = tk.Radiobutton(payment_lf, text="Cash", variable=self.payment_type, value="Cash", indicatoron=0, font=styles.FONT_BODY_BOLD, width=12)
        self.cash_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)
        self.gpay_payment_button = tk.Radiobutton(payment_lf, text="GPay", variable=self.payment_type, value="GPay", indicatoron=0, font=styles.FONT_BODY_BOLD, width=12)
        self.gpay_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)

        card_lf = tk.LabelFrame(payment_row_frame, text="Card Status", font=("Arial", 10, "bold"), bg="#f5f5f5", bd=2, relief="groove")
        card_lf.grid(row=0, column=1, sticky="ns", padx=(20, 0))

        self.card_checkbox = tk.Checkbutton(
            card_lf, 
            text="Card Given", 
            variable=self.card_given, 
            font=("Arial", 12, "bold"), 
            bg="#f5f5f5",
            fg="#0056b3",
            activebackground="#f5f5f5",
            activeforeground="#0056b3",
            selectcolor="white",
            cursor="hand2"
        )
        self.card_checkbox.pack(side="left", padx=(10, 5), pady=5)

        self.btn_update_card_status = tk.Button(
            card_lf,
            text="Update Card Status",
            font=("Arial", 9, "bold"),
            bg="#17a2b8",
            fg="white",
            relief="flat",
            command=self._update_only_card_status,
            cursor="hand2",
            padx=8,
            pady=2
        )
        self.btn_update_card_status.pack(side="left", padx=(5, 10), pady=5)

        tk.Label(calc_frame, text="GPay Amount (₹):", font=("Arial", 12), bg="#f5f5f5").grid(row=4, column=0, sticky="e", padx=5, pady=5)
        self.gpay_amount_entry = tk.Entry(calc_frame, textvariable=self.gpay_amount, font=("Arial", 12))
        self.gpay_amount_entry.grid(row=4, column=1, sticky="ew", padx=5, pady=5)
        
        total_frame = tk.Frame(calc_frame, bg="#d4e6f1", bd=2, relief="groove")
        total_frame.grid(row=5, column=0, columnspan=4, sticky="ew", padx=5, pady=10, ipady=5)
        total_frame.columnconfigure((0,1), weight=1)
        tk.Label(total_frame, text="Total Given:", font=("Arial", 14, "bold"), bg="#d4e6f1").grid(row=0, column=0, padx=10)
        total_given_entry = tk.Entry(total_frame, textvariable=self.total_given_amount, font=("Arial", 14, "bold"), fg="#0056b3", state="readonly", justify='center')
        total_given_entry.grid(row=1, column=0, padx=10)
        total_given_entry.config(takefocus=0)

        tk.Label(total_frame, text="Cash Given:", font=("Arial", 14, "bold"), bg="#d4e6f1").grid(row=0, column=1, padx=10)
        cash_given_entry = tk.Entry(total_frame, textvariable=self.cash_given_amount, font=("Arial", 14, "bold"), fg="green", state="readonly", justify='center')
        cash_given_entry.grid(row=1, column=1, padx=10)
        cash_given_entry.config(takefocus=0)

        btn_frame = tk.Frame(parent_frame, bg="#e6edee"); btn_frame.pack(pady=20)
        self.save_button = tk.Button(btn_frame, text="Save (Ctrl+S)", font=("Arial", 12, "bold"), bg="green", fg="white", width=12, command=self._save_data)
        self.save_button.pack(side="left", padx=10)
        tk.Button(btn_frame, text="Next Form (Ctrl+Z)", font=("Arial", 12, "bold"), bg="orange", fg="black", width=15, command=self._next_form).pack(side="left", padx=10)
        
        tk.Button(
            btn_frame, 
            text="🪪 Card (Ctrl+B)",
            font=("Arial", 12, "bold"), 
            bg="#17a2b8", 
            fg="white", 
            command=self._print_silent_card_only,
            padx=10, 
            pady=2
        ).pack(side="left", padx=5)

        self.over_print_btn = tk.Button(btn_frame, text="Receipt (Ctrl+P)", font=styles.FONT_BODY_BOLD, 
                                        bg="#6f42c1", fg="white", command=self._print_over_receipt)
        self.over_print_btn.pack(side="left", padx=10)
        tk.Button(
            btn_frame, 
            text="🖨️ Dual Print (Ctrl+O)", 
            font=("Arial", 12, "bold"), 
            bg="#17a2b8", 
            fg="white", 
            command=self._print_silent_receipt_and_card,
            padx=10, 
            pady=2
        ).pack(side="left", padx=5)

    def _update_selected_item(self):
        selected_items = self.items_tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select an item to update.")
            return
        if len(selected_items) > 1:
            messagebox.showwarning("Multiple Selection", "Please select only one item to update.")
            return
            
        index = int(self.items_tree.item(selected_items[0], 'values')[0]) - 1
        if not (0 <= index < len(self.item_list)):
            return
            
        current_item = self.item_list[index]
        
        # Create Edit Dialog
        edit_win = tk.Toplevel(self)
        edit_win.title("Edit Item")
        edit_win.geometry("400x320")
        edit_win.transient(self)
        edit_win.grab_set()
        edit_win.configure(bg="#e6edee")
        
        # Center dialog
        edit_win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (edit_win.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (edit_win.winfo_height() // 2)
        edit_win.geometry(f"+{x}+{y}")
        
        tk.Label(edit_win, text="Item Name:", font=("Arial", 11, "bold"), bg="#e6edee").pack(pady=(10, 2))
        name_var = tk.StringVar(value=current_item['name'])
        name_entry = tk.Entry(edit_win, textvariable=name_var, font=("Arial", 11))
        name_entry.pack(fill="x", padx=20, pady=2)
        
        # --- FIX: Temporarily swap self.item_entry to enable global auto-suggestions ---
        original_item_entry = self.item_entry
        self.item_entry = name_entry
        
        name_entry.bind('<KeyRelease>', self._on_key_release_suggestion)
        name_entry.bind('<Down>', self._handle_arrow_down)
        name_entry.bind('<Up>', self._handle_arrow_up)
        name_entry.bind('<Return>', self._handle_enter_key)
        name_entry.bind('<FocusOut>', self._hide_suggestion_popup)
        # ------------------------------------------------------------------------------
        
        tk.Label(edit_win, text="Purity:", font=("Arial", 11, "bold"), bg="#e6edee").pack(pady=(10, 2))
        purity_var = tk.StringVar(value=current_item['purity'])
        purity_cb = ttk.Combobox(edit_win, textvariable=purity_var, font=("Arial", 11), state="readonly")
        purity_cb['values'] = self.purity_combobox['values']
        purity_cb.pack(fill="x", padx=20, pady=2)
        
        tk.Label(edit_win, text="Qty:", font=("Arial", 11, "bold"), bg="#e6edee").pack(pady=(10, 2))
        qty_var = tk.IntVar(value=int(current_item['qty']))
        qty_entry = tk.Entry(edit_win, textvariable=qty_var, font=("Arial", 11))
        qty_entry.pack(fill="x", padx=20, pady=2)
        
        tk.Label(edit_win, text="Weight (g):", font=("Arial", 11, "bold"), bg="#e6edee").pack(pady=(10, 2))
        weight_var = tk.DoubleVar(value=float(current_item['weight']))
        weight_entry = tk.Entry(edit_win, textvariable=weight_var, font=("Arial", 11))
        weight_entry.pack(fill="x", padx=20, pady=2)
        
        def save_item_update():
            new_name = name_var.get().strip()
            try:
                new_qty = qty_var.get()
                new_weight = weight_var.get()
            except ValueError:
                messagebox.showerror("Error", "Invalid Qty or Weight.", parent=edit_win)
                return
                
            if not new_name or new_qty <= 0 or new_weight <= 0:
                messagebox.showerror("Error", "Please enter valid item details.", parent=edit_win)
                return
                
            # Update memory
            self.item_list[index] = {
                "name": new_name,
                "purity": purity_var.get(),
                "qty": new_qty,
                "weight": f"{new_weight:.3f}"
            }
            
            # Update UI
            self._refresh_items_display()
            self._calculate_original_amount_from_items()
            
            # If in edit mode, update ONLY the item details in the database instantly
            if self.edit_mode and self.form_no.get():
                try:
                    table_name = self._get_active_table_name()
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        cursor = conn.cursor()
                        cursor.execute(f"UPDATE {table_name} SET items=?, total_items=?, total_weight=? WHERE form_no=?", 
                                       (json.dumps(self.item_list), self.total_items.get(), self.total_weight.get(), self.form_no.get()))
                        conn.commit()
                    self._save_to_csv(self.form_no.get())
                    messagebox.showinfo("Success", "Item updated successfully in database!", parent=edit_win)
                except Exception as e:
                    messagebox.showerror("Database Error", f"Failed to update item in database: {e}", parent=edit_win)
            
            # Restore original item_entry before destroying
            self.item_entry = original_item_entry
            edit_win.destroy()
            
        def on_close():
            # Restore original item_entry if user closes with 'X'
            self.item_entry = original_item_entry
            edit_win.destroy()
            
        edit_win.protocol("WM_DELETE_WINDOW", on_close)
            
        tk.Button(edit_win, text="Save Item", font=("Arial", 11, "bold"), bg=styles.COLOR_ACCENT_GREEN, fg="white", command=save_item_update).pack(pady=20)


    def _open_settings_dialog(self):
        settings_win = tk.Toplevel(self)
        settings_win.title("Loan Settings (Read-Only)")
        settings_win.geometry("600x500")
        settings_win.transient(self)
        settings_win.grab_set()

        # Notice label telling user this is read-only
        tk.Label(settings_win, text="ℹ️ Settings are Read-Only here. Modify them in the Main Settings Page.", fg="blue", font=("Arial", 10, "italic")).pack(pady=5)

        notebook = ttk.Notebook(settings_win)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        gold_frame = ttk.Frame(notebook)
        silver_frame = ttk.Frame(notebook)
        general_frame = ttk.Frame(notebook)
        history_frame = ttk.Frame(notebook) 

        notebook.add(gold_frame, text="🪙 Gold")
        notebook.add(silver_frame, text="🥈 Silver")
        notebook.add(general_frame, text="⚙️ Formula")
        notebook.add(history_frame, text="🕰️ History")

        # Configuration Variables mapped exactly from the active loan_settings
        g_int_var = tk.DoubleVar(value=self.loan_settings.get("gold_interest_rate", 1.75))
        g_val_var = tk.DoubleVar(value=self.loan_settings.get("gold_value_percent", 85))

        s_int_var = tk.DoubleVar(value=self.loan_settings.get("silver_interest_rate", 3.0))
        s_val_var = tk.DoubleVar(value=self.loan_settings.get("silver_value_percent", 50))

        p_div_var = tk.IntVar(value=self.loan_settings.get("paper_charge_divisor", 10000))
        p_mul_var = tk.IntVar(value=self.loan_settings.get("paper_charge_multiplier", 10))

        def create_readonly_field(parent, label, var, row):
            tk.Label(parent, text=label, font=("Arial", 11)).grid(row=row, column=0, sticky="w", pady=10, padx=10)
            tk.Entry(parent, textvariable=var, font=("Arial", 11, "bold"), width=15, state="readonly").grid(row=row, column=1, pady=10, padx=10)

        # Gold Tab
        create_readonly_field(gold_frame, "Interest Rate (% per month):", g_int_var, 1)
        create_readonly_field(gold_frame, "Value Amount Percentage (%):", g_val_var, 2)

        # Silver Tab
        create_readonly_field(silver_frame, "Interest Rate (% per month):", s_int_var, 1)
        create_readonly_field(silver_frame, "Value Amount Percentage (%):", s_val_var, 2)

        # General Tab
        create_readonly_field(general_frame, "Paper Charge Divisor:", p_div_var, 1)
        create_readonly_field(general_frame, "Paper Charge Multiplier:", p_mul_var, 2)

        # --- BUILD HISTORY TAB ---
        tree = ttk.Treeview(history_frame, columns=("Date", "Gold", "Silver"), show="headings", height=10)
        tree.heading("Date", text="Effective Date")
        tree.heading("Gold", text="Gold (Int% / Val%)")
        tree.heading("Silver", text="Silver (Int% / Val%)")
        tree.column("Date", width=120, anchor="center")
        tree.column("Gold", width=160, anchor="center")
        tree.column("Silver", width=160, anchor="center")
        
        scr = ttk.Scrollbar(history_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scr.set)
        tree.pack(side="left", fill="both", expand=True)
        scr.pack(side="right", fill="y")

        # Determine which settings prefix to look for in history
        prefix_map = {"regular_loan": "regular", "big_loan": "big", "box_loan": "box"}
        pfx = prefix_map.get(self.config_key, "regular")

        # Fetch past data for the table
        try:
            import sqlite3, json, datetime
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT effective_date, entry_settings FROM settings_history ORDER BY effective_date DESC")
                for row in cursor.fetchall():
                    eff_date = row[0]
                    try:
                        disp_date = datetime.datetime.strptime(eff_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except Exception:
                        disp_date = eff_date
                    st = json.loads(row[1]) if row[1] else {}
                    
                    # Get the correct prefixed data for history
                    g_int = st.get(f"{pfx}_gold_interest_rate", st.get("gold_interest_rate", "-"))
                    g_val = st.get(f"{pfx}_gold_value_percent", st.get("gold_value_percent", "-"))
                    s_int = st.get(f"{pfx}_silver_interest_rate", st.get("silver_interest_rate", "-"))
                    s_val = st.get(f"{pfx}_silver_value_percent", st.get("silver_value_percent", "-"))
                    
                    g_str = f"{g_int}% / {g_val}%"
                    s_str = f"{s_int}% / {s_val}%"
                    tree.insert("", "end", values=(disp_date, g_str, s_str))
        except Exception:
            pass 

        btn_frame = tk.Frame(settings_win)
        btn_frame.pack(fill="x", pady=10)
        tk.Button(btn_frame, text="Close Window", font=("Arial", 12, "bold"), bg="gray", fg="white", command=settings_win.destroy, width=20, pady=5).pack()


    def _print_receipt(self, event=None):
        # --- FIX: Check if the loan is actually saved in the database memory ---
        if not getattr(self, 'db_data', None):
            messagebox.showwarning("Unsaved Loan", "Please SAVE the new loan or SEARCH for an existing loan before printing.", parent=self)
            return

        loan_no = self.form_no.get()
        data = self._get_print_data() 
        
        c_photo = getattr(self, 'customer_photo_data', None)
        i_photo = getattr(self, 'item_photo_data', None)

        try:
            from pages.customer_print import generate_html_receipt
            html = generate_html_receipt(data, self.item_list, c_photo, i_photo)
            self._open_html_in_browser(html)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Customer Print: {e}", parent=self)

    def _print_over_receipt(self, event=None):
        # --- FIX: Check if the loan is actually saved in the database memory ---
        if not getattr(self, 'db_data', None):
            messagebox.showwarning("Unsaved Loan", "Please SAVE the new loan or SEARCH for an existing loan before printing.", parent=self)
            return

        loan_no = self.form_no.get()
        data = self._get_print_data()
        c_photo = getattr(self, 'customer_photo_data', None)
        i_photo = getattr(self, 'item_photo_data', None)

        try:
            html = generate_over_receipt(data, self.item_list, c_photo, i_photo)
            self._open_html_in_browser(html)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Over Print: {e}", parent=self)

    def _get_print_data(self):
        due_date_str = ""
        try:
            loan_date_str = self.date.get()
            loan_date_obj = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
            try:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
            except ValueError:
                due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)
            due_date_str = due_date_obj.strftime("%d/%m/%Y")
        except Exception:
            due_date_str = ""

        return {
            'form_no': self.form_no.get(),
            'loan_no': self.form_no.get(),
            'date': self.date.get(),
            'due_date': due_date_str,
            'name': self.name.get(),
            'father_name': self.father_name.get(),
            'address': self.address_entry.get("1.0", "end-1c").strip(),
            'District': self.district.get(),
            'post': self.post.get(),
            'pincode': self.pincode.get(),
            'phone': self.phone.get(),
            'aadhaar': self.aadhaar.get(),
            'original_amount': self.original_amount.get(),
            'value_amount': self.value_amount.get(),
            'total_items': len(self.item_list),
            'item_desc': ", ".join([i['name'] for i in self.item_list])
        }

    def _open_html_in_browser(self, html_content):
        if html_content:
            try:
                with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                    f.write(html_content)
                    report_path = f.name
                webbrowser.open(f'file://{os.path.realpath(report_path)}')
            except Exception as e:
                messagebox.showerror("Preview Error", f"Could not open browser: {e}")

    def _on_key_release_suggestion(self, event):
        widget = event.widget
        if widget == self.name_entry:
            self._update_suggestions(event, self.customer_names_list)
        elif widget == self.father_name_entry:
            self._update_suggestions(event, self.relation_names_list)
        elif widget == self.phone_entry:
            self._update_suggestions(event, self.phone_numbers_list)
        elif widget == self.post_entry:
            self._update_suggestions(event, self.filtered_post_list)
        elif widget == self.address_entry:
            self._update_address_suggestions(event)
        elif widget == self.item_entry:
            self._update_multi_item_suggestions(event)

    def _autofill_customer_details(self, data):
        self.name.set(data.get('name', ''))
        self.father_name.set(data.get('father_name', ''))
        self.address_entry.delete("1.0", tk.END)
        self.address_entry.insert("1.0", data.get('address', ''))
        self.district.set(data.get('District', 'திருச்சிராப்பள்ளி'))
        self.state.set(data.get('StateName', ''))
        self.post.set(data.get('post', ''))
        self.pincode.set(data.get('pincode', ''))
        self.aadhaar.set(data.get('aadhaar', ''))

    def _on_phone_change(self):
        phone_no = self.phone.get()
        if len(phone_no) == 10:
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    for table in self.all_loan_tables:
                        cursor.execute(f"SELECT * FROM {table} WHERE phone = ? ORDER BY id DESC LIMIT 1", (phone_no,))
                        data = cursor.fetchone()
                        if data:
                            self._autofill_customer_details(dict(data))
                            messagebox.showinfo(
                                "Customer Found",
                                "Existing customer details have been filled in. Please verify and edit if necessary."
                            )
                            self.item_entry.focus_set()
                            return 
            except sqlite3.Error as e:
                messagebox.showwarning("Database Search Warning", f"Could not search for phone number: {e}")

    def _get_active_table_name(self):
        return self.gold_table_name if self.loan_type.get() == "Gold" else self.silver_table_name

    def _get_active_csv_folder(self):
        return self.gold_csv_folder if self.loan_type.get() == "Gold" else self.silver_csv_folder

    def _load_config(self, key):
        db_config = None
        json_config = None

        try:
            if os.path.exists(CONFIG_FILE):
                # FIXED: Added encoding='utf-8' to prevent UnicodeDecodeError with Tamil characters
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
                    
        except sqlite3.Error as e:
            messagebox.showerror("DB Save Error", f"Failed to save configuration to database for {key}: {e}")

        self._save_config_to_json(key, data_to_save)
    
    def _save_config_to_json(self, key, data_to_save):
        full_config = {}
        if os.path.exists(CONFIG_FILE):
            try:
                # Added encoding='utf-8' here too
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    full_config = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        full_config[key] = data_to_save

        try:
            # Added encoding='utf-8' for writing
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(full_config, f, indent=4, ensure_ascii=False)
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
        prefix_example = f"{self.gold_prefix}-A-00001"
        prompt_message = f"Please enter the starting Form Number (e.g., {prefix_example}):"
        while True:
            start_form_no = simpledialog.askstring(title, prompt_message, parent=self)
            if start_form_no is None: return False
            loan_prefix, series, num, num_len = self._parse_form_no(start_form_no)
            if loan_prefix and series and num is not None:
                if num > 10000:
                    messagebox.showerror("Invalid Number", "The starting number cannot be greater than 10000.", parent=self)
                    continue
                self._save_config(key, { "series_prefix": series, "last_number": num - 1 })
                return True
            else:
                messagebox.showerror("Invalid Format", f"Please use the format {self.gold_prefix}-C-00001 or {self.silver_prefix}-AA-00001.", parent=self)

    def _get_next_form_number(self):
        config = self._load_config(self.config_key)
        if not config:
            messagebox.showerror("Error", f"Configuration for '{self.config_key}' is missing in both database and file. Please run setup.") 
            return "CONFIG-ERROR"
        last_num, series = config.get("last_number", 0), config.get("series_prefix", "-A-")
        next_num = last_num + 1
        if next_num > 10000:
            series, next_num = self._increment_series(series), 1
        loan_prefix = self.gold_prefix if self.loan_type.get() == "Gold" else self.silver_prefix
        return f"{loan_prefix}{series}{str(next_num).zfill(5)}"

    def _parse_form_no(self, form_no_str):
        if not form_no_str: return None, self.series_prefix, 0, 5
        match = re.match(r'^([A-Z]+)(-[A-Z]+-)(\d+)$', form_no_str, re.IGNORECASE)
        if match:
            loan_prefix, series_prefix, num_str = match.group(1).upper(), match.group(2), match.group(3)
            return loan_prefix, series_prefix, int(num_str), len(num_str)
        return None, self.series_prefix, 0, 5
    
    def _set_loan_type(self, loan_type_str):
        self.loan_type.set(loan_type_str)
        if loan_type_str == "Gold":
            self.gold_button.config(relief="sunken", bg=styles.COLOR_ACCENT_BLUE, fg="white")
            self.silver_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
        else:
            self.silver_button.config(relief="sunken", bg=styles.COLOR_ACCENT_GRAY, fg="white")
            self.gold_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
        self._sync_ui_to_loan_type()
        current_form_no = self.form_no.get()
        _, series, num, num_len = self._parse_form_no(current_form_no)
        new_loan_prefix = self.gold_prefix if self.loan_type.get() == "Gold" else self.silver_prefix
        if self.edit_mode:
             self.form_no.set(f"{new_loan_prefix}{series}{str(num).zfill(num_len)}")
        elif not self.edit_mode:
            self.form_no.set(self._get_next_form_number())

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
                for table in self.all_loan_tables:
                    try:
                        cursor.execute(f"SELECT DISTINCT name FROM {table} WHERE name IS NOT NULL AND name != ''")
                        all_names.update(row[0] for row in cursor.fetchall())
                        
                        cursor.execute(f"SELECT DISTINCT father_name FROM {table} WHERE father_name IS NOT NULL AND father_name != ''")
                        all_relations.update(row[0] for row in cursor.fetchall())
                        
                        cursor.execute(f"SELECT DISTINCT phone FROM {table} WHERE phone IS NOT NULL AND phone != ''")
                        all_phones.update(row[0] for row in cursor.fetchall())
                    except sqlite3.OperationalError:
                        print(f"Warning: Table '{table}' not found while loading helper data.")
                
                self.customer_names_list = sorted(list(all_names))
                self.relation_names_list = sorted(list(all_relations))
                self.phone_numbers_list = sorted(list(all_phones))

        except sqlite3.Error as e: messagebox.showerror("Database Error", f"Could not load helper data: {e}")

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

    def _initialize_variables(self):
        self._load_loan_settings() # <--- Loads customized settings here
        
        self.loan_type = tk.StringVar(value="Gold")
        self.form_no = tk.StringVar()
        self.date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.name = tk.StringVar(); self.father_name = tk.StringVar()
        self.district = tk.StringVar(value="திருச்சிராப்பள்ளி"); self.state = tk.StringVar()
        self.post = tk.StringVar(); self.pincode = tk.StringVar()
        self.phone = tk.StringVar(); self.aadhaar = tk.StringVar()
        self.item_name = tk.StringVar(); self.purity = tk.StringVar()
        self.qty = tk.IntVar(value=1); self.weight = tk.DoubleVar(value=0.0)
        self.item_list = []
        self.total_items = tk.IntVar(value=0); self.total_weight = tk.StringVar(value="0.000")
        self.value_amount = tk.IntVar(value=0); self.original_amount = tk.IntVar(value=0)
        self.one_month_interest = tk.IntVar(value=0); self.paper_charge = tk.IntVar(value=10)
        self.total_given_amount = tk.IntVar(value=0)
        self.payment_type = tk.StringVar(value="Cash")
        self.gpay_amount = tk.DoubleVar(value=0.0)
        self.cash_given_amount = tk.StringVar(value="₹ 0.00")
        self.affect_capital = tk.BooleanVar(value=True)
        # --- ADD THIS: Default to True (Ticked = Given) ---
        self.card_given = tk.BooleanVar(value=True)
        self.original_amount.trace_add("write", self._calculate_interest)
        self.one_month_interest.trace_add("write", self._calculate_total)
        self.paper_charge.trace_add("write", self._calculate_total)
        self.total_given_amount.trace_add("write", self._update_cash_given_amount)
        self.gpay_amount.trace_add("write", self._update_cash_given_amount)
        self.payment_type.trace_add("write", self._update_payment_fields)
        
        # --- NEW: Track customer variables to save to draft memory instantly ---
        self.phone.trace_add("write", self._save_draft_state)
        self.name.trace_add("write", self._save_draft_state)
        self.father_name.trace_add("write", self._save_draft_state)
        self.aadhaar.trace_add("write", self._save_draft_state)
        self.district.trace_add("write", self._save_draft_state)
        self.post.trace_add("write", self._save_draft_state)
        self.pincode.trace_add("write", self._save_draft_state)
        
        self.customer_photo_data = None; self.item_photo_data = None

    def _sync_ui_to_loan_type(self):
        loan_type = self.loan_type.get()
        loan_prefix = self.gold_prefix if loan_type == "Gold" else self.silver_prefix
        title_text = f"{loan_prefix.upper()} LOAN ENTRY/EDIT"
        title_color = "#DAA520" if loan_type == "Gold" else "#5AE97B"
        self.title_label.config(text=title_text, fg=title_color)
        if loan_type == "Gold":
            self.purity_combobox['values'] = ["KDM", "NON-KDM","24K", "22K", "18K", "Below 18K"]
            self.purity.set("KDM")
            self.items_frame.config(text="Gold Items (Compulsory)")
            self.add_item_btn.config(bg="#FFD700", fg="black")
        else:
            self.purity_combobox['values'] = ["99.9%", "70%", "92.5%"]
            self.purity.set("70%")
            self.items_frame.config(text="Silver Items (Compulsory)")
            self.add_item_btn.config(bg="#5AE97B", fg="black")
        self._calculate_interest()

    def _save_draft_state(self, *args):
        # Do not save draft if we are editing an existing completed loan
        if getattr(self, 'edit_mode', False): return
        # Prevent errors if widgets aren't fully created yet
        if not hasattr(self, 'address_entry') or not hasattr(self, 'note_entry'): return
        
        LoanEntryPage.shared_draft_customer_data = {
            "name": self.name.get(),
            "father_name": self.father_name.get(),
            "address": self.address_entry.get("1.0", "end-1c"),
            "district": self.district.get(),
            "state": self.state.get(),
            "post": self.post.get(),
            "pincode": self.pincode.get(),
            "phone": self.phone.get(),
            "aadhaar": self.aadhaar.get(),
            "notes": self.note_entry.get("1.0", "end-1c")
        }

    def _save_draft_state_event(self, event=None):
        # Ignore non-typing keys like arrows or shift
        if event and event.keysym in ("Up", "Down", "Left", "Right", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"):
            return
        self._save_draft_state()

    def _load_draft_state(self):
        if not LoanEntryPage.shared_draft_customer_data: return
        data = LoanEntryPage.shared_draft_customer_data
        
        self.name.set(data.get("name", ""))
        self.father_name.set(data.get("father_name", ""))
        self.district.set(data.get("district", "திருச்சிராப்பள்ளி"))
        self.state.set(data.get("state", ""))
        self.post.set(data.get("post", ""))
        self.pincode.set(data.get("pincode", ""))
        self.phone.set(data.get("phone", ""))
        self.aadhaar.set(data.get("aadhaar", ""))
        
        if "address" in data:
            self.address_entry.delete("1.0", tk.END)
            self.address_entry.insert("1.0", data["address"])
        if "notes" in data:
            self.note_entry.delete("1.0", tk.END)
            self.note_entry.insert("1.0", data["notes"])

    def _reset_form(self, get_new_number=True):
        LoanEntryPage.shared_draft_customer_data.clear() # --- NEW: Wipe memory on new form ---
        self.edit_mode = False; self.db_data = {}
        self.save_button.config(text="Save (Ctrl+S)")
        self.original_amount_before_edit = 0; self.total_given_amount_before_edit = 0
        self.interest_amount_before_edit = 0
        if get_new_number: self.form_no.set(self._get_next_form_number())
        else: self.form_no.set("")
        self.date.set(datetime.date.today().strftime("%d/%m/%Y"))
        for var in [self.name, self.father_name, self.post, self.pincode, self.phone, self.aadhaar, self.item_name, self.state]: var.set("")
        self.district.set("திருச்சிராப்பள்ளி")
        self._on_district_change()
        for var_int in [self.value_amount, self.original_amount, self.total_given_amount, self.total_items, self.one_month_interest, self.paper_charge, self.qty, self.gpay_amount]:
            var_int.set(10 if var_int == self.paper_charge else (1 if var_int == self.qty else 0))
        self.payment_type.set("Cash")
        
        # --- ADD THIS: Reset card_given to True and re-enable checkbox on new form ---
        self.card_given.set(True)
        if hasattr(self, 'card_checkbox'):
            self.card_checkbox.config(state="normal")
            
        self.address_entry.delete("1.0", tk.END); self.note_entry.delete("1.0", tk.END)
        self.weight.set(0.0); self.total_weight.set("0.000")
        self.item_list.clear(); self._refresh_items_display()
        self.customer_photo_data = None; self.item_photo_data = None
        self._update_photo_label(self.customer_photo_label, None, "customer")
        self._update_photo_label(self.item_photo_label, None, "item")
        self._set_loan_type(self.loan_type.get())
        self.canvas.yview_moveto(0)
        self.phone_entry.focus_set()
        
    def _is_form_dirty(self):
        if self.edit_mode: return False
        return bool(self.name.get() or self.father_name.get() or self.address_entry.get("1.0", "end-1c").strip() or self.item_list)

    def _next_form(self):
        if self._is_form_dirty():
            response = messagebox.askyesnocancel("Unsaved Changes", "The current form has unsaved data. Do you want to save it before proceeding?")
            if response is True: 
                if self._validate_data():
                    self._save_data() 
                    self._reset_form(get_new_number=True) 
                return 
            elif response is None: 
                return
        self._reset_form(get_new_number=True)

    def _calculate_interest(self, *args):
        try:
            current_amount = self.original_amount.get()
            
            if self.loan_type.get() == "Gold":
                base_rate = self.loan_settings.get("gold_interest_rate", 1.75)
                rate = base_rate / 100.0
            else:
                base_rate = self.loan_settings.get("silver_interest_rate", 3.0)
                rate = base_rate / 100.0
                
            # --- NEW: Update the label with the active percentage ---
            self.interest_label_var.set(f"One Month Interest ({base_rate:g}%):")
                
            interest = current_amount * rate
            
            if interest > 0:
                rounded_interest = math.ceil(interest / 10) * 10
            else:
                rounded_interest = 0
            
            self.one_month_interest.set(rounded_interest)

            # --- 2. Modified: Dynamic Doc Charge Calculation via Settings ---
            divisor = self.loan_settings.get("paper_charge_divisor", 10000)
            multiplier = self.loan_settings.get("paper_charge_multiplier", 10)
            
            if current_amount > 0 and divisor > 0:
                doc_charge = math.ceil(current_amount / divisor) * multiplier
                self.paper_charge.set(doc_charge)
            else:
                self.paper_charge.set(0)

        except (tk.TclError, ValueError):
            self.one_month_interest.set(0)
            self.paper_charge.set(0)

    def _calculate_total(self, *args):
        try:
            self.total_given_amount.set(self.original_amount.get() - self.one_month_interest.get() - self.paper_charge.get())
        except (tk.TclError, ValueError): self.total_given_amount.set(0)
            
    def _update_payment_fields(self, *args):
        SELECTED_BG_COLOR = "#43B736"  
        SELECTED_FG_COLOR = "black"

        UNSELECTED_BG_COLOR = "#B50D0D" 
        UNSELECTED_FG_COLOR = "black"

        if self.payment_type.get() == "GPay":
            self.gpay_amount_entry.config(state="normal")
            self.gpay_amount_entry.focus_set()

            self.cash_payment_button.config(
                relief="raised", 
                bg=UNSELECTED_BG_COLOR, 
                fg=UNSELECTED_FG_COLOR,
                selectcolor=UNSELECTED_BG_COLOR  
            )
            
            self.gpay_payment_button.config(
                relief="sunken", 
                bg=SELECTED_BG_COLOR, 
                fg=SELECTED_FG_COLOR,
                selectcolor=SELECTED_BG_COLOR  
            )
        else: 
            self.gpay_amount.set(0.0)
            self.gpay_amount_entry.config(state="disabled")

            self.cash_payment_button.config(
                relief="sunken", 
                bg=SELECTED_BG_COLOR, 
                fg=SELECTED_FG_COLOR,
                selectcolor=SELECTED_BG_COLOR 
            )
            
            self.gpay_payment_button.config(
                relief="raised", 
                bg=UNSELECTED_BG_COLOR, 
                fg=UNSELECTED_FG_COLOR,
                selectcolor=UNSELECTED_BG_COLOR  
            )

    def _update_cash_given_amount(self, *args):
        try:
            self.cash_given_amount.set(f"₹ {self.total_given_amount.get() - self.gpay_amount.get():,.2f}")
        except (tk.TclError, ValueError): self.cash_given_amount.set("₹ 0.00")
            
    def _get_gpay_balance(self):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM GpayCapitalAccount")
                return (result[0] if (result := cursor.fetchone()) and result[0] is not None else 0.0)
        except sqlite3.Error: return 0.0
            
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

    def _save_data(self):
        if not self._validate_data(): return
        if self.edit_mode: self._update_existing_loan()
        else: self._insert_new_loan()

    def _update_only_card_status(self):
        """Directly updates only the card_given status in the database and CSV without altering financial data."""
        form_no = self.form_no.get().strip()
        if not form_no:
            messagebox.showwarning("Warning", "Please search or load a loan first.", parent=self)
            return

        conn = sqlite3.connect(styles.DB_PATH)
        cursor = conn.cursor()
        target_table = None

        # Check in active table first
        active_table = self._get_active_table_name()
        cursor.execute(f"SELECT id FROM {active_table} WHERE form_no = ?", (form_no,))
        if cursor.fetchone():
            target_table = active_table
        else:
            # Check across all loan tables
            for tbl in self.all_loan_tables:
                try:
                    cursor.execute(f"SELECT id FROM {tbl} WHERE form_no = ?", (form_no,))
                    if cursor.fetchone():
                        target_table = tbl
                        break
                except sqlite3.Error:
                    continue

        if not target_table:
            conn.close()
            messagebox.showinfo("Unsaved Loan", "This loan has not been saved yet. Card status will be saved when you click 'Save'.", parent=self)
            return

        card_val = 1 if self.card_given.get() else 0
        status_label = "Card Given" if card_val == 1 else "Card Not Given"

        try:
            cursor.execute(
                f"UPDATE {target_table} SET card_given = ?, updated_at = ? WHERE form_no = ?",
                (card_val, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), form_no)
            )
            conn.commit()
            conn.close()

            # Update the CSV record
            try:
                self._save_to_csv(form_no)
            except Exception:
                pass

            messagebox.showinfo("Updated", f"Card Status for {form_no} successfully updated to '{status_label}'!", parent=self)
        except Exception as e:
            if conn:
                conn.close()
            messagebox.showerror("Error", f"Failed to update card status: {e}", parent=self)

    def _validate_data(self):
        if not all(s.strip() for s in [self.name.get(), self.father_name.get(), self.address_entry.get("1.0", "end-1c")]):
            messagebox.showerror("Validation Error", "Name, Father's/Husband's Name, and Address are compulsory fields.")
            return False
        if not self.item_list:
            messagebox.showerror("Validation Error", "At least one item must be added to the loan.")
            return False
        
        try:
            current_original_amount = self.original_amount.get()
        except tk.TclError:
            messagebox.showerror("Validation Error", "Original Amount must be a valid number.")
            return False

        if current_original_amount <= 0:
            messagebox.showerror("Validation Error", "Original Amount must be greater than zero.")
            return False
            
        if self.gpay_amount.get() > self.total_given_amount.get():
            messagebox.showerror("Validation Error", "GPay amount cannot be greater than the Total Given Amount.")
            return False
        if self.affect_capital.get() and self.payment_type.get() == "GPay" and self.gpay_amount.get() > 0 and self.gpay_amount.get() > self._get_gpay_balance():
            messagebox.showerror("Insufficient GPay Balance", f"The GPay amount exceeds the available balance of ₹{self._get_gpay_balance():,.2f}.")
            return False
        
        if self.config_key == "regular_loan":
            if current_original_amount >= 50000:
                messagebox.showerror("Validation Error", "Amount is ₹50,000 or more.\n\nPlease use the 'Big Loan Entry' page for this transaction.")
                return False
                
        elif self.config_key == "big_loan":
            if current_original_amount < 50000:
                messagebox.showerror("Validation Error", "Amount must be ₹50,000 or more for a 'Big Loan'.\n\nPlease use the 'Gold / Silver Loan Entry' page for smaller amounts.")
                return False
        
        return True

    def _get_notes_with_interest(self, existing_notes):
        interest_amount = self.one_month_interest.get()
        now = datetime.datetime.now()
        date_str = now.strftime("%d/%m/%Y")
        time_str = now.strftime("%I:%M:%S %p")
        
        interest_note = f"**FIRST MONTH INTEREST : {interest_amount} AND {date_str}, {time_str}**"
        note_pattern = re.compile(r"^\s*\*\*FIRST MONTH INTEREST\s*:.*?\*\*\s*$", re.MULTILINE | re.IGNORECASE)
        
        if note_pattern.search(existing_notes):
            final_notes = note_pattern.sub(interest_note, existing_notes)
        else:
            final_notes = f"{existing_notes}\n{interest_note}".strip()
            
        return final_notes

    def _insert_new_loan(self):
        expected_next_form_no = self._get_next_form_number()
        form_no_to_save = self.form_no.get()
        table_name = self._get_active_table_name()
        
        conn = sqlite3.connect(styles.DB_PATH)
        cursor = conn.cursor()
        
        # --- CONCURRENCY FIX START ---
        # Parse the core sequence to check across BOTH tables that share this config
        _, ui_series, ui_num, num_len = self._parse_form_no(form_no_to_save)
        sequence_suffix = f"{ui_series}{str(ui_num).zfill(num_len)}"
        
        gold_form_check = f"{self.gold_prefix}{sequence_suffix}"
        silver_form_check = f"{self.silver_prefix}{sequence_suffix}"
        
        # Check if this sequence is taken by EITHER the Gold or Silver table
        cursor.execute(f"SELECT id FROM {self.gold_table_name} WHERE form_no = ?", (gold_form_check,))
        gold_conflict = cursor.fetchone()
        
        cursor.execute(f"SELECT id FROM {self.silver_table_name} WHERE form_no = ?", (silver_form_check,))
        silver_conflict = cursor.fetchone()
        
        if gold_conflict or silver_conflict:
            # The sequence is taken by either Gold or Silver!
            if expected_next_form_no != form_no_to_save:
                # Double-check the new expected number
                _, exp_series, exp_num, exp_len = self._parse_form_no(expected_next_form_no)
                exp_suffix = f"{exp_series}{str(exp_num).zfill(exp_len)}"
                
                cursor.execute(f"SELECT id FROM {self.gold_table_name} WHERE form_no = ?", (f"{self.gold_prefix}{exp_suffix}",))
                exp_gold_conflict = cursor.fetchone()
                cursor.execute(f"SELECT id FROM {self.silver_table_name} WHERE form_no = ?", (f"{self.silver_prefix}{exp_suffix}",))
                exp_silver_conflict = cursor.fetchone()
                
                if not exp_gold_conflict and not exp_silver_conflict:
                    messagebox.showinfo(
                        "Concurrency Update", 
                        f"Sequence '{sequence_suffix}' was already used in another window/loan type.\n\n"
                        f"Auto-correcting and saving as: '{expected_next_form_no}'."
                    )
                    form_no_to_save = expected_next_form_no
                    self.form_no.set(form_no_to_save)
                else:
                    messagebox.showerror("Error", "Multiple sequence conflicts detected. Please click 'Next Form' to refresh.")
                    conn.close()
                    return
            else:
                messagebox.showerror("Error", f"Form sequence '{sequence_suffix}' already exists. Please refresh.")
                conn.close()
                return
        # --- CONCURRENCY FIX END ---

        loan_date_str = self.date.get()
        loan_date_obj = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
        
        try:
            due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1)
        except ValueError: 
            due_date_obj = loan_date_obj.replace(year=loan_date_obj.year + 1, day=28)
        due_date_str = due_date_obj.strftime("%d/%m/%Y")
        
        try:
            with conn:
                total_given = self.total_given_amount.get()
                gpay_paid = self.gpay_amount.get()
                cash_paid = total_given - gpay_paid
                payment_details = {"date": loan_date_str, "paymentType": self.payment_type.get(), "Gpayamount": gpay_paid, "cashamount": cash_paid}
                
                user_notes = self.note_entry.get("1.0", "end-1c").strip()
                final_notes = self._get_notes_with_interest(user_notes)

                # CREATE THE SNAPSHOT OF SETTINGS FOR THIS LOAN
                global_settings = getattr(self, 'full_global_settings', {})
                rates_snapshot_json = json.dumps({
                    "due_settings": global_settings.get("loan_due_settings", {}),
                    "close_settings": global_settings.get("loan_close_settings", {})
                })

                sql = f"""INSERT INTO {table_name} (
                            form_no, loan_date, due_date, name, father_name, address, 
                            District, StateName, post, pincode, phone, aadhaar, items, 
                            total_items, total_weight, value_amount, original_amount, 
                            present_amount, total_given_amount, one_month_interest, 
                            paper_amount, status, notes, CusPhoto, ItemPhoto, 
                            created_at, updated_at, LoanPaymentType, applied_rates, card_given
                          ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
                
                params = (
                    form_no_to_save, loan_date_str, due_date_str, self.name.get(), self.father_name.get(), 
                    self.address_entry.get("1.0", "end-1c"), self.district.get(), self.state.get(), 
                    self.post.get(), self.pincode.get(), self.phone.get(), self.aadhaar.get(), 
                    json.dumps(self.item_list), self.total_items.get(), self.total_weight.get(), 
                    self.value_amount.get(), self.original_amount.get(), self.original_amount.get(), 
                    total_given, self.one_month_interest.get(), self.paper_charge.get(), 
                    "Active", final_notes, self.customer_photo_data, self.item_photo_data, 
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                    json.dumps(payment_details), rates_snapshot_json,
                    1 if self.card_given.get() else 0
                )
                cursor.execute(sql, params)
                
                interest_amount = self.one_month_interest.get()
                if interest_amount > 0:
                    cursor.execute("INSERT INTO interest_log (log_date, log_time, related_form_no, source, amount) VALUES (?, ?, ?, ?, ?)", (loan_date_str, datetime.datetime.now().strftime("%H:%M:%S"), form_no_to_save, "New Loan", interest_amount))
                
                cust_name = self.name.get()

                if self.affect_capital.get():
                    if gpay_paid > 0: 
                        self._log_gpay_capital_transaction(conn, 'Debit', gpay_paid, f"New Loan (GPay): {cust_name} -  {form_no_to_save}")
                    if cash_paid > 0: 
                        self._log_capital_transaction(conn, 'Debit', cash_paid, f"New Loan(Cash): {cust_name} - {form_no_to_save}" if gpay_paid == 0 else f"New Loan (Cash Part): {form_no_to_save} - {cust_name}")
                
                if self.affect_capital.get() and form_no_to_save == expected_next_form_no:
                    config = self._load_config(self.config_key)
                    if config:
                        _, series, num, _ = self._parse_form_no(form_no_to_save)
                        config["series_prefix"] = series
                        config["last_number"] = num
                        if num >= 10000:
                            config["series_prefix"] = self._increment_series(series)
                            config["last_number"] = 0
                        self._save_config(self.config_key, config, conn=conn)

            self._load_helper_data()
            self._save_to_csv(form_no_to_save)
            messagebox.showinfo("Success", f"Loan {form_no_to_save} saved successfully!")
            self._search_and_load_loan()
            
        except sqlite3.IntegrityError: 
            messagebox.showerror("Error", f"Form number '{form_no_to_save}' already exists.")
        except Exception as e: 
            messagebox.showerror("Database Error", f"An error occurred: {e}\n{traceback.format_exc()}")
        finally:
            if conn: 
                conn.close()
            
    def _update_existing_loan(self):
        form_no, table_name = self.form_no.get(), self._get_active_table_name()
        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                if self.affect_capital.get():
                    old_gpay = 0.0; old_cash = 0.0
                    try:
                        payment_data = json.loads(self.db_data.get('LoanPaymentType', '{}'))
                        old_gpay, old_cash = payment_data.get('Gpayamount', 0.0), payment_data.get('cashamount', 0.0)
                    except (json.JSONDecodeError, TypeError): old_cash = self.total_given_amount_before_edit
                    new_gpay = self.gpay_amount.get()
                    new_cash = self.total_given_amount.get() - new_gpay
                    
                    cust_name = self.name.get()

                    if (gpay_delta := new_gpay - old_gpay) != 0: 
                        self._log_gpay_capital_transaction(conn, 'Debit' if gpay_delta > 0 else 'Credit', abs(gpay_delta), f"Loan Edit Adj (GPay): {cust_name} - {form_no}")
                    if (cash_delta := new_cash - old_cash) != 0: 
                        self._log_capital_transaction(conn, 'Debit' if cash_delta > 0 else 'Credit', abs(cash_delta), f"Loan Edit Adj (Cash): {cust_name} - {form_no}")
                
                payment_details_json = json.dumps({"date": self.date.get(), "paymentType": self.payment_type.get(), "Gpayamount": self.gpay_amount.get(), "cashamount": self.total_given_amount.get() - self.gpay_amount.get()})
                
                final_notes = self.note_entry.get("1.0", "end-1c").strip()
                current_interest = self.one_month_interest.get()
                
                if current_interest != self.interest_amount_before_edit:
                    final_notes = self._get_notes_with_interest(final_notes)

                sql = f"""UPDATE {table_name} SET name=?, father_name=?, address=?, District=?, StateName=?, post=?, pincode=?, phone=?, aadhaar=?, items=?, total_items=?, total_weight=?, value_amount=?, original_amount=?, present_amount=?, total_given_amount=?, one_month_interest=?, paper_amount=?, notes=?, CusPhoto=?, ItemPhoto=?, updated_at=?, LoanPaymentType=?, card_given=? WHERE form_no=?"""
                params = (self.name.get(), self.father_name.get(), self.address_entry.get("1.0", "end-1c"), self.district.get(), self.state.get(), self.post.get(), self.pincode.get(), self.phone.get(), self.aadhaar.get(), json.dumps(self.item_list), self.total_items.get(), self.total_weight.get(), self.value_amount.get(), self.original_amount.get(), self.original_amount.get(), self.total_given_amount.get(), self.one_month_interest.get(), self.paper_charge.get(), final_notes, self.customer_photo_data, self.item_photo_data, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), payment_details_json, 1 if self.card_given.get() else 0, form_no)
                
                # Execute and explicitly commit the transaction so changes are locked into the database
                conn.execute(sql, params)
                conn.commit()

            self._load_helper_data()
            self._save_to_csv(form_no)
            messagebox.showinfo("Success", f"Loan {form_no} updated successfully!")
            self._search_and_load_loan()
        except Exception as e: 
            messagebox.showerror("Update Error", f"Failed to update loan: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()

    def _save_to_csv(self, form_no):
        folder, table_name = self._get_active_csv_folder(), self._get_active_table_name()
        
        # --- FIX: Use BASE_DIR to lock the CSV folder to the database directory ---
        csv_path = os.path.join(BASE_DIR, "CSV", folder, "records.csv")
        
        try:
            csv.field_size_limit(1000000000)
            
            os.makedirs(os.path.dirname(csv_path), exist_ok=True)
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            result = conn.cursor().execute(f"SELECT * FROM {table_name} WHERE form_no = ?", (form_no,)).fetchone()
            if not result: return
            row_dict = dict(result)
            
            file_exists = os.path.isfile(csv_path)
            header = list(row_dict.keys())
            if not file_exists:
                with open(csv_path, 'w', newline='', encoding='utf-8-sig') as file:
                    csv.writer(file).writerow(header)

            with open(csv_path, 'r+', newline='', encoding='utf-8-sig') as file:
                reader = csv.reader(file)
                all_rows = list(reader)
                header_from_file = all_rows[0] if all_rows else header
                form_no_index = header_from_file.index('form_no') if 'form_no' in header_from_file else -1
                if form_no_index == -1: return
                new_row = [row_dict.get(h, '') for h in header_from_file]
                found = any(i > 0 and len(row) > form_no_index and row[form_no_index] == form_no and (all_rows.__setitem__(i, new_row) or True) for i, row in enumerate(all_rows))
                if not found: all_rows.append(new_row)
                file.seek(0); file.truncate()
                csv.writer(file).writerows(all_rows)
        except Exception as e: messagebox.showwarning("CSV Warning", f"Could not save to CSV file: {e}")
        finally:
            if 'conn' in locals() and conn: conn.close()
            csv.field_size_limit(131072)
    
    def _calculate_value_amount_from_online_rate(self):
        try:
            total_weight = float(self.total_weight.get())
            if total_weight <= 0:
                self.value_amount.set(0)
                return

            loan_type = self.loan_type.get()
            rate_key = "online_rate_gold" if loan_type == "Gold" else "online_rate_silver"

            today_str = datetime.date.today().strftime("%Y-%m-%d")
            online_rate = 0.0
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                
                query = """
                    SELECT rate_value 
                    FROM gold_rates 
                    WHERE rate_key = ? AND rate_date <= ?
                    ORDER BY rate_date DESC
                    LIMIT 1
                """
                cursor.execute(query, (rate_key, today_str))
                
                result = cursor.fetchone()
                if result: 
                    online_rate = result[0]

            if online_rate > 0:
                market_value = total_weight * online_rate
                
                # --- Modified: Dynamic Value Calculation via Settings ---
                if loan_type == "Silver":
                    pct = self.loan_settings.get("silver_value_percent", 50) / 100.0
                    loan_value = market_value * pct 
                else:
                    pct = self.loan_settings.get("gold_value_percent", 85) / 100.0
                    loan_value = market_value * pct 
                
                rounded_value = math.ceil(loan_value / 10) * 10
                self.value_amount.set(int(rounded_value))
            else:
                self.value_amount.set(0)

        except (sqlite3.Error, ValueError, tk.TclError) as e:
            self.value_amount.set(0)
            print(f"Could not auto-calculate value amount: {e}")

    def _calculate_original_amount_from_items(self):
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        total_value = 0.0
        rates = {}
        loan_type = self.loan_type.get()

        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()

            rate_keys = ('gold_loan_kdm', 'gold_loan_non_kdm') if loan_type == "Gold" else ('silver_loan_925', 'silver_loan_below_925')

            placeholders = ','.join('?' for _ in rate_keys)
            query = f"SELECT rate_key, rate_value FROM gold_rates WHERE rate_date = ? AND rate_key IN ({placeholders})"
            cursor.execute(query, (today_str,) + rate_keys)
            
            for key, value in cursor.fetchall(): rates[key] = value
            conn.close()

            # --- Modified: Overriding with customized Settings if present ---
            if loan_type == "Gold":
                rate_kdm = self.loan_settings.get("gold_kdm_rate", 0.0)
                if rate_kdm <= 0: rate_kdm = rates.get("gold_loan_kdm", 0.0)
                
                rate_non_kdm = self.loan_settings.get("gold_non_kdm_rate", 0.0)
                if rate_non_kdm <= 0: rate_non_kdm = rates.get("gold_loan_non_kdm", 0.0)

                if rate_kdm == 0 and rate_non_kdm == 0: return

                for item in self.item_list:
                    weight, purity = float(item.get('weight', 0.0)), item.get('purity')
                    if purity == 'KDM': total_value += weight * rate_kdm
                    elif purity == 'NON-KDM': total_value += weight * rate_non_kdm
            
            elif loan_type == "Silver":
                rate_925 = self.loan_settings.get("silver_925_rate", 0.0)
                if rate_925 <= 0: rate_925 = rates.get("silver_loan_925", 0.0)
                
                rate_below_925 = self.loan_settings.get("silver_below_925_rate", 0.0)
                if rate_below_925 <= 0: rate_below_925 = rates.get("silver_loan_below_925", 0.0)

                if rate_925 == 0 and rate_below_925 == 0: return

                for item in self.item_list:
                    weight, purity = float(item.get('weight', 0.0)), item.get('purity')
                    if purity == '92.5%': total_value += weight * rate_925
                    elif purity == 'Below 92.5%': total_value += weight * rate_below_925

            self.original_amount.set(round(total_value))

        except (sqlite3.Error, ValueError) as e:
            print(f"Could not auto-calculate original amount: {e}")

    def _add_item(self):
        name, purity, qty, weight = self.item_name.get(), self.purity.get(), self.qty.get(), self.weight.get()
        if not name or qty <= 0 or weight <= 0:
            messagebox.showerror("Error", "Please enter valid item name, quantity, and weight.")
            return
        self.item_list.append({"name": name, "purity": purity, "qty": qty, "weight": f"{weight:.3f}"})
        self._refresh_items_display()
        self.item_name.set(""); self.qty.set(1); self.weight.set(0.0)
        self.item_entry.focus_set()
        self._calculate_original_amount_from_items()

    def _delete_item(self):
        selected_items = self.items_tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select an item to delete.")
            return
        indices_to_delete = sorted([int(self.items_tree.item(item_id, 'values')[0]) - 1 for item_id in selected_items], reverse=True)
        for index in indices_to_delete:
            if 0 <= index < len(self.item_list): del self.item_list[index]
        self._refresh_items_display()
        self._calculate_original_amount_from_items()

    def _refresh_items_display(self):
        for i in self.items_tree.get_children(): self.items_tree.delete(i)
        total_qty, total_w = 0, 0.0
        for i, item in enumerate(self.item_list):
            self.items_tree.insert("", "end", values=(f"{i+1}", item['name'], item['purity'], item['qty'], item['weight']))
            total_qty += item['qty']; total_w += float(item['weight'])
        self.total_items.set(total_qty); self.total_weight.set(f"{total_w:.3f}")
        self._calculate_value_amount_from_online_rate()
    
    def _on_district_change(self, event=None):
        selected_district = self.district.get()
        filtered_locations = [loc for loc in self.locations_data if loc['district'] == selected_district]
        self.filtered_post_list = sorted([loc['post'] for loc in filtered_locations])
        self.filtered_pincode_list = sorted(list(set([str(loc['pincode']) for loc in filtered_locations])))
        self.post.set(''); self.pincode.set('')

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
        full_text, cursor_pos = entry.get(), entry.index(tk.INSERT)
        start_index = full_text.rfind(' ', 0, cursor_pos) + 1
        current_word = full_text[start_index:cursor_pos].lower()
        self.suggestion_listbox.delete(0, tk.END)
        if not current_word: self.suggestion_popup.withdraw(); return
        source_list = self.gold_item_list if self.loan_type.get() == "Gold" else self.silver_item_list
        suggestions = [item for item in source_list if item.lower().startswith(current_word)]
        if suggestions:
            for item in suggestions: self.suggestion_listbox.insert(tk.END, item)
            try:
                x, y, w = entry.winfo_rootx(), entry.winfo_rooty() + entry.winfo_height(), entry.winfo_width()
                self.suggestion_popup.geometry(f'{w}x100+{x}+{y}'); self.suggestion_popup.deiconify()
            except tk.TclError: self.suggestion_popup.withdraw()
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

    def _confirm_suggestion(self):
        if not self.suggestion_listbox.curselection(): return
        selected_value = self.suggestion_listbox.get(self.suggestion_listbox.curselection())
        active_widget = self.active_entry_for_suggestion
        
        if active_widget == self.item_entry:
            full_text = self.item_entry.get(); cursor_pos = self.item_entry.index(tk.INSERT)
            start_index = full_text.rfind(' ', 0, cursor_pos) + 1
            end_index_offset = full_text.find(' ', cursor_pos); end_index = end_index_offset if end_index_offset != -1 else len(full_text)
            self.item_entry.delete(start_index, end_index); self.item_entry.insert(start_index, selected_value + " ")
        
        elif isinstance(active_widget, tk.Entry):
            if active_widget == self.post_entry:
                location_info = next((loc for loc in self.locations_data if str(loc['post']) == str(selected_value)), None)
                if location_info: self.post.set(location_info['post']); self.pincode.set(location_info['pincode']); self.state.set(location_info['state'])
            elif active_widget == self.name_entry: self.name.set(selected_value)
            elif active_widget == self.phone_entry: self.phone.set(selected_value); self.after(50, self._on_phone_change)
            elif active_widget == self.father_name_entry: self.father_name.set(selected_value)

        elif isinstance(active_widget, tk.Text) and active_widget == self.address_entry:
            text_up_to_cursor = self.address_entry.get("insert linestart", "insert")
            match = re.search(r'(\S+)$', text_up_to_cursor)
            if match:
                start_of_word = match.start(1); line_number = self.address_entry.index("insert").split('.')[0]
                start_index = f"{line_number}.{start_of_word}"
                self.address_entry.delete(start_index, "insert"); self.address_entry.insert("insert", selected_value)

        self.suggestion_popup.withdraw()
        
        if active_widget == self.phone_entry:
            self.father_name_entry.focus_set()
        elif active_widget == self.father_name_entry:
            self.address_entry.focus_set()
        elif active_widget == self.address_entry:
            self.district_combobox.focus_set()
        elif active_widget == self.district_combobox:
            self.post_entry.focus_set()
        elif active_widget == self.post_entry:
            self.pincode_entry.focus_set()
        elif active_widget == self.pincode_entry:
            self.aadhaar_entry.focus_set()
        elif active_widget == self.aadhaar_entry:
            self.item_entry.focus_set()
        elif active_widget == self.item_entry:
            self.purity_combobox.focus_set()
        elif active_widget == self.name_entry:
             self.father_name_entry.focus_set()
        else:
            active_widget.focus_set()

    def _on_suggestion_select(self, event): self._confirm_suggestion()
    def _handle_arrow_down(self, event): listbox = self.suggestion_listbox; cur = listbox.curselection(); next_idx = (cur[0] + 1) % listbox.size() if cur else 0; listbox.selection_clear(0, tk.END); listbox.selection_set(next_idx); listbox.activate(next_idx); listbox.see(next_idx); return "break"
    def _handle_arrow_up(self, event): listbox = self.suggestion_listbox; cur = listbox.curselection(); next_idx = (cur[0] - 1) % listbox.size() if cur else listbox.size() - 1; listbox.selection_clear(0, tk.END); listbox.selection_set(next_idx); listbox.activate(next_idx); listbox.see(next_idx); return "break"
    def _handle_enter_key(self, event):
        if self.suggestion_popup.winfo_viewable(): self._confirm_suggestion(); return "break"
    
    def _cancel_hide_popup(self, event=None):
        if self._hide_id: self.after_cancel(self._hide_id); self._hide_id = None
    def _hide_suggestion_popup(self, event=None):
        if self.suggestion_popup.winfo_viewable(): self._hide_id = self.after(150, self.suggestion_popup.withdraw)
    
    def _validate_digit_input(self, P, max_len): return P == "" or (P.isdigit() and len(P) <= int(max_len))
    
    def _search_and_load_loan(self):
        form_no_to_search = self.form_no.get()
        if not form_no_to_search:
            messagebox.showwarning("Input Error", "Please enter a Form Number to search.")
            return
        table_name = self._get_active_table_name()
        conn = sqlite3.connect(styles.DB_PATH)
        conn.row_factory = sqlite3.Row
        data = conn.cursor().execute(f"SELECT * FROM {table_name} WHERE form_no = ?", (form_no_to_search,)).fetchone()
        conn.close()
        if data:
            LoanEntryPage.shared_draft_customer_data.clear() # --- NEW: Wipe memory on search ---
            self.db_data = dict(data); self.edit_mode = True
            self.save_button.config(text="Update (Ctrl+S)")
            self.original_amount_before_edit = data['original_amount']
            self.total_given_amount_before_edit = data['total_given_amount']
            self._populate_form_for_edit(self.db_data)
        else:
            messagebox.showinfo("Not Found", f"No {self.loan_type.get()} loan found with Form No '{form_no_to_search}'.")
    
    def _populate_form_for_edit(self, data):
        self.date.set(data['loan_date'])
        self.name.set(data['name']); self.father_name.set(data['father_name'])
        self.address_entry.delete("1.0", tk.END); self.address_entry.insert("1.0", data['address'])
        self.district.set(data['District']); self.state.set(data['StateName'])
        self.post.set(data['post']); self.pincode.set(data['pincode'])
        self.phone.set(data['phone']); self.aadhaar.set(data['aadhaar'])
        self.note_entry.delete("1.0", tk.END); self.note_entry.insert("1.0", data.get('notes') or "")
        
        # --- FIX: Safer check for card_given status ---
        cg = data.get('card_given')
        self.card_given.set(True if cg is None or cg == 1 else False)
        
        # Keep checkbox normal so user can change it and click "Update Card Status"
        if hasattr(self, 'card_checkbox'):
            self.card_checkbox.config(state="normal")
            
        try: self.item_list = json.loads(data['items'])
        except (json.JSONDecodeError, TypeError): self.item_list = []
        self._refresh_items_display()
        self.value_amount.set(data['value_amount']); self.original_amount.set(data['original_amount'])
        self.one_month_interest.set(data['one_month_interest']); self.paper_charge.set(data['paper_amount'])
        self.interest_amount_before_edit = data['one_month_interest']
        try:
            payment_details = json.loads(data.get('LoanPaymentType', '{}') or '{}')
            self.payment_type.set(payment_details.get('paymentType', 'Cash'))
            self.gpay_amount.set(payment_details.get('Gpayamount', 0.0))
        except (json.JSONDecodeError, TypeError):
            self.payment_type.set('Cash'); self.gpay_amount.set(0.0)
        self.customer_photo_data, self.item_photo_data = data['CusPhoto'], data['ItemPhoto']
        self._update_photo_label(self.customer_photo_label, self.customer_photo_data, "customer")
        self._update_photo_label(self.item_photo_label, self.item_photo_data, "item")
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
        if not cap.isOpened():
            messagebox.showerror("Camera Error", f"Could not open Camera {camera_index}."); return
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

        capture_window = tk.Toplevel(self); capture_window.title(f"Capture - Camera {camera_index} (SPACE to capture, ESC to close)")
        label = tk.Label(capture_window); label.pack()
        captured_image = None
        
        def update_frame():
            nonlocal captured_image; ret, frame = cap.read()
            if ret:
                captured_image = frame
                
                preview_frame = frame.copy()
                cv2.putText(preview_frame, "SPACE: Capture | ESC: Close", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                resized_preview = cv2.resize(preview_frame, (800, 450))
                
                img = cv2.cvtColor(resized_preview, cv2.COLOR_BGR2RGB)
                img_pil = Image.fromarray(img)
                img_tk = ImageTk.PhotoImage(image=img_pil)
                
                label.imgtk = img_tk; label.configure(image=img_tk)
                label.after(10, update_frame)
            else: cap.release(); capture_window.destroy()
            
        def on_key(event):
            if event.keysym == 'space' and captured_image is not None:
                resized_for_saving = cv2.resize(captured_image, (1280, 720))
                
                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                _, img_encoded = cv2.imencode('.jpg', resized_for_saving, encode_param)
                
                photo_binary = img_encoded.tobytes()
                
                if photo_type == "customer": self.customer_photo_data = photo_binary; label_to_update = self.customer_photo_label
                else: self.item_photo_data = photo_binary; label_to_update = self.item_photo_label
                
                self._update_photo_label(label_to_update, photo_binary, photo_type)
                cap.release(); capture_window.destroy()
            elif event.keysym == 'Escape': cap.release(); capture_window.destroy()

        capture_window.bind("<Key>", on_key)
        capture_window.protocol("WM_DELETE_WINDOW", lambda: (cap.release(), capture_window.destroy()))
        update_frame(); capture_window.grab_set()

    def _update_photo_label(self, label, photo_data, photo_type):
        default_text = f"{photo_type.capitalize()} Photo\n(Click to Capture)"
        try:
            if photo_data:
                img = Image.open(io.BytesIO(photo_data)).resize((200, 150), Image.Resampling.LANCZOS)
                img_tk = ImageTk.PhotoImage(img)
                label.config(image=img_tk, text=""); label.image = img_tk
            else:
                label.config(image=self.placeholder_photo, text=default_text); label.image = self.placeholder_photo
        except Exception:
            label.config(image=self.placeholder_photo, text=f"Error displaying\n{photo_type} photo"); label.image = self.placeholder_photo

    def _open_district_manager(self):
        manager_win = tk.Toplevel(self); manager_win.title("Manage Locations"); manager_win.geometry("600x500"); manager_win.transient(self); manager_win.grab_set()
        
        tk.Label(manager_win, text="Manage Districts, Posts, and Pincodes", font=styles.FONT_HEADER).pack(pady=10)
        tree_frame = ttk.Frame(manager_win); tree_frame.pack(padx=10, pady=5, fill="both", expand=True)
        tree = ttk.Treeview(tree_frame, columns=("District", "Post", "Pincode"), show="headings")
        tree.heading("District", text="District"); tree.heading("Post", text="Post Office"); tree.heading("Pincode", text="Pincode")
        tree.column("District", width=150); tree.column("Post", width=200); tree.column("Pincode", width=100)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview); tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")

        def populate_tree():
            tree.delete(*tree.get_children())
            for loc in sorted(self.locations_data, key=lambda x: (x['district'], x['post'])):
                tree.insert("", "end", values=(loc['district'], loc['post'], loc['pincode']))

        def add_location():
            add_win = tk.Toplevel(manager_win); add_win.title("Add New Location"); add_win.transient(manager_win); add_win.grab_set()
            add_win.geometry("350x250")
            
            tk.Label(add_win, text="District:", font=styles.FONT_BODY).pack(pady=(10,0))
            dist_entry = tk.Entry(add_win, font=styles.FONT_BODY); dist_entry.pack(pady=2, padx=10, fill="x")
            
            tk.Label(add_win, text="Post Office Name:", font=styles.FONT_BODY).pack(pady=(5,0))
            post_entry = tk.Entry(add_win, font=styles.FONT_BODY); post_entry.pack(pady=2, padx=10, fill="x")
            
            tk.Label(add_win, text="Pincode:", font=styles.FONT_BODY).pack(pady=(5,0))
            pin_entry = tk.Entry(add_win, font=styles.FONT_BODY); pin_entry.pack(pady=2, padx=10, fill="x")
            
            def save_new_location():
                dist, post, pin = dist_entry.get().strip(), post_entry.get().strip(), pin_entry.get().strip()
                if not all([dist, post, pin]): messagebox.showerror("Error", "All fields are required.", parent=add_win); return
                if not pin.isdigit() or len(pin) != 6: messagebox.showerror("Error", "Pincode must be 6 digits.", parent=add_win); return
                
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn:
                        conn.execute("INSERT INTO post_insert (District, OfficeName, Pincode, StateName) VALUES (?, ?, ?, ?)", (dist, post, pin, "தமிழ்நாடு"))
                    self._load_location_data(); populate_tree(); self.district_combobox['values'] = self.district_list
                    add_win.destroy()
                except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to add location: {e}", parent=add_win)
            
            tk.Button(add_win, text="Save", command=save_new_location, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(pady=15)

        def delete_location():
            selected = tree.selection()
            if not selected: messagebox.showwarning("No Selection", "Please select a location to delete.", parent=manager_win); return
            if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete the selected location?", parent=manager_win): return
            
            item = tree.item(selected[0], 'values')
            post_to_delete = item[1]
            
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.execute("DELETE FROM post_insert WHERE OfficeName = ?", (post_to_delete,))
                self._load_location_data(); populate_tree(); self.district_combobox['values'] = self.district_list
            except sqlite3.Error as e: messagebox.showerror("Database Error", f"Failed to delete location: {e}", parent=manager_win)

        btn_frame = tk.Frame(manager_win); btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Add New", command=add_location, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=10)
        tk.Button(btn_frame, text="Delete Selected", command=delete_location, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=10)
        
        populate_tree()

    def _open_address_manager(self):
        manager_win = tk.Toplevel(self); manager_win.title("Manage Street Names"); manager_win.geometry("400x350"); manager_win.transient(self); manager_win.grab_set()

        tk.Label(manager_win, text="Manage Common Street Names", font=styles.FONT_HEADER).pack(pady=10)
        list_frame = ttk.Frame(manager_win); list_frame.pack(padx=10, pady=5, fill="both", expand=True)
        listbox = tk.Listbox(list_frame, font=styles.FONT_BODY)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=listbox.yview); listbox.config(yscrollcommand=scrollbar.set)
        listbox.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        
        def populate_list():
            listbox.delete(0, tk.END)
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    for row in conn.execute("SELECT street_name FROM address ORDER BY street_name"): listbox.insert(tk.END, row[0])
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Could not load streets: {e}", parent=manager_win)
        
        def add_street():
            new_street = simpledialog.askstring("Add Street", "Enter new street name:", parent=manager_win)
            if new_street and new_street.strip():
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("INSERT OR IGNORE INTO address (street_name) VALUES (?)", (new_street.strip(),))
                    self._load_helper_data(); populate_list()
                except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to add street: {e}", parent=manager_win)
        
        def delete_street():
            if not (selected := listbox.curselection()): messagebox.showwarning("No Selection", "Please select a street to delete.", parent=manager_win); return
            if not messagebox.askyesno("Confirm", f"Delete '{listbox.get(selected[0])}'?", parent=manager_win): return
            try:
                with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("DELETE FROM address WHERE street_name = ?", (listbox.get(selected[0]),))
                self._load_helper_data(); populate_list()
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to delete street: {e}", parent=manager_win)

        btn_frame = tk.Frame(manager_win); btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Add New", command=add_street, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=10)
        tk.Button(btn_frame, text="Delete Selected", command=delete_street, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=10)
        populate_list()

    def _open_item_manager(self):
        manager_win = tk.Toplevel(self); manager_win.title("Manage Item Names"); manager_win.geometry("400x350"); manager_win.transient(self); manager_win.grab_set()
        
        current_loan_type = self.loan_type.get()
        tk.Label(manager_win, text=f"Manage {current_loan_type} Item Names", font=styles.FONT_HEADER).pack(pady=10)
        list_frame = ttk.Frame(manager_win); list_frame.pack(padx=10, pady=5, fill="both", expand=True)
        listbox = tk.Listbox(list_frame, font=styles.FONT_BODY)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=listbox.yview); listbox.config(yscrollcommand=scrollbar.set)
        listbox.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        
        def populate_list():
            listbox.delete(0, tk.END)
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    for row in conn.execute("SELECT name FROM item_name WHERE item_type = ? ORDER BY name", (current_loan_type,)): listbox.insert(tk.END, row[0])
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Could not load items: {e}", parent=manager_win)
        
        def add_item():
            new_item = simpledialog.askstring("Add Item", f"Enter new {current_loan_type} item name:", parent=manager_win)
            if new_item and new_item.strip():
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("INSERT OR IGNORE INTO item_name (item_type, name) VALUES (?, ?)", (current_loan_type, new_item.strip()))
                    self._load_helper_data(); populate_list()
                except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to add item: {e}", parent=manager_win)
        
        def delete_item():
            if not (selected := listbox.curselection()): messagebox.showwarning("No Selection", "Please select an item to delete.", parent=manager_win); return
            if not messagebox.askyesno("Confirm", f"Delete '{listbox.get(selected[0])}'?", parent=manager_win): return
            try:
                with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("DELETE FROM item_name WHERE item_type = ? AND name = ?", (current_loan_type, listbox.get(selected[0])))
                self._load_helper_data(); populate_list()
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to delete item: {e}", parent=manager_win)

        btn_frame = tk.Frame(manager_win); btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Add New", command=add_item, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=10)
        tk.Button(btn_frame, text="Delete Selected", command=delete_item, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=10)
        populate_list()