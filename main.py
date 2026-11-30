# File: main.py

import tkinter as tk
from tkinter import ttk
import sqlite3
import hashlib
import os
from tkinter import messagebox
from datetime import datetime
from tkinter import simpledialog
import threading

# Import all the page classes

from pages.user_management_page import UserManagementPage
from pages.dashboard_page import DashboardPage
from pages.loan_entry_page import LoanEntryPage
from pages.daily_payments_page import DailyPaymentsPage
from pages.customer_search_page import CustomerSearchPage
from pages.capital_account import CapitalAccountPage
from pages.outer_loan_page import OuterLoanPage
from pages.GpayCapital import GpayCapitalPage
from pages.loan_close_page import LoanClosePage
from pages.due_entry_page import DueEntryPage
from pages.big_loan_entry_page import BigLoanEntryPage
# from pages.interest_page import InterestPage
# from pages.gold_silver_sale_page import GoldSilverSalePage
from pages.temp_loan_page import TempLoanPage
from pages.outer_capital_page import OuterCapitalPage
import app_styles as styles
from init_db import setup_database
from pages.gdrive_backup import GoogleDriveBackup
from pages.box_loan_page import BoxLoanPage
from pages.analysis_page import AnalysisPage
# Add this with your other imports
from pages.terabox_backup import TeraBoxBackup
from tkinter import filedialog
from pages.settings_page import SettingsPage


class HockShopApp:
    # In main.py, inside the HockShopApp class

    def __init__(self, root, logged_in_user, user_role):
        self.root = root
        self.logged_in_user = logged_in_user
        self.user_role = user_role 
        self.root.title("JEEVA SHOP MANAGEMENT SOFTWARE")
        self.root.geometry("1200x700")
        self.root.configure(bg=styles.COLOR_BACKGROUND)
        self.root.minsize(1000, 600)

        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self.root.bind_class("Entry", "<FocusIn>", self._select_all_on_focus)
        self.root.bind_class("TEntry", "<FocusIn>", self._select_all_on_focus)
        self.root.bind_class("TCombobox", "<FocusIn>", self._select_all_on_focus)
        self.root.bind_class("Button", "<Return>", self._invoke_button)
        self.root.bind_class("TButton", "<Return>", self._invoke_button)
        self.root.bind_class("Radiobutton", "<Return>", self._invoke_button)
        self.root.bind_class("TRadiobutton", "<Return>", self._invoke_button)

        self.selected_button = None
        self.search_page_instance = None
        
        # --- MODIFICATION: Initialize the menu_items list here ---
        self.menu_items = []
        
        self._create_widgets()
        # --- MODIFICATION: Call the new function to create shortcuts ---
        self._create_keyboard_shortcuts()
        self._prompt_for_opening_capital()
        # Start the live updating balances in the navigation bar
        self._update_nav_balances()

        # In your main.py file's __init__ method:
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

        self._check_and_update_overdue_loans()
        self.switch_page("Dashboard", lambda: self.show_content(DashboardPage))

    # File: main.py
# (Inside the HockShopApp class)

    

    def _run_backup_task(self, run_gdrive=False, run_dropbox=False, run_terabox=False, run_website=False, loading_window=None, loading_label=None):
        """
        Comprehensive background backup task for Google Drive, Dropbox, and TeraBox.
        """
        import sqlite3
        import app_styles as styles
        from tkinter import messagebox
        
        # 1. Database Checkpoint (Ensures the .db file is fully saved before backup)
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.execute("PRAGMA wal_checkpoint(FULL)")
        except Exception as e:
            print(f"Checkpoint warning: {e}")

        report = "Backup Results:\n\n"

        # Helper to safely update the loading label from a background thread
        def update_ui(text):
            if loading_label:
                self.root.after(0, lambda: loading_label.config(text=text))

        # 2. Run Google Drive Backup
        if run_gdrive:
            update_ui("Uploading to Google Drive...")
            try:
                from pages.gdrive_backup import GoogleDriveBackup
                handler = GoogleDriveBackup()
                _, error = handler.backup_database(styles.DB_PATH)
                report += f"✅ Google Drive: {'Success' if not error else f'Failed ({error})'}\n"
            except Exception as e:
                report += f"❌ Google Drive: Error ({e})\n"

        # 3. Run Dropbox Backup
        if run_dropbox:
            update_ui("Uploading to Dropbox...")
            try:
                from pages.dropbox_backup import DropboxBackup
                handler = DropboxBackup()
                _, error = handler.backup_database(styles.DB_PATH)
                report += f"✅ Dropbox: {'Success' if not error else f'Failed ({error})'}\n"
            except Exception as e:
                report += f"❌ Dropbox: Error ({e})\n"

        # 4. Run TeraBox Backup
        if run_terabox:
            update_ui("Copying to TeraBox...")
            try:
                from pages.terabox_backup import TeraBoxBackup
                handler = TeraBoxBackup()
                _, error = handler.backup_database(styles.DB_PATH)
                report += f"✅ TeraBox: {'Success' if not error else f'Failed ({error})'}\n"
            except Exception as e:
                report += f"❌ TeraBox: Error ({e})\n"

        # 5. Run Website Backup
        if run_website:
            update_ui("Uploading to Website...")
            try:
                from pages.web_backup import WebBackup
                handler = WebBackup()
                _, error = handler.backup_database(styles.DB_PATH)
                report += f"✅ Website: {'Success' if not error else f'Failed ({error})'}\n"
            except Exception as e:
                report += f"❌ Website: Error ({e})\n"

        # 5. Final Report & Close Application
        # We use root.after() to ensure UI actions (like destroying windows and showing messages)
        # happen safely on the main thread.
        def finish():
            if loading_window:
                loading_window.destroy()
            messagebox.showinfo("Backup Complete", report)
            self.root.destroy() # Finally close the app

        self.root.after(0, finish)

    def _on_closing(self):
        """Creates a colorful, compact, and professional exit dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Exit Confirmation")
        
        # Compact dimensions
        width, height = 380, 340
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (width // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (height // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.resizable(False, False)
        
        # Light bluish-gray background for the main window
        bg_color = "#f4f6f9"
        dialog.configure(bg=bg_color)
        dialog.transient(self.root)
        dialog.grab_set()

        self.user_choice = "cancel" 

        gdrive_var = tk.BooleanVar(value=True)
        dropbox_var = tk.BooleanVar(value=True)
        terabox_var = tk.BooleanVar(value=False)
        website_var = tk.BooleanVar(value=True)

        # --- 1. VIBRANT HEADER BLOCK ---
        header_frame = tk.Frame(dialog, bg="#0056b3", pady=15) 
        header_frame.pack(fill="x")
        
        tk.Label(header_frame, text="🛡️ Backup & Exit", font=("Arial", 14, "bold"), bg="#0056b3", fg="white").pack()
        tk.Label(header_frame, text="Secure your data before leaving.", font=("Arial", 9), bg="#0056b3", fg="#d0e1f9").pack()

        # --- 2. WHITE CARD WITH COLORED BORDER ---
        chk_container = tk.Frame(dialog, bg=bg_color)
        chk_container.pack(pady=15, padx=25, fill="x")
        
        chk_frame = tk.Frame(chk_container, bg="white", highlightbackground=styles.COLOR_ACCENT_GRAY, highlightthickness=2, bd=0)
        chk_frame.pack(fill="x")

        check_style = {
            "bg": "white", "fg": "#2c3e50", "font": ("Arial", 10, "bold"), 
            "activebackground": "white", "selectcolor": "#e8f8f5", 
            "relief": "flat", "cursor": "hand2"
        }
        
        tk.Checkbutton(chk_frame, text=" Google Drive", variable=gdrive_var, **check_style).pack(anchor="w", padx=20, pady=(15, 5))
        tk.Checkbutton(chk_frame, text=" Dropbox", variable=dropbox_var, **check_style).pack(anchor="w", padx=20, pady=5)
        tk.Checkbutton(chk_frame, text=" TeraBox", variable=terabox_var, **check_style).pack(anchor="w", padx=20, pady=5)
        tk.Checkbutton(chk_frame, text=" Website", variable=website_var, **check_style).pack(anchor="w", padx=20, pady=(5, 15))

        # --- ACTION FUNCTIONS ---
        def proceed():
            today_str = datetime.now().strftime("%d/%m/%Y")
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cursor = conn.cursor()
                    
                    # 1. BLOCK: Check if Daily Payment Tally is saved for TODAY
                    cursor.execute("SELECT 1 FROM FinalTally WHERE tally_date = ?", (today_str,))
                    if not cursor.fetchone():
                        messagebox.showwarning("Save Tally Required", "Please save today's 'Daily Payment Tally' before backing up!", parent=dialog)
                        return # Stop the backup and keep the dialog open

                    # 2. AUTO-SAVE: Save Outer Capital Tally for all places silently
                    tally_sql_date = datetime.now().strftime("%Y%m%d")
                    cursor.execute(f"""
                        SELECT place_name, SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) as balance 
                        FROM OuterCapitalAccount 
                        WHERE (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) <= ?
                        GROUP BY place_name
                    """, (tally_sql_date,))
                    all_balances = {row[0]: row[1] for row in cursor.fetchall()}

                    cursor.execute("SELECT place_name FROM outer_loan_places")
                    places = [row[0] for row in cursor.fetchall()]

                    tally_data_to_insert = [(today_str, place, all_balances.get(place, 0.0)) for place in places]
                    if tally_data_to_insert:
                        cursor.executemany("INSERT OR REPLACE INTO OuterCapitalTally (tally_date, place_name, closing_balance) VALUES (?, ?, ?)", tally_data_to_insert)
                    
                    conn.commit()
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", f"Pre-backup check failed: {e}", parent=dialog)
                return

            self.user_choice = "proceed"
            self.gdrive_selected = gdrive_var.get()
            self.dropbox_selected = dropbox_var.get()
            self.terabox_selected = terabox_var.get()
            self.website_selected = website_var.get()
            dialog.destroy()

        def exit_without_backup():
            # Skips all checks and closes immediately
            self.user_choice = "exit"
            dialog.destroy()

        # --- 3. VIBRANT ACTION BUTTONS ---
        btn_frame = tk.Frame(dialog, bg=bg_color)
        btn_frame.pack(fill="x", padx=20, pady=5)

        tk.Button(btn_frame, text="Cancel", bg="#6c757d", fg="white", font=("Arial", 9, "bold"), 
                  width=10, relief="flat", command=dialog.destroy).pack(side="left")
        
        tk.Button(btn_frame, text="Backup & Close", bg="#28a745", fg="white", 
                  font=("Arial", 9, "bold"), width=15, relief="flat", command=proceed).pack(side="right", padx=(10, 0))
        
        tk.Button(btn_frame, text="Just Close", bg="#dc3545", fg="white", 
                  font=("Arial", 9, "bold"), width=10, relief="flat", command=exit_without_backup).pack(side="right")

        self.root.wait_window(dialog)
        
        # --- 4. COLORFUL LOADING SCREEN ---
        if self.user_choice == "proceed":
            loading_window = tk.Toplevel(self.root)
            loading_window.title("Backing Up")
            loading_window.geometry("320x120")
            loading_window.resizable(False, False)
            loading_window.configure(bg="white")
            
            lx = self.root.winfo_x() + (self.root.winfo_width() // 2) - 160
            ly = self.root.winfo_y() + (self.root.winfo_height() // 2) - 60
            loading_window.geometry(f"+{lx}+{ly}")
            
            top_stripe = tk.Frame(loading_window, bg=styles.COLOR_ACCENT_GRAY, height=6)
            top_stripe.pack(fill="x", side="top")
            
            tk.Label(loading_window, text="🚀 Processing Backup...", font=("Arial", 11, "bold"), bg="white", fg="#0056b3").pack(pady=(25, 5))
            loading_label = tk.Label(loading_window, text="Please wait...", font=("Arial", 10), bg="white", fg="#6c757d")
            loading_label.pack()
            
            loading_window.transient(self.root)
            loading_window.grab_set()

            kwargs = {
                'run_gdrive': self.gdrive_selected,
                'run_dropbox': self.dropbox_selected,
                'run_terabox': self.terabox_selected,
                'run_website': self.website_selected,
                'loading_window': loading_window,
                'loading_label': loading_label
            }

            if self.terabox_selected:
                from pages.terabox_backup import TeraBoxBackup
                tb_handler = TeraBoxBackup()
                if not tb_handler.backup_folder:
                    from tkinter import filedialog
                    folder_selected = filedialog.askdirectory(title="Select TeraBox Folder")
                    if folder_selected:
                        tb_handler.save_backup_path(folder_selected)
                    else:
                        kwargs['run_terabox'] = False

            self.root.protocol("WM_DELETE_WINDOW", lambda: None)
            backup_thread = threading.Thread(target=self._run_backup_task, kwargs=kwargs)
            backup_thread.daemon = True
            backup_thread.start()
            
        elif self.user_choice == "exit":
            self.root.destroy()

    def _prompt_for_opening_capital(self):
        """
        Prompts the user to set today's opening capital.
        - Fetches the last 'capital_by_owner' from FinalTally as a default.
        - **MODIFIED: If 'Cancel' is hit, no entry is created.**
        - If 'OK' is hit, sets it to the user-provided amount.
        - Inserts into BOTH MainCapitalAccount and capital_transactions if OK.
        """
        today_str = datetime.now().strftime("%d/%m/%Y")
        
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # 1. Check if opening capital is already set for today
            cursor.execute("""
                SELECT 1 FROM MainCapitalAccount 
                WHERE transaction_date = ? AND description = 'Opening Capital'
            """, (today_str,))
            
            if cursor.fetchone():
                print(f"Opening capital for {today_str} is already set. Skipping prompt.")
                conn.close()
                return

            # 2. Get the last owner capital AND date from FinalTally
            default_amount = 0.0
            last_tally_date_str = "No previous data"
            
            try:
                cursor.execute("""
                    SELECT capital_by_owner, tally_date 
                    FROM FinalTally 
                    ORDER BY 
                        SUBSTR(tally_date, 7, 4) DESC,  -- Sort by Year
                        SUBSTR(tally_date, 4, 2) DESC,  -- Sort by Month
                        SUBSTR(tally_date, 1, 2) DESC   -- Sort by Day
                    LIMIT 1
                """)
                
                result = cursor.fetchone()
                if result:
                    default_amount = result['capital_by_owner']
                    last_tally_date_str = result['tally_date']
                    
            except sqlite3.Error as e:
                print(f"Could not fetch last owner capital (this is okay if table is new): {e}")

            # 3. Show the dialog prompt to the user
            prompt_title = "Opening Cash Capital"
            prompt_text = (
                f"Today's Date: {today_str}\n\n"
                f"Suggested amount from {last_tally_date_str}:\n"
                f"(Owner Capital from last tally)\n\n"
                f"Set Today's Opening Capital:"
            )
            
            opening_amount = simpledialog.askfloat(
                prompt_title, 
                prompt_text, 
                initialvalue=default_amount, 
                parent=self.root
            )

            # --- MODIFICATION: Only save if user clicked 'OK' ---
            
            # 4. Handle the user's response
            if opening_amount is not None:  # User clicked 'OK'
                final_amount = opening_amount
                
                # 5. Insert the new 'Opening Capital' record into BOTH tables
                now_time = datetime.now().strftime("%H:%M:%S")
                
                cursor.execute("""
                    INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description)
                    VALUES (?, ?, ?, ?, ?)
                """, (today_str, now_time, 'Credit', final_amount, 'Opening Capital'))
                
                cursor.execute("""
                    INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description)
                    VALUES (?, ?, ?, ?, ?)
                """, (today_str, now_time, 'Credit', final_amount, 'Opening Capital'))
                
                conn.commit()
                print(f"Set Opening Capital for {today_str} to: {final_amount} in both tables.")
            
            else: # User clicked 'Cancel'
                print(f"User cancelled setting Opening Capital for {today_str}. No entry created.")
                # We do nothing, as requested.
            
            # --- END OF MODIFICATION ---

        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to set opening capital: {e}", parent=self.root)
        except Exception as e:
            messagebox.showerror("Error", f"An unexpected error occurred: {e}", parent=self.root)
        finally:
            if 'conn' in locals() and conn:
                conn.close()
    
    # File: main.py
# (Inside the HockShopApp class)

    # def _prompt_for_opening_capital(self):
    #     """
    #     Prompts the user to set today's opening capital.
    #     - Fetches the last 'capital_by_owner' from FinalTally as a default.
    #     - If 'Cancel' is hit, sets opening capital to 0.0.
    #     - If 'OK' is hit, sets it to the user-provided amount.
    #     - Skips if opening capital is already set for today.
    #     - Inserts into BOTH MainCapitalAccount and capital_transactions.
    #     - **MODIFIED: Correctly sorts text dates (DD/MM/YYYY) to find the latest.**
    #     """
    #     today_str = datetime.now().strftime("%d/%m/%Y")
        
    #     try:
    #         conn = sqlite3.connect(styles.DB_PATH)
    #         conn.row_factory = sqlite3.Row
    #         cursor = conn.cursor()

    #         # 1. Check if opening capital is already set for today
    #         cursor.execute("""
    #             SELECT 1 FROM MainCapitalAccount 
    #             WHERE transaction_date = ? AND description = 'Opening Capital'
    #         """, (today_str,))
            
    #         if cursor.fetchone():
    #             print(f"Opening capital for {today_str} is already set. Skipping prompt.")
    #             conn.close()
    #             return

    #         # 2. Get the last owner capital from FinalTally as the default
    #         default_amount = 0.0
    #         try:
    #             # --- THIS QUERY IS NOW FIXED ---
    #             # It now converts 'DD/MM/YYYY' to 'YYYY-MM-DD' for correct sorting
    #             cursor.execute("""
    #                 SELECT capital_by_owner 
    #                 FROM FinalTally 
    #                 ORDER BY 
    #                     SUBSTR(tally_date, 7, 4) DESC,  -- Sort by Year
    #                     SUBSTR(tally_date, 4, 2) DESC,  -- Sort by Month
    #                     SUBSTR(tally_date, 1, 2) DESC   -- Sort by Day
    #                 LIMIT 1
    #             """)
    #             # --- END OF FIX ---
                
    #             result = cursor.fetchone()
    #             if result:
    #                 default_amount = result['capital_by_owner']
    #         except sqlite3.Error as e:
    #             print(f"Could not fetch last owner capital (this is okay if table is new): {e}")

    #         # 3. Show the dialog prompt to the user
    #         prompt_title = "Opening Cash Capital"
    #         prompt_text = f"Set Today's ( {today_str} ) Opening Capital:"
            
    #         opening_amount = simpledialog.askfloat(
    #             prompt_title, 
    #             prompt_text, 
    #             initialvalue=default_amount, 
    #             parent=self.root
    #         )

    #         # 4. Handle the user's response
    #         final_amount = 0.0
    #         if opening_amount is not None:  # User clicked 'OK'
    #             final_amount = opening_amount
            
    #         # 5. Insert the new 'Opening Capital' record into BOTH tables
    #         now_time = datetime.now().strftime("%H:%M:%S")
            
    #         cursor.execute("""
    #             INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description)
    #             VALUES (?, ?, ?, ?, ?)
    #         """, (today_str, now_time, 'Credit', final_amount, 'Opening Capital'))
            
    #         cursor.execute("""
    #             INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description)
    #             VALUES (?, ?, ?, ?, ?)
    #         """, (today_str, now_time, 'Credit', final_amount, 'Opening Capital'))
            
    #         conn.commit()
    #         print(f"Set Opening Capital for {today_str} to: {final_amount} in both tables.")

    #     except sqlite3.Error as e:
    #         messagebox.showerror("Database Error", f"Failed to set opening capital: {e}", parent=self.root)
    #     except Exception as e:
    #         messagebox.showerror("Error", f"An unexpected error occurred: {e}", parent=self.root)
    #     finally:
    #         if 'conn' in locals() and conn:
    #             conn.close()

    def _check_and_update_overdue_loans(self):
        """
        Uses a single vectorized SQL UPDATE per table instead of looping row-by-row in Python,
        and runs at most once per calendar day for instant app startup.
        """
        today_ymd = datetime.now().strftime("%Y%m%d")
        tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver", "BoxLoanGold", "BoxLoanSilver"]

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cursor.execute("SELECT setting_value FROM global_settings WHERE setting_key = 'last_overdue_check_ymd'")
                row = cursor.fetchone()
                if row and row[0] == today_ymd:
                    return  # Already checked today — 0ms startup!

                for table in tables:
                    due_ymd = "(substr(due_date, 7, 4) || substr(due_date, 4, 2) || substr(due_date, 1, 2))"
                    cursor.execute(f"""
                        UPDATE {table}
                        SET status = CASE
                            WHEN status = 'Active' AND {due_ymd} < ? THEN 'OverDue'
                            WHEN status = 'OverDue' AND {due_ymd} >= ? THEN 'Active'
                            ELSE status
                        END
                        WHERE status IN ('Active', 'OverDue')
                          AND length(due_date) = 10
                          AND (
                              (status = 'Active' AND {due_ymd} < ?)
                              OR (status = 'OverDue' AND {due_ymd} >= ?)
                          )
                    """, (today_ymd, today_ymd, today_ymd, today_ymd))

                cursor.execute(
                    "INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES ('last_overdue_check_ymd', ?)",
                    (today_ymd,)
                )
                conn.commit()
        except sqlite3.Error as e:
            print(f"Error updating overdue loans: {e}")

    def _update_nav_balances(self):
        """
        Calculates Cash and GPay balances entirely inside SQLite and skips recalculation
        if the database has not been modified since the last check.
        """
        try:
            if not hasattr(self, '_nav_db_conn') or self._nav_db_conn is None:
                self._nav_db_conn = sqlite3.connect(styles.DB_PATH)
                self._last_db_data_version = None

            cursor = self._nav_db_conn.cursor()
            cursor.execute("PRAGMA data_version")
            current_version = cursor.fetchone()[0]

            # Only recalculate if the database actually changed (or on first load)
            if current_version != getattr(self, '_last_db_data_version', None):
                self._last_db_data_version = current_version
                today_ymd = datetime.now().strftime("%Y%m%d")
                date_ymd_expr = "(substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2))"

                cursor.execute(f"""
                    SELECT id, {date_ymd_expr} AS ymd, amount
                    FROM MainCapitalAccount
                    WHERE description = 'Opening Capital' AND {date_ymd_expr} <= ?
                    ORDER BY ymd DESC, id DESC
                    LIMIT 1
                """, (today_ymd,))
                latest_open = cursor.fetchone()

                if latest_open:
                    open_id, open_ymd, open_amt = latest_open[0], latest_open[1], float(latest_open[2] or 0.0)
                    cursor.execute(f"""
                        SELECT COALESCE(SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END), 0.0)
                        FROM MainCapitalAccount
                        WHERE ({date_ymd_expr} > ?) OR ({date_ymd_expr} = ? AND id != ?)
                    """, (open_ymd, open_ymd, open_id))
                    extra_bal = float(cursor.fetchone()[0] or 0.0)
                    total_cash_balance = open_amt + extra_bal
                else:
                    cursor.execute("""
                        SELECT COALESCE(SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END), 0.0)
                        FROM MainCapitalAccount
                    """)
                    total_cash_balance = float(cursor.fetchone()[0] or 0.0)

                self.nav_cash_var.set(f"Cash: ₹ {total_cash_balance:,.2f}")

                cursor.execute("""
                    SELECT COALESCE(SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END), 0.0)
                    FROM GpayCapitalAccount
                """)
                gpay_capital = float(cursor.fetchone()[0] or 0.0)
                self.nav_gpay_var.set(f"GPay: ₹ {gpay_capital:,.2f}")

        except Exception as e:
            print(f"Navigation bar balance update error: {e}")
            self._nav_db_conn = None

        self.root.after(4000, self._update_nav_balances)
    # In main.py, inside the HockShopApp class

    def _create_widgets(self):
        sidebar_container = tk.Frame(self.root, bg="#1a2c38", width=215)
        sidebar_container.grid(row=0, column=0, sticky="ns")
        sidebar_container.grid_propagate(False)

        # 1. PACK TOP LOGO + QUICK NOTE ICON
        logo_frame = tk.Frame(sidebar_container, bg="#1a2c38", padx=5, pady=6)
        logo_frame.pack(fill="x", side="top")

        logo_inner = tk.Frame(logo_frame, bg="#1a2c38")
        logo_inner.pack(anchor="center")

        tk.Label(logo_inner, text="JEEVA SHOP", font=("Arial", 16, "bold"), bg="#1a2c38", fg="white").pack(side="left")

        note_btn = tk.Button(
            logo_inner,
            text="📝",
            font=("Arial", 12, "bold"),
            bg="#ffc107",
            fg="black",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=5,
            pady=1,
            activebackground="#e0a800",
            command=self._open_shop_note_popup
        )
        note_btn.pack(side="left", padx=(8, 0))

        # 2. PACK BOTTOM CONTAINER FIRST (Reserves space at the bottom, prevents hiding)
        self.nav_cash_var = tk.StringVar(value="Cash: ₹ 0.00")
        self.nav_gpay_var = tk.StringVar(value="GPay: ₹ 0.00")

        bottom_container = tk.Frame(sidebar_container, bg="#111d24", pady=10, padx=10)
        bottom_container.pack(fill="x", side="bottom", pady=(0, 40)) 

        settings_btn = tk.Button(
            bottom_container, 
            text="⚙️", 
            font=("Arial", 18), 
            bg="#17a2b8", 
            fg="white", 
            bd=0,
            relief="flat",
            cursor="hand2",
            command=lambda: self.switch_page("Settings", lambda: self.show_content(SettingsPage))
        )
        settings_btn.pack(side="left", fill="y", padx=(0, 10))

        balance_inner_frame = tk.Frame(bottom_container, bg="#111d24")
        balance_inner_frame.pack(side="left", fill="both", expand=True)
        
        tk.Label(balance_inner_frame, textvariable=self.nav_cash_var, font=("Arial", 10, "bold"), bg="#111d24", fg="#28a745").pack(anchor="w")
        tk.Label(balance_inner_frame, textvariable=self.nav_gpay_var, font=("Arial", 10, "bold"), bg="#111d24", fg="#007bff").pack(anchor="w", pady=(4,0))

        # 3. PACK MIDDLE MENU FRAME LAST
        self.sidebar_frame = tk.Frame(sidebar_container, bg="#1a2c38")
        self.sidebar_frame.pack(fill="both", expand=True, side="top")

        self.content_area = tk.Frame(self.root, bg=styles.COLOR_BACKGROUND)
        self.content_area.grid(row=0, column=1, sticky="nsew")

        self.menu_items = [
            ("Dashboard", lambda: self.show_content(DashboardPage)),
        ]

        if self.user_role == 'Admin':
            self.menu_items.append(("Business Analysis", lambda: self.show_content(AnalysisPage)))

        self.menu_items.extend([
            ("Gold / Silver Loan Entry", lambda: self.show_content(LoanEntryPage)),
            ("Big Loan Entry", lambda: self.show_content(BigLoanEntryPage)),
            ("Gold / Silver Close", lambda: self.show_content(LoanClosePage)),
            ("Gold / Silver Due & Extra", lambda: self.show_content(DueEntryPage)),
            ("Customer Search", lambda: self.show_content(CustomerSearchPage)),
            ("Outer Loan & Released", lambda: self.show_content(OuterLoanPage)),
            ("Daily Payments", lambda: self.show_content(DailyPaymentsPage)),
            ("Temp Loan", lambda: self.show_content(TempLoanPage)),
            ("Box Loan Entry", lambda: self.show_content(BoxLoanPage)),
            ("Cash Capital Account", lambda: self.show_content(CapitalAccountPage)),
            ("Gpay Capital Account", lambda: self.show_content(GpayCapitalPage)),
            ("Outer Capital", lambda: self.show_content(OuterCapitalPage)),
        ])

        for text, command in self.menu_items:
            btn = tk.Button(
                self.sidebar_frame, text=text, width=19, anchor="w",
                bg="#1a2c38", fg="white", bd=0, font=("Arial", 12),
                activebackground="#17a2b8", activeforeground="white",
                command=lambda t=text, c=command: self.switch_page(t, c)
            )
            btn.pack(padx=10, pady=2, ipady=5, fill="x")

    def _open_shop_note_popup(self):
        """Opens a quick auto-saving note pad with Latest Edit Date displayed at the top."""
        import json

        if hasattr(self, '_shop_note_win') and self._shop_note_win and self._shop_note_win.winfo_exists():
            self._shop_note_win.lift()
            self._shop_note_win.focus_force()
            return

        note_win = tk.Toplevel(self.root)
        self._shop_note_win = note_win
        note_win.title("Jeeva Shop — Quick Note")
        note_win.configure(bg="#fff9c4")

        # Position right next to the top-left JEEVA SHOP header
        x = self.root.winfo_rootx() + 220
        y = self.root.winfo_rooty() + 10
        note_win.geometry(f"380x320+{x}+{y}")
        note_win.minsize(300, 220)

        # Load saved note and timestamp from database
        saved_text = ""
        saved_date = "Never Edited"
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cur = conn.cursor()
                cur.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
                cur.execute("SELECT setting_value FROM global_settings WHERE setting_key = 'shop_quick_note'")
                row = cur.fetchone()
                if row and row[0]:
                    data = json.loads(row[0])
                    saved_text = data.get("text", "")
                    saved_date = data.get("updated_at", "Never Edited")
        except Exception as e:
            print(f"Error loading quick note: {e}")

        # Top Bar showing Latest Edit Date
        top_bar = tk.Frame(note_win, bg="#f57f17", padx=10, pady=6)
        top_bar.pack(fill="x", side="top")

        date_var = tk.StringVar(value=f"🕒 Latest Edit: {saved_date}")
        tk.Label(top_bar, textvariable=date_var, font=("Arial", 9, "bold"), bg="#f57f17", fg="white", anchor="w").pack(side="left", fill="x", expand=True)

        # Text Area with Scrollbar
        text_frame = tk.Frame(note_win, bg="#fff9c4", padx=8, pady=8)
        text_frame.pack(fill="both", expand=True)

        scroll_y = ttk.Scrollbar(text_frame, orient="vertical")
        note_text = tk.Text(
            text_frame,
            font=("Arial", 11),
            bg="#fffde7",
            fg="#212529",
            wrap="word",
            relief="flat",
            padx=8,
            pady=8,
            undo=True,
            yscrollcommand=scroll_y.set
        )
        scroll_y.config(command=note_text.yview)
        scroll_y.pack(side="right", fill="y")
        note_text.pack(side="left", fill="both", expand=True)

        note_text.insert("1.0", saved_text)
        note_text.focus_set()

        last_saved_content = [saved_text]

        def auto_save_note(event=None):
            if not note_text.winfo_exists():
                return
            current_content = note_text.get("1.0", "end-1c")
            if current_content == last_saved_content[0]:
                return

            now_str = datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
            last_saved_content[0] = current_content
            date_var.set(f"🕒 Latest Edit: {now_str}")

            payload = json.dumps({
                "text": current_content,
                "updated_at": now_str
            }, ensure_ascii=False)

            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)",
                        ("shop_quick_note", payload)
                    )
                    conn.commit()
            except Exception as e:
                print(f"Error auto-saving quick note: {e}")

        def on_close_note():
            auto_save_note()
            note_win.destroy()

        note_text.bind("<KeyRelease>", auto_save_note)
        note_win.protocol("WM_DELETE_WINDOW", on_close_note)

    # In main.py, inside the HockShopApp class


    def _create_keyboard_shortcuts(self):
        """Binds Ctrl+1, Ctrl+2, etc., to the sidebar menu items."""
        # Loop through the first 10 items in the menu (for keys 1-9 and 0)
        for i, (page_name, command) in enumerate(self.menu_items):
            # Stop after binding the first 10 items (Ctrl+1 through Ctrl+0)
            if i >= 10:
                break
            
            # Map index to key number: index 0 -> key 1, ..., index 8 -> key 9, index 9 -> key 0
            key_number = (i + 1) % 10
            
            # --- FIX: Added 'Key-' to explicitly tell Tkinter these are Keyboard numbers, not Mouse Clicks ---
            shortcut_key = f"<Control-Key-{key_number}>"
            
            # bind_all() creates a global shortcut that works regardless of focus.
            self.root.bind_all(shortcut_key, lambda event=None, name=page_name, cmd=command: self.switch_page(name, cmd))

    

    def switch_page(self, page_name, command_func):
        if page_name == "Logout":
            command_func()
            return
        self.set_active_button(page_name)
        command_func()

    def clear_content_area(self):
        for widget in self.content_area.winfo_children():
            widget.destroy()

    def set_active_button(self, button_text):
        if self.selected_button:
            # Resets the previously selected button to the default dark background
            self.selected_button.config(bg="#1a2c38")
            
        for widget in self.sidebar_frame.winfo_children():
            if isinstance(widget, tk.Button) and widget.cget("text") == button_text:
                # Changes the newly selected button to your custom cyan color
                widget.config(bg="#17a2b8") 
                self.selected_button = widget
                break

    # --- MODIFIED: Added 'serial_no=None' to handle redirects ---
    def show_content(self, frame_class, form_no=None, serial_no=None):
        self.clear_content_area()
        
        frame_instance = None 
        
        if frame_class == DashboardPage:
            frame_instance = frame_class(self.content_area, logged_in_user=self.logged_in_user)
            
        elif frame_class == CustomerSearchPage:
            frame_instance = frame_class(self.content_area, user_role=self.user_role)
            
            self.search_page_instance = frame_instance
            self.search_page_instance.bind("<<RedirectClosePage>>", self.navigate_to_close_page)
            self.search_page_instance.bind("<<RedirectDueExtraPage>>", self.navigate_to_due_page)
            self.search_page_instance.bind("<<RedirectTempLoanPage>>", self.navigate_to_temp_loan_page)
        
        elif frame_class in [LoanClosePage, DueEntryPage]:
            frame_instance = frame_class(self.content_area, form_no=form_no)
        
        elif frame_class == TempLoanPage:
            frame_instance = frame_class(self.content_area, serial_no=serial_no)

        elif frame_class == AnalysisPage:
            frame_instance = frame_class(self.content_area)
            
        # --- MODIFIED: Pass user_role to Capital pages ---
        elif frame_class == CapitalAccountPage:
            frame_instance = frame_class(self.content_area, user_role=self.user_role)
            
        elif frame_class == GpayCapitalPage:
            frame_instance = frame_class(self.content_area, user_role=self.user_role)
        # -------------------------------------------------

        else:
            frame_instance = frame_class(self.content_area)
            
        frame_instance.pack(fill="both", expand=True)

    def navigate_to_close_page(self, event):
        """Handles the redirect event from the search page."""
        if not self.search_page_instance:
            return
            
        form_no = self.search_page_instance.redirect_form_no
        # print(f"Main App: Navigating to CLOSE PAGE for {form_no}")
        
        self.set_active_button("Gold / Silver Close")
        self.show_content(LoanClosePage, form_no=form_no)

    def navigate_to_due_page(self, event):
        """Handles the redirect event from the search page."""
        if not self.search_page_instance:
            return
            
        form_no = self.search_page_instance.redirect_form_no
        # print(f"Main App: Navigating to DUE & EXTRA PAGE for {form_no}")
        
        self.set_active_button("Gold / Silver Due & Extra")
        self.show_content(DueEntryPage, form_no=form_no)

    # --- NEW: Handler method for Temp Loan Page redirect ---
    def navigate_to_temp_loan_page(self, event):
        """Handles the redirect event from the search page."""
        if not self.search_page_instance:
            return
            
        # Get the serial_no that the search page stored
        serial_no = self.search_page_instance.redirect_serial_no
        
        # print(f"Main App: Navigating to TEMP LOAN PAGE for {serial_no}")
        
        # 1. Switch active button
        self.set_active_button("Temp Loan")
        # 2. Show the 'Temp Loan' page and pass the serial_no
        self.show_content(TempLoanPage, serial_no=serial_no)
    # --- END NEW ---

    def _select_all_on_focus(self, event):
        widget = event.widget
        if isinstance(widget, (tk.Entry, ttk.Entry, ttk.Combobox)):
            try:
                widget.select_range(0, 'end')
                widget.icursor('end')
            except Exception:
                pass

    def _invoke_button(self, event):
        widget = event.widget
        try:
            widget.invoke()
        except Exception:
            pass
        return "break"

    def logout(self):
        self._on_closing()

def show_login_window():
    login_window = tk.Tk()
    login_window.title("Login - JEEVA SHOP")
    login_window.configure(bg="#1c1c1c")
    window_width, window_height = 500, 450
    screen_width, screen_height = login_window.winfo_screenwidth(), login_window.winfo_screenheight()
    x, y = (screen_width // 2) - (window_width // 2), (screen_height // 2) - (window_height // 2)
    login_window.geometry(f"{window_width}x{window_height}+{x}+{y}")
    login_window.resizable(False, False)

    frame = tk.Frame(login_window, bg="#1c1c1c", padx=40, pady=40)
    frame.pack(expand=True)
    tk.Label(frame, text="LOGIN", font=("Arial", 32, "bold"), fg="white", bg="#1c1c1c").grid(row=0, column=0, columnspan=2, pady=(0, 30))

    tk.Label(frame, text="Username", font=("Arial", 14), fg="white", bg="#1c1c1c").grid(row=1, column=0, sticky="w", pady=(0, 5))
    username_entry = tk.Entry(frame, font=("Arial", 14), width=25)
    username_entry.grid(row=1, column=1, pady=(0, 5))
    username_entry.focus()

    tk.Label(frame, text="Password", font=("Arial", 14), fg="white", bg="#1c1c1c").grid(row=2, column=0, sticky="w", pady=(0, 5))
    password_entry = tk.Entry(frame, font=("Arial", 14), width=25, show="*")
    password_entry.grid(row=2, column=1, pady=(0, 5))

    def check_login():
        try:
            setup_database() 
        except Exception as e:
            messagebox.showerror("Database Update Failed", f"Could not update the database schema: {e}")
            return

        user, pwd = username_entry.get(), password_entry.get()
        if not user or not pwd:
            messagebox.showerror("Login Failed", "Please enter both username and password.")
            return

        try:
            conn = sqlite3.connect(styles.DB_PATH)
            conn.row_factory = sqlite3.Row 
            cur = conn.cursor()
            user_to_check = user.upper()
            hashed_pwd = hashlib.sha256(pwd.encode('utf-8')).hexdigest()
            
            cur.execute("SELECT role, password FROM users WHERE username=?", (user_to_check,))
            user_data = cur.fetchone()

            if user_data and user_data['password'] == hashed_pwd:
                user_role = user_data['role'] 
                login_window.destroy()
                root = tk.Tk()
                HockShopApp(root, logged_in_user=user_to_check, user_role=user_role)
                root.mainloop()
            else:
                messagebox.showerror("Login Failed", "Invalid username or password.")
            conn.close()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"An error occurred with the database: {e}")
            

    def prompt_admin_login():
        """Prompts for admin credentials before opening the user management window."""
        admin_user = simpledialog.askstring("Admin Login", "Enter Admin Username:", parent=login_window)
        if not admin_user:
            return

        admin_pwd = simpledialog.askstring("Admin Login", "Enter Admin Password:", show='*', parent=login_window)
        if not admin_pwd:
            return

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT password, role FROM users WHERE username = ?", (admin_user.upper(),))
                user_data = cursor.fetchone()

                if not user_data:
                    messagebox.showerror("Authentication Failed", "Admin user not found.", parent=login_window)
                    return

                hashed_admin_pwd = hashlib.sha256(admin_pwd.encode('utf-8')).hexdigest()
                
                if user_data['password'] == hashed_admin_pwd and user_data['role'] == 'Admin':
                    UserManagementPage(login_window)
                else:
                    messagebox.showerror("Authentication Failed", "Invalid admin credentials or insufficient permissions.", parent=login_window)
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"An error occurred: {e}", parent=login_window)


    login_window.bind('<Return>', lambda event: check_login())
    login_btn = tk.Button(frame, text="LOGIN", font=("Arial", 14, "bold"), bg="yellow", fg="black", padx=20, pady=5, command=check_login)
    login_btn.grid(row=3, column=0, columnspan=2, pady=(20,10))

    manage_users_btn = tk.Button(frame, text="Manage Users", font=("Arial", 11), bg="#566573", fg="white", command=prompt_admin_login)
    manage_users_btn.grid(row=4, column=0, columnspan=2, pady=(10, 20))

    login_window.mainloop()


if __name__ == "__main__":
    show_login_window()