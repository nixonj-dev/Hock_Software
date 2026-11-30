# File: pages/search_settings.py
# Settings Window for Customer Search Page - Persistent Default Values (No To Date)

import tkinter as tk
from tkinter import ttk, messagebox
from tkcalendar import DateEntry
import json
import datetime
import os
import app_styles as styles

# Force JSON to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
SETTINGS_FILE = os.path.join(BASE_DIR, "search_defaults.json")

# ─────────────────────────────────────────────
#  DEFAULT FALLBACK VALUES (first-time launch)
# ─────────────────────────────────────────────

PLACE_DATE_TYPES = {
    "Default Loan Page": ["Loan Date", "Closing Date", "Due Date", "Loan & Close Date"],
    "Box Loan":          ["Loan Date", "Closing Date", "Due Date", "Loan & Close Date"],
    "Outer Loan":        ["Transaction Date", "Closing Date", "Loan & Close Date"],
    "Temp Loan":         ["Transaction Date", "Closing Date", "Transaction & Close Date"],
    "Sale":              ["Sale Date"],
}

PLACE_SEARCH_BY = {
    "Default Loan Page": ["Name", "Form No", "Father Name", "Phone", "Aadhaar No"],
    "Box Loan":          ["Name", "Form No", "Father Name", "Phone", "Aadhaar No"],
    "Outer Loan":        ["Loan No", "Place", "Outer Loan No"],
    "Temp Loan":         ["Serial No", "Name", "Phone", "Linked Loan No"],
    "Sale":              ["Receipt No", "Name", "Father Name", "Phone No", "Aadhaar No"],
}

PLACE_STATUSES = {
    "Default Loan Page": ["All", "Active", "Closed", "OverDue", "Sold"],
    "Box Loan":          ["All", "Active", "Closed", "OverDue", "Sold"],
    "Outer Loan":        ["All", "Outer Active", "Outer Closed", "Transferred",
                          "Loan Active", "Loan Close", "Loan Overdue"],
    "Temp Loan":         ["All", "Active", "Closed"],
    "Sale":              ["All"],
}

LOAN_TYPES = ["All", "GL", "SL", "GL & SL", "BG", "BS", "BG & BS"]
SORT_OPTIONS = ["By Form No", "By Date", "By SMS Date"]
SEARCH_PLACES = ["Default Loan Page", "Box Loan", "Outer Loan", "Temp Loan", "Sale"]

def get_factory_defaults():
    """Generates the nested dictionary schema for all places."""
    defaults = {
        "last_active_place": "Default Loan Page",
        "places": {}
    }
    for p in SEARCH_PLACES:
        defaults["places"][p] = {
            "search_by": PLACE_SEARCH_BY.get(p, [""])[0],
            "sort_by": "By Date",
            "status_filter": "All",
            "loan_type_filter": "All",
            "outer_place_filter": "All",
            "outer_status_filter": "All", 
            "outer_loan_type": "All",
            "date_type": PLACE_DATE_TYPES.get(p, [""])[0],
            "from_date": "01/01/2015"
        }
    return defaults

# ─────────────────────────────────────────────
#  LOAD / SAVE HELPERS
# ─────────────────────────────────────────────
# Force JSON to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
SETTINGS_FILE = os.path.join(BASE_DIR, "search_defaults.json")
DEFAULTS_FILE = SETTINGS_FILE  # <-- ADD THIS LINE
# ─────────────────────────────────────────────
#  LOAD / SAVE HELPERS
# ─────────────────────────────────────────────

def _migrate_if_needed(raw):
    """Migrates old flat settings dictionaries to the new nested place-based structure."""
    if not isinstance(raw, dict):
        return get_factory_defaults()
    
    # If it's already in the new format
    if "places" in raw and isinstance(raw["places"], dict):
        # Ensure all required search places exist
        factory = get_factory_defaults()
        for p in SEARCH_PLACES:
            if p not in raw["places"]:
                raw["places"][p] = factory["places"][p]
        if "last_active_place" not in raw:
            raw["last_active_place"] = "Default Loan Page"
        return raw

    # Otherwise, migrate old flat config to the new format under 'Default Loan Page'
    factory = get_factory_defaults()
    default_place_data = factory["places"]["Default Loan Page"]
    
    for k in default_place_data.keys():
        if k in raw:
            default_place_data[k] = raw[k]
            
    factory["places"]["Default Loan Page"] = default_place_data
    if "search_place" in raw and raw["search_place"] in SEARCH_PLACES:
        factory["last_active_place"] = raw["search_place"]
        
    return factory


def load_defaults():
    """Loads search defaults from search_defaults.json first, falling back to the database."""
    raw = styles.load_json_with_db_fallback(DEFAULTS_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    return _migrate_if_needed(raw)


def save_defaults(data):
    """Saves search defaults to both search_defaults.json and the database."""
    try:
        return styles.save_json_and_db(DEFAULTS_FILE, data)
    except Exception as e:
        print(f"[search_settings] Could not save defaults: {e}")
        return False


# ─────────────────────────────────────────────
#  SETTINGS WINDOW
# ─────────────────────────────────────────────

class SearchSettingsWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("⚙ Search Page – Default Settings")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # Load the newly nested defaults
        self._full_config = load_defaults()
        self._current_place = self._full_config["last_active_place"]

        self._build_ui()

        # Center on parent
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width()  - self.winfo_width())  // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{px}+{py}")

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self):
        BG_HEADER = "#2c3e50"
        BG_BODY   = "#f4f6f8"
        BG_CARD   = "#ffffff"
        ACCENT    = "#3498db"
        BTN_SAVE  = "#27ae60"
        BTN_RESET = "#e67e22"
        BTN_CANCEL= "#95a5a6"
        FONT_H    = ("Arial", 11, "bold")
        FONT_B    = ("Arial", 11)

        self.configure(bg=BG_BODY)
        header = tk.Frame(self, bg=BG_HEADER, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="⚙  Search Page  –  Default Settings", font=("Arial", 14, "bold"), bg=BG_HEADER, fg="white").pack()
        tk.Label(header, text="Defaults are saved per place. Select a place below to edit its defaults.", font=("Arial", 9), bg=BG_HEADER, fg="#bdc3c7").pack(pady=(2, 0))

        canvas = tk.Canvas(self, bg=BG_BODY, highlightthickness=0, width=560, height=480)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        body = tk.Frame(canvas, bg=BG_BODY, padx=20, pady=10)
        win_id = canvas.create_window((0, 0), window=body, anchor="nw")

        def _on_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=canvas.winfo_width())

        body.bind("<Configure>", _on_configure)
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))

        def _scroll(e):
            try:
                if canvas.winfo_exists():
                    canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            except tk.TclError: pass
        canvas.bind_all("<MouseWheel>", _scroll)

        def _on_destroy(e):
            if e.widget == self: self.unbind_all("<MouseWheel>")
        self.bind("<Destroy>", _on_destroy)

        def card(parent, title):
            frm = tk.LabelFrame(parent, text=f"  {title}  ", font=("Arial", 10, "bold"), bg=BG_CARD, fg="#2c3e50", relief="groove", bd=2, padx=12, pady=8)
            frm.pack(fill="x", pady=6)
            return frm

        def row(parent, label, widget_fn, row_idx):
            tk.Label(parent, text=label, font=FONT_H, bg=BG_CARD, fg="#2c3e50", anchor="w", width=20).grid(row=row_idx, column=0, sticky="w", pady=4)
            w = widget_fn(parent)
            w.grid(row=row_idx, column=1, sticky="ew", padx=(10, 0), pady=4)
            parent.columnconfigure(1, weight=1)
            return w

        # ── StringVars for the Current Place ──────────────────────────────────
        p_data = self._full_config["places"][self._current_place]

        self.v_place      = tk.StringVar(value=self._current_place)
        self.v_search_by  = tk.StringVar(value=p_data.get("search_by", ""))
        self.v_sort       = tk.StringVar(value=p_data.get("sort_by", ""))
        self.v_status     = tk.StringVar(value=p_data.get("status_filter", ""))
        self.v_loan_type  = tk.StringVar(value=p_data.get("loan_type_filter", ""))
        self.v_outer_status = tk.StringVar(value=p_data.get("outer_status_filter", ""))
        self.v_outer_place  = tk.StringVar(value=p_data.get("outer_place_filter", ""))
        self.v_date_type  = tk.StringVar(value=p_data.get("date_type", ""))
        self.v_from_date  = tk.StringVar(value=p_data.get("from_date", ""))

        # ── Section 1: Context ─────────────────────────────────────────────────
        c1 = card(body, "📍  Search Context")
        def make_place(p):
            cb = ttk.Combobox(p, textvariable=self.v_place, values=SEARCH_PLACES, state="readonly", font=FONT_B, width=22)
            cb.bind("<<ComboboxSelected>>", self._on_place_change)
            return cb
        row(c1, "Search Place (Select to Edit):", make_place, 0)

        def make_search_by(p):
            self.cb_search_by = ttk.Combobox(p, textvariable=self.v_search_by, values=PLACE_SEARCH_BY.get(self._current_place, []), state="readonly", font=FONT_B, width=22)
            return self.cb_search_by
        row(c1, "Search By:", make_search_by, 1)

        def make_sort(p):
            return ttk.Combobox(p, textvariable=self.v_sort, values=SORT_OPTIONS, state="readonly", font=FONT_B, width=22)
        row(c1, "Arrange (Sort):", make_sort, 2)

        # ── Section 2: Filters ─────────────────────────────────────────────────
        c2 = card(body, "🔽  Filter Defaults")
        def make_status(p):
            self.btn_status = tk.Button(p, textvariable=self.v_status, font=FONT_B, width=20, anchor="w", bg="#f0f0f0", relief="groove", command=lambda: self._open_multi_select_dialog("Select Default Statuses", PLACE_STATUSES.get(self.v_place.get(), ["All"]), self.v_status))
            return self.btn_status
        row(c2, "Status:", make_status, 0)

        def make_loan_type(p):
            self.cb_loan_type = ttk.Combobox(p, textvariable=self.v_loan_type, values=LOAN_TYPES, state="readonly", font=FONT_B, width=22)
            if self._current_place not in ["Default Loan Page", "Box Loan"]:
                self.cb_loan_type["state"] = "disabled"
            return self.cb_loan_type
        row(c2, "Loan Type:", make_loan_type, 1)

        def make_outer_status(p):
            options = ["All", "Active", "Outer Closed", "Transferred", "Not In Outer"]
            self.btn_outer_status = tk.Button(
                p, textvariable=self.v_outer_status, font=FONT_B, width=20,
                anchor="w", bg="#f0f0f0", relief="groove",
                command=lambda: self._open_multi_select_dialog("Select Outer Statuses", options, self.v_outer_status)
            )
            return self.btn_outer_status
        row(c2, "Outer Status:", make_outer_status, 2)

        def make_outer_place(p):
            # Fetch the actual places directly from the database
            places = ["All"]
            try:
                import sqlite3, app_styles as styles
                with sqlite3.connect(styles.DB_PATH) as conn:
                    res = conn.execute("SELECT DISTINCT place_name FROM outer_loan_places ORDER BY place_name").fetchall()
                    places.extend([r[0] for r in res])
            except Exception:
                pass
            
            self.btn_outer_place = tk.Button(p, textvariable=self.v_outer_place, font=FONT_B, width=20, anchor="w", bg="#f0f0f0", relief="groove", command=lambda: self._open_multi_select_dialog("Select Outer Places", places, self.v_outer_place))
            return self.btn_outer_place
        row(c2, "Outer Place:", make_outer_place, 3)

        # ── Section 3: Date ────────────────────────────────────────────────────
        c3 = card(body, "📅  Date Defaults")
        def make_date_type(p):
            self.cb_date_type = ttk.Combobox(p, textvariable=self.v_date_type, values=PLACE_DATE_TYPES.get(self._current_place, []), state="readonly", font=FONT_B, width=22)
            return self.cb_date_type
        row(c3, "Filter Date By:", make_date_type, 0)

        tk.Label(c3, text="From Date:", font=FONT_H, bg=BG_CARD, fg="#2c3e50", anchor="w", width=20).grid(row=1, column=0, sticky="w", pady=4)
        self.from_date_entry = DateEntry(c3, textvariable=self.v_from_date, width=20, date_pattern="dd/mm/y", font=FONT_B)
        try: self.from_date_entry.set_date(datetime.datetime.strptime(p_data.get("from_date", "01/01/2015"), "%d/%m/%Y").date())
        except ValueError: pass
        self.from_date_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=4)

        c3.columnconfigure(1, weight=1)

        # ── Info note ─────────────────────────────────────────────────────────
        note_frame = tk.Frame(body, bg="#eaf4fb", bd=1, relief="groove")
        note_frame.pack(fill="x", pady=(4, 10))
        tk.Label(note_frame, text="ℹ  Settings are saved PER PLACE. Change 'Search Place' above to configure others.", font=("Arial", 9), bg="#eaf4fb", fg="#2471a3", justify="left", padx=10, pady=6).pack(anchor="w")

        # ── Footer Buttons ────────────────────────────────────────────────────
        footer = tk.Frame(self, bg="#ecf0f1", pady=10)
        footer.pack(fill="x", side="bottom")

        tk.Button(footer, text="✔  Save All Defaults", font=("Arial", 11, "bold"), bg=BTN_SAVE, fg="white", relief="flat", padx=18, pady=6, command=self._save).pack(side="left", padx=18)
        tk.Button(footer, text="↺  Factory Reset", font=("Arial", 11, "bold"), bg=BTN_RESET, fg="white", relief="flat", padx=18, pady=6, command=self._reset_factory).pack(side="left")
        tk.Button(footer, text="✕  Cancel", font=("Arial", 11), bg=BTN_CANCEL, fg="white", relief="flat", padx=18, pady=6, command=self.destroy).pack(side="right", padx=18)

    # ── Event Handlers ─────────────────────────────────────────────────────────

    def _open_multi_select_dialog(self, title, options, string_var):
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("250x300")
        tk.Label(dialog, text="Select one or more:").pack(pady=10)

        vars_ = {}
        current_selection = string_var.get().split(',')
        all_var = tk.BooleanVar(value=("All" in current_selection))

        def on_all_toggle():
            if all_var.get():
                for v in vars_.values(): v.set(False)

        tk.Checkbutton(dialog, text="All", variable=all_var, command=on_all_toggle).pack(anchor="w", padx=20)
        ttk.Separator(dialog).pack(fill="x", padx=20, pady=5)

        for opt in options:
            if opt == "All": continue
            var = tk.BooleanVar(value=(opt in current_selection))
            def on_item_toggle(v=var):
                if v.get(): all_var.set(False)
            tk.Checkbutton(dialog, text=opt, variable=var, command=on_item_toggle).pack(anchor="w", padx=20)
            vars_[opt] = var

        def on_apply():
            if all_var.get(): selected = ["All"]
            else: selected = [opt for opt, v in vars_.items() if v.get()]
            string_var.set(",".join(selected) if selected else "All")
            dialog.destroy()

        tk.Button(dialog, text="Apply", command=on_apply, bg="#27ae60", fg="white").pack(pady=10)

    def _save_current_ui_to_dict(self, place_key):
        """Saves current UI values into the memory dictionary for the given place."""
        p_data = self._full_config["places"][place_key]
        p_data["search_by"] = self.v_search_by.get()
        p_data["sort_by"] = self.v_sort.get()
        p_data["status_filter"] = self.v_status.get()
        p_data["loan_type_filter"] = self.v_loan_type.get()
        p_data["outer_status_filter"] = self.v_outer_status.get()
        p_data["outer_place_filter"] = self.v_outer_place.get()
        p_data["date_type"] = self.v_date_type.get()
        p_data["from_date"] = self.v_from_date.get()

    def _on_place_change(self, event=None):
        new_place = self.v_place.get()

        if event is not None:
            # User triggered a change. Save the currently visible settings into memory
            self._save_current_ui_to_dict(self._current_place)
        
        # Load the new place's settings from memory
        self._current_place = new_place
        p_data = self._full_config["places"][new_place]

        self.v_search_by.set(p_data.get("search_by", ""))
        self.v_sort.set(p_data.get("sort_by", ""))
        self.v_status.set(p_data.get("status_filter", ""))
        self.v_loan_type.set(p_data.get("loan_type_filter", ""))
        self.v_outer_status.set(p_data.get("outer_status_filter", ""))
        self.v_outer_place.set(p_data.get("outer_place_filter", ""))
        self.v_date_type.set(p_data.get("date_type", ""))
        self.v_from_date.set(p_data.get("from_date", ""))

        # Update Dropdowns
        self.cb_search_by["values"] = PLACE_SEARCH_BY.get(new_place, [])
        self.cb_date_type["values"] = PLACE_DATE_TYPES.get(new_place, [])

        if new_place in ["Default Loan Page", "Box Loan"]:
            self.cb_loan_type["state"] = "readonly"
        else:
            self.cb_loan_type["state"] = "disabled"
            
        # Update Calendars visually
        try:
            self.from_date_entry.set_date(datetime.datetime.strptime(p_data.get("from_date", "01/01/2015"), "%d/%m/%Y").date())
        except Exception: pass

    def _save(self):
        """Save EVERYTHING to file."""
        self._save_current_ui_to_dict(self._current_place)
        self._full_config["last_active_place"] = self.v_place.get()

        try:
            # Only validate from_dt
            from_dt = datetime.datetime.strptime(self.v_from_date.get(), "%d/%m/%Y")
        except ValueError:
            messagebox.showwarning("Invalid Date", "Please enter a valid From Date.", parent=self)
            return

        if save_defaults(self._full_config):
            messagebox.showinfo("✔ Saved", "Defaults for ALL places saved successfully!", parent=self)
            self.destroy()

    def _reset_factory(self):
        if not messagebox.askyesno("Reset All", "This resets ALL places to the original defaults.\nAre you sure?", parent=self):
            return

        self._full_config = get_factory_defaults()
        self._current_place = self._full_config["last_active_place"]
        self.v_place.set(self._current_place)
        self._on_place_change(event=None) 

        messagebox.showinfo("Reset Done", "All fields reset. Click 'Save All Defaults' to apply them permanently.", parent=self)