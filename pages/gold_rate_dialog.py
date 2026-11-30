# File: pages/gold_rate_dialog.py

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
import app_styles as styles

class GoldRateDialog(tk.Toplevel):
    def __init__(self, parent, edit_mode=False):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()
        
        self.edit_mode = edit_mode
        self.title("Set/Edit Today's Rates")
        self.geometry("450x700") # Increased height for new fields
        self.configure(bg=styles.COLOR_BACKGROUND)

        # ### MODIFIED START: Added new keys for online rates ###
        self.rates = {
            "online_rate_gold": tk.DoubleVar(),
            "online_rate_silver": tk.DoubleVar(),
            "gold_loan_kdm": tk.DoubleVar(),
            "gold_loan_non_kdm": tk.DoubleVar(),
            "gold_sale_kdm": tk.DoubleVar(),
            "gold_sale_non_kdm": tk.DoubleVar(),
            "silver_loan_925": tk.DoubleVar(),
            "silver_loan_below_925": tk.DoubleVar(),
            "silver_sale_925": tk.DoubleVar(),
            "silver_sale_below_925": tk.DoubleVar()
        }
        # ### MODIFIED END ###
        
        main_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND, padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        main_frame.columnconfigure(1, weight=1)

        tk.Label(main_frame, text="Please set the rates per gram (₹)", font=styles.FONT_HEADER, bg=styles.COLOR_BACKGROUND).grid(row=0, column=0, columnspan=2, pady=(0, 10))
        
        # ### NEW WIDGETS START: Added section for Online Rates ###
        tk.Label(main_frame, text="Online / Market Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).grid(row=1, column=0, columnspan=2, pady=(10, 2), sticky="w")
        self._create_rate_entry(main_frame, 2, "Online Gold Rate:", self.rates["online_rate_gold"])
        self._create_rate_entry(main_frame, 3, "Online Silver Rate:", self.rates["online_rate_silver"])
        ttk.Separator(main_frame, orient='horizontal').grid(row=4, column=0, columnspan=2, sticky='ew', pady=15)
        # ### NEW WIDGETS END ###

        # --- Loan Rates (Row numbers updated) ---
        tk.Label(main_frame, text="Gold Loan Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).grid(row=5, column=0, columnspan=2, pady=(10, 2), sticky="w")
        self._create_rate_entry(main_frame, 6, "Gold Loan (KDM):", self.rates["gold_loan_kdm"])
        self._create_rate_entry(main_frame, 7, "Gold Loan (NON-KDM):", self.rates["gold_loan_non_kdm"])

        # --- Sale Rates (Row numbers updated) ---
        tk.Label(main_frame, text="Gold Sale Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).grid(row=8, column=0, columnspan=2, pady=(15, 2), sticky="w")
        self._create_rate_entry(main_frame, 9, "Gold Sale (KDM):", self.rates["gold_sale_kdm"])
        self._create_rate_entry(main_frame, 10, "Gold Sale (NON-KDM):", self.rates["gold_sale_non_kdm"])
        
        ttk.Separator(main_frame, orient='horizontal').grid(row=11, column=0, columnspan=2, sticky='ew', pady=15)

        # --- Silver Rates (Row numbers updated) ---
        tk.Label(main_frame, text="Silver Loan Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).grid(row=12, column=0, columnspan=2, pady=(10, 2), sticky="w")
        self._create_rate_entry(main_frame, 13, "Silver Loan (92.5%):", self.rates["silver_loan_925"])
        self._create_rate_entry(main_frame, 14, "Silver Loan (Below 92.5%):", self.rates["silver_loan_below_925"])

        tk.Label(main_frame, text="Silver Sale Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).grid(row=15, column=0, columnspan=2, pady=(15, 2), sticky="w")
        self._create_rate_entry(main_frame, 16, "Silver Sale (92.5%):", self.rates["silver_sale_925"])
        self._create_rate_entry(main_frame, 17, "Silver Sale (Below 92.5%):", self.rates["silver_sale_below_925"])

        save_button = tk.Button(main_frame, text="Save Rates", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", command=self._save_rates)
        save_button.grid(row=18, column=0, columnspan=2, pady=20, ipady=5)

        if not self.edit_mode:
            self.protocol("WM_DELETE_WINDOW", self._on_closing_initial_dialog)
        
        self._reset_rate_fields()
        if self.edit_mode:
            self._load_current_rates()

        self.wait_window(self)

    def _reset_rate_fields(self):
        """Sets all rate entry variables to 0.0."""
        for key in self.rates:
            self.rates[key].set(0.0)

    def _create_rate_entry(self, parent, row, label_text, var):
        label = tk.Label(parent, text=label_text, font=styles.FONT_BODY, bg=styles.COLOR_BACKGROUND)
        label.grid(row=row, column=0, sticky="w", padx=5, pady=5)
        entry = tk.Entry(parent, textvariable=var, font=styles.FONT_BODY, justify="right")
        entry.grid(row=row, column=1, sticky="ew", padx=5, pady=5)

    def _load_current_rates(self):
        today = datetime.date.today()
        today_str = today.strftime("%Y-%m-%d")
        
        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            
            # 1. Try to fetch rates for TODAY
            cursor.execute("SELECT rate_key, rate_value FROM gold_rates WHERE rate_date = ?", (today_str,))
            today_rates = cursor.fetchall()

            if today_rates:
                # If rates for today exist, load them
                for key, value in today_rates:
                    if key in self.rates:
                        self.rates[key].set(value)
            else:
                # 2. If NO rates for today, find the MOST RECENT past rates
                
                # This query finds the most recent date *before* today
                query = """
                    SELECT rate_key, rate_value 
                    FROM gold_rates
                    WHERE rate_date = (
                        SELECT MAX(rate_date) 
                        FROM gold_rates 
                        WHERE rate_date < ?
                    )
                """
                cursor.execute(query, (today_str,))
                last_rates = cursor.fetchall()
                
                if last_rates:
                    # If we found past rates, load them as the default
                    for key, value in last_rates:
                        if key in self.rates:
                            self.rates[key].set(value)
            
            conn.close()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to load current rates: {e}", parent=self)

    def _save_rates(self):
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        rates_to_save = []

        for key, var in self.rates.items():
            try:
                value = var.get()
                if value < 0:
                    messagebox.showerror("Invalid Input", f"Rate for '{key.replace('_', ' ').title()}' must be a positive number.", parent=self)
                    return
                rates_to_save.append((today_str, key, value))
            except tk.TclError:
                messagebox.showerror("Invalid Input", "Please enter valid numbers for all rates.", parent=self)
                return

        try:
            conn = sqlite3.connect(styles.DB_PATH)
            cursor = conn.cursor()
            cursor.executemany("INSERT OR REPLACE INTO gold_rates (rate_date, rate_key, rate_value) VALUES (?, ?, ?)", rates_to_save)
            conn.commit()
            conn.close()
            
            messagebox.showinfo("Success", "Today's rates have been saved successfully.", parent=self)
            self.destroy()
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save rates: {e}", parent=self)

    def _on_closing_initial_dialog(self):
        if messagebox.askyesno("Exit Application?", "You must set the daily rates to continue. Do you want to exit the application instead?", parent=self):
            self.master.destroy()