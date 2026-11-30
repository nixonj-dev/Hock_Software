# File: pages/call_letter_page.py

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import json
from datetime import datetime, date
import math
from calendar import monthrange
import app_styles as styles

class CallLetterWindow(tk.Toplevel):
    def __init__(self, parent, search_data, original_columns, headings):
        super().__init__(parent)
        self.title("Call & Letter Manager")
        self.geometry("1200x700")
        self.minsize(900, 600)
        self.resizable(True, True)
        self.grab_set()
        self.configure(bg="#e6edee")
        
        self.search_data = search_data
        
        # --- FILTER OUT UNWANTED COLUMNS ---
        exclude_cols = {'doc_charge', 'interest', 'total_due_int', 'total_close_int', 'sale_amount', 'aadhaar', 'copy_aadhaar'}
        self.display_columns = [c for c in original_columns if c not in exclude_cols]
        self.headings = headings
        
        self.extra_db_map = {}
        self.grouped_data = {}
        self.phone_latest_status = {}
        self.phone_latest_letter_status = {}
        self.phone_latest_letter_display = {}
        self.letter_checked = {}  # Tracks checkbox states

        # --- Performance Caches ---
        self._historical_settings_list = []
        self._hist_lookup_cache = {}
        self._months_cache = {}
        self._formatted_item_cache = {}
        self._letter_tree_populated = False
        
        self._load_close_settings()
        self.load_extra_db_data()
        self.group_data()
        self.build_ui()
        self.setup_tooltip()

    def _load_close_settings(self):
        self.close_settings = {
            "close_gold_normal_rate": 1.75, "close_gold_penalty_rate": 2.0,
            "close_silver_normal_rate": 3.0, "close_silver_penalty_rate": 3.5,
            "close_penalty_threshold_months": 18
        }
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT setting_value FROM global_settings WHERE setting_key='loan_close_settings'")
                row = cursor.fetchone()
                if row and row[0]:
                    self.close_settings.update(json.loads(row[0]))

                # Preload ALL historical close_settings once into memory (avoids 1000s of DB queries)
                cursor.execute("SELECT effective_date, close_settings FROM settings_history ORDER BY effective_date DESC")
                for eff_date, close_json in cursor.fetchall():
                    if eff_date and close_json:
                        try:
                            self._historical_settings_list.append((str(eff_date), json.loads(close_json)))
                        except Exception:
                            pass
        except Exception:
            pass

    def _get_historical_settings(self, loan_date_str, setting_type="close_settings"):
        """Instant in-memory lookup of historical settings (0 DB queries)."""
        if not loan_date_str:
            return None
        if loan_date_str in self._hist_lookup_cache:
            return self._hist_lookup_cache[loan_date_str]

        try:
            parts = loan_date_str.split('/')
            if len(parts) == 3:
                l_date = f"{parts[2]}-{parts[1]}-{parts[0]}"
            else:
                l_date = datetime.strptime(loan_date_str, "%d/%m/%Y").strftime("%Y-%m-%d")

            for eff_date, settings_dict in self._historical_settings_list:
                if eff_date <= l_date:
                    self._hist_lookup_cache[loan_date_str] = settings_dict
                    return settings_dict
        except Exception:
            pass

        self._hist_lookup_cache[loan_date_str] = None
        return None

    

    def _calculate_months(self, loan_date_str, end_date_str=None):
        cache_key = (loan_date_str, end_date_str)
        if cache_key in self._months_cache:
            return self._months_cache[cache_key]

        try:
            loan_date = datetime.strptime(loan_date_str, "%d/%m/%Y").date()
            if end_date_str:
                end_date = datetime.strptime(end_date_str, "%d/%m/%Y").date()
            else:
                end_date = date.today()
                
            if end_date < loan_date:
                self._months_cache[cache_key] = 0.0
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
                last_anniversary_date = date(last_anniversary_year, last_anniversary_month, loan_date.day)
            except ValueError:
                last_anniversary_date = date(last_anniversary_year, last_anniversary_month, monthrange(last_anniversary_year, last_anniversary_month)[1])

            days_into_current_month = (end_date - last_anniversary_date).days
            fraction = 0.0
            if days_into_current_month > 15:
                fraction = 1.0
            elif days_into_current_month >= 1:
                fraction = 0.5
            res = months + fraction
            self._months_cache[cache_key] = res
            return res
        except Exception:
            self._months_cache[cache_key] = 0.0
            return 0.0

    def load_extra_db_data(self):
        """Routes form numbers directly to their matching table by prefix instead of scanning all 7 tables."""
        if not self.search_data:
            return

        table_batches = {
            "gold_loan": [],
            "silver_loan": [],
            "BigLoanGold": [],
            "BigLoanSilver": [],
            "BoxLoanGold": [],
            "BoxLoanSilver": [],
            "temp_loans": []
        }

        for r in self.search_data:
            fno = str(r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or '').strip()
            if not fno:
                continue
            up = fno.upper()
            if up.startswith("GL"):
                table_batches["gold_loan"].append(fno)
            elif up.startswith("SL"):
                table_batches["silver_loan"].append(fno)
            elif up.startswith("BG"):
                table_batches["BigLoanGold"].append(fno)
            elif up.startswith("BS"):
                table_batches["BigLoanSilver"].append(fno)
            elif up.startswith("BXG"):
                table_batches["BoxLoanGold"].append(fno)
            elif up.startswith("BXS"):
                table_batches["BoxLoanSilver"].append(fno)
            elif up.startswith("TL"):
                table_batches["temp_loans"].append(fno)
            else:
                for t_k in ("gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"):
                    table_batches[t_k].append(fno)

        with sqlite3.connect(styles.DB_PATH) as conn:
            cur = conn.cursor()
            for t in ("gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"):
                fnos = table_batches[t]
                if not fnos:
                    continue
                for i in range(0, len(fnos), 900):
                    batch = fnos[i:i+900]
                    placeholders = ",".join("?" for _ in batch)
                    try:
                        cur.execute(
                            f"SELECT form_no, call_history, due_month_count, applied_rates, "
                            f"letter_history, address, post, pincode, name, father_name, phone, items "
                            f"FROM {t} WHERE form_no IN ({placeholders})",
                            batch
                        )
                        for r in cur.fetchall():
                            self.extra_db_map[r[0]] = {
                                'call_history': r[1],
                                'due_month_count': r[2] or 0,
                                'applied_rates': r[3],
                                'letter_history': r[4],
                                'address': r[5],
                                'post': r[6],
                                'pincode': r[7],
                                'name': r[8],
                                'father_name': r[9],
                                'phone': r[10],
                                'items': r[11]
                            }
                    except sqlite3.OperationalError:
                        pass

            temp_fnos = table_batches["temp_loans"]
            if temp_fnos:
                for i in range(0, len(temp_fnos), 900):
                    batch = temp_fnos[i:i+900]
                    placeholders = ",".join("?" for _ in batch)
                    try:
                        cur.execute(
                            f"SELECT serial_no, call_history, letter_history, address, name, phone_no "
                            f"FROM temp_loans WHERE serial_no IN ({placeholders})",
                            batch
                        )
                        for r in cur.fetchall():
                            self.extra_db_map[r[0]] = {
                                'call_history': r[1],
                                'due_month_count': 0,
                                'applied_rates': None,
                                'letter_history': r[2],
                                'address': r[3],
                                'post': '',
                                'pincode': '',
                                'name': r[4],
                                'father_name': '',
                                'phone': r[5],
                                'items': '[]'
                            }
                    except sqlite3.OperationalError:
                        pass

    def get_formatted_item_name(self, r):
        """Formats each loan's items as 'ITEM NAME-NO COUNT' with in-memory caching."""
        import re
        fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
        if fno and fno in self._formatted_item_cache:
            return self._formatted_item_cache[fno]

        extra = self.extra_db_map.get(fno, {})
        items_json = extra.get('items') or r.get('items')

        if items_json:
            try:
                items_list = json.loads(items_json) if isinstance(items_json, str) else items_json
                if isinstance(items_list, list) and items_list:
                    formatted = []
                    for it in items_list:
                        nm = str(it.get('name', '')).strip()
                        qty = it.get('qty', 1)
                        if nm:
                            formatted.append(f"{nm}-{qty}")
                    if formatted:
                        res = ", ".join(formatted)
                        if fno:
                            self._formatted_item_cache[fno] = res
                        return res
            except Exception:
                pass

        raw_item = str(r.get('item_name', '')).strip()
        if not raw_item:
            return ""
        parts = [p.strip() for p in raw_item.split(',') if p.strip()]
        out_parts = []
        for p in parts:
            m = re.match(r'^(.*?)\s*\((\d+)\)(?:-[\d.]+g)?\s*$', p, flags=re.IGNORECASE)
            if m:
                out_parts.append(f"{m.group(1).strip()}-{m.group(2)}")
            elif re.search(r'-\d+$', p):
                out_parts.append(p)
            else:
                clean_p = re.sub(r'-[\d.]+g$', '', p, flags=re.IGNORECASE).strip()
                out_parts.append(f"{clean_p}-1")
        res = ", ".join(out_parts)
        if fno:
            self._formatted_item_cache[fno] = res
        return res

    

    def _calc_loan_dues(self, row):
        l_type = str(row.get('loan_type', '')).lower()
        form_no = row.get('form_no') or row.get('loan_no') or ''
        status = row.get('status', row.get('loan_status', 'Active'))
        
        if 'big' in l_type or form_no.startswith('BG') or form_no.startswith('BS'): pfx = "big"
        elif 'box' in l_type or form_no.startswith('BX'): pfx = "box"
        else: pfx = "regular"

        amt_raw = row.get('present_amount') or row.get('amount') or row.get('loan_amount') or 0
        try:
            if isinstance(amt_raw, str): amt = float(amt_raw.replace('₹', '').replace(',', '').strip())
            else: amt = float(amt_raw)
        except Exception: amt = 0.0

        if amt <= 0: return "0", 0, 0

        loan_date = row.get('loan_date') or row.get('transaction_date')
        if not loan_date: return "0", 0, int(amt)

        closing_date = row.get('closed_date') or row.get('closing_date')
        if status in ['Closed', 'Sold'] and closing_date:
            total_months = self._calculate_months(loan_date, closing_date)
        else:
            total_months = self._calculate_months(loan_date)

        extra_data = self.extra_db_map.get(form_no, {})
        applied_rates_json = extra_data.get('applied_rates')
        active_settings = None
        
        if applied_rates_json:
            try:
                snapshot = json.loads(applied_rates_json)
                active_settings = snapshot.get("close_settings")
            except Exception: pass

        if not active_settings and loan_date:
            active_settings = self._get_historical_settings(loan_date, "close_settings")

        if not active_settings:
            active_settings = self.close_settings

        def get_setting(key, fallback):
            val = active_settings.get(f"{pfx}_{key}")
            if val is None and pfx == "regular": val = active_settings.get(key)
            return val if val is not None else fallback

        threshold = int(get_setting("close_penalty_threshold_months", 18))

        try:
            omi_raw = row.get('interest', 0)
            if isinstance(omi_raw, str): one_month_int = float(omi_raw.replace('₹', '').replace(',', '').strip())
            else: one_month_int = float(omi_raw or 0)
        except Exception: one_month_int = 0
        
        due_month_count = float(extra_data.get('due_month_count', 0))

        present_months = (total_months - 1 if one_month_int > 0 else total_months) - due_month_count
        if present_months < 0: present_months = 0
        
        present_months_display = f"{present_months:.1f}".replace('.0', '')

        if status in ['Closed', 'Sold']:
            try: rounded_int = int(float(str(row.get('total_close_int', 0)).replace('₹', '').replace(',', '').strip()))
            except: rounded_int = 0
            total_pay = int(amt) + rounded_int
            return present_months_display, rounded_int, total_pay

        is_gold = 'gold' in l_type or form_no.startswith('GL') or form_no.startswith('BG') or form_no.startswith('BXG')
        if is_gold:
            n_rate = float(get_setting("close_gold_normal_rate", 1.75)) / 100.0
            p_rate = float(get_setting("close_gold_penalty_rate", 2.0)) / 100.0
        else:
            n_rate = float(get_setting("close_silver_normal_rate", 3.0)) / 100.0
            p_rate = float(get_setting("close_silver_penalty_rate", 3.5)) / 100.0

        rate = p_rate if present_months > threshold else n_rate
        
        total_int = (amt * rate) * present_months
        rounded_int = math.ceil(total_int / 10) * 10
        total_pay = amt + rounded_int

        return present_months_display, int(rounded_int), int(total_pay)
        
    def ensure_db_columns(self):
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver", "temp_loans"]
        with sqlite3.connect(styles.DB_PATH) as conn:
            cur = conn.cursor()
            for t in tables:
                try: cur.execute(f"ALTER TABLE {t} ADD COLUMN call_history TEXT")
                except sqlite3.OperationalError: pass
                try: cur.execute(f"ALTER TABLE {t} ADD COLUMN letter_history TEXT")
                except sqlite3.OperationalError: pass
                    
    

    
                        
    def group_data(self):
        self.grouped_data.clear()
        self.phone_latest_status.clear()
        self.phone_latest_letter_status.clear()
        self.phone_latest_letter_display = {}

        for row in self.search_data:
            phone = str(row.get('phone', '')).strip()
            clean_phone = "".join(filter(str.isdigit, phone))
            
            if len(clean_phone) < 10:
                phone_key = "Not Having Number"
            else:
                phone_key = clean_phone
                
            if phone_key not in self.grouped_data:
                self.grouped_data[phone_key] = []
                
            form_no = row.get('form_no') or row.get('loan_no') or row.get('serial_no') or row.get('receipt_no')
            
            extra_data = self.extra_db_map.get(form_no, {})
            hist_str = extra_data.get('call_history')
            letter_hist_str = extra_data.get('letter_history')
            row['db_due_month_count'] = extra_data.get('due_month_count', 0)
            
            try:
                hist = json.loads(hist_str) if hist_str else []
            except json.JSONDecodeError:
                hist = []
            row['call_history_obj'] = hist
            
            try:
                l_hist = json.loads(letter_hist_str) if letter_hist_str else []
            except json.JSONDecodeError:
                l_hist = []
            row['letter_history_obj'] = l_hist
            
            self.grouped_data[phone_key].append(row)
            
        self._refresh_group_statuses()

    def _refresh_group_statuses(self):
        """Recalculates Call and Letter statuses and sent dates for all phone groups."""
        if not hasattr(self, 'phone_latest_letter_display'):
            self.phone_latest_letter_display = {}

        for phone, rows in self.grouped_data.items():
            c_statuses = []
            l_statuses = []
            latest_sent_date = ""

            for r in rows:
                c_hist = r.get('call_history_obj', [])
                if not c_hist:
                    c_statuses.append("NOT CALLED")
                else:
                    c_statuses.append(c_hist[-1].get('status', 'NOT CALLED'))
                
                l_hist = r.get('letter_history_obj', [])
                if not l_hist:
                    l_statuses.append("NOT SEND")
                else:
                    last_l = l_hist[-1]
                    stat = last_l.get('status', 'SEND')
                    l_statuses.append(stat)
                    sent_dt = last_l.get('date') or last_l.get('time', '').split(' ')[0]
                    if sent_dt:
                        latest_sent_date = sent_dt
            
            if "NOT CALLED" in c_statuses:
                self.phone_latest_status[phone] = "NOT CALLED"
            elif "CALL NOT TAKEN" in c_statuses:
                self.phone_latest_status[phone] = "CALL NOT TAKEN"
            elif "CALL TAKEN" in c_statuses:
                self.phone_latest_status[phone] = "CALL TAKEN"
            else:
                self.phone_latest_status[phone] = "NOT CALLED"
            
            if "SEND" in l_statuses and "NOT SEND" not in l_statuses:
                self.phone_latest_letter_status[phone] = "SEND"
                self.phone_latest_letter_display[phone] = f"SEND ({latest_sent_date})" if latest_sent_date else "SEND"
            elif "SEND" in l_statuses:
                # At least one loan in the group was sent
                self.phone_latest_letter_status[phone] = "SEND"
                self.phone_latest_letter_display[phone] = f"SEND ({latest_sent_date})" if latest_sent_date else "SEND"
            else:
                self.phone_latest_letter_status[phone] = "NOT SEND"
                self.phone_latest_letter_display[phone] = "NOT SEND"
            
    def build_ui(self):
        toggle_frame = tk.Frame(self, bg="#ffffff", pady=15, bd=1, relief="groove")
        toggle_frame.pack(fill="x")
        self.view_var = tk.StringVar(value="Call")
        
        tk.Radiobutton(toggle_frame, text="📞 CALL PAGE", variable=self.view_var, value="Call", 
                       indicatoron=0, width=20, font=("Arial", 12, "bold"), 
                       bg="#17a2b8", fg="white", selectcolor="#0056b3", 
                       command=self.switch_view).pack(side="left", padx=20)
        tk.Radiobutton(toggle_frame, text="✉ SEND LETTER", variable=self.view_var, value="Letter", 
                       indicatoron=0, width=20, font=("Arial", 12, "bold"), 
                       bg="#17a2b8", fg="white", selectcolor="#0056b3", 
                       command=self.switch_view).pack(side="left")

        self.container = tk.Frame(self, bg="#e6edee")
        self.container.pack(fill="both", expand=True, padx=20, pady=10)
        
        self.build_call_page()
        self.build_letter_page()
        self.switch_view()

    def setup_tooltip(self):
        self.tooltip = tk.Toplevel(self)
        self.tooltip.wm_overrideredirect(True)
        self.tooltip_label = tk.Label(self.tooltip, background="#fff9c4", relief="solid", borderwidth=1, justify="left", font=("Arial", 11), wraplength=500, padx=8, pady=5)
        self.tooltip_label.pack()
        self.tooltip.withdraw()
        
        self.call_tree.bind("<Motion>", self.on_tree_motion)
        self.call_tree.bind("<Leave>", lambda e: self.tooltip.withdraw())
        
        self.letter_tree.bind("<Motion>", self.on_tree_motion)
        self.letter_tree.bind("<Leave>", lambda e: self.tooltip.withdraw())
        
    def on_tree_motion(self, event):
        tree = event.widget
        item_id = tree.identify_row(event.y)
        column_id = tree.identify_column(event.x)
        
        if item_id and column_id:
            col_name = tree.column(column_id, "id")
            if "item_name" in col_name.lower() or "address" in col_name.lower() or "notes" in col_name.lower() or "remarks" in col_name.lower():
                text = tree.set(item_id, column_id)
                if text and text.strip() and text not in ["📋", "☑", "☐"]:
                    self.tooltip_label.config(text=text)
                    x = tree.winfo_rootx() + event.x + 15
                    y = tree.winfo_rooty() + event.y + 15
                    self.tooltip.wm_geometry(f"+{x}+{y}")
                    self.tooltip.deiconify()
                    return
        self.tooltip.withdraw()

    # ---------------------------------------------------------
    # CALL PAGE LOGIC
    # ---------------------------------------------------------
    def build_call_page(self):
        self.call_frame = tk.Frame(self.container, bg="#e6edee")
        
        filter_frame = tk.Frame(self.call_frame, bg="#e6edee")
        filter_frame.pack(fill="x", pady=5)
        
        tk.Label(filter_frame, text="Global Search:", font=("Arial", 11, "bold"), bg="#e6edee").pack(side="left", padx=(0, 5))
        self.global_search_var = tk.StringVar()
        search_entry = tk.Entry(filter_frame, textvariable=self.global_search_var, font=("Arial", 11), width=20, bg="#ffffff", relief="flat")
        search_entry.pack(side="left", padx=(0, 20), ipady=2)
        search_entry.bind("<KeyRelease>", lambda e: self.populate_call_tree())
        
        tk.Label(filter_frame, text="Filter Status:", font=("Arial", 11, "bold"), bg="#e6edee").pack(side="left")
        self.filter_var = tk.StringVar(value="All")
        
        def open_filter_dialog():
            dlg = tk.Toplevel(self)
            dlg.title("Select Status")
            dlg.geometry("280x280")
            dlg.transient(self)
            dlg.grab_set()
            options = ["All", "CALL TAKEN", "CALL NOT TAKEN", "NOT CALLED", "Not Having Number"]
            vars_ = {}
            current = self.filter_var.get().split(',')
            all_var = tk.BooleanVar(value=("All" in current))
            def on_all_toggle():
                if all_var.get():
                    for v in vars_.values(): v.set(False)
            tk.Checkbutton(dlg, text="All", variable=all_var, command=on_all_toggle, font=("Arial", 10, "bold")).pack(anchor="w", padx=20, pady=10)
            ttk.Separator(dlg).pack(fill="x")
            for opt in options[1:]:
                v = tk.BooleanVar(value=(opt in current))
                def on_opt_toggle(v=v):
                    if v.get(): all_var.set(False)
                tk.Checkbutton(dlg, text=opt, variable=v, command=on_opt_toggle, font=("Arial", 10)).pack(anchor="w", padx=20, pady=5)
                vars_[opt] = v
                
            def apply_f():
                if all_var.get(): self.filter_var.set("All")
                else:
                    sel = [opt for opt, v in vars_.items() if v.get()]
                    self.filter_var.set(",".join(sel) if sel else "All")
                dlg.destroy()
                self.populate_call_tree()
                
            tk.Button(dlg, text="Apply Filters", command=apply_f, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=("Arial", 10, "bold"), width=15).pack(pady=15)
            
        tk.Button(filter_frame, textvariable=self.filter_var, width=40, command=open_filter_dialog, bg="white", relief="groove", anchor="w").pack(side="left", padx=10)
        
        shortcut_lbl = tk.Label(filter_frame, text="Shortcuts: Ctrl+A (TAKEN) | Ctrl+S (NOT TAKEN)", font=("Arial", 10, "bold", "italic"), fg="#dc3545", bg="#e6edee")
        shortcut_lbl.pack(side="right", padx=10)
        
        counts_frame = tk.Frame(self.call_frame, bg="#e6edee")
        counts_frame.pack(fill="x", pady=5)
        
        self.total_groups_var = tk.StringVar(value="Total Groups: 0")
        self.taken_var = tk.StringVar(value="Call Taken: 0")
        self.not_taken_var = tk.StringVar(value="Call Not Taken: 0")
        self.not_called_var = tk.StringVar(value="Not Called: 0")
        
        tk.Label(counts_frame, textvariable=self.total_groups_var, font=("Arial", 10, "bold"), fg="#0d6efd", bg="#e6edee").pack(side="left", padx=10)
        tk.Label(counts_frame, text="|", fg="#ccc", bg="#e6edee").pack(side="left")
        tk.Label(counts_frame, textvariable=self.taken_var, font=("Arial", 10, "bold"), fg="#198754", bg="#e6edee").pack(side="left", padx=10)
        tk.Label(counts_frame, text="|", fg="#ccc", bg="#e6edee").pack(side="left")
        tk.Label(counts_frame, textvariable=self.not_taken_var, font=("Arial", 10, "bold"), fg="#dc3545", bg="#e6edee").pack(side="left", padx=10)
        tk.Label(counts_frame, text="|", fg="#ccc", bg="#e6edee").pack(side="left")
        tk.Label(counts_frame, textvariable=self.not_called_var, font=("Arial", 10, "bold"), fg="#6c757d", bg="#e6edee").pack(side="left", padx=10)

        tree_frame = tk.Frame(self.call_frame)
        tree_frame.pack(fill="both", expand=True)
        
        cols = ["call_status"]
        self.extended_cols = []
        for c in self.display_columns:
            cols.append(c)
            self.extended_cols.append(c)
            if c in ['present_amount', 'amount', 'loan_amount']:
                cols.extend(["calc_months", "calc_interest", "calc_total_pay"])
                self.extended_cols.extend(["calc_months", "calc_interest", "calc_total_pay"])

        self.call_tree = ttk.Treeview(tree_frame, columns=cols, show="tree headings")
        
        self.call_tree.heading("#0", text="PHONE NO")
        self.call_tree.column("#0", width=180, anchor="w")
        
        for c in cols:
            if c == "call_status":
                self.call_tree.heading(c, text="CALL STATUS / LAST CALL")
                self.call_tree.column(c, width=200, anchor="center")
            elif c == "calc_months":
                self.call_tree.heading(c, text="Total Month")
                self.call_tree.column(c, width=90, anchor="center")
            elif c == "calc_interest":
                self.call_tree.heading(c, text="Interest (₹)")
                self.call_tree.column(c, width=110, anchor="e")
            elif c == "calc_total_pay":
                self.call_tree.heading(c, text="Total Pay (₹)")
                self.call_tree.column(c, width=120, anchor="e")
            elif c.startswith("copy"):
                self.call_tree.heading(c, text="📋")
                self.call_tree.column(c, width=40, anchor="center")
            else:
                self.call_tree.heading(c, text=self.headings.get(c, c))
                w = 110
                if "address" in c.lower(): w = 350
                elif "item_name" in c.lower(): w = 350
                elif "name" in c.lower(): w = 180
                elif c in ['present_amount', 'amount', 'loan_amount']: w = 110
                self.call_tree.column(c, width=w, anchor="e" if "amount" in c.lower() else "w")
            
        scroll_y = ttk.Scrollbar(tree_frame, orient="vertical", command=self.call_tree.yview)
        scroll_x = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.call_tree.xview)
        self.call_tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        self.call_tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        
        self.call_tree.tag_configure('group_taken', font=("Arial", 11, "bold"), background="#d1e7dd", foreground="#0f5132")
        self.call_tree.tag_configure('group_not_taken', font=("Arial", 11, "bold"), background="#f8d7da", foreground="#842029")
        self.call_tree.tag_configure('group_not_called', font=("Arial", 11, "bold"), background="#fff3cd", foreground="#664d03")
        self.call_tree.tag_configure('child', background="#ffffff", foreground="black")
        
        self.populate_call_tree()
        
        self.bind("<Control-a>", lambda e: self.mark_call_status("CALL TAKEN"))
        self.bind("<Control-A>", lambda e: self.mark_call_status("CALL TAKEN"))
        self.bind("<Control-s>", lambda e: self.mark_call_status("CALL NOT TAKEN"))
        self.bind("<Control-S>", lambda e: self.mark_call_status("CALL NOT TAKEN"))
        
        self.call_tree.bind("<Return>", self.on_call_enter_key)
        self.call_tree.bind("<Double-1>", self.on_call_enter_key)
        self.call_tree.bind("<ButtonPress-1>", self.on_call_cell_click)
        
        self.call_tree.bind("<Left>", lambda e: self.call_tree.xview_scroll(-1000, "units") or "break")
        self.call_tree.bind("<Right>", lambda e: self.call_tree.xview_scroll(1000, "units") or "break")

    def get_full_address(self, r):
        form_no = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
        extra = self.extra_db_map.get(form_no, {})
        
        addr = str(extra.get('address') or r.get('address') or r.get('address_full') or '').strip()
        post = str(extra.get('post') or r.get('post') or '').strip()
        pincode = str(extra.get('pincode') or r.get('pincode') or '').strip()
        
        addr = addr.replace('\n', ', ')
        
        parts = []
        if addr: parts.append(addr)
        if post and post.lower() not in ["none", "null"]: parts.append(f"Post: {post}")
        if pincode and pincode.lower() not in ["none", "null"]: parts.append(f"Pin: {pincode}")
        
        return ", ".join(parts)

    def populate_call_tree(self):
        self.call_tree.delete(*self.call_tree.get_children())
        filters = self.filter_var.get().split(',')
        search_q = self.global_search_var.get().strip().lower()
        
        t_groups, t_taken, t_not_taken, t_not_called = 0, 0, 0, 0
        
        for phone, rows in self.grouped_data.items():
            status = self.phone_latest_status[phone]
            
            if "All" not in filters:
                if phone == "Not Having Number":
                    if "Not Having Number" not in filters: continue
                else:
                    if status not in filters: continue

            matching_rows = []
            if search_q:
                if search_q in phone.lower():
                    matching_rows = rows
                else:
                    for r in rows:
                        row_text = " ".join(str(v) for v in r.values()).lower()
                        if search_q in row_text: matching_rows.append(r)
                if not matching_rows: continue
            else:
                matching_rows = rows
                
            first_row = matching_rows[0]
            name = first_row.get('name', '')
            fname = first_row.get('father_name', '')
            addr = self.get_full_address(first_row)
            
            parent_vals = [""] * len(self.extended_cols)
            
            tag = 'group_not_called'
            if status == "CALL TAKEN": tag = 'group_taken'; t_taken += 1
            elif status == "CALL NOT TAKEN": tag = 'group_not_taken'; t_not_taken += 1
            else: t_not_called += 1
            t_groups += 1
            
            group_total_pay = 0
            child_rows_data = []
            
            for r in matching_rows:
                months, interest, t_pay = self._calc_loan_dues(r)
                group_total_pay += t_pay
                
                c_vals = []
                for c in self.extended_cols:
                    if c == "calc_months": c_vals.append(str(months))
                    elif c == "calc_interest": c_vals.append(f"₹ {interest:,}")
                    elif c == "calc_total_pay": c_vals.append(f"₹ {t_pay:,}")
                    elif c.startswith("copy"): c_vals.append("📋")
                    elif c in ['address_full', 'address']: c_vals.append(self.get_full_address(r))
                    else: c_vals.append(r.get(c, ""))
                    
                hist = r.get('call_history_obj', [])
                if hist:
                    last_call_date = hist[-1].get('time', '').split(' ')[0]
                else:
                    last_call_date = "Never"
                    
                child_rows_data.append((last_call_date, c_vals))
            
            for idx, c in enumerate(self.extended_cols):
                if c.startswith("copy"): parent_vals[idx] = "📋"
                elif c == 'name': parent_vals[idx] = name
                elif c == 'father_name': parent_vals[idx] = fname
                elif c == 'phone': parent_vals[idx] = phone
                elif c in ['address_full', 'address']: parent_vals[idx] = addr
                elif c == 'calc_total_pay': parent_vals[idx] = f"₹ {group_total_pay:,}"
            
            display_phone = phone if phone != "Not Having Number" else "No Number"
            parent_id = self.call_tree.insert("", "end", text=f"📞 {display_phone}", values=[status] + parent_vals, tags=(tag,), open=False)
            
            for last_call, c_vals in child_rows_data:
                self.call_tree.insert(parent_id, "end", text="↳", values=[last_call] + c_vals, tags=('child',))
                
        self.total_groups_var.set(f"Total Groups: {t_groups}")
        self.taken_var.set(f"Call Taken: {t_taken}")
        self.not_taken_var.set(f"Call Not Taken: {t_not_taken}")
        self.not_called_var.set(f"Not Called: {t_not_called}")
                
    def on_call_enter_key(self, event):
        sel = self.call_tree.selection()
        if sel:
            item = sel[0]
            if self.call_tree.get_children(item):
                is_open = self.call_tree.item(item, "open")
                self.call_tree.item(item, open=not is_open)
        return "break"
            
    def on_call_cell_click(self, event):
        region = self.call_tree.identify_region(event.x, event.y)
        if region == "cell":
            column_id = self.call_tree.identify_column(event.x)
            item_id = self.call_tree.identify_row(event.y)
            if not item_id: return
            
            col_name = self.call_tree.column(column_id, "id")
            
            if col_name.startswith("copy"):
                cols = self.call_tree['columns']
                idx = list(cols).index(col_name)
                
                if idx > 0:
                    target_col = cols[idx - 1]
                    copy_text = self.call_tree.set(item_id, target_col)
                    
                    if not copy_text or str(copy_text).strip() == "":
                        parent_id = self.call_tree.parent(item_id)
                        if parent_id:
                            copy_text = self.call_tree.set(parent_id, target_col)
                            
                    if (not copy_text or str(copy_text).strip() == "") and "phone" in target_col.lower():
                        target_item = self.call_tree.parent(item_id) if self.call_tree.parent(item_id) else item_id
                        text_val = self.call_tree.item(target_item, "text")
                        copy_text = text_val.replace("📞 ", "").replace("↳", "").strip()
                        if copy_text == "No Number": copy_text = ""
                        
                    if copy_text and str(copy_text) != "📋" and str(copy_text).strip():
                        self.clipboard_clear()
                        self.clipboard_append(str(copy_text).strip())
                        messagebox.showinfo("Copied", f"Copied to clipboard:\n{copy_text}", parent=self)

    def mark_call_status(self, new_status):
        sel = self.call_tree.selection()
        if not sel: 
            messagebox.showwarning("Select Target", "Please select a Phone Group to apply the Call Status.", parent=self)
            return
        
        item = sel[0]
        parent = self.call_tree.parent(item)
        group_item = parent if parent else item
        
        group_text = self.call_tree.item(group_item, "text")
        phone = group_text.replace("📞 ", "").strip()
        if phone == "No Number": phone = "Not Having Number"
        
        if not phone or phone not in self.grouped_data:
            return
            
        timestamp = datetime.now().strftime("%d/%m/%Y %I:%M %p")
        new_entry = {"status": new_status, "time": timestamp}
        
        form_nos_to_update = []
        for r in self.grouped_data[phone]:
            fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
            if fno: form_nos_to_update.append(fno)
            r['call_history_obj'].append(new_entry)
            
        self.phone_latest_status[phone] = new_status
        
        if form_nos_to_update:
            tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver", "temp_loans"]
            with sqlite3.connect(styles.DB_PATH) as conn:
                cur = conn.cursor()
                for t in tables:
                    id_col = "serial_no" if t == "temp_loans" else "form_no"
                    for fno in form_nos_to_update:
                        try:
                            cur.execute(f"SELECT call_history FROM {t} WHERE {id_col} = ?", (fno,))
                            res = cur.fetchone()
                            if res:
                                try: hist = json.loads(res[0]) if res[0] else []
                                except json.JSONDecodeError: hist = []
                                hist.append(new_entry)
                                cur.execute(f"UPDATE {t} SET call_history = ? WHERE {id_col} = ?", (json.dumps(hist), fno))
                        except sqlite3.OperationalError: pass
                conn.commit()
                            
        self.populate_call_tree()
        
        for iid in self.call_tree.get_children():
            check_phone = phone if phone != "Not Having Number" else "No Number"
            if self.call_tree.item(iid, "text").replace("📞 ", "").strip() == check_phone:
                next_item = self.call_tree.next(iid)
                if next_item:
                    self.call_tree.selection_set(next_item)
                    self.call_tree.see(next_item)
                break

    # ---------------------------------------------------------
    # LETTER PAGE LOGIC
    # ---------------------------------------------------------
    def build_letter_page(self):
        self.letter_frame = tk.Frame(self.container, bg="#e6edee")
        
        filter_frame = tk.Frame(self.letter_frame, bg="#e6edee")
        filter_frame.pack(fill="x", pady=5)
        
        tk.Label(filter_frame, text="Global Search:", font=("Arial", 10, "bold"), bg="#e6edee").pack(side="left", padx=(0, 4))
        self.letter_global_search_var = tk.StringVar()
        search_entry = tk.Entry(filter_frame, textvariable=self.letter_global_search_var, font=("Arial", 10), width=14, bg="#ffffff", relief="flat")
        search_entry.pack(side="left", padx=(0, 8), ipady=2)
        search_entry.bind("<KeyRelease>", lambda e: self.populate_letter_tree())
        
        tk.Label(filter_frame, text="Filter:", font=("Arial", 10, "bold"), bg="#e6edee").pack(side="left")
        self.letter_filter_var = tk.StringVar(value="All")
        
        def open_l_filter_dialog():
            dlg = tk.Toplevel(self)
            dlg.title("Select Status")
            dlg.geometry("280x250")
            dlg.transient(self)
            dlg.grab_set()
            options = ["All", "SEND", "NOT SEND", "Not Having Number"]
            vars_ = {}
            current = self.letter_filter_var.get().split(',')
            all_var = tk.BooleanVar(value=("All" in current))
            def on_all_toggle():
                if all_var.get():
                    for v in vars_.values(): v.set(False)
            tk.Checkbutton(dlg, text="All", variable=all_var, command=on_all_toggle, font=("Arial", 10, "bold")).pack(anchor="w", padx=20, pady=10)
            ttk.Separator(dlg).pack(fill="x")
            for opt in options[1:]:
                v = tk.BooleanVar(value=(opt in current))
                def on_opt_toggle(v=v):
                    if v.get(): all_var.set(False)
                tk.Checkbutton(dlg, text=opt, variable=v, command=on_opt_toggle, font=("Arial", 10)).pack(anchor="w", padx=20, pady=5)
                vars_[opt] = v
                
            def apply_f():
                if all_var.get(): self.letter_filter_var.set("All")
                else:
                    sel = [opt for opt, v in vars_.items() if v.get()]
                    self.letter_filter_var.set(",".join(sel) if sel else "All")
                dlg.destroy()
                self.populate_letter_tree()
                
            tk.Button(dlg, text="Apply Filters", command=apply_f, bg=styles.COLOR_ACCENT_GREEN, fg="white", font=("Arial", 10, "bold"), width=15).pack(pady=15)
            
        tk.Button(filter_frame, textvariable=self.letter_filter_var, width=12, command=open_l_filter_dialog, bg="white", relief="groove", anchor="w").pack(side="left", padx=4)

        tk.Label(filter_frame, text="Select First:", font=("Arial", 10, "bold"), bg="#e6edee", fg="#0d6efd").pack(side="left", padx=(8, 2))
        self.select_first_var = tk.StringVar()
        select_first_entry = tk.Entry(filter_frame, textvariable=self.select_first_var, font=("Arial", 10, "bold"), width=6, bg="#ffffff", justify="center", relief="solid", bd=1)
        select_first_entry.pack(side="left", padx=(0, 8), ipady=1)
        select_first_entry.bind("<KeyRelease>", self.select_first_n_groups)
        select_first_entry.bind("<Return>", self.select_first_n_groups)
        
        tk.Label(filter_frame, text="Notice Date:", font=("Arial", 10, "bold"), bg="#e6edee").pack(side="left", padx=(6, 2))
        self.letter_notice_date_var = tk.StringVar(value=datetime.today().strftime("%d/%m/%Y"))
        
        from tkcalendar import DateEntry
        date_entry = DateEntry(filter_frame, textvariable=self.letter_notice_date_var, font=("Arial", 10), width=10, date_pattern='dd/mm/y')
        date_entry.pack(side="left", padx=(0, 10))
        
        tk.Button(filter_frame, text="🖨️ Print Letters", font=("Arial", 10, "bold"), bg="#6f42c1", fg="white", width=12, relief="flat", command=self.print_letters).pack(side="left", padx=4)
        tk.Button(filter_frame, text="📐 Layout & Preview", font=("Arial", 10, "bold"), bg="#17a2b8", fg="white", width=15, relief="flat", command=self._open_letter_layout_editor).pack(side="left", padx=4)
        
        counts_frame = tk.Frame(self.letter_frame, bg="#e6edee")
        counts_frame.pack(fill="x", pady=5)
        
        self.letter_total_groups_var = tk.StringVar(value="Total Groups: 0")
        self.letter_send_var = tk.StringVar(value="Send: 0")
        self.letter_not_send_var = tk.StringVar(value="Not Send: 0")
        
        tk.Label(counts_frame, textvariable=self.letter_total_groups_var, font=("Arial", 10, "bold"), fg="#0d6efd", bg="#e6edee").pack(side="left", padx=10)
        tk.Label(counts_frame, text="|", fg="#ccc", bg="#e6edee").pack(side="left")
        tk.Label(counts_frame, textvariable=self.letter_send_var, font=("Arial", 10, "bold"), fg="#198754", bg="#e6edee").pack(side="left", padx=10)
        tk.Label(counts_frame, text="|", fg="#ccc", bg="#e6edee").pack(side="left")
        tk.Label(counts_frame, textvariable=self.letter_not_send_var, font=("Arial", 10, "bold"), fg="#dc3545", bg="#e6edee").pack(side="left", padx=10)

        tree_frame = tk.Frame(self.letter_frame)
        tree_frame.pack(fill="both", expand=True)
        
        l_cols = [
            "check", "letter_status", "loan_no", "name", "father_name", 
            "address", "post", "pincode", "sms_date", "call_date", 
            "loan_date", "loan_amount", "item_name", "loan_type"
        ]
        
        self.letter_tree = ttk.Treeview(tree_frame, columns=l_cols, show="tree headings")
        
        self.letter_tree.heading("#0", text="PHONE NO / NOTICE DATE")
        self.letter_tree.column("#0", width=200, anchor="w")
        
        self.letter_tree.heading("check", text="☑")
        self.letter_tree.column("check", width=50, anchor="center")
        self.letter_tree.heading("letter_status", text="LETTER STATUS")
        self.letter_tree.column("letter_status", width=150, anchor="center")
        self.letter_tree.heading("loan_no", text="Loan No")
        self.letter_tree.column("loan_no", width=130, anchor="center")
        self.letter_tree.heading("name", text="Name")
        self.letter_tree.column("name", width=180)
        self.letter_tree.heading("father_name", text="Father Name")
        self.letter_tree.column("father_name", width=180)
        
        self.letter_tree.heading("address", text="Address")
        self.letter_tree.column("address", width=250)
        self.letter_tree.heading("post", text="Post")
        self.letter_tree.column("post", width=120)
        self.letter_tree.heading("pincode", text="Pincode")
        self.letter_tree.column("pincode", width=100)
        
        self.letter_tree.heading("sms_date", text="Last SMS Date")
        self.letter_tree.column("sms_date", width=120, anchor="center")
        self.letter_tree.heading("call_date", text="Last Call & Status")
        self.letter_tree.column("call_date", width=200, anchor="center")
        
        self.letter_tree.heading("loan_date", text="Loan Date")
        self.letter_tree.column("loan_date", width=100, anchor="center")
        self.letter_tree.heading("loan_amount", text="Loan Amount (₹)")
        self.letter_tree.column("loan_amount", width=120, anchor="e")
        self.letter_tree.heading("item_name", text="Item Name (Name-Count)")
        self.letter_tree.column("item_name", width=300)
        self.letter_tree.heading("loan_type", text="Loan Type")
        self.letter_tree.column("loan_type", width=100, anchor="center")
            
        scroll_y = ttk.Scrollbar(tree_frame, orient="vertical", command=self.letter_tree.yview)
        scroll_x = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.letter_tree.xview)
        self.letter_tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        self.letter_tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        
        self.letter_tree.tag_configure('l_send', font=("Arial", 11, "bold"), background="#d1e7dd", foreground="#0f5132")
        self.letter_tree.tag_configure('l_not_send', font=("Arial", 11, "bold"), background="#f8d7da", foreground="#842029")
        self.letter_tree.tag_configure('l_child', background="#ffffff", foreground="black")
        
        self.letter_tree.bind("<Return>", self.on_letter_enter_key)
        self.letter_tree.bind("<Double-1>", self.on_letter_enter_key)
        self.letter_tree.bind("<ButtonPress-1>", self.on_letter_cell_click)
        self.letter_tree.bind("<Left>", lambda e: self.letter_tree.xview_scroll(-1000, "units") or "break")
        self.letter_tree.bind("<Right>", lambda e: self.letter_tree.xview_scroll(1000, "units") or "break")

    def select_first_n_groups(self, event=None):
        """Selects (☑) the first N visible groups and all their child loans in the Send Letter tree."""
        raw_val = self.select_first_var.get().strip()
        if not raw_val:
            n_count = 0
        elif raw_val.isdigit():
            n_count = int(raw_val)
        else:
            return

        self.letter_checked.clear()
        top_groups = self.letter_tree.get_children("")

        for idx, grp_iid in enumerate(top_groups):
            should_check = idx < n_count
            self.letter_checked[grp_iid] = should_check
            p_vals = list(self.letter_tree.item(grp_iid, "values"))
            if p_vals:
                p_vals[0] = "☑" if should_check else "☐"
                self.letter_tree.item(grp_iid, values=p_vals)

            for child_iid in self.letter_tree.get_children(grp_iid):
                self.letter_checked[child_iid] = should_check
                c_vals = list(self.letter_tree.item(child_iid, "values"))
                if c_vals:
                    c_vals[0] = "☑" if should_check else "☐"
                    self.letter_tree.item(child_iid, values=c_vals)

    def populate_letter_tree(self):
        if not hasattr(self, 'letter_tree'):
            return
            
        self._refresh_group_statuses()
        self.letter_tree.delete(*self.letter_tree.get_children())
        filters = self.letter_filter_var.get().split(',')
        search_q = self.letter_global_search_var.get().strip().lower()
        
        t_groups, t_send, t_not_send = 0, 0, 0
        
        for phone, rows in self.grouped_data.items():
            status = self.phone_latest_letter_status.get(phone, "NOT SEND")
            group_status_display = self.phone_latest_letter_display.get(phone, status)
            
            if "All" not in filters:
                if phone == "Not Having Number":
                    if "Not Having Number" not in filters:
                        continue
                else:
                    if status not in filters:
                        continue

            matching_rows = []
            if search_q:
                if search_q in phone.lower():
                    matching_rows = rows
                else:
                    for r in rows:
                        fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
                        extra = self.extra_db_map.get(fno, {})
                        
                        addr = str(extra.get('address') or r.get('address') or r.get('address_full') or '').strip().replace('\n', ', ')
                        post = str(extra.get('post') or r.get('post') or '').strip()
                        pincode = str(extra.get('pincode') or r.get('pincode') or '').strip()
                        fmt_item = self.get_formatted_item_name(r)
                        
                        search_vals = [r.get('name',''), r.get('father_name',''), addr, post, pincode, fmt_item, str(fno), str(r.get('amount',''))]
                        row_text = " ".join(search_vals).lower()
                        if search_q in row_text:
                            matching_rows.append(r)
                if not matching_rows:
                    continue
            else:
                matching_rows = rows
                
            first_row = matching_rows[0]
            name = first_row.get('name', '')
            fname = first_row.get('father_name', '')
            
            fno_first = first_row.get('form_no') or first_row.get('loan_no') or first_row.get('serial_no') or first_row.get('receipt_no')
            extra_first = self.extra_db_map.get(fno_first, {})
            addr = str(extra_first.get('address') or first_row.get('address') or first_row.get('address_full') or '').strip().replace('\n', ', ')
            post = str(extra_first.get('post') or first_row.get('post') or '').strip()
            pincode = str(extra_first.get('pincode') or first_row.get('pincode') or '').strip()
            
            group_loan_nos = ", ".join(
                str(r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or '')
                for r in matching_rows
            )

            tag = 'l_send' if status == "SEND" else 'l_not_send'
            if status == "SEND":
                t_send += 1
            else:
                t_not_send += 1
            t_groups += 1
            
            group_iid = f"l_grp_{phone}"
            is_checked = self.letter_checked.get(group_iid, False)
            check_str = "☑" if is_checked else "☐"
            
            p_vals = [check_str, group_status_display, group_loan_nos, name, fname, addr, post, pincode, "", "", "", "", "", ""]
            
            display_phone = phone if phone != "Not Having Number" else "No Number"
            self.letter_tree.insert("", "end", iid=group_iid, text=f"📞 {display_phone}", values=p_vals, tags=(tag,), open=False)
            
            for r in matching_rows:
                fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or ''
                child_iid = f"l_chd_{fno}_{phone}"
                
                c_is_checked = self.letter_checked.get(child_iid, False)
                c_check_str = "☑" if c_is_checked else "☐"
                
                l_hist = r.get('letter_history_obj', [])
                if l_hist:
                    last_l = l_hist[-1]
                    l_sent_dt = last_l.get('date') or last_l.get('time', '').split(' ')[0]
                    l_notice_dt = last_l.get('notice_date', '')
                    child_status_display = f"SEND ({l_sent_dt})" if l_sent_dt else "SEND"
                    child_tree_text = f"↳ Notice: {l_notice_dt}" if l_notice_dt else (f"↳ {l_sent_dt}" if l_sent_dt else "↳")
                else:
                    child_status_display = "NOT SEND"
                    child_tree_text = "↳"

                extra = self.extra_db_map.get(fno, {})
                c_addr = str(extra.get('address') or r.get('address') or r.get('address_full') or '').strip().replace('\n', ', ')
                c_post = str(extra.get('post') or r.get('post') or '').strip()
                c_pin = str(extra.get('pincode') or r.get('pincode') or '').strip()
                
                l_date = r.get('loan_date') or r.get('transaction_date', '')
                amt_raw = r.get('present_amount') or r.get('amount') or r.get('loan_amount') or 0
                try:
                    amt = f"₹ {float(str(amt_raw).replace('₹', '').replace(',', '').strip()):,.2f}"
                except Exception:
                    amt = str(amt_raw)
                
                sms_date = str(r.get('last_sms_date') or '').strip()
                if not sms_date or sms_date.lower() in ['null', 'none']:
                    sms_date = "Never"
                    
                c_hist = r.get('call_history_obj', [])
                if c_hist:
                    last_call = c_hist[-1]
                    call_time = last_call.get('time', '').split(' ')[0]
                    call_stat = last_call.get('status', 'Unknown')
                    call_info = f"{call_time} ({call_stat})"
                else:
                    call_info = "Never Called"
                
                c_vals = [
                    c_check_str, child_status_display, fno, r.get('name', ''), r.get('father_name', ''), 
                    c_addr, c_post, c_pin, sms_date, call_info, l_date, amt, 
                    self.get_formatted_item_name(r), r.get('loan_type', '')
                ]
                
                self.letter_tree.insert(group_iid, "end", iid=child_iid, text=child_tree_text, values=c_vals, tags=('l_child',))
                
        self.letter_total_groups_var.set(f"Total Groups: {t_groups}")
        self.letter_send_var.set(f"Send: {t_send}")
        self.letter_not_send_var.set(f"Not Send: {t_not_send}")

    def on_letter_enter_key(self, event):
        sel = self.letter_tree.selection()
        if sel:
            item = sel[0]
            if self.letter_tree.get_children(item):
                is_open = self.letter_tree.item(item, "open")
                self.letter_tree.item(item, open=not is_open)
        return "break"
        
    def on_letter_cell_click(self, event):
        region = self.letter_tree.identify_region(event.x, event.y)
        if region == "cell":
            column_id = self.letter_tree.identify_column(event.x)
            item_id = self.letter_tree.identify_row(event.y)
            if not item_id: return
            
            col_name = self.letter_tree.column(column_id, "id")
            
            if col_name == "check":
                is_checked = self.letter_checked.get(item_id, False)
                new_state = not is_checked
                self.letter_checked[item_id] = new_state
                
                vals = list(self.letter_tree.item(item_id, "values"))
                vals[0] = "☑" if new_state else "☐"
                self.letter_tree.item(item_id, values=vals)
                
                children = self.letter_tree.get_children(item_id)
                if children:
                    for child in children:
                        self.letter_checked[child] = new_state
                        c_vals = list(self.letter_tree.item(child, "values"))
                        c_vals[0] = "☑" if new_state else "☐"
                        self.letter_tree.item(child, values=c_vals)
                
                parent = self.letter_tree.parent(item_id)
                if parent:
                    siblings = self.letter_tree.get_children(parent)
                    all_checked = all(self.letter_checked.get(sib, False) for sib in siblings)
                    self.letter_checked[parent] = all_checked
                    p_vals = list(self.letter_tree.item(parent, "values"))
                    p_vals[0] = "☑" if all_checked else "☐"
                    self.letter_tree.item(parent, values=p_vals)

    def _get_default_letter_layout(self):
        """Returns the default layout for 215.9 x 355.6 mm Legal paper with explicit widths & heights."""
        return {
            "top_cross": {
                "top": 8.0, "left": 108.0, "width": 120.0, "height": 12.0,
                "font_size": 10, "color": "#0000CC",
                "justify": "center", "border": False,
                "text": "+\nபுனித சந்தியாகப்பர் துணை"
            },
            "main_title": {
                "top": 20.0, "left": 108.0, "width": 130.0, "height": 14.0,
                "font_size": 18, "color": "#0000CC",
                "justify": "center", "border": True,
                "text": "பகிரங்க ஏல அறிவிப்பு"
            },
            "notice_date": {
                "top": 36.0, "left": 148.0, "width": 55.0, "height": 8.0,
                "font_size": 11, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "தேதி: {date}"
            },
            "shop_address": {
                "top": 44.0, "left": 108.0, "width": 125.0, "height": 30.0,
                "font_size": 13, "color": "#0000CC",
                "justify": "center", "border": True,
                "text": "நியூ ஜீவாஅன் கோ.,\nநகை அடகு கடை,\n9, மலையாண்டித் தெரு, நகைக்கடை சந்து,\nமணப்பாறை - 621-306."
            },
            "intro_text": {
                "top": 78.0, "left": 108.0, "width": 175.0, "height": 12.0,
                "font_size": 9, "color": "#0000CC",
                "justify": "center", "border": False,
                "text": "தாங்கள் எங்களிடம் அடகுவைத்து மீட்கப்படாமலிருக்கும் கெடுவு கடந்த தங்கம், வெள்ளி நகைகளை\nரெவின்யூ டிவிசன் ஆபீஸர் (R.D.O) உத்திரவுடன்"
            },
            "warning_text": {
                "top": 92.0, "left": 108.0, "width": 165.0, "height": 16.0,
                "font_size": 14, "color": "#0000CC",
                "justify": "center", "border": False,
                "text": "பகிரங்க ஏலம் விடப்படும் என்பதை அறியவும்.\nஇதுவே கடைசி அறிவிப்பு"
            },
            "points_text": {
                "top": 112.0, "left": 22.0, "width": 172.0, "height": 42.0,
                "font_size": 9, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": (
                    "I.     இதுவரை பல நோட்டீஸ்கள் அனுப்பியும் எந்தவித பதிலும் இல்லை.\n"
                    "II.    இனியும் அலட்சியமாக இருந்தால் நாங்கள் பொறுப்பல்ல.\n"
                    "III.   ஏல நிபந்தனைகளை அனுசரிப்பதே முறை.\n"
                    "IV.    புத்தக வடிவிலான கேட்லாக்தான் இது. இதுவே கடைசி கேட்லாக்.\n"
                    "V.     ஏலம் விடப்பட்ட நகைகளை........................தேதிக்குப்பின் வந்து கேட்டால் அதற்கு நாங்கள் பொறுப்பல்ல.\n"
                    "VI.    இதுவே நாங்கள் அனுப்பும் கடைசி நோட்டீஸ்."
                )
            },
            "loan_table": {
                "top": 158.0, "left": 22.0, "width": 172.0, "height": 62.0,
                "font_size": 10, "color": "#0000CC",
                "header_font_size": 10, "header_color": "#0000CC",
                "justify": "left", "border": True,
                "text": "[ LOAN TABLE ]"
            },
            "footer": {
                "top": 232.0, "left": 108.0, "width": 175.0, "height": 10.0,
                "font_size": 11, "color": "#DD0000",
                "justify": "center", "border": False,
                "text": "குறிப்பு: வரும் பொழுது இந்த நோட்டிசை அவசியம் கொண்டு வர வேண்டும்."
            },
            "ack_title": {
                "top": 252.0, "left": 108.0, "width": 120.0, "height": 10.0,
                "font_size": 11, "color": "#0000CC",
                "justify": "center", "border": False,
                "text": "பதிவு அஞ்சல்/ஒப்புதல் அட்டை"
            },
            "sender_title": {
                "top": 265.0, "left": 18.0, "width": 75.0, "height": 8.0,
                "font_size": 11, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "அனுப்புனர்:"
            },
            "sender_details": {
                "top": 275.0, "left": 18.0, "width": 85.0, "height": 32.0,
                "font_size": 10, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": (
                    "நியூ ஜீவா அன் கோ.,\n"
                    "நகை அடகு கடை,\n"
                    "9, மலையாண்டித் தெரு, நகைக்கடை சந்து,\n"
                    "மணப்பாறை 621 306.\n"
                    "MOB NO: 9787782533"
                )
            },
            "receiver_title": {
                "top": 265.0, "left": 110.0, "width": 60.0, "height": 8.0,
                "font_size": 11, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "பெறுநர்:"
            },
            "receiver_name": {
                "top": 273.0, "left": 122.0, "width": 82.0, "height": 18.0,
                "font_size": 11, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "திரு:\n{name} ,\n{father_name}"
            },
            "receiver_address": {
                "top": 293.0, "left": 122.0, "width": 82.0, "height": 16.0,
                "font_size": 10, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "{address},\n{post} - {pincode},"
            },
            "receiver_phone": {
                "top": 308.0, "left": 122.0, "width": 82.0, "height": 10.0,
                "font_size": 10, "color": "#0000CC",
                "justify": "left", "border": False,
                "text": "Cell: {phone}"
            }
        }


    def _get_placeholder_values(self, phone, rows, notice_date):
        """Builds a dictionary of all dynamic column values for a specific customer group."""
        first_row = rows[0] if rows else {}
        fno_first = first_row.get('form_no') or first_row.get('loan_no') or first_row.get('serial_no') or first_row.get('receipt_no') or ''
        extra_first = self.extra_db_map.get(fno_first, {})

        cust_name = str(extra_first.get('name') or first_row.get('name') or '').strip()
        father_name = str(extra_first.get('father_name') or first_row.get('father_name') or '').strip()
        addr_line = str(extra_first.get('address') or first_row.get('address') or first_row.get('address_full') or '').strip().replace('\n', ', ')
        post_line = str(extra_first.get('post') or first_row.get('post') or '').strip()
        pin_line = str(extra_first.get('pincode') or first_row.get('pincode') or '').strip()

        if post_line.lower() in ['none', 'null']:
            post_line = ''
        if pin_line.lower() in ['none', 'null']:
            pin_line = ''

        sms_date = str(first_row.get('last_sms_date') or '').strip()
        if not sms_date or sms_date.lower() in ['null', 'none']:
            sms_date = "Never"

        c_hist = first_row.get('call_history_obj', [])
        if c_hist:
            last_call = c_hist[-1]
            call_info = f"{last_call.get('time', '').split(' ')[0]} ({last_call.get('status', 'Unknown')})"
        else:
            call_info = "Never Called"

        form_nos_list, dates_list, items_list, amts_list = [], [], [], []
        for r in rows:
            fn = str(r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or '')
            ld = str(r.get('loan_date') or r.get('transaction_date') or '')
            it = self.get_formatted_item_name(r)
            amt_raw = r.get('present_amount') or r.get('amount') or r.get('loan_amount') or 0
            try:
                amt_str = f"₹ {float(str(amt_raw).replace('₹', '').replace(',', '').strip()):,.2f}"
            except Exception:
                amt_str = str(amt_raw)
            if fn: form_nos_list.append(fn)
            if ld: dates_list.append(ld)
            if it: items_list.append(it)
            if amt_str: amts_list.append(amt_str)

        db_phone = str(extra_first.get('phone') or first_row.get('phone') or '').strip()
        display_phone = phone if phone != "Not Having Number" else db_phone
        letter_status = self.phone_latest_letter_status.get(phone, "NOT SEND")
        current_date_str = datetime.now().strftime("%d/%m/%Y")

        return {
            "{phone}": display_phone,
            "{letter_status}": letter_status,
            "{name}": cust_name,
            "{father_name}": father_name,
            "{address}": addr_line,
            "{post}": post_line,
            "{pincode}": pin_line,
            "{sms_date}": sms_date,
            "{call_date}": call_info,
            "{loan_date}": ", ".join(dates_list),
            "{loan_amount}": ", ".join(amts_list),
            "{item_name}": ", ".join(items_list),
            "{loan_type}": str(first_row.get('loan_type', '')),
            "{form_no}": ", ".join(form_nos_list),
            "{date}": notice_date,
            "{current_date}": current_date_str
        }

    def _resolve_element_text(self, key, raw_text, ph_map):
        """
        Replaces all placeholders with dynamic customer data for the current group.
        Also ensures receiver and date fields dynamically update even if static text was saved earlier.
        """
        content = str(raw_text or "")

        if "{" not in content:
            if key == "receiver_name" or key.startswith("col_name_"):
                fname = ph_map.get("{father_name}", "")
                content = f"திரு:\n{ph_map.get('{name}', '')}" + (f" ,\n{fname}" if fname else "")
            elif key.startswith("col_father_name_"):
                content = ph_map.get("{father_name}", "")
            elif key == "receiver_address" or key.startswith("col_address_"):
                addr = ph_map.get("{address}", "")
                post = ph_map.get("{post}", "")
                pin = ph_map.get("{pincode}", "")
                post_pin = f"{post} - {pin}".strip(" -")
                content = f"{addr},\n{post_pin}," if post_pin else addr
            elif key.startswith("col_post_"):
                content = ph_map.get("{post}", "")
            elif key.startswith("col_pincode_"):
                content = ph_map.get("{pincode}", "")
            elif key == "receiver_phone" or key.startswith("col_phone_"):
                content = f"Cell: {ph_map.get('{phone}', '')}"
            elif key.startswith("col_current_date_"):
                content = ph_map.get("{current_date}", datetime.now().strftime("%d/%m/%Y"))
            elif key == "receiver_details":
                addr = ph_map.get("{address}", "")
                post = ph_map.get("{post}", "")
                pin = ph_map.get("{pincode}", "")
                post_pin = f"{post} - {pin}".strip(" -")
                content = (
                    f"பெறுநர்:\nதிரு:\n{ph_map.get('{name}', '')} ,\n{ph_map.get('{father_name}', '')}\n"
                    f"{addr},\n{post_pin}\nCell: {ph_map.get('{phone}', '')}"
                )

        for k_ph, v_ph in ph_map.items():
            content = content.replace(k_ph, str(v_ph))

        return content

    def _open_letter_layout_editor(self):
        import os, json
        from tkinter import colorchooser

        editor = tk.Toplevel(self)
        editor.title("Professional Letter Layout Editor — Legal Size (215.9 × 355.6 mm)")
        editor.geometry("1300x840")
        editor.minsize(950, 650)
        editor.resizable(True, True)
        editor.grab_set()
        editor.configure(bg="#e6edee")

        config_path = os.path.join(os.path.dirname(os.path.abspath(styles.DB_PATH)), 'letter_layout.json')
        defaults = self._get_default_letter_layout()

        self.ll_layout = {k: v.copy() for k, v in defaults.items()}

        saved_data = styles.load_json_with_db_fallback(config_path, {})
        if isinstance(saved_data, dict) and saved_data.get("_layout_version") == 3:
            elements = saved_data.get("elements", {})
            if elements:
                for k, v in elements.items():
                    base_def = defaults.get(k, {"width": 85.0, "height": 15.0, "header_font_size": 10, "header_color": "#0000CC"}).copy()
                    base_def.update(v)
                    self.ll_layout[k] = base_def

        PAPER_W_MM = 215.9
        PAPER_H_MM = 355.6
        self.ll_scale = 2.8

        left_outer = tk.Frame(editor, bg="#e6edee", width=445)
        left_outer.pack(side="left", fill="y", padx=10, pady=10)
        left_outer.pack_propagate(False)

        right_panel = tk.LabelFrame(
            editor,
            text=" 👁️ Live WYSIWYG Legal Paper Preview (215.9 × 355.6 mm) — Drag Inside to Move | Drag Red Dotted Edge to Resize ",
            font=("Arial", 10, "bold"), bg="#d0d7de", padx=5, pady=5
        )
        right_panel.pack(side="right", fill="both", expand=True, padx=(0, 10), pady=10)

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
        sel_lf = tk.LabelFrame(left_outer, text=" 1. Selected Layout Element ", font=("Arial", 10, "bold"), bg="#e6edee", padx=8, pady=5)
        sel_lf.pack(fill="x", pady=(0, 6))

        self.ll_active_item = tk.StringVar(value=next(iter(self.ll_layout.keys()), "main_title"))
        self.ll_combo = ttk.Combobox(sel_lf, textvariable=self.ll_active_item, values=list(self.ll_layout.keys()), state="readonly", font=("Arial", 10, "bold"), width=26)
        self.ll_combo.pack(side="left", padx=(0, 6), fill="x", expand=True)

        def delete_selected_element():
            key = self.ll_active_item.get()
            if not key or key not in self.ll_layout:
                return
            if len(self.ll_layout) <= 1:
                messagebox.showwarning("Cannot Delete", "At least one element must remain on the layout.", parent=editor)
                return
            if messagebox.askyesno("Delete Element", f"Remove '{key}' from the letter layout?", parent=editor):
                del self.ll_layout[key]
                remaining = list(self.ll_layout.keys())
                self.ll_combo['values'] = remaining
                self.ll_active_item.set(remaining[0])
                load_element_data()
                render_all()

        tk.Button(sel_lf, text="🗑️ Delete", font=("Arial", 9, "bold"), bg="#dc3545", fg="white", relief="flat", command=delete_selected_element).pack(side="right")

        # 2. Position, Box Size, Font, Color & Table Header Options
        controls_lf = tk.LabelFrame(left_outer, text=" 2. Position, Box Size, Font & Table Header Style ", font=("Arial", 10, "bold"), bg="#e6edee", padx=8, pady=5)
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
        tk.Spinbox(controls_lf, from_=0.0, to=350.0, increment=1.0, textvariable=self.ll_top, width=7, font=("Arial", 9)).grid(row=0, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Left (X mm):", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=0, column=2, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=0.0, to=210.0, increment=1.0, textvariable=self.ll_left, width=7, font=("Arial", 9)).grid(row=0, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Width (mm):", bg="#e6edee", font=("Arial", 9, "bold"), fg="#b30000").grid(row=1, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=15.0, to=205.0, increment=1.0, textvariable=self.ll_width, width=7, font=("Arial", 9)).grid(row=1, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Height (mm):", bg="#e6edee", font=("Arial", 9, "bold"), fg="#b30000").grid(row=1, column=2, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=5.0, to=250.0, increment=1.0, textvariable=self.ll_height, width=7, font=("Arial", 9)).grid(row=1, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Font Size:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Spinbox(controls_lf, from_=6, to=42, textvariable=self.ll_font_size, width=7, font=("Arial", 9)).grid(row=2, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Font Color:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=2, column=2, sticky="w", pady=3)
        def _pick_color():
            color = colorchooser.askcolor(initialcolor=self.ll_color.get(), parent=editor)[1]
            if color:
                self.ll_color.set(color)
                self.color_btn.config(bg=color)
                update_canvas()
        self.color_btn = tk.Button(controls_lf, text="      ", command=_pick_color, relief="solid", bd=1, cursor="hand2")
        self.color_btn.grid(row=2, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Tbl Hdr Font:", bg="#e6edee", font=("Arial", 9, "bold"), fg="#004085").grid(row=3, column=0, sticky="w", pady=3)
        self.hdr_font_spin = tk.Spinbox(controls_lf, from_=6, to=36, textvariable=self.ll_hdr_font_size, width=7, font=("Arial", 9))
        self.hdr_font_spin.grid(row=3, column=1, sticky="w", padx=4)

        tk.Label(controls_lf, text="Tbl Hdr Color:", bg="#e6edee", font=("Arial", 9, "bold"), fg="#004085").grid(row=3, column=2, sticky="w", pady=3)
        def _pick_hdr_color():
            color = colorchooser.askcolor(initialcolor=self.ll_hdr_color.get(), parent=editor)[1]
            if color:
                self.ll_hdr_color.set(color)
                self.hdr_color_btn.config(bg=color)
                update_canvas()
        self.hdr_color_btn = tk.Button(controls_lf, text="      ", command=_pick_hdr_color, relief="solid", bd=1, cursor="hand2")
        self.hdr_color_btn.grid(row=3, column=3, sticky="w", padx=4)

        tk.Label(controls_lf, text="Alignment:", bg="#e6edee", font=("Arial", 9, "bold")).grid(row=4, column=0, sticky="w", pady=3)
        align_cb = ttk.Combobox(controls_lf, textvariable=self.ll_justify, values=["left", "center", "right"], state="readonly", width=8, font=("Arial", 9))
        align_cb.grid(row=4, column=1, sticky="w", padx=4)

        tk.Checkbutton(controls_lf, text="Draw Box Border", variable=self.ll_border, bg="#e6edee", font=("Arial", 9, "bold"), command=lambda: update_canvas()).grid(row=4, column=2, columnspan=2, sticky="w", padx=4)

        # 3. Clickable Column Placeholders
        ph_lf = tk.LabelFrame(left_outer, text=" 3. Send Letter Columns (Click to Add & Drag) ", font=("Arial", 10, "bold"), bg="#e6edee", padx=6, pady=5)
        ph_lf.pack(fill="x", pady=(0, 6))

        self.ph_mode_var = tk.StringVar(value="new")
        mode_row = tk.Frame(ph_lf, bg="#e6edee")
        mode_row.pack(fill="x", pady=(0, 4))
        tk.Radiobutton(mode_row, text="➕ Create New Draggable Label", variable=self.ph_mode_var, value="new", bg="#e6edee", font=("Arial", 8, "bold"), fg="#0d6efd").pack(side="left")
        tk.Radiobutton(mode_row, text="📎 Insert into Text Box", variable=self.ph_mode_var, value="insert", bg="#e6edee", font=("Arial", 8, "bold"), fg="#198754").pack(side="left", padx=8)

        placeholder_columns = [
            ("📞 Phone", "phone", "{phone}"),
            ("📨 Status", "letter_status", "{letter_status}"),
            ("👤 Name", "name", "{name}"),
            ("👨 Father", "father_name", "{father_name}"),
            ("🏠 Address", "address", "{address}"),
            ("📮 Post", "post", "{post}"),
            ("📍 Pincode", "pincode", "{pincode}"),
            ("💬 SMS Date", "sms_date", "{sms_date}"),
            ("📲 Call Date", "call_date", "{call_date}"),
            ("📅 Loan Date", "loan_date", "{loan_date}"),
            ("💰 Amount", "loan_amount", "{loan_amount}"),
            ("💍 Item Name", "item_name", "{item_name}"),
            ("🏷️ Loan Type", "loan_type", "{loan_type}"),
            ("🔢 Form No", "form_no", "{form_no}"),
            ("🗓️ Notice Date", "notice_date", "{date}"),
            ("📆 Current Date", "current_date", "{current_date}"),
            ("📝 Custom Text", "custom_text", "புதிய வாசகம்"),
        ]

        btn_grid = tk.Frame(ph_lf, bg="#e6edee")
        btn_grid.pack(fill="x")

        def on_placeholder_click(col_key, tag_text):
            if self.ph_mode_var.get() == "insert":
                self.ll_text_box.insert(tk.INSERT, tag_text)
                update_canvas()
            else:
                idx = 1
                new_key = f"col_{col_key}_{idx}"
                while new_key in self.ll_layout:
                    idx += 1
                    new_key = f"col_{col_key}_{idx}"

                y_frac = self.ll_canvas.yview()[0]
                spawn_top = round(max(15.0, min(330.0, (y_frac * PAPER_H_MM) + 40.0)), 1)
                self.ll_layout[new_key] = {
                    "top": spawn_top,
                    "left": 40.0,
                    "width": 75.0,
                    "height": 12.0,
                    "font_size": 11,
                    "color": "#0000CC",
                    "header_font_size": 10,
                    "header_color": "#0000CC",
                    "justify": "left",
                    "border": False,
                    "text": tag_text
                }
                self.ll_combo['values'] = list(self.ll_layout.keys())
                self.ll_active_item.set(new_key)
                load_element_data()
                render_all()

        for i, (btn_lbl, col_key, tag_txt) in enumerate(placeholder_columns):
            r_idx, c_idx = divmod(i, 4)
            btn_grid.columnconfigure(c_idx, weight=1)
            b = tk.Button(
                btn_grid, text=btn_lbl, font=("Arial", 8, "bold"),
                bg="#ffffff", fg="#004085", activebackground="#cce5ff",
                relief="groove", bd=1, pady=2, cursor="hand2",
                command=lambda ck=col_key, tt=tag_txt: on_placeholder_click(ck, tt)
            )
            b.grid(row=r_idx, column=c_idx, sticky="ew", padx=2, pady=2)

        # 4. Text Content Editor
        txt_lf = tk.LabelFrame(left_outer, text=" 4. Edit Selected Element Text ", font=("Arial", 10, "bold"), bg="#e6edee", padx=6, pady=5)
        txt_lf.pack(fill="both", expand=True, pady=(0, 6))

        self.ll_text_box = tk.Text(txt_lf, font=("Arial", 10), height=5, wrap="word")
        self.ll_text_box.pack(fill="both", expand=True)

        # Sample Customer Data for Live Preview
        sample_phone = next(iter(self.grouped_data.keys()), "9876543210")
        sample_rows = self.grouped_data.get(sample_phone, [{}])
        notice_dt = getattr(self, 'letter_notice_date_var', tk.StringVar(value=datetime.today().strftime("%d/%m/%Y"))).get()
        current_dt_str = datetime.now().strftime("%d/%m/%Y")
        preview_ph_map = self._get_placeholder_values(sample_phone, sample_rows, notice_dt)
        preview_ph_map["{current_date}"] = current_dt_str
        if not preview_ph_map.get("{name}"):
            preview_ph_map.update({
                "{phone}": "9876543210", "{letter_status}": "NOT SEND",
                "{name}": "மாதிரி வாடிக்கையாளர்", "{father_name}": "தந்தை பெயர்",
                "{address}": "12, மெயின் ரோடு", "{post}": "மணப்பாறை",
                "{pincode}": "621306", "{sms_date}": "15/10/2026",
                "{call_date}": "18/10/2026 (CALL TAKEN)", "{loan_date}": "10/01/2025",
                "{loan_amount}": "₹ 25,000.00", "{item_name}": "செயின்-1, மோதிரம்-1",
                "{loan_type}": "Gold", "{form_no}": "GL-A-00105",
                "{date}": notice_dt, "{current_date}": current_dt_str
            })

        self.ll_drag_data = {"mode": None, "key": None, "x": 0, "y": 0}
        self.ll_element_bboxes = {}
        self._is_updating = False

        def replace_placeholders_for_preview(key, raw_str):
            return self._resolve_element_text(key, raw_str, preview_ph_map)

        def load_element_data(*args):
            key = self.ll_active_item.get()
            if key not in self.ll_layout:
                return
            self._is_updating = True
            data = self.ll_layout[key]
            self.ll_top.set(round(float(data.get("top", 10.0)), 1))
            self.ll_left.set(round(float(data.get("left", 10.0)), 1))
            self.ll_width.set(round(float(data.get("width", 172.0 if key == "loan_table" else 85.0)), 1))
            self.ll_height.set(round(float(data.get("height", 62.0 if key == "loan_table" else 15.0)), 1))
            self.ll_font_size.set(int(data.get("font_size", 11)))
            self.ll_color.set(data.get("color", "#0000CC"))
            self.ll_hdr_font_size.set(int(data.get("header_font_size", data.get("font_size", 10))))
            self.ll_hdr_color.set(data.get("header_color", data.get("color", "#0000CC")))
            self.ll_justify.set(data.get("justify", "left"))
            self.ll_border.set(bool(data.get("border", False)))
            self.color_btn.config(bg=data.get("color", "#0000CC"))
            self.hdr_color_btn.config(bg=data.get("header_color", data.get("color", "#0000CC")))

            self.ll_text_box.delete("1.0", tk.END)
            self.ll_text_box.insert("1.0", data.get("text", ""))
            self._is_updating = False
            render_all()

        def update_canvas(*args):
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
            render_all()

        def render_all():
            SCALE = self.ll_scale
            pad_x, pad_y = 20, 20
            pw = int(PAPER_W_MM * SCALE)
            ph = int(PAPER_H_MM * SCALE)

            self.ll_canvas.delete("all")
            self.ll_element_bboxes.clear()
            self.ll_canvas.configure(scrollregion=(0, 0, pw + pad_x * 2, ph + pad_y * 2))

            self.ll_canvas.create_rectangle(pad_x + 5, pad_y + 5, pad_x + pw + 5, pad_y + ph + 5, fill="#555e68", outline="")
            self.ll_canvas.create_rectangle(pad_x, pad_y, pad_x + pw, pad_y + ph, fill="#ffffff", outline="#222222", width=2)

            for mm in range(10, int(PAPER_W_MM), 10):
                gx = pad_x + mm * SCALE
                self.ll_canvas.create_line(gx, pad_y, gx, pad_y + ph, fill="#f1f5f9", dash=(2, 2))
            for mm in range(10, int(PAPER_H_MM), 10):
                gy = pad_y + mm * SCALE
                self.ll_canvas.create_line(pad_x, gy, pad_x + pw, gy, fill="#f1f5f9", dash=(2, 2))

            active_key = self.ll_active_item.get()

            for key, conf in self.ll_layout.items():
                x = pad_x + float(conf.get("left", 15.0)) * SCALE
                y = pad_y + float(conf.get("top", 15.0)) * SCALE
                w_mm = float(conf.get("width", 172.0 if key == "loan_table" else 85.0))
                h_mm = float(conf.get("height", 62.0 if key == "loan_table" else 15.0))
                pt_size = int(conf.get("font_size", 11))
                px_font = max(8, int(round(pt_size * 0.3528 * SCALE)))
                c = conf.get("color", "#0000CC")
                just = conf.get("justify", "left")
                has_border = bool(conf.get("border", False))
                tag_group = f"el_{key}"

                if key == "loan_table":
                    tw = w_mm * SCALE
                    th = h_mm * SCALE
                    hdr_pt = int(conf.get("header_font_size", pt_size))
                    hdr_px_font = max(8, int(round(hdr_pt * 0.3528 * SCALE)))
                    hdr_c = conf.get("header_color", c)
                    header_h = max(10.0 * SCALE, hdr_px_font * 2.2)
                    col_splits = [0.0, 0.22, 0.42, 0.72, 0.92, 1.0]

                    self.ll_canvas.create_rectangle(x, y, x + tw, y + th, outline=c, width=2, fill="#ffffff", tags=("draggable", tag_group))
                    self.ll_canvas.create_line(x, y + header_h, x + tw, y + header_h, fill=c, width=2, tags=("draggable", tag_group))

                    for sp in col_splits[1:-1]:
                        cx = x + tw * sp
                        top_y = y + (header_h * 0.5 if sp == 0.92 else 0)
                        self.ll_canvas.create_line(cx, top_y, cx, y + th, fill=c, width=1, tags=("draggable", tag_group))

                    headers = [
                        (0.015, "அடகு எண்"),
                        (0.23, "அடகு தேதி"),
                        (0.43, "நகை விபரம்"),
                        (0.73, "அசல் தொகை\nரூ.          பை")
                    ]
                    for h_off, h_txt in headers:
                        self.ll_canvas.create_text(
                            x + tw * h_off, y + 4, text=h_txt, anchor="nw",
                            font=("Arial", -hdr_px_font, "bold"), fill=hdr_c,
                            tags=("draggable", tag_group)
                        )

                    ry = y + header_h + 6
                    item_col_w = max(25, int(tw * 0.28))
                    for r_data in sample_rows[:3]:
                        fn = str(r_data.get('form_no') or r_data.get('loan_no') or 'GL-A-00105')
                        ld = str(r_data.get('loan_date') or '10/01/2025')
                        it = self.get_formatted_item_name(r_data) or "செயின்-1, மோதிரம்-1"
                        amt_raw = r_data.get('present_amount') or r_data.get('amount') or 25000
                        try:
                            amt_s = f"{float(str(amt_raw).replace('₹', '').replace(',', '').strip()):,.0f}"
                        except Exception:
                            amt_s = str(amt_raw)
                        self.ll_canvas.create_text(x + tw * 0.015, ry, text=fn, anchor="nw", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                        self.ll_canvas.create_text(x + tw * 0.23, ry, text=ld, anchor="nw", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                        it_id = self.ll_canvas.create_text(x + tw * 0.43, ry, text=it, anchor="nw", font=("Arial", -px_font, "bold"), fill=c, width=item_col_w, tags=("draggable", tag_group))
                        self.ll_canvas.create_text(x + tw * 0.90, ry, text=amt_s, anchor="ne", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                        self.ll_canvas.create_text(x + tw * 0.93, ry, text="00", anchor="nw", font=("Arial", -px_font, "bold"), fill=c, tags=("draggable", tag_group))
                        it_bbox = self.ll_canvas.bbox(it_id)
                        row_step = max(px_font + 6, (it_bbox[3] - it_bbox[1]) + 4 if it_bbox else px_font + 6)
                        ry += row_step

                    self.ll_element_bboxes[key] = (x, y, x + tw, y + th)
                else:
                    disp_txt = replace_placeholders_for_preview(key, conf.get("text", ""))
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

        def _detect_resize_zone(cx, cy, key):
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

        def on_canvas_hover(event):
            cx = self.ll_canvas.canvasx(event.x)
            cy = self.ll_canvas.canvasy(event.y)
            active_key = self.ll_active_item.get()
            zone = _detect_resize_zone(cx, cy, active_key)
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

        def on_drag_start(event):
            cx = self.ll_canvas.canvasx(event.x)
            cy = self.ll_canvas.canvasy(event.y)
            active_key = self.ll_active_item.get()

            zone = _detect_resize_zone(cx, cy, active_key)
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
                            load_element_data()
                        return
            self.ll_drag_data = {"mode": None, "key": None, "x": 0, "y": 0}

        def on_drag_motion(event):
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
                new_left = round(max(2.0, min(208.0, float(conf.get("left", 15.0)) + (dx / SCALE))), 1)
                new_top = round(max(2.0, min(348.0, float(conf.get("top", 15.0)) + (dy / SCALE))), 1)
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
                curr_w = float(conf.get("width", 85.0))
                curr_h = float(conf.get("height", 15.0))
                just = conf.get("justify", "left")

                if "e" in mode:
                    delta_w = (dx * 2.0 / SCALE) if just == "center" else (dx / SCALE)
                    curr_w = round(max(15.0, min(200.0, curr_w + delta_w)), 1)
                elif "w" in mode:
                    delta_w = (-dx * 2.0 / SCALE) if just == "center" else (-dx / SCALE)
                    new_w = round(max(15.0, min(200.0, curr_w + delta_w)), 1)
                    if just == "left":
                        conf["left"] = round(max(2.0, float(conf.get("left", 15.0)) + (dx / SCALE)), 1)
                    curr_w = new_w

                if "s" in mode:
                    curr_h = round(max(6.0, min(260.0, curr_h + (dy / SCALE))), 1)

                conf["width"] = curr_w
                conf["height"] = curr_h

                self._is_updating = True
                self.ll_width.set(curr_w)
                self.ll_height.set(curr_h)
                self.ll_left.set(conf["left"])
                self._is_updating = False
                render_all()

        self.ll_canvas.bind("<Motion>", on_canvas_hover)
        self.ll_canvas.bind("<ButtonPress-1>", on_drag_start)
        self.ll_canvas.bind("<B1-Motion>", on_drag_motion)

        self.ll_combo.bind("<<ComboboxSelected>>", load_element_data)
        align_cb.bind("<<ComboboxSelected>>", update_canvas)
        self.ll_text_box.bind("<KeyRelease>", update_canvas)
        for var in [self.ll_top, self.ll_left, self.ll_width, self.ll_height, self.ll_font_size, self.ll_hdr_font_size]:
            var.trace_add("write", update_canvas)

        def save_layout():
            payload = {
                "_layout_version": 3,
                "elements": self.ll_layout
            }
            styles.save_json_and_db(config_path, payload)
            messagebox.showinfo("Saved", "Letter Layout (215.9 × 355.6 mm) Saved to JSON & Database!", parent=editor)
            editor.destroy()

        def reset_defaults():
            if messagebox.askyesno("Reset Layout", "Restore default 215.9 × 355.6 mm Legal Notice layout?", parent=editor):
                self.ll_layout = {k: v.copy() for k, v in self._get_default_letter_layout().items()}
                self.ll_combo['values'] = list(self.ll_layout.keys())
                self.ll_active_item.set("main_title")
                load_element_data()

        btn_frame = tk.Frame(left_outer, bg="#e6edee")
        btn_frame.pack(fill="x", pady=4)
        tk.Button(btn_frame, text="💾 Save Layout & Apply", font=("Arial", 11, "bold"), bg="#28a745", fg="white", pady=6, command=save_layout).pack(side="left", fill="x", expand=True, padx=(0, 4))
        tk.Button(btn_frame, text="🔄 Reset Defaults", font=("Arial", 10, "bold"), bg="#dc3545", fg="white", pady=6, command=reset_defaults).pack(side="right", padx=(4, 0))

        load_element_data()

    def print_letters(self):
        import os, json
        import app_styles as styles

        customers_to_print = {}
        for phone, rows in self.grouped_data.items():
            group_iid = f"l_grp_{phone}"
            group_checked = self.letter_checked.get(group_iid, False)
            checked_rows = []
            for r in rows:
                fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
                child_iid = f"l_chd_{fno}_{phone}"
                if self.letter_checked.get(child_iid, False) or group_checked:
                    checked_rows.append(r)
            if checked_rows:
                customers_to_print[phone] = checked_rows

        if not customers_to_print:
            messagebox.showwarning("No Selection", "Please check (☑) at least one group or loan to print.", parent=self)
            return

        # ─── FIXED: Use reliable fallback method for Printer Settings ──────────────
        config_path = os.path.join(os.path.dirname(os.path.abspath(styles.DB_PATH)), 'config.json')
        target_printer = "None"
        try:
            cfg_data = styles.load_json_with_db_fallback(config_path, {})
            if isinstance(cfg_data, dict):
                target_printer = cfg_data.get("letter_printer", "None")
        except Exception:
            pass

        if target_printer == "None" or not target_printer:
            messagebox.showerror("Printer Setup Required", "Please assign the 'Letter Printer' in Master Settings -> Printer Hardware first.", parent=self)
            return

        total_loans_count = sum(len(r_list) for r_list in customers_to_print.values())
        if not messagebox.askyesno(
            "Confirm Print Queue",
            f"Ready to add {len(customers_to_print)} customer group letter(s) ({total_loans_count} loan(s)) to Printer Queue:\n\n🖨️ '{target_printer}'?",
            parent=self
        ):
            return

        # ─── FIXED: Use reliable fallback method for Letter Layout ───────────────
        layout_path = os.path.join(os.path.dirname(os.path.abspath(styles.DB_PATH)), 'letter_layout.json')
        defaults = self._get_default_letter_layout()
        layout_data = {k: v.copy() for k, v in defaults.items()}

        try:
            saved_data = styles.load_json_with_db_fallback(layout_path, {})
            if isinstance(saved_data, dict) and saved_data.get("_layout_version") == 3:
                saved_elements = saved_data.get("elements", {})
                if saved_elements:
                    layout_data = {}
                    for k, v in saved_elements.items():
                        base_def = defaults.get(k, {"width": 85.0, "height": 15.0, "header_font_size": 10, "header_color": "#0000CC"}).copy()
                        base_def.update(v)
                        layout_data[k] = base_def
        except Exception:
            pass

        notice_date = getattr(self, 'letter_notice_date_var', tk.StringVar(value=datetime.today().strftime("%d/%m/%Y"))).get()
        current_date_str = datetime.now().strftime("%d/%m/%Y")
        timestamp = datetime.now().strftime("%d/%m/%Y %I:%M %p")
        new_entry = {
            "status": "SEND",
            "date": current_date_str,
            "notice_date": notice_date,
            "time": timestamp
        }

        queued_groups = 0
        loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver", "temp_loans"]

        try:
            with sqlite3.connect(styles.DB_PATH, timeout=30.0) as conn:
                cur = conn.cursor()

                for phone, rows in customers_to_print.items():
                    success = self._send_letter_group_to_spooler(phone, rows, layout_data, notice_date, target_printer)
                    if success:
                        queued_groups += 1
                        for r in rows:
                            r.setdefault('letter_history_obj', []).append(new_entry)
                            fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
                            if fno in self.extra_db_map:
                                self.extra_db_map[fno]['letter_history'] = json.dumps(r['letter_history_obj'])

                            for t in loan_tables:
                                id_col = "serial_no" if t == "temp_loans" else "form_no"
                                try:
                                    cur.execute(f"SELECT letter_history FROM {t} WHERE {id_col} = ?", (fno,))
                                    res = cur.fetchone()
                                    if res is not None:
                                        try:
                                            hist = json.loads(res[0]) if res[0] else []
                                        except Exception:
                                            hist = []
                                        hist.append(new_entry)
                                        cur.execute(f"UPDATE {t} SET letter_history = ? WHERE {id_col} = ?", (json.dumps(hist), fno))
                                except sqlite3.OperationalError:
                                    pass
                conn.commit()

            self.letter_checked.clear()
            if hasattr(self, 'select_first_var'):
                self.select_first_var.set("")
            self.populate_letter_tree()

            messagebox.showinfo(
                "Added to Printer Queue",
                f"Successfully added {queued_groups} group letter(s) to '{target_printer}' queue!\n\n"
                f"Sent Date ({current_date_str}) and Notice Date ({notice_date}) saved in database.",
                parent=self
            )
        except Exception as e:
            messagebox.showerror("Print Error", f"Failed to queue letters: {e}", parent=self)

    def _wrap_gdi_lines(self, hDC, text, max_width_px):
        """Word-wraps multiline text to fit strictly within max_width_px so GDI print matches preview wrapping."""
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
                    # If a single word is wider than max_width_px, split it character by character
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

    def _send_letter_group_to_spooler(self, phone, rows, layout_data, notice_date, target_printer):
        """
        Sends a single customer group's Legal-size (215.9 x 355.6 mm) letter
        using the exact saved layout, box widths, table dimensions, and wrapped text.
        """
        import os, tempfile, subprocess

        try:
            import win32print
            import win32ui
            import win32con
            has_win32 = True
        except ImportError:
            has_win32 = False

        ph_map = self._get_placeholder_values(phone, rows, notice_date)

        # 1. Native Windows Spooler Queue
        if has_win32:
            hDC = None
            try:
                try:
                    import win32gui
                    hPrinter = win32print.OpenPrinter(target_printer)
                    try:
                        prn_info = win32print.GetPrinter(hPrinter, 2)
                        devmode = prn_info.get("pDevMode")
                        if devmode:
                            devmode.PaperSize = win32con.DMPAPER_LEGAL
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

                cust_name = ph_map.get("{name}", "Customer")
                hDC.StartDoc(f"Notice_{phone}_{cust_name}")
                hDC.StartPage()

                dpi_x = hDC.GetDeviceCaps(win32con.LOGPIXELSX) or 300
                dpi_y = hDC.GetDeviceCaps(win32con.LOGPIXELSY) or 300
                phys_w_px = hDC.GetDeviceCaps(win32con.HORZRES) or int((215.9 / 25.4) * dpi_x)
                phys_h_px = hDC.GetDeviceCaps(win32con.VERTRES) or int((355.6 / 25.4) * dpi_y)

                printable_w_mm = (phys_w_px / dpi_x) * 25.4
                printable_h_mm = (phys_h_px / dpi_y) * 25.4

                max_bottom_mm = 335.0
                for k_el, c_el in layout_data.items():
                    el_top = float(c_el.get("top", 0.0))
                    el_h = float(c_el.get("height", 62.0 if k_el == "loan_table" else 18.0))
                    if el_top + el_h > max_bottom_mm:
                        max_bottom_mm = el_top + el_h

                scale_x = min(1.0, (printable_w_mm - 4.0) / 215.9) if printable_w_mm < 215.9 else 1.0
                scale_y = min(1.0, (printable_h_mm - 6.0) / max_bottom_mm) if printable_h_mm < max_bottom_mm else 1.0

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

                for key, conf in layout_data.items():
                    t_mm = float(conf.get("top", 0.0))
                    l_mm = float(conf.get("left", 0.0))
                    w_mm = float(conf.get("width", 172.0 if key == "loan_table" else 85.0))
                    h_mm = float(conf.get("height", 62.0 if key == "loan_table" else 15.0))
                    fs = int(conf.get("font_size", 11))
                    color_ref = hex_to_colorref(conf.get("color", "#0000CC"))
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

                    if key == "loan_table":
                        tw_px = mm_x(w_mm)
                        hdr_fs = int(conf.get("header_font_size", fs))
                        hdr_color_ref = hex_to_colorref(conf.get("header_color", conf.get("color", "#0000CC")))
                        scaled_hdr_fs = max(7, int(round(hdr_fs * min(scale_x, scale_y))))
                        hdr_font_height = -int((scaled_hdr_fs * dpi_y) / 72)

                        hdr_font = win32ui.CreateFont({
                            "name": "Nirmala UI",
                            "height": hdr_font_height,
                            "weight": win32con.FW_BOLD,
                            "charset": win32con.DEFAULT_CHARSET
                        })
                        gdi_objects.append(hdr_font)

                        header_h_px = max(mm_y(11.0), int(abs(hdr_font_height) * 2.3))
                        base_row_h_px = max(mm_y(7.5), int(abs(font_height) * 1.55))
                        min_table_h_px = mm_y(h_mm)

                        pad_px = mm_x(1.5)
                        col_splits = [0.0, 0.22, 0.42, 0.72, 0.92, 1.0]
                        max_item_w = int(tw_px * (col_splits[3] - col_splits[2])) - (pad_px * 2)

                        # Pre-wrap item rows so table height expands if needed
                        hDC.SelectObject(font)
                        prepared_rows = []
                        total_rows_h = 0
                        for r in rows:
                            fno = str(r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or '')
                            ldate = str(r.get('loan_date') or r.get('transaction_date') or '')
                            item_str = self.get_formatted_item_name(r)
                            amt_raw = r.get('present_amount') or r.get('amount') or r.get('loan_amount') or 0
                            try:
                                amt_val = float(str(amt_raw).replace('₹', '').replace(',', '').strip())
                                rupees = f"{int(amt_val):,}"
                                paise = f"{int(round((amt_val - int(amt_val)) * 100)):02d}"
                            except Exception:
                                rupees, paise = str(amt_raw), "00"

                            wrapped_items = self._wrap_gdi_lines(hDC, item_str, max_item_w)
                            r_h = max(base_row_h_px, len(wrapped_items) * int(abs(font_height) * 1.35) + mm_y(1.5))
                            total_rows_h += r_h
                            prepared_rows.append((fno, ldate, wrapped_items, rupees, paise, r_h))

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
                            top_line_y = y_px + (int(header_h_px * 0.45) if sp == 0.92 else 0)
                            hDC.MoveTo(cx, top_line_y)
                            hDC.LineTo(cx, y_px + th_px)

                        # Draw Table Headers using Header Font & Header Color
                        hDC.SelectObject(hdr_font)
                        hDC.SetTextColor(hdr_color_ref)
                        hDC.TextOut(x_px + int(tw_px * col_splits[0]) + pad_px, y_px + mm_y(2.0), "அடகு எண்")
                        hDC.TextOut(x_px + int(tw_px * col_splits[1]) + pad_px, y_px + mm_y(2.0), "அடகு தேதி")
                        hDC.TextOut(x_px + int(tw_px * col_splits[2]) + pad_px, y_px + mm_y(2.0), "நகை விபரம்")
                        hDC.TextOut(x_px + int(tw_px * col_splits[3]) + pad_px, y_px + mm_y(1.0), "அசல் தொகை")
                        hDC.TextOut(x_px + int(tw_px * 0.74) + pad_px, y_px + int(header_h_px * 0.52), "ரூ.")
                        hDC.TextOut(x_px + int(tw_px * col_splits[4]) + pad_px, y_px + int(header_h_px * 0.52), "பை")

                        # Draw Table Body Rows using Body Font & Body Color
                        hDC.SelectObject(font)
                        hDC.SetTextColor(color_ref)
                        curr_row_y = y_px + header_h_px + mm_y(1.8)
                        for fno, ldate, wrapped_items, rupees, paise, r_h in prepared_rows:
                            hDC.TextOut(x_px + int(tw_px * col_splits[0]) + pad_px, curr_row_y, fno)
                            hDC.TextOut(x_px + int(tw_px * col_splits[1]) + pad_px, curr_row_y, ldate)

                            iy = curr_row_y
                            for iln in wrapped_items:
                                hDC.TextOut(x_px + int(tw_px * col_splits[2]) + pad_px, iy, iln)
                                iy += int(abs(font_height) * 1.3)

                            rw_px, _ = hDC.GetTextExtent(rupees)
                            rs_right_edge = x_px + int(tw_px * col_splits[4]) - pad_px
                            hDC.TextOut(max(x_px + int(tw_px * col_splits[3]), rs_right_edge - rw_px), curr_row_y, rupees)
                            hDC.TextOut(x_px + int(tw_px * col_splits[4]) + pad_px, curr_row_y, paise)

                            curr_row_y += r_h
                    else:
                        content = self._resolve_element_text(key, raw_text, ph_map)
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
                print(f"Native GDI Letter Spool Error for {phone}: {e}")
                if hDC:
                    try:
                        hDC.AbortDoc()
                        hDC.DeleteDC()
                    except Exception:
                        pass

        # 2. Fallback: Headless Browser Spooling per Group (Wrapped to Exact Width)
        page_html = '<div class="page">\n'
        for key, conf in layout_data.items():
            t_mm = float(conf.get("top", 0))
            l_mm = float(conf.get("left", 0))
            w_mm = float(conf.get("width", 172.0 if key == "loan_table" else 85.0))
            h_mm = float(conf.get("height", 62.0 if key == "loan_table" else 15.0))
            fs = int(conf.get("font_size", 11))
            color = conf.get("color", "#0000CC")
            just = conf.get("justify", "left")
            has_border = bool(conf.get("border", False))
            raw_text = conf.get("text", "")

            if key == "loan_table":
                hdr_fs = int(conf.get("header_font_size", fs))
                hdr_color = conf.get("header_color", color)
                table_rows = ""
                for r in rows:
                    fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no') or ''
                    ldate = r.get('loan_date') or r.get('transaction_date', '')
                    item = self.get_formatted_item_name(r)
                    amt_raw = r.get('present_amount') or r.get('amount') or r.get('loan_amount') or 0
                    try:
                        amt_val = float(str(amt_raw).replace('₹', '').replace(',', '').strip())
                        rupees = f"{int(amt_val):,}"
                        paise = f"{int(round((amt_val - int(amt_val)) * 100)):02d}"
                    except Exception:
                        rupees, paise = str(amt_raw), "00"

                    table_rows += (
                        f"<tr>"
                        f"<td style='border-right: 1.5px solid {color}; padding: 4px 6px;'>{fno}</td>"
                        f"<td style='border-right: 1.5px solid {color}; padding: 4px 6px;'>{ldate}</td>"
                        f"<td style='border-right: 1.5px solid {color}; padding: 4px 6px; word-wrap: break-word;'>{item}</td>"
                        f"<td style='border-right: 1.5px solid {color}; padding: 4px 6px; text-align: right;'>{rupees}</td>"
                        f"<td style='padding: 4px 4px; text-align: center;'>{paise}</td>"
                        f"</tr>"
                    )

                content = f"""
                <table style="width: {w_mm}mm; min-height: {h_mm}mm; border: 2px solid {color}; border-collapse: collapse; font-size: {fs}pt; color: {color}; font-weight: bold; table-layout: fixed;">
                   <thead>
                     <tr style="border-bottom: 2px solid {color}; height: 10mm; font-size: {hdr_fs}pt; color: {hdr_color};">
                       <th style="width: 22%; border-right: 1.5px solid {color}; padding: 4px 6px; text-align: left;">அடகு எண்</th>
                       <th style="width: 20%; border-right: 1.5px solid {color}; padding: 4px 6px; text-align: left;">அடகு தேதி</th>
                       <th style="width: 30%; border-right: 1.5px solid {color}; padding: 4px 6px; text-align: left;">நகை விபரம்</th>
                       <th style="width: 20%; border-right: 1.5px solid {color}; padding: 4px 6px; text-align: center;">அசல் தொகை<br>ரூ.</th>
                       <th style="width: 8%; padding: 4px 4px; text-align: bottom;">பை</th>
                     </tr>
                   </thead>
                   <tbody style="vertical-align: top;">{table_rows}</tbody>
                </table>
                """
                page_html += f'<div style="position: absolute; top: {t_mm}mm; left: {l_mm}mm;">{content}</div>\n'
            else:
                content = self._resolve_element_text(key, raw_text, ph_map).replace('\n', '<br>')
                transform_css = "transform: translateX(-50%);" if just == "center" else ("transform: translateX(-100%);" if just == "right" else "")
                border_css = f"border: 2px solid {color}; border-radius: {'8px' if key == 'main_title' else '2px'}; padding: 4px 8px;" if has_border else ""

                page_html += (
                    f'<div style="position: absolute; top: {t_mm}mm; left: {l_mm}mm; '
                    f'width: {w_mm}mm; min-height: {h_mm}mm; '
                    f'font-size: {fs}pt; font-weight: bold; color: {color}; '
                    f'text-align: {just}; {transform_css} {border_css} '
                    f'line-height: 1.45; white-space: pre-wrap; word-wrap: break-word; overflow-wrap: break-word; box-sizing: border-box;">{content}</div>\n'
                )

        page_html += '</div>\n'
        full_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    @page {{ size: 215.9mm 355.6mm; margin: 0; }}
    body {{ font-family: 'Nirmala UI', Arial, sans-serif; background-color: #ffffff; padding: 0; margin: 0; }}
    .page {{ width: 215.9mm; height: 355.6mm; position: relative; box-sizing: border-box; }}
</style>
</head>
<body>
{page_html}
</body>
</html>"""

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
            print(f"Fallback browser print error for {phone}: {e}")

        return False

    def print_letters(self):
        import os, json

        customers_to_print = {}
        for phone, rows in self.grouped_data.items():
            group_iid = f"l_grp_{phone}"
            group_checked = self.letter_checked.get(group_iid, False)
            checked_rows = []
            for r in rows:
                fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
                child_iid = f"l_chd_{fno}_{phone}"
                if self.letter_checked.get(child_iid, False) or group_checked:
                    checked_rows.append(r)
            if checked_rows:
                customers_to_print[phone] = checked_rows

        if not customers_to_print:
            messagebox.showwarning("No Selection", "Please check (☑) at least one group or loan to print.", parent=self)
            return

        target_printer = "None"
        config_path = os.path.join(os.path.dirname(os.path.abspath(styles.DB_PATH)), 'config.json')
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    target_printer = json.load(f).get("letter_printer", "None")
            except Exception:
                pass

        if target_printer == "None" or not target_printer:
            messagebox.showerror("Printer Setup Required", "Please assign the 'Letter Printer' in Master Settings -> Printer Hardware first.", parent=self)
            return

        total_loans_count = sum(len(r_list) for r_list in customers_to_print.values())
        if not messagebox.askyesno(
            "Confirm Print Queue",
            f"Ready to add {len(customers_to_print)} customer group letter(s) ({total_loans_count} loan(s)) to Printer Queue:\n\n🖨️ '{target_printer}'?",
            parent=self
        ):
            return

        # Strictly load the user's saved preview layout
        layout_path = os.path.join(os.path.dirname(os.path.abspath(styles.DB_PATH)), 'letter_layout.json')
        defaults = self._get_default_letter_layout()
        layout_data = {k: v.copy() for k, v in defaults.items()}

        if os.path.exists(layout_path):
            try:
                with open(layout_path, 'r', encoding='utf-8') as f:
                    saved_data = json.load(f)
                if isinstance(saved_data, dict) and saved_data.get("_layout_version") == 3:
                    saved_elements = saved_data.get("elements", {})
                    if saved_elements:
                        layout_data = {}
                        for k, v in saved_elements.items():
                            base_def = defaults.get(k, {"width": 85.0, "height": 15.0, "header_font_size": 10, "header_color": "#0000CC"}).copy()
                            base_def.update(v)
                            layout_data[k] = base_def
            except Exception:
                pass

        notice_date = getattr(self, 'letter_notice_date_var', tk.StringVar(value=datetime.today().strftime("%d/%m/%Y"))).get()
        current_date_str = datetime.now().strftime("%d/%m/%Y")
        timestamp = datetime.now().strftime("%d/%m/%Y %I:%M %p")
        new_entry = {
            "status": "SEND",
            "date": current_date_str,
            "notice_date": notice_date,
            "time": timestamp
        }

        queued_groups = 0
        loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver", "temp_loans"]

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cur = conn.cursor()

                for phone, rows in customers_to_print.items():
                    success = self._send_letter_group_to_spooler(phone, rows, layout_data, notice_date, target_printer)
                    if success:
                        queued_groups += 1
                        for r in rows:
                            r.setdefault('letter_history_obj', []).append(new_entry)
                            fno = r.get('form_no') or r.get('loan_no') or r.get('serial_no') or r.get('receipt_no')
                            if fno in self.extra_db_map:
                                self.extra_db_map[fno]['letter_history'] = json.dumps(r['letter_history_obj'])

                            for t in loan_tables:
                                id_col = "serial_no" if t == "temp_loans" else "form_no"
                                try:
                                    cur.execute(f"SELECT letter_history FROM {t} WHERE {id_col} = ?", (fno,))
                                    res = cur.fetchone()
                                    if res is not None:
                                        try:
                                            hist = json.loads(res[0]) if res[0] else []
                                        except Exception:
                                            hist = []
                                        hist.append(new_entry)
                                        cur.execute(f"UPDATE {t} SET letter_history = ? WHERE {id_col} = ?", (json.dumps(hist), fno))
                                except sqlite3.OperationalError:
                                    pass
                conn.commit()

            self.letter_checked.clear()
            if hasattr(self, 'select_first_var'):
                self.select_first_var.set("")
            self.populate_letter_tree()

            messagebox.showinfo(
                "Added to Printer Queue",
                f"Successfully added {queued_groups} group letter(s) to '{target_printer}' queue!\n\n"
                f"Sent Date ({current_date_str}) and Notice Date ({notice_date}) saved in database.",
                parent=self
            )
        except Exception as e:
            messagebox.showerror("Print Error", f"Failed to queue letters: {e}", parent=self)


    def switch_view(self):
        v = self.view_var.get()
        if v == "Call":
            if hasattr(self, 'letter_frame'):
                self.letter_frame.pack_forget()
            if hasattr(self, 'call_frame'):
                self.call_frame.pack(fill="both", expand=True)
        else:
            if hasattr(self, 'call_frame'):
                self.call_frame.pack_forget()
            if hasattr(self, 'letter_frame'):
                self.letter_frame.pack(fill="both", expand=True)
            if not getattr(self, '_letter_tree_populated', False):
                self._letter_tree_populated = True
                self.populate_letter_tree()