# File: pages/outer_capital_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import datetime
from tkcalendar import DateEntry
import app_styles as styles
import tempfile
import webbrowser
import os

class OuterCapitalPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=styles.COLOR_BACKGROUND)
        
        # --- NEW: Variables for per-place management ---
        self.place_names = []
        self.selected_place_var = tk.StringVar()
        self.selected_place_capital = tk.StringVar(value="₹ 0.00")
        
        self.selected_date_var = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.saved_tally_var = tk.StringVar(value="Saved Tally: N/A")
        
        self._create_styles()
        self._create_widgets()
        self._load_place_names() # Load places first
        self._on_place_or_date_change() # Initial data load

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview.Heading", font=styles.FONT_BODY_BOLD, background=styles.COLOR_SURFACE, foreground=styles.COLOR_PRIMARY_TEXT, padding=10, borderwidth=0)
        style.map("Treeview.Heading", background=[('active', '#f8f9fa')])
        style.configure("Treeview", font=styles.FONT_BODY, rowheight=30, borderwidth=0, relief="flat")
        style.map("Treeview", background=[('selected', '#a9cce3')])
        
        style.configure("Edit.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_BLUE, foreground="white")
        style.map("Edit.TButton", background=[('active', '#0056b3')])
        style.configure("Remove.TButton", font=styles.FONT_SMALL, background=styles.COLOR_ACCENT_RED, foreground="white")
        style.map("Remove.TButton", background=[('active', '#b21f2d')])

    def _create_widgets(self):
        self.columnconfigure(0, weight=1)

        header_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        header_frame.grid(row=0, column=0, sticky="ew", padx=25, pady=(20, 10))
        header_frame.columnconfigure(1, weight=1)

        tk.Label(header_frame, text="Outer Capital ", font=styles.FONT_TITLE, bg=styles.COLOR_BACKGROUND, fg=styles.COLOR_PRIMARY_TEXT).grid(row=0, column=0, sticky="w")
        
        # --- MODIFIED: Date and Place selectors are now together ---
        selector_frame = tk.Frame(header_frame, bg=styles.COLOR_BACKGROUND)
        selector_frame.grid(row=0, column=1, sticky="e")

        tk.Label(selector_frame, text="Select Date:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(20, 5))
        date_entry = DateEntry(selector_frame, textvariable=self.selected_date_var, width=12, date_pattern='dd/mm/y', font=styles.FONT_BODY_BOLD)
        date_entry.pack(side="left")
        date_entry.bind("<<DateEntrySelected>>", self._on_place_or_date_change)

        tk.Label(selector_frame, text="Select Place:", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left", padx=(10, 5))
        self.place_combo = ttk.Combobox(selector_frame, textvariable=self.selected_place_var, state="readonly", font=styles.FONT_BODY_BOLD, width=15)
        self.place_combo.pack(side="left")
        self.place_combo.bind("<<ComboboxSelected>>", self._on_place_or_date_change)
        
        

        summary_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        summary_frame.grid(row=1, column=0, sticky="ew", padx=25, pady=10)
        
        balance_card = tk.Frame(summary_frame, bg=styles.COLOR_SURFACE, bd=1, relief="solid", highlightbackground="#d5dbdb", highlightthickness=1)
        balance_card.pack(side="left", fill="x", expand=True)
        balance_card.columnconfigure(0, weight=1)

        # --- MODIFIED: Labels now refer to the selected place ---
        tk.Label(balance_card, text="Capital Balance for Selected Place", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, fg=styles.COLOR_SECONDARY_TEXT).grid(row=0, column=0, columnspan=2, padx=20, pady=(10, 0), sticky="w")
        tk.Label(balance_card, textvariable=self.selected_place_capital, font=("Arial", 22, "bold"), bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_BLUE).grid(row=1, column=0, padx=20, pady=(0, 5), sticky="w")
        tk.Label(balance_card, textvariable=self.saved_tally_var, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_SURFACE, fg=styles.COLOR_ACCENT_GRAY).grid(row=2, column=0, columnspan=2, padx=20, pady=(0, 10), sticky="w")
        
        # --- THIS BUTTON IS THE CHANGE ---
        tk.Button(balance_card, text="Save Today's Tally (All Places)", font=styles.FONT_BODY, bg=styles.COLOR_ACCENT_GRAY, fg="white", command=self._save_tally_for_all_places).grid(row=1, column=1, padx=20, pady=(0,5), sticky="e")
        # --- END OF CHANGE ---

        action_frame = tk.Frame(summary_frame, bg=styles.COLOR_BACKGROUND)
        action_frame.pack(side="left", padx=20)
        tk.Button(action_frame, text="+ Add Capital", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat", width=30, command=lambda: self._open_transaction_dialog('Credit')).pack(pady=5, fill="x")
        tk.Button(action_frame, text="- Withdraw Capital", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white", relief="flat", width=30, command=lambda: self._open_transaction_dialog('Debit')).pack(pady=5, fill="x")
        tk.Button(action_frame, text="Transfer to/from Main Capital", font=styles.FONT_BODY_BOLD, bg="#fd7e14", fg="white", relief="flat", width=30, command=self._open_main_capital_transfer_dialog).pack(pady=5, fill="x")
        
        filter_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        filter_frame.grid(row=2, column=0, sticky="ew", padx=25, pady=10)
        
        tk.Label(filter_frame, text="Transaction History for Selected Place & Date", font=styles.FONT_BODY_BOLD, bg=styles.COLOR_BACKGROUND).pack(side="left")
        tk.Button(filter_frame, text="Print Report", font=styles.FONT_BODY_BOLD, bg="#007bff", fg="white", relief="flat", command=self._handle_report_generation).pack(side="right")
        
        tree_container = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        tree_container.grid(row=3, column=0, sticky="nsew", padx=25, pady=10)
        tree_container.rowconfigure(0, weight=1); tree_container.columnconfigure(0, weight=1)
        
        tree_frame = tk.Frame(tree_container)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        tree_frame.rowconfigure(0, weight=1); tree_frame.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(tree_frame, columns=("Date", "Time", "Description", "Credit", "Debit"), show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.heading("Date", text="Date"); self.tree.column("Date", width=120, anchor="center")
        self.tree.heading("Time", text="Time"); self.tree.column("Time", width=120, anchor="center")
        self.tree.heading("Description", text="Description"); self.tree.column("Description", width=400)
        self.tree.heading("Credit", text="Credit (₹)"); self.tree.column("Credit", width=150, anchor="e")
        self.tree.heading("Debit", text="Debit (₹)"); self.tree.column("Debit", width=150, anchor="e")
        self.tree.tag_configure('credit', foreground=styles.COLOR_ACCENT_GREEN)
        self.tree.tag_configure('debit', foreground=styles.COLOR_ACCENT_RED)
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        action_button_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        action_button_frame.grid(row=4, column=0, sticky="w", padx=25, pady=(5, 10))

        self.edit_btn = ttk.Button(action_button_frame, text="Edit Selected", state="disabled", style="Edit.TButton", command=self._edit_transaction)
        self.edit_btn.pack(side="left", padx=(0, 5))
        self.remove_btn = ttk.Button(action_button_frame, text="Delete Selected", state="disabled", style="Remove.TButton", command=self._delete_transaction)
        self.remove_btn.pack(side="left")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

    def _load_place_names(self):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT place_name FROM outer_loan_places ORDER BY place_name ASC")
                self.place_names = [row[0] for row in cursor.fetchall()]
                self.place_combo['values'] = self.place_names
                if self.place_names:
                    self.selected_place_var.set(self.place_names[0])
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Could not load place names: {e}")
            self.place_names = []

    def _on_place_or_date_change(self, event=None):
        place = self.selected_place_var.get()
        date = self.selected_date_var.get()
        if not place or not date:
            return
        self.fetch_and_display_data(place, date)
        self._load_saved_tally_for_date(place, date)
        
    def _load_saved_tally_for_date(self, place_name, date_str):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT closing_balance FROM OuterCapitalTally WHERE tally_date = ? AND place_name = ?", (date_str, place_name))
                result = cursor.fetchone()
                if result:
                    self.saved_tally_var.set(f"Saved Tally for {date_str}: ₹ {result[0]:,.2f}")
                else:
                    self.saved_tally_var.set(f"Saved Tally for {date_str}: Not Saved")
        except sqlite3.Error as e:
            self.saved_tally_var.set("Saved Tally: DB Error")
            print(f"Error loading saved tally: {e}")
            
    def fetch_and_display_data(self, place_name, date_str):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # Calculate balance for the selected place
                cursor.execute("SELECT SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) FROM OuterCapitalAccount WHERE place_name = ?", (place_name,))
                balance_result = cursor.fetchone()
                total_balance = balance_result[0] if balance_result and balance_result[0] is not None else 0.0
                self.selected_place_capital.set(f"₹ {total_balance:,.2f}")

                # Fetch transactions for the selected place and date
                query = "SELECT id, transaction_date, transaction_time, transaction_type, amount, description FROM OuterCapitalAccount WHERE transaction_date = ? AND place_name = ? ORDER BY id DESC"
                cursor.execute(query, (date_str, place_name))
                transactions = cursor.fetchall()
                
                for i in self.tree.get_children(): self.tree.delete(i)
                
                for trans in transactions:
                    tag = 'credit' if trans['transaction_type'] == 'Credit' else 'debit'
                    try:
                        time_obj = datetime.datetime.strptime(trans['transaction_time'], "%H:%M:%S")
                        formatted_time = time_obj.strftime("%I:%M:%S %p")
                    except ValueError: formatted_time = trans['transaction_time']

                    amount_formatted = f"{trans['amount']:,.2f}"
                    credit_val = amount_formatted if trans['transaction_type'] == 'Credit' else ""
                    debit_val = amount_formatted if trans['transaction_type'] == 'Debit' else ""
                    
                    self.tree.insert("", "end", iid=trans['id'], values=(trans['transaction_date'], formatted_time, trans['description'], credit_val, debit_val), tags=(tag,))
                
                self._on_tree_select()
        except sqlite3.Error as e: 
            messagebox.showerror("Database Error", f"Failed to fetch Outer Capital data: {e}")

    def _open_transaction_dialog(self, transaction_type, is_edit=False, trans_data=None):
        selected_place = self.selected_place_var.get()
        if not selected_place:
            messagebox.showwarning("No Place Selected", "Please select a place from the dropdown first.")
            return

        title_action = "Edit Transaction" if is_edit else ("Add Capital" if transaction_type == 'Credit' else "Withdraw Capital")
        title = f"{title_action} for {selected_place}"
        
        dialog = tk.Toplevel(self)
        dialog.title(title); dialog.geometry("400x300"); dialog.transient(self); dialog.grab_set()
        
        amount_var = tk.DoubleVar()
        desc_var = tk.StringVar()
        
        if is_edit and trans_data:
            amount_var.set(trans_data['amount']); desc_var.set(trans_data['description'])
        else:
            desc_var.set(f"Outer Capital ({selected_place}): ")

        tk.Label(dialog, text="Amount (₹):", font=styles.FONT_BODY).pack(pady=(20, 5))
        tk.Entry(dialog, textvariable=amount_var, font=styles.FONT_BODY).pack(pady=5, padx=20, fill="x")
        tk.Label(dialog, text="Description:", font=styles.FONT_BODY).pack(pady=5)
        desc_entry = tk.Entry(dialog, textvariable=desc_var, font=styles.FONT_BODY)
        desc_entry.pack(pady=5, padx=20, fill="x")
        
        if not is_edit: desc_entry.icursor(tk.END); desc_entry.focus_set()
        
        def on_save():
            amount, description = amount_var.get(), desc_var.get().strip()
            if amount <= 0:
                messagebox.showerror("Invalid Input", "Amount must be greater than zero.", parent=dialog)
                return
            if f"({selected_place})" not in description:
                messagebox.showerror("Invalid Description", f"Description must include '({selected_place})' to be editable later.", parent=dialog)
                return
            
            if is_edit: self._update_transaction(trans_data, amount, description)
            else: self._save_transaction(selected_place, transaction_type, amount, description)
            dialog.destroy()

        save_btn = tk.Button(dialog, text="Save Transaction", command=on_save, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white", relief="flat")
        save_btn.pack(pady=20)

    def _save_transaction(self, place_name, transaction_type, amount, description):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                current_date = self.selected_date_var.get()
                current_time = datetime.datetime.now().strftime("%H:%M:%S")
                
                cursor.execute(
                    "INSERT INTO OuterCapitalAccount (transaction_date, transaction_time, transaction_type, place_name, amount, description) VALUES (?, ?, ?, ?, ?, ?)",
                    (current_date, current_time, transaction_type, place_name, amount, description)
                )
            self._on_place_or_date_change()
            messagebox.showinfo("Success", "Transaction saved successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save transaction: {e}")

    def _is_transaction_modifiable(self, selected_id):
        if not selected_id: return False
        item = self.tree.item(selected_id, 'values')
        if not item: return False
        description = item[2]
        return "Outer Capital" in description and f"({self.selected_place_var.get()})" in description

    def _on_tree_select(self, event=None):
        selected_id = self.tree.selection()[0] if self.tree.selection() else None
        if self._is_transaction_modifiable(selected_id):
            self.edit_btn.config(state="normal"); self.remove_btn.config(state="normal")
        else:
            self.edit_btn.config(state="disabled"); self.remove_btn.config(state="disabled")

    def _get_transaction_from_db(self, trans_id):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                result = conn.cursor().execute("SELECT * FROM OuterCapitalAccount WHERE id = ?", (trans_id,)).fetchone()
                return dict(result) if result else None
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to fetch transaction details: {e}")
            return None

    def _edit_transaction(self):
        if not self.tree.selection(): return
        selected_id = int(self.tree.selection()[0])
        trans_data = self._get_transaction_from_db(selected_id)
        if trans_data:
            self._open_transaction_dialog(trans_data['transaction_type'], is_edit=True, trans_data=trans_data)

    def _update_transaction(self, old_trans_data, new_amount, new_description):
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.execute("UPDATE OuterCapitalAccount SET amount = ?, description = ? WHERE id = ?",
                               (new_amount, new_description, old_trans_data['id']))
            self._on_place_or_date_change()
            messagebox.showinfo("Success", "Transaction updated successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to update transaction: {e}")

    def _delete_transaction(self):
        if not self.tree.selection(): return
        selected_id = int(self.tree.selection()[0])
        trans_data = self._get_transaction_from_db(selected_id)
        if not trans_data or not messagebox.askyesno("Confirm Deletion", f"Permanently delete this transaction?\n\n'{trans_data['description']}'"):
            return

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.execute("DELETE FROM OuterCapitalAccount WHERE id = ?", (trans_data['id'],))
            self._on_place_or_date_change()
            messagebox.showinfo("Success", "Transaction deleted successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to delete transaction: {e}")

    def _save_tally_for_all_places(self):
        tally_date_str = self.selected_date_var.get()
        if not messagebox.askyesno("Confirm Save", f"This will save the closing balance for ALL places as of the end of {tally_date_str}.\n\nThis will overwrite any existing tallies for this date.\n\nContinue?"):
            return
        
        try:
            # Convert the selected date to YYYYMMDD format for comparison
            tally_sql_date = datetime.datetime.strptime(tally_date_str, "%d/%m/%Y").strftime("%Y%m%d")

            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # 1. Get the closing balance for ALL places, UP TO the selected date
                # This correctly calculates the balance for every existing place.
                cursor.execute(f"""
                    SELECT 
                        place_name, 
                        SUM(CASE WHEN transaction_type = 'Credit' THEN amount ELSE -amount END) as balance 
                    FROM OuterCapitalAccount 
                    WHERE (substr(transaction_date, 7, 4) || substr(transaction_date, 4, 2) || substr(transaction_date, 1, 2)) <= ?
                    GROUP BY place_name
                """, (tally_sql_date,))
                
                # Store balances in a dictionary for easy lookup
                all_balances = {row['place_name']: row['balance'] for row in cursor.fetchall()}

                tally_data_to_insert = []
                
                # 2. Loop through the official list of places from self.place_names (e.g., BLJ, KTBF, LANNA)
                for place in self.place_names:
                    # Get the balance from the query, or default to 0.0 if the place has no transactions
                    closing_balance = all_balances.get(place, 0.0)
                    
                    # Add this place's specific data to the list
                    tally_data_to_insert.append((tally_date_str, place, closing_balance))

                # 3. Insert or Replace all the new, correct tally records at once
                if tally_data_to_insert:
                    cursor.executemany(
                        "INSERT OR REPLACE INTO OuterCapitalTally (tally_date, place_name, closing_balance) VALUES (?, ?, ?)",
                        tally_data_to_insert
                    )
            
            self._on_place_or_date_change() # Refresh view for current place
            messagebox.showinfo("Success", f"Tally for {tally_date_str} saved successfully for all places.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save tallies: {e}")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

    ### MODIFIED START: This entire function has been updated ###
    def _open_main_capital_transfer_dialog(self):
        selected_place = self.selected_place_var.get()
        if not selected_place:
            messagebox.showwarning("No Place Selected", "Please select a place first.")
            return

        dialog = tk.Toplevel(self)
        dialog.title(f"Transfer to/from Main Capital ({selected_place})")
        dialog.geometry("450x300")
        dialog.transient(self)
        dialog.grab_set()
        
        amount_var = tk.DoubleVar()
        try:
            current_balance_str = self.selected_place_capital.get().replace("₹", "").replace(",", "")
            current_balance = float(current_balance_str)
            amount_var.set(abs(current_balance))
        except (ValueError, tk.TclError):
            amount_var.set(0.0)

        # Default to Credit, as this is a common action (moving money INTO Main from Outer)
        type_var = tk.StringVar(value="Credit")
        desc_var = tk.StringVar(value=f"Transfer from Outer Capital ({selected_place}) to Main Capital")
        
        main_frame = tk.Frame(dialog, padx=20, pady=10)
        main_frame.pack(fill="both", expand=True)

        tk.Label(main_frame, text="Amount (₹):", font=styles.FONT_BODY).pack(pady=5)
        tk.Entry(main_frame, textvariable=amount_var, font=styles.FONT_BODY).pack(pady=5, fill="x")

        tk.Label(main_frame, text="Transfer Type:", font=styles.FONT_BODY).pack(pady=5)
        ttk.Combobox(main_frame, textvariable=type_var, values=["Credit", "Debit"], state="readonly", font=styles.FONT_BODY).pack(pady=5, fill="x")
        
        # Clarify that this action is for the MAIN capital account
        tk.Label(main_frame, text="(Action for the Main Capital Account)", font=styles.FONT_SMALL).pack()

        tk.Label(main_frame, text="Description:", font=styles.FONT_BODY).pack(pady=5)
        tk.Entry(main_frame, textvariable=desc_var, font=styles.FONT_BODY).pack(pady=5, fill="x")

        def on_save():
            amount, main_capital_type, description = amount_var.get(), type_var.get(), desc_var.get().strip()
            if amount <= 0 or not description:
                messagebox.showerror("Invalid Input", "Amount must be > 0 and description cannot be empty.", parent=dialog)
                return
            
            self._save_main_capital_transfer(amount, main_capital_type, description, selected_place)
            dialog.destroy()

        save_btn = tk.Button(main_frame, text="Save Transfer", command=on_save, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white")
        save_btn.pack(pady=20)
    ### MODIFIED END ###

    ### MODIFIED START: This entire function has been updated ###
    def _save_main_capital_transfer(self, amount, main_capital_type, description, place_name):
        # Determine the action for the Outer Capital Account (it's the opposite of the main action)
        if main_capital_type == 'Credit':
            outer_capital_type = 'Debit'  # Money comes FROM Outer Capital
        else: # main_capital_type is 'Debit'
            outer_capital_type = 'Credit' # Money goes TO Outer Capital
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                current_date = self.selected_date_var.get()
                current_time = datetime.datetime.now().strftime("%H:%M:%S")
                
                # 1. Transaction for the Main Capital Account (Master Ledger)
                cursor.execute(
                    "INSERT INTO MainCapitalAccount (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, main_capital_type, amount, description)
                )

                # 2. Transaction for the Daily Payments cash log
                cursor.execute(
                    "INSERT INTO capital_transactions (transaction_date, transaction_time, transaction_type, amount, description) VALUES (?, ?, ?, ?, ?)",
                    (current_date, current_time, main_capital_type, amount, description)
                )

                # 3. Transaction for the Outer Capital Account
                cursor.execute(
                    "INSERT INTO OuterCapitalAccount (transaction_date, transaction_time, transaction_type, place_name, amount, description) VALUES (?, ?, ?, ?, ?, ?)",
                    (current_date, current_time, outer_capital_type, place_name, amount, description)
                )

            self._on_place_or_date_change() # Refresh the UI
            messagebox.showinfo("Success", "Transfer completed successfully.")
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to save transfer: {e}")
    ### MODIFIED END ###

    def _handle_report_generation(self):
        items = self.tree.get_children()
        if not items:
            messagebox.showinfo("No Data", "There is no data to generate a report for the selected criteria.")
            return

        report_data = [self.tree.item(item, 'values') for item in items]
        html_content = self._generate_report_html(report_data)
        
        try:
            with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as f:
                webbrowser.open(f'file://{os.path.realpath(f.name)}')
                f.write(html_content)
        except Exception as e:
            messagebox.showerror("Preview Error", f"Could not open the report in browser:\n{e}")

    def _generate_report_html(self, report_data):
        date_str = self.selected_date_var.get()
        place_str = self.selected_place_var.get()
        print_timestamp = datetime.datetime.now().strftime("%d/%m/%Y %I:%M:%S %p")
        title = f"OUTER-CAPITAL-{place_str}-{date_str.replace('/', '-')}"
        rows_html, total_credit, total_debit = "", 0.0, 0.0

        for row in report_data:
            _, time, desc, credit, debit = row
            if credit: total_credit += float(credit.replace(',', ''))
            if debit: total_debit += float(debit.replace(',', ''))
            rows_html += f'<tr><td>{time}</td><td>{desc}</td><td class="credit text-right">{credit}</td><td class="debit text-right">{debit}</td></tr>'
        
        return f"""
        <!DOCTYPE html><html><head><title>{title}</title>
        <style>
            body {{ font-family: sans-serif; }} .container {{ max-width: 1000px; margin: auto; }}
            .header {{ text-align: center; border-bottom: 2px solid #007bff; padding-bottom: 15px; margin-bottom: 25px; position: relative; }}
            h1, p {{ margin: 0; }} .print-time {{ position: absolute; top: 0; left: 0; font-size: 12px; }}
            table {{ width: 100%; border-collapse: collapse; }} th, td {{ border: 1px solid #dee2e6; padding: 10px; }}
            thead {{ background-color: #e9ecef; }} tfoot {{ font-weight: bold; background-color: #f1f3f5; }}
            .credit {{ color: #28a745; }} .debit {{ color: #dc3545; }} .text-right {{ text-align: right; }}
        </style></head><body><div class="container"><div class="header">
            <div class="print-time">Printed: {print_timestamp}</div>
            <h1>Outer Capital Report</h1><p>For Place: {place_str} on Date: {date_str}</p>
        </div><table><thead><tr>
            <th>Time</th><th>Description</th><th class="text-right">Credit (₹)</th><th class="text-right">Debit (₹)</th>
        </tr></thead><tbody>{rows_html}</tbody><tfoot><tr>
            <td colspan="2" class="text-right">Total</td>
            <td class="text-right credit">{total_credit:,.2f}</td>
            <td class="text-right debit">{total_debit:,.2f}</td>
        </tr></tfoot></table></div></body></html>
        """