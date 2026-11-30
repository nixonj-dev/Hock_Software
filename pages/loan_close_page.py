# File: pages/loan_close_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
import json
import os
import csv
import math
from calendar import monthrange
import traceback
from PIL import Image, ImageTk
import io
import app_styles as styles
from tkcalendar import DateEntry
import sys
import re

# --- Import OpenCV if available ---
try:
    original_stderr = sys.stderr
    sys.stderr = open(os.devnull, 'w')
    import cv2
    sys.stderr.close()
    sys.stderr = original_stderr
except ImportError:
    cv2 = None

BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

class LoanClosePage(tk.Frame):
    def __init__(self, parent, form_no=None):
        super().__init__(parent)
        self.parent = parent
        
        self.takefocus = 1
        self.form_no_var = tk.StringVar()
        
        self.db_data = {}
        self.edit_mode = tk.BooleanVar(value=False)
        
        self.table_name = None 
        self.csv_folder = None 
        self.interest_rate = 0.0175 

        self._initialize_variables()
        self._create_widgets()
        self._set_loan_type("Gold")
        
        self._bind_mousewheel_to_children(self)

        self.bind_all("<Control-Q>", lambda e: self._capture_photo("closing_customer"))
        self.bind_all("<Control-W>", lambda e: self._capture_photo("receipt"))
        self.bind_all("<Control-D>", lambda e: self._set_loan_type("Gold"))
        self.bind_all("<Control-F>", lambda e: self._set_loan_type("Silver"))
        self.bind_all("<Control-Z>", lambda e: self._close_loan())
        # --- NEW: Shortcut for Copy Info ---
        self.bind_all("<Control-E>", self._copy_full_info)
        self.bind_all("<Control-e>", self._copy_full_info)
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
            "close_gold_normal_rate": 1.75, "close_gold_penalty_rate": 2.0,
            "close_silver_normal_rate": 3.0, "close_silver_penalty_rate": 3.5,
            "close_penalty_threshold_months": 18,
            "close_letter_extra_amount": 0,
            "regular_close_letter_extra_amount": 0,
            "big_close_letter_extra_amount": 0,
            "box_close_letter_extra_amount": 0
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
                        except Exception:
                            pass
            db_settings = self.full_global_settings.get("loan_close_settings")
            if isinstance(db_settings, dict):
                default_settings.update(db_settings)
        except Exception:
            pass

        self.loan_settings = default_settings
        return default_settings

    def _save_loan_settings(self, settings):
        import sqlite3, json
        self.loan_settings = settings
        self.full_global_settings["loan_close_settings"] = settings
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cursor.execute("INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)", 
                               ("loan_close_settings", json.dumps(settings)))
                conn.commit()
        except Exception:
            pass

        try:
            full_config = {}
            if os.path.exists('config.json'):
                with open('config.json', 'r') as f:
                    full_config = json.load(f)
            full_config["loan_close_settings"] = settings
            with open('config.json', 'w') as f:
                json.dump(full_config, f, indent=4)
            messagebox.showinfo("Success", "Closing Settings saved successfully!")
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
        
        full_config["loan_close_settings"] = settings
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(full_config, f, indent=4)
            self.loan_settings = settings
            messagebox.showinfo("Success", "Closing Settings saved successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")

    def _on_mousewheel(self, event):
        if isinstance(event.widget, (ttk.Treeview, tk.Text)):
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
            
        self.canvas.yview_scroll(-5, "units")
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

        self.canvas.yview_scroll(5, "units")
        return "break"

    def _bind_mousewheel_to_children(self, widget):
        widget.bind('<MouseWheel>', self._on_mousewheel)
        widget.bind('<Button-4>', self._on_mousewheel) 
        widget.bind('<Button-5>', self._on_mousewheel)
        for child in widget.winfo_children():
            self._bind_mousewheel_to_children(child)

    def _initialize_variables(self):
        self._load_loan_settings()

        self.loan_type = tk.StringVar(value="Gold")
        self.search_form_no = tk.StringVar()
        
        self.affect_capital = tk.BooleanVar(value=True)

        self.loan_status = tk.StringVar()
        self.closing_date = tk.StringVar()
        self.call_detail_var = tk.StringVar(value="-")
        self.letter_detail_var = tk.StringVar(value="-")

        self.loan_date = tk.StringVar()
        self.due_date = tk.StringVar()
        self.name = tk.StringVar()
        self.father_name = tk.StringVar()
        self.phone = tk.StringVar()
        self.pincode = tk.StringVar()
        self.post = tk.StringVar()
        self.aadhaar = tk.StringVar()
        self.total_items = tk.IntVar(value=0)
        self.total_weight = tk.DoubleVar(value=0.0)
        self.original_amount = tk.IntVar(value=0)
        self.present_amount = tk.IntVar(value=0)
        self.value_amount = tk.IntVar(value=0)
        self.total_month_display = tk.StringVar(value="0")
        
        self.close_total_interest = tk.IntVar(value=0)
        self.extra_closing_amount = tk.IntVar(value=0)
        self.close_total_in_amount = tk.IntVar(value=0)
        
        self.close_payment_type = tk.StringVar(value="Cash")
        self.close_gpay_amount = tk.DoubleVar(value=0.0)
        self.close_cash_amount_display = tk.StringVar(value="₹ 0.00")
        
        self.sale_amount = tk.IntVar(value=0)
        self.sale_payment_mode_var = tk.StringVar(value="Cash")
        self.sale_gpay_amount = tk.DoubleVar(value=0.0)
        self.sale_cash_amount_display = tk.StringVar(value="₹ 0.00")

        self.customer_photo_data = None
        self.item_photo_data = None
        self.closing_customer_photo_data = None
        self.receipt_photo_data = None
        
        self.present_amount.trace_add("write", self._calculate_closing_amounts)
        self.close_total_interest.trace_add("write", self._calculate_closing_amounts)
        self.extra_closing_amount.trace_add("write", self._calculate_closing_amounts)
        self.close_gpay_amount.trace_add("write", self._update_close_cash_display)
        self.close_payment_type.trace_add("write", self._update_closing_payment_fields)
        self.affect_capital.trace_add("write", self._on_affect_capital_change)
        
        self.sale_amount.trace_add("write", self._calculate_sale_amounts)
        self.sale_gpay_amount.trace_add("write", self._calculate_sale_amounts)
        self.sale_payment_mode_var.trace_add("write", self._update_sale_payment_fields)
        
        self.card_given = tk.BooleanVar(value=True)
        self.card_lost = tk.BooleanVar(value=False)
        self.lost_bond_attached = tk.BooleanVar(value=False)
        
    def _calculate_months(self, loan_date_str, end_date_str=None):
        try:
            loan_date = datetime.datetime.strptime(loan_date_str, "%d/%m/%Y").date()
            
            # --- FIX: Use closing date if provided, otherwise use today ---
            if end_date_str:
                end_date = datetime.datetime.strptime(end_date_str, "%d/%m/%Y").date()
            else:
                end_date = datetime.date.today()

            if end_date < loan_date:
                return 0.0

            months = (end_date.year - loan_date.year) * 12 + (end_date.month - loan_date.month)
            anniversary_day = loan_date.day
            try:
                this_month_anniversary = end_date.replace(day=anniversary_day)
            except ValueError:
                this_month_anniversary = end_date.replace(day=monthrange(end_date.year, end_date.month)[1])

            if end_date < this_month_anniversary:
                months -= 1

            last_anniversary_month = loan_date.month + months
            last_anniversary_year = loan_date.year + (last_anniversary_month - 1) // 12
            last_anniversary_month = (last_anniversary_month - 1) % 12 + 1
            
            try:
                last_anniversary_date = datetime.date(last_anniversary_year, last_anniversary_month, loan_date.day)
            except ValueError:
                last_anniversary_date = datetime.date(last_anniversary_year, last_anniversary_month, monthrange(last_anniversary_year, last_anniversary_month)[1])

            days_into_current_month = (end_date - last_anniversary_date).days

            fraction = 0.0
            if days_into_current_month > 15:
                fraction = 1.0
            elif days_into_current_month >= 1:
                fraction = 0.5
            
            return months + fraction
        except (ValueError, TypeError):
            return 0.0

    def _show_full_text_view(self, text_content, title):
        if not text_content.strip():
            messagebox.showinfo(title, "This field is empty.")
            return

        view_win = tk.Toplevel(self)
        view_win.title(title)
        view_win.geometry("500x400")
        view_win.transient(self)
        view_win.grab_set()

        text_frame = tk.Frame(view_win)
        text_frame.pack(padx=10, pady=10, fill="both", expand=True)

        text_widget = tk.Text(text_frame, wrap="word", font=("Arial", 11), height=15)
        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=text_widget.yview)
        text_widget.config(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        text_widget.pack(side="left", fill="both", expand=True)
        
        text_widget.insert("1.0", text_content)
        text_widget.config(state="disabled")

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

        self.gold_button = tk.Button(type_lf, text="GOLD LOAN (Ctrl+D)", font=styles.FONT_HEADER, relief="raised", bd=2, command=lambda: self._set_loan_type("Gold"), width=12)
        self.gold_button.pack(side="left", fill="x", expand=True, padx=5, ipady=10)
        self.silver_button = tk.Button(type_lf, text="SILVER LOAN (Ctrl+F)", font=styles.FONT_HEADER, relief="raised", bd=2, command=lambda: self._set_loan_type("Silver"), width=12)
        self.silver_button.pack(side="left", fill="x", expand=True, padx=5, ipady=10)

        top_container = tk.Frame(scrollable_frame, bg="#e6edee")
        top_container.pack(fill="x", padx=10, pady=(10,0))
        
        photo_display_frame = tk.Frame(top_container, bg="#e6edee")
        photo_display_frame.pack(side="right", padx=(10, 20), anchor="n")

        self.customer_photo_label = tk.Label(photo_display_frame, text="Customer Photo", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.customer_photo_label.grid(row=0, column=0, padx=5, pady=5)
        self.customer_photo_label.bind("<Button-1>", lambda e: self._show_full_image(self.customer_photo_data, "Customer Photo"))

        self.item_photo_label = tk.Label(photo_display_frame, text="Item Photo", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.item_photo_label.grid(row=0, column=1, padx=5, pady=5)
        self.item_photo_label.bind("<Button-1>", lambda e: self._show_full_image(self.item_photo_data, "Item Photo"))
        
        self.closing_customer_photo_label = tk.Label(photo_display_frame, text="Closing Customer\n(Ctrl+Q)", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.closing_customer_photo_label.grid(row=1, column=0, padx=5, pady=5)
        self.closing_customer_photo_label.bind("<Button-1>", lambda e: self._handle_photo_click("closing_customer"))

        self.receipt_photo_label = tk.Label(photo_display_frame, text="Receipt Photo\n(Ctrl+W)", font=("Arial", 9), bg="white", relief="solid", borderwidth=1, image=self.placeholder_photo, compound=tk.CENTER, cursor="hand2")
        self.receipt_photo_label.grid(row=1, column=1, padx=5, pady=5)
        self.receipt_photo_label.bind("<Button-1>", lambda e: self._handle_photo_click("receipt"))

        left_header_panel = tk.Frame(top_container, bg="#e6edee")
        left_header_panel.pack(side="left", fill="x", expand=True)
        
        title_frame = tk.Frame(left_header_panel, bg="#e6edee"); title_frame.pack(fill="x", pady=10, padx=10)
        self.title_label = tk.Label(title_frame, text="", font=("Arial", 24, "bold"), bg="#e6edee")
        self.title_label.pack(side="left")
        
        # --- NEW SETTINGS BUTTON ---
        settings_btn = tk.Button(title_frame, text="⚙️ Settings", font=styles.FONT_BODY_BOLD, bg="#17a2b8", fg="white", command=self._open_settings_dialog)
        settings_btn.pack(side="left", padx=20)
        
        # --- MOVED: TRANSACTION TYPE (AFFECT CAPITAL) ---
        capital_option_frame = tk.LabelFrame(title_frame, text="Transaction Type", font=styles.FONT_SMALL, bg="#e6edee", bd=2, relief="groove")
        capital_option_frame.pack(side="left", padx=(10, 5))
        tk.Radiobutton(capital_option_frame, text="Affect Capital", variable=self.affect_capital, value=True, bg="#e6edee", font=styles.FONT_BODY).pack(side="left", padx=5)
        tk.Radiobutton(capital_option_frame, text="Not Affect", variable=self.affect_capital, value=False, bg="#e6edee", font=styles.FONT_BODY).pack(side="left", padx=5)
        # ------------------------------------------------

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
        
        # --- MOVED: Copy Button is now safely in the search_frame right next to Edit ---
        tk.Button(search_frame, text="📋 Copy Info (Ctrl+E)", font=("Arial", 10, "bold"), bg="#6c757d", fg="white", command=self._copy_full_info).pack(side="left", padx=10)

        status_frame = tk.Frame(left_header_panel, bg="#e6edee")
        status_frame.pack(fill="x", pady=5, padx=10)
        tk.Label(status_frame, text="Loan Status:", font=("Arial", 12, "bold"), bg="#e6edee").pack(side="left")
        tk.Entry(status_frame, textvariable=self.loan_status, font=("Arial", 12, "bold"), state='readonly', fg="orange red").pack(side="left", padx=5)
        tk.Label(status_frame, text="Closing Date:", font=("Arial", 12, "bold"), bg="#e6edee").pack(side="left", padx=20)
        self.closing_date_entry = DateEntry(status_frame, textvariable=self.closing_date, date_pattern='dd/mm/y', font=("Arial", 12, "bold"), state='disabled')
        self.closing_date_entry.pack(side="left", padx=5)
        # --- NEW: Call & Letter Details Bar Below Loan Status ---
        cl_note_frame = tk.Frame(left_header_panel, bg="#e6edee")
        cl_note_frame.pack(fill="x", pady=(4, 6), padx=10)

        tk.Label(cl_note_frame, text="📞 Call", font=("Arial", 11, "bold"), bg="#e6edee", fg="#2c3e50").pack(side="left")
        self.call_detail_label = tk.Label(
            cl_note_frame, textvariable=self.call_detail_var,
            font=("Arial", 11, "bold"), bg="#ffffff", fg="#6c757d",
            padx=10, pady=3, relief="groove", bd=1
        )
        self.call_detail_label.pack(side="left", padx=(5, 20))

        tk.Label(cl_note_frame, text="✉ Letter", font=("Arial", 11, "bold"), bg="#e6edee", fg="#2c3e50").pack(side="left")
        self.letter_detail_label = tk.Label(
            cl_note_frame, textvariable=self.letter_detail_var,
            font=("Arial", 11, "bold"), bg="#ffffff", fg="#6c757d",
            padx=10, pady=3, relief="groove", bd=1
        )
        self.letter_detail_label.pack(side="left", padx=5)
        
        
        cust_frame = tk.LabelFrame(scrollable_frame, text="Customer Information", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        cust_frame.pack(fill="x", pady=10, padx=20)
        cust_frame.columnconfigure(1, weight=1, uniform="group1"); cust_frame.columnconfigure(3, weight=1, uniform="group1")
        self.customer_widgets = []

        tk.Label(cust_frame, text="Loan Date:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        loan_date_entry = tk.Entry(cust_frame, textvariable=self.loan_date, font=("Arial", 12), state='readonly'); loan_date_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Due Date:", font=("Arial", 12, "bold"), bg="#f5f5f5").grid(row=0, column=2, sticky="w", padx=5, pady=2)
        due_date_entry = tk.Entry(cust_frame, textvariable=self.due_date, font=("Arial", 12), state='readonly'); due_date_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Name:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        name_entry = tk.Entry(cust_frame, textvariable=self.name, font=("Arial", 12), state='readonly'); name_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Father's Name:", font=("Arial", 12), bg="#f5f5f5").grid(row=1, column=2, sticky="w", padx=5, pady=2)
        fname_entry = tk.Entry(cust_frame, textvariable=self.father_name, font=("Arial", 12), state='readonly'); fname_entry.grid(row=1, column=3, sticky="ew", padx=5, pady=2)
        
        tk.Label(cust_frame, text="Address:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=0, sticky="nw", padx=5, pady=2)
        address_frame = tk.Frame(cust_frame); address_frame.grid(row=2, column=1, rowspan=3, sticky="nsew", padx=5, pady=2)
        address_scrollbar = ttk.Scrollbar(address_frame)
        self.address_text = tk.Text(address_frame, font=("Arial", 12), height=5, state='disabled', yscrollcommand=address_scrollbar.set, relief='flat')
        address_scrollbar.config(command=self.address_text.yview); address_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.address_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.address_text.bind("<Double-1>", lambda e: self._show_full_text_view(self.address_text.get('1.0', 'end'), "Full Address View"))

        tk.Label(cust_frame, text="Notes:", font=("Arial", 12), bg="#f5f5f5").grid(row=2, column=2, sticky="nw", padx=5, pady=2)
        notes_frame = tk.Frame(cust_frame); notes_frame.grid(row=2, column=3, rowspan=3, sticky="nsew", padx=5, pady=2)
        notes_scrollbar = ttk.Scrollbar(notes_frame)
        self.notes_text = tk.Text(notes_frame, font=("Arial", 12), height=5, state='disabled', yscrollcommand=notes_scrollbar.set, relief='flat')
        notes_scrollbar.config(command=self.notes_text.yview); notes_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.notes_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.notes_text.bind("<Double-1>", lambda e: self._show_full_text_view(self.notes_text.get('1.0', 'end'), "Full Notes View"))

        tk.Label(cust_frame, text="Phone:", font=("Arial", 12), bg="#f5f5f5").grid(row=5, column=0, sticky="w", padx=5, pady=2)
        phone_entry = tk.Entry(cust_frame, textvariable=self.phone, font=("Arial", 12), state='readonly'); phone_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Aadhaar:", font=("Arial", 12), bg="#f5f5f5").grid(row=5, column=2, sticky="w", padx=5, pady=2)
        aadhaar_entry = tk.Entry(cust_frame, textvariable=self.aadhaar, font=("Arial", 12), state='readonly'); aadhaar_entry.grid(row=5, column=3, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Post:", font=("Arial", 12), bg="#f5f5f5").grid(row=6, column=0, sticky="w", padx=5, pady=2)
        post_entry = tk.Entry(cust_frame, textvariable=self.post, font=("Arial", 12), state='readonly'); post_entry.grid(row=6, column=1, sticky="ew", padx=5, pady=2)
        tk.Label(cust_frame, text="Pincode:", font=("Arial", 12), bg="#f5f5f5").grid(row=6, column=2, sticky="w", padx=5, pady=2)
        pincode_entry = tk.Entry(cust_frame, textvariable=self.pincode, font=("Arial", 12), state='readonly'); pincode_entry.grid(row=6, column=3, sticky="ew", padx=5, pady=2)

        tk.Label(cust_frame, text="Remarks:", font=("Arial", 12), bg="#f5f5f5").grid(row=7, column=0, sticky="nw", padx=5, pady=2)
        remarks_frame = tk.Frame(cust_frame)
        remarks_frame.grid(row=7, column=1, rowspan=2, sticky="nsew", padx=5, pady=2)
        remarks_scrollbar = ttk.Scrollbar(remarks_frame)
        self.remarks_text = tk.Text(remarks_frame, font=("Arial", 12), height=4, state='disabled', yscrollcommand=remarks_scrollbar.set, relief='flat')
        remarks_scrollbar.config(command=self.remarks_text.yview)
        remarks_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.remarks_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.remarks_text.bind("<Double-1>", lambda e: self._show_full_text_view(self.remarks_text.get('1.0', 'end'), "Full Remarks View"))

        tk.Label(cust_frame, text="Temp Loan Detail:", font=("Arial", 12), bg="#f5f5f5").grid(row=7, column=2, sticky="nw", padx=5, pady=2)
        temp_loan_frame = tk.Frame(cust_frame)
        temp_loan_frame.grid(row=7, column=3, rowspan=2, sticky="nsew", padx=5, pady=2)
        temp_loan_scrollbar = ttk.Scrollbar(temp_loan_frame)
        self.temp_loan_text = tk.Text(temp_loan_frame, font=("Arial", 12), height=4, state='disabled', yscrollcommand=temp_loan_scrollbar.set, relief='flat')
        temp_loan_scrollbar.config(command=self.temp_loan_text.yview)
        temp_loan_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.temp_loan_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.temp_loan_text.bind("<Double-1>", lambda e: self._show_full_text_view(self.temp_loan_text.get('1.0', 'end'), "Full Temp Loan Details View"))

        self.manage_remarks_button = tk.Button(cust_frame, text="Manage & Add Remarks", font=styles.FONT_SMALL, command=self._open_remarks_manager)
        self.manage_remarks_button.grid(row=9, column=1, sticky="w", padx=5)
        
        self.customer_widgets.extend([loan_date_entry, due_date_entry, name_entry, fname_entry, phone_entry, pincode_entry, post_entry, aadhaar_entry, self.address_text, self.notes_text, self.remarks_text, self.temp_loan_text])
        
        self.items_frame = tk.LabelFrame(scrollable_frame, text="Items Information", font=("Arial", 12, "bold"), bg="#f5f5f5", padx=10, pady=10)
        self.items_frame.pack(fill="x", pady=10, padx=20)
        items_tree_frame = tk.Frame(self.items_frame)
        items_tree_frame.pack(fill="both", expand=True)
        self.items_tree = ttk.Treeview(items_tree_frame, columns=("Item", "Purity", "Qty", "Weight"), show="headings", height=3)
        items_y_scrollbar = ttk.Scrollbar(items_tree_frame, orient="vertical", command=self.items_tree.yview)
        self.items_tree.configure(yscrollcommand=items_y_scrollbar.set)
        self.items_tree.pack(side="left", fill="both", expand=True)
        items_y_scrollbar.pack(side="right", fill="y")
        self.items_tree.heading("Item", text="Item"); self.items_tree.column("Item", width=300)
        self.items_tree.heading("Purity", text="Purity"); self.items_tree.column("Purity", width=100)
        self.items_tree.heading("Qty", text="Qty"); self.items_tree.column("Qty", width=80)
        self.items_tree.heading("Weight", text="Weight (g)"); self.items_tree.column("Weight", width=100)
        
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

        calc_frame = tk.LabelFrame(scrollable_frame, text="Closing Calculation", font=("Arial", 12, "bold"), bg="#f0faff", padx=10, pady=10)
        calc_frame.pack(fill="x", pady=10, padx=20)
        for i in [1, 3]: calc_frame.columnconfigure(i, weight=1)
        tk.Label(calc_frame, text="Value Amount:", font=("Arial", 12), bg="#f0faff").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.value_amount, font=("Arial", 12), state="readonly").grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Original Amount:", font=("Arial", 12), bg="#f0faff").grid(row=0, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.original_amount, font=("Arial", 12), state="readonly").grid(row=0, column=3, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Total Month:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.total_month_display, font=("Arial", 12, "bold"), state="readonly", fg="blue").grid(row=1, column=1, sticky="ew", padx=5, pady=3)
        
        tk.Label(calc_frame, text="Present Amount:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=1, column=2, sticky="w", padx=5, pady=3)
        tk.Entry(calc_frame, textvariable=self.present_amount, font=("Arial", 12, "bold"), state="readonly", readonlybackground=styles.COLOR_HIGHLIGHT_BG, fg=styles.COLOR_ACCENT_BLUE, relief="solid", bd=1).grid(row=1, column=3, sticky="ew", padx=5, pady=3)

        separator = ttk.Separator(calc_frame, orient='horizontal'); separator.grid(row=2, column=0, columnspan=4, sticky='ew', pady=10)
        
        self.interest_entry = tk.Entry(calc_frame, textvariable=self.close_total_interest, font=("Arial", 12, "bold"), fg="red")
        self.extra_amount_entry = tk.Entry(calc_frame, textvariable=self.extra_closing_amount, font=("Arial", 12, "bold"))
        self.payment_lf = tk.LabelFrame(calc_frame, text="Payment Type", font=("Arial", 10, "bold"), bg="#f0faff", bd=2, relief="groove")
        self.gpay_amount_entry = tk.Entry(calc_frame, textvariable=self.close_gpay_amount, font=("Arial", 12, "bold"))
        self.cash_amount_display_entry = tk.Entry(calc_frame, textvariable=self.close_cash_amount_display, font=("Arial", 12, "bold"), state="readonly")
        
        self.interest_label_var = tk.StringVar(value="Total Interest Amount:")
        tk.Label(calc_frame, textvariable=self.interest_label_var, font=("Arial", 12, "bold"), bg="#f0faff", fg="red").grid(row=3, column=0, sticky="w", padx=5, pady=3)
        self.interest_entry.grid(row=3, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Extra Closing Amount:", font=("Arial", 12, "bold"), bg="#f0faff").grid(row=3, column=2, sticky="w", padx=5, pady=3)
        self.extra_amount_entry.grid(row=3, column=3, sticky="ew", padx=5, pady=3)
        
        self.payment_lf.grid(row=4, column=0, columnspan=4, sticky="ew", padx=5, pady=8)
        self.cash_payment_button = tk.Radiobutton(self.payment_lf, text="Cash", variable=self.close_payment_type, value="Cash", indicatoron=0, font=styles.FONT_BODY_BOLD, width=10)
        self.cash_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)
        self.gpay_payment_button = tk.Radiobutton(self.payment_lf, text="GPay", variable=self.close_payment_type, value="GPay", indicatoron=0, font=styles.FONT_BODY_BOLD, width=10)
        self.gpay_payment_button.pack(side="left", padx=5, pady=5, expand=True, fill='x', ipady=5)
        
        tk.Label(calc_frame, text="GPay Amount (₹):", font=("Arial", 12), bg="#f0faff").grid(row=5, column=0, sticky="w", padx=5, pady=3)
        self.gpay_amount_entry.grid(row=5, column=1, sticky="ew", padx=5, pady=3)
        tk.Label(calc_frame, text="Cash Amount (₹):", font=("Arial", 12), bg="#f0faff").grid(row=5, column=2, sticky="w", padx=5, pady=3)
        self.cash_amount_display_entry.grid(row=5, column=3, sticky="ew", padx=5, pady=3)
        separator2 = ttk.Separator(calc_frame, orient='horizontal'); separator2.grid(row=6, column=0, columnspan=4, sticky='ew', pady=10)
        
        # --- HIGHLIGHTED UNIQUE CARD FOR TOTAL IN AMOUNT ---
        total_in_card = tk.Frame(
            calc_frame,
            bg="#d1e7dd",
            highlightbackground="#198754",
            highlightthickness=2,
            padx=10,
            pady=6
        )
        total_in_card.grid(row=7, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
        total_in_card.columnconfigure(1, weight=1)

        tk.Label(
            total_in_card,
            text="💰 TOTAL IN AMOUNT (₹):",
            font=("Arial", 13, "bold"),
            bg="#d1e7dd",
            fg="#0f5132"
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))

        self.total_in_amount_entry = tk.Entry(
            total_in_card,
            textvariable=self.close_total_in_amount,
            font=("Arial", 18, "bold"),
            fg="#0f5132",
            bg="#ffffff",
            readonlybackground="#ffffff",
            relief="solid",
            bd=2,
            justify="right",
            state="readonly"
        )
        self.total_in_amount_entry.grid(row=0, column=1, sticky="ew", ipady=2)

        tk.Label(calc_frame, text="Sale Amount:", font=("Arial", 14, "bold"), bg="#f0faff", fg="#DAA520").grid(row=7, column=2, sticky="w", padx=5, pady=3)
        self.sale_amount_entry = tk.Entry(calc_frame, textvariable=self.sale_amount, font=("Arial", 14, "bold"), fg="#DAA520")
        self.sale_amount_entry.grid(row=7, column=3, sticky="ew", padx=5, pady=3)

        # --- NEW: Card Status Checkboxes placed below Total IN Amount (row 8, cols 0 & 1) ---
        card_status_frame = tk.Frame(calc_frame, bg="#f0faff")
        card_status_frame.grid(row=8, column=0, columnspan=2, sticky="w", padx=5, pady=3)

        self.card_checkbox = tk.Checkbutton(
            card_status_frame, 
            text="Card Given", 
            variable=self.card_given, 
            font=("Arial", 11, "bold"), 
            bg="#f0faff",
            fg="#6c757d", # Grayed out to show it's read-only
            state="disabled", # READ-ONLY! Cannot change on Close Page
            disabledforeground="#6c757d"
        )
        self.card_checkbox.pack(side="left", padx=(0, 10))

        self.card_lost_checkbox = tk.Checkbutton(
            card_status_frame, 
            text="Card Lost", 
            variable=self.card_lost, 
            font=("Arial", 11, "bold"), 
            bg="#f0faff",
            fg="#dc3545", # Red color for attention
            selectcolor="white",
            cursor="hand2"
        )
        self.card_lost_checkbox.pack(side="left", padx=(0, 10))

        self.lost_bond_checkbox = tk.Checkbutton(
            card_status_frame, 
            text="Lost Bond Attached", 
            variable=self.lost_bond_attached, 
            font=("Arial", 11, "bold"), 
            bg="#f0faff",
            fg="#28a745", # Green color for document attached
            selectcolor="white",
            cursor="hand2"
        )
        self.lost_bond_checkbox.pack(side="left")

        # --- NEW: "PL" -> Print Lost Bond Button ---
        self.print_lost_bond_btn = tk.Button(
            card_status_frame,
            text="🖨️ PL",
            font=("Arial", 10, "bold"),
            bg="#6f42c1",
            fg="white",
            activebackground="#59339d",
            activeforeground="white",
            relief="raised",
            bd=2,
            padx=8,
            pady=1,
            cursor="hand2",
            command=self._open_print_lost_bond_preview
        )
        self.print_lost_bond_btn.pack(side="left", padx=(10, 0))

        tk.Label(calc_frame, text="Sale Pay Mode:", font=("Arial", 10, "bold"), bg="#f0faff").grid(row=8, column=2, sticky="w", padx=5, pady=3)
        self.sale_mode_cb = ttk.Combobox(calc_frame, textvariable=self.sale_payment_mode_var, values=["Cash", "GPay"], state="readonly", width=10)
        self.sale_mode_cb.grid(row=8, column=3, sticky="w", padx=5, pady=3)

        tk.Label(calc_frame, text="Sale GPay Amt:", font=("Arial", 10), bg="#f0faff").grid(row=9, column=0, sticky="e", padx=5)
        self.sale_gpay_entry = tk.Entry(calc_frame, textvariable=self.sale_gpay_amount, font=("Arial", 10), width=10, state="disabled")
        self.sale_gpay_entry.grid(row=9, column=1, sticky="w", padx=5)

        tk.Label(calc_frame, text="Sale Cash Amt:", font=("Arial", 10), bg="#f0faff").grid(row=9, column=2, sticky="e", padx=5)
        tk.Entry(calc_frame, textvariable=self.sale_cash_amount_display, font=("Arial", 10, "bold"), state="readonly", width=12).grid(row=9, column=3, sticky="w", padx=5)
        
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

        final_btn_frame = tk.Frame(scrollable_frame, bg="#e6edee")
        final_btn_frame.pack(pady=20)
        
            # 1. NEW: Remark Box Container (Left Side)
        remarks_side_frame = tk.Frame(final_btn_frame, bg="#e6edee")
        remarks_side_frame.pack(side="left", padx=(20, 10))

        tk.Label(remarks_side_frame, text="Closing Remarks (Double-Click to Expand):", 
                 font=("Arial", 10, "bold"), bg="#e6edee").pack(anchor="w")

        # This is the box that stays near the button
        self.closing_remarks_input = tk.Text(remarks_side_frame, height=3, width=45, font=("Arial", 11))
        self.closing_remarks_input.pack(side="left", pady=5)

        # Bind double-click to open separately
        self.closing_remarks_input.bind("<Double-1>", self._open_remarks_popup)

        # 2. Existing Buttons (Right Side of the remarks)
        self.close_loan_button = tk.Button(final_btn_frame, text="CLOSE LOAN (Ctrl+Z)", 
                                           font=("Arial", 14, "bold"), bg="red", fg="white", 
                                           command=self._close_loan, width=20)
        self.close_loan_button.pack(side="left", padx=10, ipady=5)

        self.sell_items_button = tk.Button(final_btn_frame, text="SELL ITEMS", 
                                           font=("Arial", 14, "bold"), bg="purple", fg="white", 
                                           command=self._sell_items, width=15, state="disabled")
        self.sell_items_button.pack(side="left", padx=10, ipady=5)

        self.reset_close_button = tk.Button(final_btn_frame, text="RESET CLOSE", font=("Arial", 14, "bold"), bg="orange", fg="black", command=self._reset_closed_loan, width=15)
        self.reset_sale_button = tk.Button(final_btn_frame, text="RESET SALE", font=("Arial", 14, "bold"), bg="#ff6b6b", fg="white", command=self._reset_sale, width=15)

    def _open_print_lost_bond_preview(self):
        """
        Opens the exact Bond Layout from Master Settings (BondLayoutEditor) populated
        with the current customer's loan data. Any text added or moved in this preview
        is strictly temporary for this print only and never overwrites the saved
        Master Settings Bond layout.
        """
        if not self.db_data:
            messagebox.showwarning(
                "No Loan Loaded",
                "Please search and load a loan first before clicking PL.",
                parent=self
            )
            return

        from pages.settings_page import BondLayoutEditor

        # Build loan_context with all customer & ornament details from the loaded loan
        try:
            raw_items = self.db_data.get("items", "[]")
            items_list = json.loads(raw_items if raw_items else "[]")
        except Exception:
            items_list = []

        loan_context = {
            "form_no": self.db_data.get("form_no") or self.search_form_no.get().strip(),
            "loan_date": self.loan_date.get() or self.db_data.get("loan_date", ""),
            "due_date": self.due_date.get() or self.db_data.get("due_date", ""),
            "closing_date": self.closing_date.get() or datetime.date.today().strftime("%d/%m/%Y"),
            "total_weight": self.total_weight.get() or self.db_data.get("total_weight", "0.000"),
            "loan_type": self.loan_type.get(),
            "name": self.name.get() or self.db_data.get("name", ""),
            "father_name": self.father_name.get() or self.db_data.get("father_name", ""),
            "address": self.address_text.get("1.0", "end-1c").strip(),
            "post": self.post.get() or self.db_data.get("post", ""),
            "pincode": self.pincode.get() or self.db_data.get("pincode", ""),
            "phone": self.phone.get() or self.db_data.get("phone", ""),
            "aadhaar": self.aadhaar.get() or self.db_data.get("aadhaar", ""),
            "items": items_list
        }

        preview_win = tk.Toplevel(self)
        preview_win.title(f"Lost Bond Print Preview — {loan_context['form_no']} ({loan_context['name']})")
        preview_win.geometry("1300x840")
        preview_win.minsize(950, 650)
        preview_win.resizable(True, True)
        preview_win.grab_set()
        preview_win.configure(bg="#e6edee")

        def on_bond_printed():
            # Automatically tick Card Lost & Lost Bond Attached when printed
            self.card_lost.set(True)
            self.lost_bond_attached.set(True)

        editor = BondLayoutEditor(
            preview_win,
            loan_context=loan_context,
            is_preview_dialog=True,
            on_print_success=on_bond_printed
        )
        editor.pack(fill="both", expand=True)

        # Bind Ctrl+P to print directly from the preview window
        preview_win.bind("<Control-p>", editor.print_bond_now)
        preview_win.bind("<Control-P>", editor.print_bond_now)

    def _copy_full_info(self, event=None):
        """Copies customer details and items to memory. Safely ignores if user is actively cutting text."""
        # Allow native Cut if typing in an Entry or Text widget and text is selected
        if event:
            widget = self.focus_get()
            if isinstance(widget, (tk.Entry, ttk.Entry, tk.Text)):
                try:
                    if hasattr(widget, 'select_present') and widget.select_present():
                        return # Let the native Cut event happen
                    elif hasattr(widget, 'tag_ranges') and widget.tag_ranges("sel"):
                        return # Let the native Cut event happen
                except Exception:
                    pass

        if not self.db_data:
            if event is None: # Only show warning if clicked manually with mouse
                messagebox.showwarning("Error", "No loan loaded to copy.", parent=self)
            return "break"
        
        import pages.loan_entry_page as lep
        import json
        import copy
        
        try:
            items_list = json.loads(self.db_data.get('items', '[]') or '[]')
        except Exception:
            items_list = []

        lep.GLOBAL_DRAFT_MEMORY = {
            "name": self.name.get(),
            "father_name": self.father_name.get(),
            "address": self.address_text.get("1.0", "end-1c"),
            "district": self.db_data.get('District', 'திருச்சிராப்பள்ளி'),
            "state": self.db_data.get('StateName', ''),
            "post": self.post.get(),
            "pincode": self.pincode.get(),
            "phone": self.phone.get(),
            "aadhaar": self.aadhaar.get(),
            "items": copy.deepcopy(items_list)
        }
        messagebox.showinfo("Copied", "Customer details and ALL items copied!\n\nOpen any Loan Entry page and click 'Paste Info'.", parent=self)
        return "break"

    def _open_remarks_popup(self, event=None):
        """Opens a separate window to edit remarks more easily."""
        popup = tk.Toplevel(self)
        popup.title("Expansion: Closing Remarks")
        popup.geometry("600x400")
        popup.transient(self)
        popup.grab_set()

        lbl = tk.Label(popup, text="Type your detailed remarks below:", font=("Arial", 11, "bold"))
        lbl.pack(pady=10)

        # Larger text area
        big_text = tk.Text(popup, font=("Arial", 12), wrap="word")
        big_text.pack(fill="both", expand=True, padx=20, pady=10)

        # Sync content from the main page box
        big_text.insert("1.0", self.closing_remarks_input.get("1.0", "end-1c"))

        def sync_and_close():
            # When closing this window, send data back to the main box
            new_content = big_text.get("1.0", "end-1c")
            self.closing_remarks_input.delete("1.0", "end")
            self.closing_remarks_input.insert("1.0", new_content)
            popup.destroy()
            btn = tk.Button(popup, text="Save & Return", bg="#28a745", fg="white", 
                        font=("Arial", 11, "bold"), command=sync_and_close)
            btn.pack(pady=15)

    def _open_settings_dialog(self):
        settings_win = tk.Toplevel(self)
        settings_win.title("Closing Settings")
        settings_win.geometry("620x480")
        settings_win.transient(self)
        settings_win.grab_set()

        tk.Label(
            settings_win,
            text="ℹ️ Interest Rates are Read-Only here. You can update the Letter Extra Charge below anytime!",
            fg="blue", font=("Arial", 10, "italic")
        ).pack(pady=5)

        notebook = ttk.Notebook(settings_win)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        gold_frame = ttk.Frame(notebook)
        silver_frame = ttk.Frame(notebook)
        general_frame = ttk.Frame(notebook)
        history_frame = ttk.Frame(notebook)

        notebook.add(gold_frame, text="🪙 Gold Rates")
        notebook.add(silver_frame, text="🥈 Silver Rates")
        notebook.add(general_frame, text="⚙️ Rules & Letter Charge")
        notebook.add(history_frame, text="🕰️ History")

        pfx = "regular"
        if getattr(self, 'table_name', None) in ["BigLoanGold", "BigLoanSilver", "big_loan_gold", "big_loan_silver"]:
            pfx = "big"
        elif getattr(self, 'table_name', None) in ["BoxLoanGold", "BoxLoanSilver", "box_loan_gold", "box_loan_silver"]:
            pfx = "box"

        self._load_loan_settings()

        def get_setting(key, fallback):
            val = self.loan_settings.get(f"{pfx}_{key}")
            if val is None:
                val = self.loan_settings.get(key)
            return val if val is not None else fallback

        g_n_var = tk.DoubleVar(value=get_setting("close_gold_normal_rate", 1.75))
        g_p_var = tk.DoubleVar(value=get_setting("close_gold_penalty_rate", 2.0))
        s_n_var = tk.DoubleVar(value=get_setting("close_silver_normal_rate", 3.0))
        s_p_var = tk.DoubleVar(value=get_setting("close_silver_penalty_rate", 3.5))
        thresh_var = tk.IntVar(value=get_setting("close_penalty_threshold_months", 18))
        letter_extra_var = tk.IntVar(value=int(float(get_setting("close_letter_extra_amount", 0) or 0)))

        def create_readonly_field(parent, label, var, row):
            tk.Label(parent, text=label, font=("Arial", 11)).grid(row=row, column=0, sticky="w", pady=15, padx=15)
            tk.Entry(parent, textvariable=var, font=("Arial", 11, "bold"), width=15, state="readonly").grid(row=row, column=1, pady=15, padx=15)

        create_readonly_field(gold_frame, "Normal Interest Rate (%):", g_n_var, 0)
        create_readonly_field(gold_frame, "Penalty/Overdue Rate (%):", g_p_var, 1)
        create_readonly_field(silver_frame, "Normal Interest Rate (%):", s_n_var, 0)
        create_readonly_field(silver_frame, "Penalty/Overdue Rate (%):", s_p_var, 1)
        create_readonly_field(general_frame, "Penalty Threshold (Months):", thresh_var, 0)

        # --- Editable Letter Sent Extra Closing Charge ---
        tk.Label(general_frame, text="Letter Sent Extra Amount (₹):", font=("Arial", 11, "bold"), fg="#b30000").grid(row=1, column=0, sticky="w", pady=15, padx=15)
        letter_entry = tk.Entry(general_frame, textvariable=letter_extra_var, font=("Arial", 12, "bold"), width=15, bg="#fff9c4")
        letter_entry.grid(row=1, column=1, pady=15, padx=15)

        def save_letter_extra_charge():
            try:
                amt_val = int(float(letter_extra_var.get() or 0))
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter a valid number for Letter Extra Amount.", parent=settings_win)
                return

            self.loan_settings["close_letter_extra_amount"] = amt_val
            for p in ["regular", "big", "box"]:
                self.loan_settings[f"{p}_close_letter_extra_amount"] = amt_val

            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cursor = conn.cursor()
                    cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                    cursor.execute(
                        "INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)",
                        ("loan_close_settings", json.dumps(self.loan_settings))
                    )
                    conn.commit()
                messagebox.showinfo("Saved", f"Letter Sent Extra Amount updated to ₹ {amt_val}!", parent=settings_win)
                if self.db_data and self.loan_status.get() not in ['Closed', 'Sold']:
                    self._populate_form()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save setting: {e}", parent=settings_win)

        tk.Button(
            general_frame, text="💾 Update Letter Extra Amount",
            font=("Arial", 10, "bold"), bg="#28a745", fg="white",
            padx=12, pady=5, command=save_letter_extra_charge
        ).grid(row=2, column=0, columnspan=2, pady=10)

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
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT effective_date, close_settings FROM settings_history ORDER BY effective_date DESC")
                for row in cursor.fetchall():
                    eff_date = row[0]
                    try:
                        disp_date = datetime.datetime.strptime(eff_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except Exception:
                        disp_date = eff_date
                    st = json.loads(row[1]) if row[1] else {}
                    
                    def get_hist(key, fallback='-'):
                        val = st.get(f"{pfx}_{key}")
                        if val is None and pfx == "regular":
                            val = st.get(key)
                        return val if val is not None else fallback

                    g_str = f"{get_hist('close_gold_normal_rate')}% / {get_hist('close_gold_penalty_rate')}%"
                    s_str = f"{get_hist('close_silver_normal_rate')}% / {get_hist('close_silver_penalty_rate')}%"
                    tree.insert("", "end", values=(disp_date, g_str, s_str))
        except Exception:
            pass

        btn_frame = tk.Frame(settings_win)
        btn_frame.pack(fill="x", pady=10)
        tk.Button(btn_frame, text="Close Window", font=("Arial", 12, "bold"), bg="gray", fg="white", command=settings_win.destroy, width=20, pady=5).pack()

    def _reset_sale(self):
        if not self.db_data or self.loan_status.get() != 'Sold':
            messagebox.showerror("Error", "A loan closed via sale (status 'Sold') must be loaded.")
            return
        
        if not messagebox.askyesno("Confirm Sale Reset", "Are you sure you want to reset this item sale?\n\nThis will reverse all capital transactions (Crediting back the Sale Cost) and set the loan to ACTIVE. This cannot be undone."):
            return

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                form_no = self.db_data['form_no']
                cust_name = self.db_data.get('name', '') 
                closing_details = json.loads(self.db_data.get('ClosingPaymentDetails', '{}') or '{}')
                
                loan_payment_type = closing_details.get('paymentType', 'Cash')
                total_in_amount = float(closing_details.get('totalReceived', 0.0))
                
                sale_gpay_amt = float(closing_details.get('saleGpayAmount', 0.0))
                sale_cash_amt = float(closing_details.get('saleCashAmount', 0.0))
                
                if sale_gpay_amt == 0 and sale_cash_amt == 0:
                    sale_amount = self.db_data.get('sale_amount', 0.0)
                    sale_cash_amt = sale_amount 

                if sale_gpay_amt > 0:
                    self._log_gpay_capital_transaction(conn, 'Credit', sale_gpay_amt, f"REVERSAL for Item Sale (GPay): {cust_name} - {form_no}")
                
                if sale_cash_amt > 0:
                    self._log_capital_transaction(conn, 'Credit', sale_cash_amt, f"REVERSAL for Item Sale (Cash): {cust_name} - {form_no}")

                if loan_payment_type == 'GPay':
                    self._log_gpay_capital_transaction(conn, 'Credit', total_in_amount, f"REVERSAL for Sale Reversal (Debit): {cust_name} - {form_no}")
                    self._log_gpay_capital_transaction(conn, 'Debit', total_in_amount, f"REVERSAL for Sale Close (Credit Back): {cust_name} - {form_no}")
                else:
                    self._log_capital_transaction(conn, 'Credit', total_in_amount, f"REVERSAL for Sale Reversal (Debit): {cust_name} - {form_no}")
                    self._log_capital_transaction(conn, 'Debit', total_in_amount, f"REVERSAL for Sale Close (Credit Back): {cust_name} - {form_no}")

                sql = f"""UPDATE {self.table_name} SET 
                                status = 'Active', closing_date = NULL, close_total_interest = NULL,
                                close_total_in_amount = NULL, extra_closing_amount = NULL, 
                                ClosingPaymentDetails = NULL, ClosingCusPhoto = NULL, 
                                ReceiptPhoto = NULL, sale_amount = NULL, updated_at = ?
                          WHERE id = ?"""
                params = (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.db_data['id'])
                conn.execute(sql, params)

            self._update_csv_record()
            messagebox.showinfo("Success", "Item sale has been reset. The loan is now Active.")
            self._fetch_loan_data() 

        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to reset sale: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()

    def _on_sale_amount_change(self, *args):
        try:
            amount = self.sale_amount.get()
            if amount > 0:
                self.sell_items_button.config(state="normal")
            else:
                self.sell_items_button.config(state="disabled")
        except tk.TclError:
            self.sell_items_button.config(state="disabled")

    def _sell_items(self):
        """Processes the sale of loan items, updating status to 'Sold' and saving remarks."""
        # 1. Validation: Ensure a valid loan is loaded and is currently Active or OverDue
        if not self.db_data or self.loan_status.get() not in ['Active', 'OverDue']:
            messagebox.showerror("Error", "An active or overdue loan must be loaded.")
            return

        try:
            # Retrieve financial values from the UI variables[cite: 4]
            sale_amount = self.sale_amount.get()
            total_in_amount = self.close_total_in_amount.get()
            sale_gpay = self.sale_gpay_amount.get()
            sale_cash = sale_amount - sale_gpay
            
            if sale_amount <= 0:
                messagebox.showerror("Error", "Sale Amount must be greater than 0.")
                return
        except tk.TclError:
            messagebox.showerror("Error", "Invalid Sale or Total Amount.")
            return

        # 2. Confirmation[cite: 4]
        loan_payment_mode = self.close_payment_type.get()
        if not messagebox.askyesno("Confirm Sale & Close", 
                                   f"Mark loan as SOLD for ₹{sale_amount:,.2f}?\n"
                                   "This will close the loan and save your remarks."):
            return

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()
                form_no = self.db_data['form_no']
                cust_name = self.db_data.get('name', '')

                # 3. Capture Remarks from the NEW closing_remarks_input widget[cite: 4]
                remarks_text = self.closing_remarks_input.get("1.0", "end-1c").strip()
                closing_date = datetime.date.today().strftime("%d/%m/%Y")

                # 4. Prepare metadata for the ClosingPaymentDetails column[cite: 4]
                closing_details = json.dumps({
                    "date": closing_date, 
                    "paymentType": loan_payment_mode,
                    "salePaymentType": self.sale_payment_mode_var.get(),
                    "saleGpayAmount": sale_gpay,
                    "saleCashAmount": sale_cash,
                    "gpayAmount": self.close_gpay_amount.get(), 
                    "cashAmount": total_in_amount - self.close_gpay_amount.get(),
                    "totalReceived": total_in_amount, 
                    "sold_item": True, 
                    "sale_amount": sale_amount
                })

                # 5. Capital Logging Logic[cite: 4]
                loan_cash = total_in_amount - self.close_gpay_amount.get()
                loan_gpay = self.close_gpay_amount.get()
                
                # Log the closure of the original loan debt
                if loan_cash > 0: self._log_capital_transaction(conn, 'Credit', loan_cash, f"Loan Closed (for Sale): {cust_name} - {form_no}")
                if loan_gpay > 0: self._log_gpay_capital_transaction(conn, 'Credit', loan_gpay, f"Loan Closed (for Sale): {cust_name} - {form_no}")
                
                # Log the reversal and the final sale debit
                if loan_cash > 0: self._log_capital_transaction(conn, 'Debit', loan_cash, f"Item Sale Reversal: {cust_name} - {form_no}")
                if loan_gpay > 0: self._log_gpay_capital_transaction(conn, 'Debit', loan_gpay, f"Item Sale Reversal: {cust_name} - {form_no}")

                if sale_gpay > 0:
                    self._log_gpay_capital_transaction(conn, 'Debit', sale_gpay, f"Item Sale (GPay): {cust_name} - {form_no}")
                if sale_cash > 0:
                    self._log_capital_transaction(conn, 'Debit', sale_cash, f"Item Sale (Cash): {cust_name} - {form_no}")

                # 6. Execute the Update Query including remarks, sale_amount, card_given, card_lost, lost_bond_attached
                sql = f"""UPDATE {self.table_name} SET
                        status = ?, closing_date = ?, close_total_interest = ?,
                        close_total_in_amount = ?, extra_closing_amount = ?,
                        updated_at = ?, ClosingPaymentDetails = ?, ClosingCusPhoto = ?,
                        ReceiptPhoto = ?, remarks = ?, sale_amount = ?, card_given = ?, card_lost = ?, lost_bond_attached = ?
                      WHERE id = ?"""
                
                params = (
                    'Sold',
                    closing_date, self.close_total_interest.get(),
                    total_in_amount, self.extra_closing_amount.get(),
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    closing_details, self.closing_customer_photo_data,
                    self.receipt_photo_data, remarks_text, sale_amount, 
                    1 if self.card_given.get() else 0, 
                    1 if self.card_lost.get() else 0, 
                    1 if self.lost_bond_attached.get() else 0, 
                    self.db_data['id']
                )
                cursor.execute(sql, params)

                # 7. Log interest to the interest_log table[cite: 4]
                interest_amount = self.close_total_interest.get()
                if interest_amount > 0:
                    cursor.execute("INSERT INTO interest_log (log_date, log_time, related_form_no, source, amount) VALUES (?, ?, ?, ?, ?)",
                                   (closing_date, datetime.datetime.now().strftime("%H:%M:%S"), form_no, "Item Sale", interest_amount))

            # Update the physical CSV backup and refresh UI[cite: 4]
            self._update_csv_record()
            messagebox.showinfo("Success", "Loan processed as Sold and remarks saved.")
            self._fetch_loan_data()
        except Exception as e:
            messagebox.showerror("Database Error", f"An error occurred: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()

    def _on_affect_capital_change(self, *args):
        if self.affect_capital.get():
            self.closing_date.set(datetime.date.today().strftime("%d/%m/%Y"))
            self.closing_date_entry.config(state="disabled")
            self.total_in_amount_entry.config(state="readonly")
            self.interest_entry.config(state="normal")
            self.extra_amount_entry.config(state="normal")
            self.gpay_amount_entry.config(state="normal")
            self.cash_payment_button.config(state="normal")
            self.gpay_payment_button.config(state="normal")
            self._update_closing_payment_fields()
            self._calculate_closing_amounts()
        else:
            self.closing_date_entry.config(state="normal")
            self.total_in_amount_entry.config(state="normal")
            self.interest_entry.config(state="disabled")
            self.extra_amount_entry.config(state="disabled")
            self.gpay_amount_entry.config(state="disabled")
            self.cash_payment_button.config(state="disabled")
            self.gpay_payment_button.config(state="disabled")
            self.close_total_interest.set(0)
            self.extra_closing_amount.set(0)
            self.close_gpay_amount.set(0)

    def _set_loan_type(self, loan_type_str):
        self.loan_type.set(loan_type_str)
        if loan_type_str == "Gold":
            self.gold_button.config(relief="sunken", bg=styles.COLOR_ACCENT_BLUE, fg="white")
            self.silver_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
            self.title_label.config(text="Gold Loan Close", fg="#DAA520")
            self.search_form_no.set("GL-")
            self.items_frame.config(text="Gold Items Information")
        else:
            self.silver_button.config(relief="sunken", bg=styles.COLOR_ACCENT_GRAY, fg="white")
            self.gold_button.config(relief="raised", bg=styles.COLOR_SURFACE, fg="black")
            self.title_label.config(text="Silver Loan Close", fg="#7f8c8d")
            self.search_form_no.set("SL-")
            self.items_frame.config(text="Silver Items Information")
        self._clear_form()

    def _fetch_loan_data(self):
        form_no_to_search = self.search_form_no.get()
        if not form_no_to_search:
            messagebox.showerror("Error", "Please enter a Form Number.")
            return

        loan_type_str = self.loan_type.get()
        if loan_type_str == "Gold":
            tables_to_check = [
                ("gold_loan", "gold_loan"), 
                ("BigLoanGold", "big_loan_gold"),
                ("BoxLoanGold", "box_loan_gold")
            ]
        else: 
            tables_to_check = [
                ("silver_loan", "silver_loan"), 
                ("BigLoanSilver", "big_loan_silver"),
                ("BoxLoanSilver", "box_loan_silver")
            ]
        
        data = None
        conn = sqlite3.connect(styles.DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        for table_name, csv_folder in tables_to_check:
            cursor.execute(f"SELECT * FROM {table_name} WHERE form_no = ?", (form_no_to_search,))
            data = cursor.fetchone()
            if data:
                self.table_name, self.csv_folder = table_name, csv_folder
                break 

        if data:
            self.db_data = dict(data)
            due_date = datetime.datetime.strptime(self.db_data['due_date'], "%d/%m/%Y").date()
            if datetime.date.today() > due_date and self.db_data['status'] == 'Active':
                cursor.execute(f"UPDATE {self.table_name} SET status = 'OverDue' WHERE id = ?", (self.db_data['id'],))
                conn.commit()
                data = cursor.execute(f"SELECT * FROM {self.table_name} WHERE id = ?", (self.db_data['id'],)).fetchone()
                self.db_data = dict(data)
            self._populate_form()
        else:
            messagebox.showinfo("Not Found", f"No record found for Form '{form_no_to_search}'.")
            self._clear_form()
        conn.close()

    def _populate_temp_loan_details(self, form_no):
        self.temp_loan_text.config(state='normal')
        self.temp_loan_text.delete('1.0', tk.END)
        
        if not self.db_data:
            self.temp_loan_text.insert('1.0', "No main loan loaded.")
            self.temp_loan_text.config(state='disabled')
            return

        try:
            details_json = self.db_data.get('TEMP_LOAN_DETAILS', '[]')
            temp_details = json.loads(details_json if details_json else '[]')

            if not temp_details:
                self.temp_loan_text.insert('1.0', "No temporary loans are linked to this loan.")
            else:
                display_str = ""
                sorted_details = sorted(temp_details, key=lambda x: x.get('timestamp', ''))
                
                for i, detail in enumerate(sorted_details, 1):
                    status = detail.get('status', 'N/A')
                    display_str += f"{i}. SERIAL: {detail.get('serial_no', 'N/A')}\n"
                    
                    if status == 'Active':
                        display_str += f"   NAME: {detail.get('name', '')}\n"
                        display_str += f"   ADDRESS: {detail.get('address', 'N/A')}\n"
                        display_str += f"   DATE: {detail.get('transaction_date', '')}\n"
                        display_str += f"   TYPE: {detail.get('transaction_type', '')}\n"
                        display_str += f"   AMOUNT: ₹{detail.get('amount', 0):,.2f}\n"
                    else:
                        display_str += f"   STATUS: {status}\n"
                        display_str += f"   DATE: {detail.get('timestamp', '')}\n"
                        display_str += f"   DETAILS: {detail.get('details', 'N/A')}\n"
                    
                    display_str += "\n" 
                    
                self.temp_loan_text.insert('1.0', display_str.strip())

        except (json.JSONDecodeError, KeyError) as e:
            self.temp_loan_text.insert('1.0', f"Error parsing temp loan details. Data might be in an old format.\n\nDetails: {e}")
        
        self.temp_loan_text.config(state='disabled')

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
        """Fills all UI widgets with data from the current loaded loan record."""
        self.focus_set()
        self._load_loan_settings()
        self.affect_capital.set(True)
        
        data = self.db_data
        status = data.get('status', '')
        
        self.loan_status.set(status)
        self.closing_date.set(data.get('closing_date') or datetime.date.today().strftime("%d/%m/%Y"))
        
        self.card_given.set(bool(data.get('card_given', 1)))
        self.card_lost.set(bool(data.get('card_lost', 0)))
        self.lost_bond_attached.set(bool(data.get('lost_bond_attached', 0)))

        # --- NEW: Parse & Display Call Details with Colors ---
        call_raw = data.get('call_history')
        call_displayed = False
        if call_raw:
            try:
                c_list = json.loads(call_raw) if isinstance(call_raw, str) else call_raw
                if isinstance(c_list, list) and c_list:
                    last_c = c_list[-1]
                    c_stat = str(last_c.get('status', '')).strip()
                    c_time = str(last_c.get('time', '')).strip()
                    if c_stat and c_stat != "NOT CALLED":
                        call_displayed = True
                        self.call_detail_var.set(f"{c_stat} ({c_time})" if c_time else c_stat)
                        if c_stat == "CALL TAKEN":
                            self.call_detail_label.config(bg="#d1e7dd", fg="#0f5132")  # Green
                        elif c_stat == "CALL NOT TAKEN":
                            self.call_detail_label.config(bg="#f8d7da", fg="#842029")  # Red
                        else:
                            self.call_detail_label.config(bg="#fff3cd", fg="#664d03")  # Amber
            except Exception:
                pass

        if not call_displayed:
            self.call_detail_var.set("-")
            self.call_detail_label.config(bg="#ffffff", fg="#6c757d")

        # --- NEW: Parse & Display Letter Details with Colors ---
        letter_raw = data.get('letter_history')
        letter_sent = False
        if letter_raw:
            try:
                l_list = json.loads(letter_raw) if isinstance(letter_raw, str) else letter_raw
                if isinstance(l_list, list) and l_list:
                    last_l = l_list[-1]
                    l_stat = str(last_l.get('status', 'SEND')).strip()
                    l_date = str(
                        last_l.get('date') or (last_l.get('time', '').split(' ')[0] if last_l.get('time') else '')
                    ).strip()
                    n_date = str(last_l.get('notice_date', '')).strip()
                    if l_stat == "SEND" or l_date or n_date:
                        letter_sent = True
                        parts = [l_stat]
                        if l_date:
                            parts.append(f"Sent: {l_date}")
                        if n_date:
                            parts.append(f"Notice: {n_date}")
                        self.letter_detail_var.set(" | ".join(parts))
                        self.letter_detail_label.config(bg="#e0cffc", fg="#3d0a91")  # Distinct Purple
            except Exception:
                pass

        if not letter_sent:
            self.letter_detail_var.set("-")
            self.letter_detail_label.config(bg="#ffffff", fg="#6c757d")
        
        # Determine if the loan was sold to manage reset button visibility
        is_sold = False
        try:
            details = json.loads(data.get('ClosingPaymentDetails', '{}') or '{}')
            if details.get('sold_item'):
                is_sold = True
        except (json.JSONDecodeError, TypeError):
            pass

        self.close_loan_button.pack_forget()
        self.sell_items_button.pack_forget()
        self.reset_close_button.pack_forget()
        self.reset_sale_button.pack_forget()

        if status in ['Closed', 'Sold']:
            if is_sold:
                self.reset_sale_button.pack(side="left", padx=10, ipady=5)
            else:
                self.reset_close_button.pack(side="left", padx=10, ipady=5)
        else: 
            self.close_loan_button.pack(side="left", padx=10, ipady=5)
            self.sell_items_button.pack(side="left", padx=10, ipady=5)

        self.customer_photo_data = data.get('CusPhoto')
        self.item_photo_data = data.get('ItemPhoto')
        self.closing_customer_photo_data = data.get('ClosingCusPhoto')
        self.receipt_photo_data = data.get('ReceiptPhoto')
        
        self._update_photo_label(self.customer_photo_label, self.customer_photo_data, "Customer Photo")
        self._update_photo_label(self.item_photo_label, self.item_photo_data, "Item Photo")
        self._update_photo_label(self.closing_customer_photo_label, self.closing_customer_photo_data, "Closing Customer\n(Ctrl+Q)")
        self._update_photo_label(self.receipt_photo_label, self.receipt_photo_data, "Receipt Photo\n(Ctrl+W)")
        
        self.loan_date.set(data.get('loan_date', ''))
        self.due_date.set(data.get('due_date', ''))
        self.name.set(data.get('name', ''))
        self.father_name.set(data.get('father_name', ''))
        self.phone.set(data.get('phone', ''))
        self.pincode.set(data.get('pincode', ''))
        self.post.set(data.get('post', ''))
        self.aadhaar.set(data.get('aadhaar', ''))
        
        for text_widget, key in [(self.address_text, 'address'), (self.notes_text, 'notes'), (self.remarks_text, 'remarks')]:
            text_widget.config(state='normal')
            text_widget.delete('1.0', tk.END)
            text_widget.insert('1.0', data.get(key) or '')
            text_widget.config(state='disabled')

        self.closing_remarks_input.config(state='normal')
        self.closing_remarks_input.delete('1.0', tk.END)
        self.closing_remarks_input.insert('1.0', data.get('remarks') or '')
        if status in ['Closed', 'Sold']:
            self.closing_remarks_input.config(state='disabled')
        else:
            self.closing_remarks_input.config(state='normal')

        for tree in [self.items_tree, self.due_tree]:
            for i in tree.get_children():
                tree.delete(i)
        try:
            items_list = json.loads(data.get('items', '[]') or '[]')
            for item in items_list: 
                self.items_tree.insert("", "end", values=(item.get('name'), item.get('purity'), item.get('qty'), item.get('weight')))
        except json.JSONDecodeError:
            pass
        
        try:
            due_list = json.loads(data.get('due_details_all', '[]') or '[]')
            for detail in due_list:
                total_int = detail.get('amount_of_month', 0) + detail.get('extra_interest', 0)
                self.due_tree.insert("", "end", values=(detail.get('date'), detail.get('no_month'), detail.get('amount_of_month'), detail.get('reduced_amount'), detail.get('extra_amount'), detail.get('extra_interest'), detail.get('total_in'), detail.get('total_out'), total_int, detail.get('status')))
        except (json.JSONDecodeError, TypeError):
            pass

        self.total_weight.set(data.get('total_weight') or 0.0)
        self.original_amount.set(data.get('original_amount') or 0)
        self.present_amount.set(data.get('present_amount') or 0)
        self.value_amount.set(data.get('value_amount') or 0)
        self.total_items.set(data.get('total_items') or 0)
        self.sale_amount.set(data.get('sale_amount') or 0)
        
        if status in ['Closed', 'Sold'] and data.get('closing_date'):
            total_months = self._calculate_months(data.get('loan_date'), data.get('closing_date'))
        else:
            total_months = self._calculate_months(data.get('loan_date'))
        
        applied_rates_json = data.get('applied_rates')
        active_settings = None
        if applied_rates_json:
            try:
                snapshot = json.loads(applied_rates_json)
                active_settings = snapshot.get("close_settings")
            except Exception:
                pass
                
        if not active_settings:
            loan_date_str = data.get('loan_date', '')
            if loan_date_str:
                active_settings = self._get_historical_settings(loan_date_str, "close_settings")

        if not active_settings:
            active_settings = self.loan_settings

        pfx = "regular"
        if getattr(self, 'table_name', None) in ["BigLoanGold", "BigLoanSilver", "big_loan_gold", "big_loan_silver"]: 
            pfx = "big"
        elif getattr(self, 'table_name', None) in ["BoxLoanGold", "BoxLoanSilver", "box_loan_gold", "box_loan_silver"]: 
            pfx = "box"

        def get_setting(key, fallback):
            val = active_settings.get(f"{pfx}_{key}")
            if val is None and pfx == "regular":
                val = active_settings.get(key)
            return val if val is not None else fallback

        threshold = int(get_setting("close_penalty_threshold_months", 18))
        
        due_month_count = data.get('due_month_count') or 0
        one_month_interest_from_db = data.get('one_month_interest') or 0

        present_month_count = (total_months - 1 if one_month_interest_from_db > 0 else total_months) - due_month_count
        if present_month_count < 0:
            present_month_count = 0
        self.total_month_display.set(f"{present_month_count:.1f}".replace('.0', ''))

        if self.loan_type.get() == "Gold":
            normal_rate = float(get_setting("close_gold_normal_rate", 1.75)) / 100.0
            penalty_rate = float(get_setting("close_gold_penalty_rate", 2.0)) / 100.0
            self.interest_rate = penalty_rate if present_month_count > threshold else normal_rate
        else:
            normal_rate = float(get_setting("close_silver_normal_rate", 3.0)) / 100.0
            penalty_rate = float(get_setting("close_silver_penalty_rate", 3.5)) / 100.0
            self.interest_rate = penalty_rate if present_month_count > threshold else normal_rate

        self.interest_label_var.set(f"Total Interest Amount ({self.interest_rate * 100:g}%):")
        self._update_present_month_count(present_month_count)
        
        if self.loan_status.get() in ['Closed', 'Sold']:
            self.extra_closing_amount.set(data.get('extra_closing_amount') or 0)
            self.close_total_in_amount.set(data.get('close_total_in_amount') or 0)
            self.close_total_interest.set(data.get('close_total_interest') or 0)
            try:
                details = json.loads(data.get('ClosingPaymentDetails', '{}') or '{}')
                self.close_payment_type.set(details.get('paymentType', 'Cash'))
                self.close_gpay_amount.set(details.get('gpayAmount', 0.0))
            except (json.JSONDecodeError, TypeError):
                pass
        else:
            base_amount = self.present_amount.get() or 0
            total_int = (base_amount * self.interest_rate) * present_month_count
            rounded_interest = math.ceil(total_int / 10) * 10
            
            self.close_total_interest.set(int(rounded_interest))

            # --- NEW: Auto-fill Extra Closing Amount if Letter was already sent ---
            if letter_sent:
                raw_extra = self.loan_settings.get(
                    f"{pfx}_close_letter_extra_amount",
                    self.loan_settings.get("close_letter_extra_amount", 0)
                )
                try:
                    auto_extra_amt = int(float(raw_extra or 0))
                except Exception:
                    auto_extra_amt = 0
                self.extra_closing_amount.set(auto_extra_amt)
            else:
                self.extra_closing_amount.set(0)

            self.close_payment_type.set("Cash")
            self.close_gpay_amount.set(0.0)
        
        self._populate_temp_loan_details(data.get('form_no'))
        self._refresh_payments_tree()

    def _update_present_month_count(self, present_months):
        if not self.db_data or not self.table_name: return
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.execute(f"UPDATE {self.table_name} SET present_month_count = ? WHERE id = ?", (present_months, self.db_data['id']))
            self.db_data['present_month_count'] = present_months

    def _calculate_closing_amounts(self, *args):
        if not self.affect_capital.get(): return
        try:
            total_in = self.present_amount.get() + self.close_total_interest.get() + self.extra_closing_amount.get()
            self.close_total_in_amount.set(round(total_in))
            self._update_close_cash_display()
        except (tk.TclError, ValueError): self.close_total_in_amount.set(0)

    def _calculate_sale_amounts(self, *args):
        try:
            total_sale = self.sale_amount.get()
            gpay_part = self.sale_gpay_amount.get()
            
            if gpay_part > total_sale:
                gpay_part = total_sale
            
            cash_part = total_sale - gpay_part
            self.sale_cash_amount_display.set(f"₹ {cash_part:,.2f}")
            
            if total_sale > 0:
                self.sell_items_button.config(state="normal")
            else:
                self.sell_items_button.config(state="disabled")
        except (tk.TclError, ValueError):
            self.sale_cash_amount_display.set("₹ 0.00")
            self.sell_items_button.config(state="disabled")

    def _update_sale_payment_fields(self, *args):
        mode = self.sale_payment_mode_var.get()
        if mode == "GPay":
            self.sale_gpay_entry.config(state="normal")
            self.sale_gpay_entry.focus_set()
        else:
            self.sale_gpay_amount.set(0.0)
            self.sale_gpay_entry.config(state="disabled")

    def _update_closing_payment_fields(self, *args):
        is_gpay = self.close_payment_type.get() == "GPay"
        
        SELECTED_BG_COLOR = "#43B736"
        SELECTED_FG_COLOR = "black"

        UNSELECTED_BG_COLOR = "#B50D0D"
        UNSELECTED_FG_COLOR = "black"
        
        if is_gpay:
            self.gpay_amount_entry.config(state="normal")
            self.gpay_amount_entry.focus_set()
            
            self.gpay_payment_button.config(
                relief="sunken", bg=SELECTED_BG_COLOR, fg=SELECTED_FG_COLOR, selectcolor=SELECTED_BG_COLOR
            )
            self.cash_payment_button.config(
                relief="raised", bg=UNSELECTED_BG_COLOR, fg=UNSELECTED_FG_COLOR, selectcolor=UNSELECTED_BG_COLOR
            )
        else:
            self.gpay_amount_entry.config(state="disabled")
            self.close_gpay_amount.set(0.0)
            
            self.cash_payment_button.config(
                relief="sunken", bg=SELECTED_BG_COLOR, fg=SELECTED_FG_COLOR, selectcolor=SELECTED_BG_COLOR
            )
            self.gpay_payment_button.config(
                relief="raised", bg=UNSELECTED_BG_COLOR, fg=UNSELECTED_FG_COLOR, selectcolor=UNSELECTED_BG_COLOR
            )

    def _update_close_cash_display(self, *args):
        try:
            self.close_cash_amount_display.set(f"₹ {self.close_total_in_amount.get() - self.close_gpay_amount.get():,.2f}")
        except (tk.TclError, ValueError): self.close_cash_amount_display.set("₹ 0.00")
            
    def _log_capital_transaction(self, conn, t_type, amount, description):
        if amount <= 0: return
        cursor, current_date, current_time = conn.cursor(), datetime.date.today().strftime("%d/%m/%Y"), datetime.datetime.now().strftime("%H:%M:%S")
        cursor.execute("INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))
        cursor.execute("INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))

    def _log_gpay_capital_transaction(self, conn, t_type, amount, description):
        if amount <= 0: return
        cursor, current_date, current_time = conn.cursor(), datetime.date.today().strftime("%d/%m/%Y"), datetime.datetime.now().strftime("%H:%M:%S")
        daily_log_type = 'Incoming' if t_type == 'Credit' else 'Outgoing'
        cursor.execute("INSERT INTO GpayAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, daily_log_type, amount, description))
        cursor.execute("INSERT INTO GpayCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)", (current_date, current_time, t_type, amount, description))

    def _get_gpay_balance(self):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                result = conn.cursor().execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM GpayCapitalAccount").fetchone()
                return result[0] if result and result[0] is not None else 0.0
        except sqlite3.Error: return 0.0

    def _handle_photo_click(self, photo_type):
        photo_data = None
        full_image_title = ""

        if photo_type == "closing_customer":
            photo_data = self.closing_customer_photo_data
            full_image_title = "Closing Customer Photo"
        elif photo_type == "receipt":
            photo_data = self.receipt_photo_data
            full_image_title = "Receipt Photo"
        
        if photo_data:
            self._show_full_image(photo_data, full_image_title)
        else:
            self._capture_photo(photo_type)

    def _close_loan(self):
        if not self.db_data or not self.table_name: 
            messagebox.showerror("Error", "Please search for a customer first.")
            return
        if self.loan_status.get() == 'Closed': 
            messagebox.showwarning("Warning", "This loan is already closed.")
            return
        if not messagebox.askyesno("Confirm Closure", "Are you sure you want to close this loan?"): 
            return

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()

                # CAPTURE REMARKS: Get text from our new closing_remarks_input box
                remarks_text = self.closing_remarks_input.get("1.0", "end-1c").strip()

                if self.affect_capital.get():
                    gpay_amount = self.close_gpay_amount.get()
                    total_in_amount = self.close_total_in_amount.get()

                    if gpay_amount > total_in_amount: 
                        messagebox.showerror("Validation Error", "GPay cannot exceed Total IN.")
                        return

                    cash_amount = total_in_amount - gpay_amount
                    closing_details = json.dumps({
                        "date": datetime.date.today().strftime("%d/%m/%Y"), 
                        "paymentType": self.close_payment_type.get(), 
                        "gpayAmount": gpay_amount, 
                        "cashAmount": cash_amount, 
                        "totalReceived": total_in_amount
                    })

                    # SQL UPDATE: Including 'remarks', 'card_given', 'card_lost', and 'lost_bond_attached'
                    sql = f"""UPDATE {self.table_name} SET 
                                status = ?, closing_date = ?, close_total_interest = ?, 
                                close_total_in_amount = ?, extra_closing_amount = ?, 
                                updated_at = ?, ClosingPaymentDetails = ?, 
                                ClosingCusPhoto = ?, ReceiptPhoto = ?, remarks = ?, card_given = ?, card_lost = ?, lost_bond_attached = ? 
                              WHERE id = ?"""

                    params = (
                        'Closed', datetime.date.today().strftime("%d/%m/%Y"), 
                        self.close_total_interest.get(), total_in_amount, 
                        self.extra_closing_amount.get(), 
                        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                        closing_details, self.closing_customer_photo_data, 
                        self.receipt_photo_data, remarks_text, 
                        1 if self.card_given.get() else 0, 
                        1 if self.card_lost.get() else 0, 
                        1 if self.lost_bond_attached.get() else 0, 
                        self.db_data['id']
                    )
                    cursor.execute(sql, params)

                    # Log interest
                    interest_amount = self.close_total_interest.get()
                    if interest_amount > 0:
                        cursor.execute("INSERT INTO interest_log (log_date, log_time, related_form_no, source, amount) VALUES (?, ?, ?, ?, ?)", 
                                       (datetime.date.today().strftime("%d/%m/%Y"), datetime.datetime.now().strftime("%H:%M:%S"), 
                                        self.db_data['form_no'], "Loan Closure", interest_amount))

                    # Log capital transactions
                    cust_name = self.db_data.get('name', '')
                    form_no = self.db_data['form_no']
                    if cash_amount > 0: self._log_capital_transaction(conn, 'Credit', cash_amount, f"Loan Closed: {cust_name} - {form_no}")
                    if gpay_amount > 0: self._log_gpay_capital_transaction(conn, 'Credit', gpay_amount, f"Loan Closed (GPay): {cust_name} - {form_no}")

                else:
                    # Historical closure without capital affect
                    # Historical closure without capital affect
                    final_closing_date = self.closing_date.get()
                    sql = f"""UPDATE {self.table_name} SET 
                                status = ?, closing_date = ?, close_total_in_amount = ?, 
                                updated_at = ?, ClosingCusPhoto = ?, ReceiptPhoto = ?, remarks = ?, card_given = ?, card_lost = ?, lost_bond_attached = ? 
                              WHERE id = ?"""
                    params = (
                        'Closed', final_closing_date, self.close_total_in_amount.get(), 
                        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                        self.closing_customer_photo_data, self.receipt_photo_data, 
                        remarks_text, 
                        1 if self.card_given.get() else 0, 
                        1 if self.card_lost.get() else 0, 
                        1 if self.lost_bond_attached.get() else 0, 
                        self.db_data['id']
                    )
                    cursor.execute(sql, params)

            self._update_csv_record()
            messagebox.showinfo("Success", "Loan closed and remarks saved.")
            self._fetch_loan_data()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to close: {e}")
        finally:
            conn.close()
    
    def _reset_closed_loan(self):
        if not self.db_data or self.loan_status.get() != 'Closed':
            messagebox.showerror("Error", "A closed loan must be loaded to use this feature.")
            return
        
        if not messagebox.askyesno("Confirm Reset", "Are you sure you want to reset this closed loan to ACTIVE status?\n\nThis will reverse the capital entry and cannot be undone."):
            return

        conn = sqlite3.connect(styles.DB_PATH)
        try:
            with conn:
                cursor = conn.cursor()
                
                cust_name = self.db_data.get('name', '')
                form_no = self.db_data['form_no']

                try:
                    closing_details = json.loads(self.db_data.get('ClosingPaymentDetails', '{}') or '{}')
                    cash_amount = closing_details.get('cashAmount', 0.0)
                    gpay_amount = closing_details.get('gpayAmount', 0.0)
                    
                    if cash_amount > 0:
                        self._log_capital_transaction(conn, 'Debit', cash_amount, f"REVERSAL for Loan Reset: {cust_name} - {form_no}")
                    if gpay_amount > 0:
                        self._log_gpay_capital_transaction(conn, 'Debit', gpay_amount, f"REVERSAL for Loan Reset (GPay): {cust_name} - {form_no}")
                except (json.JSONDecodeError, TypeError) as e:
                    messagebox.showwarning("Capital Warning", f"Could not parse original closing payment details to reverse capital. Please check manually.\nDetails: {e}")
                
                sql = f"""UPDATE {self.table_name} SET 
                                status = 'Active', 
                                closing_date = NULL, 
                                close_total_interest = NULL,
                                close_total_in_amount = NULL, 
                                extra_closing_amount = NULL, 
                                ClosingPaymentDetails = NULL, 
                                ClosingCusPhoto = NULL, 
                                ReceiptPhoto = NULL,
                                updated_at = ?
                          WHERE id = ?"""
                params = (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.db_data['id'])
                cursor.execute(sql, params)
            
            self._update_csv_record()
            messagebox.showinfo("Success", "Loan has been reset to Active status.")
            self._fetch_loan_data() 

        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to reset loan: {e}\n{traceback.format_exc()}")
        finally:
            if conn: conn.close()
    
    def _update_csv_record(self):
        if not self.db_data or not self.table_name or not self.csv_folder: return
        form_no = self.db_data.get('form_no')
        csv_path = os.path.join("CSV", self.csv_folder, "records.csv")
        try:
            csv.field_size_limit(1000000000)

            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                result = conn.cursor().execute(f"SELECT * FROM {self.table_name} WHERE form_no = ?", (form_no,)).fetchone()
                if not result: return
                updated_row_dict = dict(result)
            
            with open(csv_path, 'r', newline='', encoding='utf-8-sig') as file:
                all_rows = list(csv.reader(file))
            header = [h.lower().strip() for h in all_rows[0]]
            form_no_index = header.index('form_no') if 'form_no' in header else -1
            if form_no_index == -1: return

            new_row = [updated_row_dict.get(h, '') for h in header]
            found = False
            for i, row in enumerate(all_rows):
                if i > 0 and len(row) > form_no_index and row[form_no_index] == form_no:
                    all_rows[i] = new_row; found = True; break
            if not found: all_rows.append(new_row)
            
            with open(csv_path, 'w', newline='', encoding='utf-8-sig') as file:
                csv.writer(file).writerows(all_rows)
        except Exception as e: messagebox.showwarning("CSV Update Warning", f"Could not update CSV record: {e}")
        finally:
            csv.field_size_limit(131072)

    def _clear_form(self):
        self.db_data = {}
        loan_prefix = "GL-" if self.loan_type.get() == "Gold" else "SL-"
        self.search_form_no.set(loan_prefix)
        for var in [self.loan_date, self.due_date, self.name, self.father_name, self.loan_status, self.closing_date, self.phone, self.pincode, self.post, self.aadhaar]:
            var.set("")
        
        if hasattr(self, 'call_detail_var'):
            self.call_detail_var.set("-")
        if hasattr(self, 'letter_detail_var'):
            self.letter_detail_var.set("-")
        if hasattr(self, 'call_detail_label'):
            self.call_detail_label.config(bg="#ffffff", fg="#6c757d")
        if hasattr(self, 'letter_detail_label'):
            self.letter_detail_label.config(bg="#ffffff", fg="#6c757d")

        for widget in [self.address_text, self.notes_text, self.remarks_text, self.temp_loan_text]:
            widget.config(state='normal')
            widget.delete('1.0', tk.END)
            widget.config(state='disabled')

        for tree in [self.items_tree, self.due_tree]:
            for i in tree.get_children():
                tree.delete(i)
        self.total_weight.set(0.0)
        for var in [self.original_amount, self.present_amount, self.value_amount, self.total_items, self.close_total_interest, self.extra_closing_amount, self.close_total_in_amount]:
            var.set(0)
        self.total_month_display.set("0")
        
        self.sale_amount.set(0)
        self.close_payment_type.set("Cash")
        self.close_gpay_amount.set(0.0)
        
        self.card_given.set(True)
        self.card_lost.set(False)
        self.lost_bond_attached.set(False)
        
        self.customer_photo_data, self.item_photo_data, self.closing_customer_photo_data, self.receipt_photo_data = None, None, None, None
        self._update_photo_label(self.customer_photo_label, None, "Customer Photo")
        self._update_photo_label(self.item_photo_label, None, "Item Photo")
        self._update_photo_label(self.closing_customer_photo_label, None, "Closing Customer\n(Ctrl+Q)")
        self._update_photo_label(self.receipt_photo_label, None, "Receipt Photo\n(Ctrl+W)")
        self._refresh_payments_tree()
        self.affect_capital.set(True)
        self.reset_close_button.pack_forget()
        self.close_loan_button.pack(side="left", padx=10, ipady=5)
        self.manage_remarks_button.grid_forget() 
        
    def _toggle_edit_mode(self):
        if not self.db_data:
            messagebox.showerror("Error", "Please search for a customer first.")
            return
            
        self.edit_mode.set(not self.edit_mode.get())
        is_editing = self.edit_mode.get()
        new_state = 'normal' if is_editing else 'readonly'
        text_state = 'normal' if is_editing else 'disabled'

        for widget in self.customer_widgets:
            widget.config(state=text_state if isinstance(widget, tk.Text) else new_state)
            
        # --- FIX: Enable editing for Card Checkboxes when Edit is clicked ---
        card_state = "normal" if is_editing else "disabled"
        self.card_checkbox.config(state=card_state)
        self.card_lost_checkbox.config(state=card_state)
        self.lost_bond_checkbox.config(state=card_state)
        
        if is_editing:
            self.edit_button.config(text="Save Changes", bg="#28a745", fg="white")
            self.manage_remarks_button.grid(row=9, column=1, sticky="w", padx=5) 
        else:
            self._save_changes()
            self.edit_button.config(text="Edit", bg="#ffc107", fg="black")
            self.manage_remarks_button.grid_forget() 

    def _save_changes(self):
        if not self.table_name: return
        with sqlite3.connect(styles.DB_PATH) as conn:
            try:
                # --- FIX: Include card status variables in the database update ---
                updated_data = (
                    self.name.get(), 
                    self.father_name.get(), 
                    self.address_text.get("1.0", "end-1c"), 
                    self.post.get(), 
                    self.pincode.get(), 
                    self.phone.get(), 
                    self.aadhaar.get(), 
                    self.notes_text.get("1.0", "end-1c"), 
                    self.remarks_text.get("1.0", "end-1c"), 
                    1 if self.card_given.get() else 0, 
                    1 if self.card_lost.get() else 0, 
                    1 if self.lost_bond_attached.get() else 0,
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                    self.db_data['id']
                )
                sql = f"""UPDATE {self.table_name} SET 
                          name = ?, father_name = ?, address = ?, post = ?, pincode = ?, 
                          phone = ?, aadhaar = ?, notes = ?, remarks = ?, 
                          card_given = ?, card_lost = ?, lost_bond_attached = ?, 
                          updated_at = ? WHERE id = ?"""
                          
                conn.execute(sql, updated_data)
                conn.commit()
                
                # Update in-memory data so it doesn't revert visually
                self.db_data['card_given'] = 1 if self.card_given.get() else 0
                self.db_data['card_lost'] = 1 if self.card_lost.get() else 0
                self.db_data['lost_bond_attached'] = 1 if self.lost_bond_attached.get() else 0
                
                messagebox.showinfo("Success", "Customer details and card status updated successfully.")
                self._update_csv_record()
                
            except Exception as e: 
                messagebox.showerror("Error", f"Failed to save changes: {e}")

    def _update_photo_label(self, label, photo_data, description):
        try:
            if photo_data:
                img = Image.open(io.BytesIO(photo_data)).resize((150, 112), Image.Resampling.LANCZOS)
                img_tk = ImageTk.PhotoImage(img)
                label.config(image=img_tk, text=""); label.image = img_tk
            else:
                label.config(image=self.placeholder_photo, text=description); label.image = self.placeholder_photo
        except Exception:
            label.config(image=self.placeholder_photo, text=f"Error loading\n{description}"); label.image = self.placeholder_photo

    def _show_full_image(self, photo_data, title):
        if not photo_data: messagebox.showinfo("No Image", f"No {title.lower()} is available for this loan."); return
        try:
            win = tk.Toplevel(self); win.title(title); win.attributes('-fullscreen', True)
            win.bind("<Escape>", lambda e: win.destroy())
            canvas = tk.Canvas(win, bg="black", highlightthickness=0); canvas.pack(fill=tk.BOTH, expand=True)
            img_pil = Image.open(io.BytesIO(photo_data))
            state = {'zoom': 1.0, 'img_tk': ImageTk.PhotoImage(img_pil)}
            img_id = canvas.create_image(self.winfo_screenwidth()/2, self.winfo_screenheight()/2, image=state['img_tk'], anchor="center")
            def zoom(e):
                if not (e.state & 4): return
                state['zoom'] *= 1.1 if e.delta > 0 else 0.9
                new_size = (int(img_pil.width * state['zoom']), int(img_pil.height * state['zoom']))
                state['img_tk'] = ImageTk.PhotoImage(img_pil.resize(new_size, Image.Resampling.LANCZOS))
                canvas.itemconfig(img_id, image=state['img_tk'])
            def start_pan(e): canvas.scan_mark(e.x, e.y)
            def pan(e): canvas.scan_dragto(e.x, e.y, gain=1)
            canvas.bind("<MouseWheel>", zoom); canvas.bind("<ButtonPress-1>", start_pan); canvas.bind("<B1-Motion>", pan)
            win.transient(self); win.grab_set()
        except Exception as e: messagebox.showerror("Image Error", f"Could not open the full image: {e}")
            
    def _refresh_payments_tree(self):
        for i in self.payments_tree.get_children(): self.payments_tree.delete(i)
        if not self.db_data: return
        
        try:
            payment_data = json.loads(self.db_data.get('LoanPaymentType', '{}') or '{}')
            date, cash, gpay = payment_data.get("date", self.db_data.get('loan_date', '')), float(payment_data.get("cashamount", 0)), float(payment_data.get("Gpayamount", 0))
            self.payments_tree.insert("", "end", values=(date, "Loan Disbursed", f"₹ {cash:,.2f}" if cash else "", f"₹ {gpay:,.2f}" if gpay else "", f"₹ {cash+gpay:,.2f}"))
        except (json.JSONDecodeError, TypeError, ValueError):
            amount = float(self.db_data.get('total_given_amount', 0))
            self.payments_tree.insert("", "end", values=(self.db_data.get('loan_date', ''), "Loan Disbursed", f"₹ {amount:,.2f}" if amount else "", "", f"₹ {amount:,.2f}"))

        try:
            all_details = json.loads(self.db_data.get('due_details_all', '[]') or '[]')
            for detail in all_details:
                desc = f"{detail.get('status', '')} Payment Received" if detail.get('status') == "Due" else f"{detail.get('status', '')} Amount Given"
                cash, gpay = float(detail.get("cashAmount", 0)), float(detail.get("gpayAmount", 0))
                self.payments_tree.insert("", "end", values=(detail.get("date", ""), desc, f"₹ {cash:,.2f}" if cash else "", f"₹ {gpay:,.2f}" if gpay else "", f"₹ {cash+gpay:,.2f}"))
        except (json.JSONDecodeError, TypeError, ValueError): pass
        
        if self.loan_status.get() in ['Closed', 'Sold']:
            try:
                closing_data = json.loads(self.db_data.get('ClosingPaymentDetails', '{}') or '{}')
                is_sold = closing_data.get('sold_item', False)

                if is_sold:
                    sale_gpay = float(closing_data.get('saleGpayAmount', 0))
                    sale_cash = float(closing_data.get('saleCashAmount', 0))
                    
                    if sale_gpay == 0 and sale_cash == 0:
                         sale_total = float(self.db_data.get('sale_amount', 0))
                    else:
                         sale_total = sale_gpay + sale_cash

                    close_gpay = float(closing_data.get('gpayAmount', 0))
                    close_cash = float(closing_data.get('cashAmount', 0))
                    total_received = closing_data.get("totalReceived", 0)
                    
                    if total_received > 0:
                        self.payments_tree.insert("", "end", values=(closing_data.get("date", ""), "Loan Closed (Internal Transfer)", f"₹ {close_cash:,.2f}" if close_cash else "", f"₹ {close_gpay:,.2f}" if close_gpay else "", f"₹ {total_received:,.2f}"))
                    
                    if sale_total > 0:
                        self.payments_tree.insert("", "end", values=(closing_data.get("date", ""), "Item Sale from Loan", f"₹ {sale_cash:,.2f}" if sale_cash else "", f"₹ {sale_gpay:,.2f}" if sale_gpay else "", f"₹ {sale_total:,.2f}"))

                else:
                    cash, gpay = float(closing_data.get("cashAmount", 0)), float(closing_data.get("gpayAmount", 0))
                    if cash + gpay > 0:
                        self.payments_tree.insert("", "end", values=(closing_data.get("date", ""), "Final Loan Closure Payment", f"₹ {cash:,.2f}" if cash else "", f"₹ {gpay:,.2f}" if gpay else "", f"₹ {cash+gpay:,.2f}"))
            
            except (json.JSONDecodeError, TypeError, ValueError) as e: 
                print(f"Could not parse closing details for log: {e}")

            
    def _capture_photo(self, photo_type):
        if not cv2: messagebox.showerror("Error", "OpenCV (cv2) library is not installed."); return
        cameras = self._get_available_cameras()
        if not cameras: messagebox.showerror("Camera Error", "No cameras found."); return
        if len(cameras) == 1: self._open_capture_window(cameras[0], photo_type)
        else: self._show_camera_selection_dialog(cameras, photo_type)

    def _get_available_cameras(self):
        available_cameras = [i for i in range(5) if (cap := cv2.VideoCapture(i, cv2.CAP_DSHOW)) and cap.isOpened() and cap.release() is None]
        return available_cameras

    def _show_camera_selection_dialog(self, cameras, photo_type):
        dialog = tk.Toplevel(self); dialog.title("Select Camera"); dialog.transient(self); dialog.grab_set(); dialog.geometry("300x150")
        tk.Label(dialog, text="Please select a camera:", pady=10, font=("Arial", 11)).pack()
        cam_var = tk.StringVar(value=f"Camera {cameras[0]}")
        ttk.Combobox(dialog, textvariable=cam_var, state="readonly", values=[f"Camera {i}" for i in cameras], font=("Arial", 10)).pack(pady=5, padx=20, fill="x")
        def on_select():
            try:
                dialog.destroy(); self._open_capture_window(int(cam_var.get().split()[-1]), photo_type)
            except (IndexError, ValueError): messagebox.showwarning("Selection Error", "Invalid camera selected.", parent=dialog)
        btn_frame = tk.Frame(dialog); btn_frame.pack(pady=15)
        ttk.Button(btn_frame, text="Start Camera", command=on_select).pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=10)
        dialog.wait_window()

    def _open_capture_window(self, camera_index, photo_type):
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened(): messagebox.showerror("Camera Error", f"Could not open Camera {camera_index}."); return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        win = tk.Toplevel(self); win.title(f"Capture - (SPACE to capture, ESC to close)")
        label = tk.Label(win); label.pack()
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
            else: cap.release(); win.destroy()

        def on_key(event):
            if event.keysym == 'space' and captured_image is not None:
                resized_for_saving = cv2.resize(captured_image, (1280, 720))

                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                _, img_encoded = cv2.imencode('.jpg', resized_for_saving, encode_param)
                
                photo_binary = img_encoded.tobytes()
                
                if photo_type == "closing_customer": 
                    self.closing_customer_photo_data = photo_binary
                    lbl, desc = self.closing_customer_photo_label, "Closing Customer"
                else: 
                    self.receipt_photo_data = photo_binary
                    lbl, desc = self.receipt_photo_label, "Receipt"

                self._update_photo_label(lbl, photo_binary, desc)
                cap.release(); win.destroy()
            elif event.keysym == 'Escape': cap.release(); win.destroy()

        win.bind("<Key>", on_key); win.protocol("WM_DELETE_WINDOW", lambda: (cap.release(), win.destroy()))
        update_frame(); win.grab_set()

    def _open_remarks_manager(self):
        manager_win = tk.Toplevel(self); manager_win.title("Manage Remarks"); manager_win.geometry("400x350"); manager_win.transient(self); manager_win.grab_set()
        
        tk.Label(manager_win, text="Manage Remark Templates", font=styles.FONT_HEADER).pack(pady=10)
        list_frame = ttk.Frame(manager_win); list_frame.pack(padx=10, pady=5, fill="both", expand=True)
        listbox = tk.Listbox(list_frame, font=styles.FONT_BODY)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=listbox.yview); listbox.config(yscrollcommand=scrollbar.set)
        listbox.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        
        def populate_list():
            listbox.delete(0, tk.END)
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    for row in conn.execute("SELECT remark_text FROM closing_remarks ORDER BY id"): listbox.insert(tk.END, row[0])
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Could not load remarks: {e}", parent=manager_win)
        
        def add_remark():
            new_remark = simpledialog.askstring("Add Remark", "Enter new remark template:", parent=manager_win)
            if new_remark and new_remark.strip():
                try:
                    with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("INSERT OR IGNORE INTO closing_remarks (remark_text) VALUES (?)", (new_remark.strip(),))
                    populate_list()
                except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to add remark: {e}", parent=manager_win)
        
        def delete_remark():
            if not (selected := listbox.curselection()): messagebox.showwarning("No Selection", "Please select a remark to delete.", parent=manager_win); return
            if not messagebox.askyesno("Confirm", f"Delete '{listbox.get(selected[0])}'?", parent=manager_win): return
            try:
                with sqlite3.connect(styles.DB_PATH) as conn: conn.execute("DELETE FROM closing_remarks WHERE remark_text = ?", (listbox.get(selected[0]),))
                populate_list()
            except sqlite3.Error as e: messagebox.showerror("DB Error", f"Failed to delete remark: {e}", parent=manager_win)

        def insert_remark():
            if not (selected := listbox.curselection()): messagebox.showwarning("No Selection", "Please select a remark to insert.", parent=manager_win); return
            
            remark_template = listbox.get(selected[0])
            timestamp = datetime.datetime.now().strftime("%d/%m/%Y %I:%M %p")
            formatted_remark = f"{remark_template}: {timestamp}"
            
            self.remarks_text.config(state="normal")
            current_content = self.remarks_text.get("1.0", "end-1c").strip()
            lines = current_content.split('\n') if current_content else []
            
            next_number = 1
            if lines:
                last_line = lines[-1].strip()
                if last_line:
                    match = re.match(r'^(\d+)\.', last_line)
                    if match:
                        next_number = int(match.group(1)) + 1
            
            new_line = f"{next_number}. {formatted_remark}"
            
            if current_content:
                self.remarks_text.insert("end", f"\n{new_line}")
            else:
                self.remarks_text.insert("end", new_line)
            
            self.remarks_text.config(state="disabled" if not self.edit_mode.get() else "normal")
            manager_win.destroy()

        btn_frame = tk.Frame(manager_win); btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Insert Selected", command=insert_remark, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white").pack(side="left", padx=5)
        tk.Button(btn_frame, text="Add New", command=add_remark, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").pack(side="left", padx=5)
        tk.Button(btn_frame, text="Delete Selected", command=delete_remark, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white").pack(side="left", padx=5)
        
        populate_list()