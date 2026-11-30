# File: pages/user_management_page.py

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import hashlib
import app_styles as styles

class EditUserDialog(tk.Toplevel):
    """A dialog for editing a user's details."""
    def __init__(self, parent, user_id, username):
        super().__init__(parent)
        self.parent = parent
        self.user_id = user_id

        self.title("Edit User")
        self.geometry("400x250")
        self.configure(bg=styles.COLOR_BACKGROUND)
        self.transient(parent)
        self.grab_set()

        self.username_var = tk.StringVar(value=username)
        self.password_var = tk.StringVar()
        self.confirm_password_var = tk.StringVar()

        self._create_widgets()

    def _create_widgets(self):
        main_frame = tk.Frame(self, bg=styles.COLOR_SURFACE, padx=20, pady=20)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        main_frame.columnconfigure(1, weight=1)

        tk.Label(main_frame, text="Username:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=0, sticky="w", pady=5)
        username_entry = tk.Entry(main_frame, textvariable=self.username_var, font=styles.FONT_BODY)
        username_entry.grid(row=0, column=1, sticky="ew", pady=5)

        tk.Label(main_frame, text="New Password\n(leave blank to keep current):", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE, justify="left").grid(row=1, column=0, sticky="w", pady=5)
        password_entry = tk.Entry(main_frame, textvariable=self.password_var, font=styles.FONT_BODY, show="*")
        password_entry.grid(row=1, column=1, sticky="ew", pady=5)

        tk.Label(main_frame, text="Confirm New Password:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=2, column=0, sticky="w", pady=5)
        confirm_password_entry = tk.Entry(main_frame, textvariable=self.confirm_password_var, font=styles.FONT_BODY, show="*")
        confirm_password_entry.grid(row=2, column=1, sticky="ew", pady=5)

        save_btn = tk.Button(main_frame, text="Save Changes", command=self._save_changes, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white")
        save_btn.grid(row=3, column=1, sticky="e", pady=15)
        
    def _save_changes(self):
        new_username = self.username_var.get().strip().upper()
        new_password = self.password_var.get()
        confirm_password = self.confirm_password_var.get()

        if not new_username:
            messagebox.showerror("Error", "Username cannot be empty.", parent=self)
            return

        if new_password != confirm_password:
            messagebox.showerror("Error", "Passwords do not match.", parent=self)
            return

        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                if new_password:
                    # If a new password is provided, update it
                    new_hashed_pwd = hashlib.sha256(new_password.encode('utf-8')).hexdigest()
                    cursor.execute("UPDATE users SET username = ?, password = ? WHERE id = ?",
                                   (new_username, new_hashed_pwd, self.user_id))
                else:
                    # Otherwise, only update the username
                    cursor.execute("UPDATE users SET username = ? WHERE id = ?",
                                   (new_username, self.user_id))
            
            messagebox.showinfo("Success", "User details updated successfully.", parent=self)
            self.parent._load_users() # Refresh the list in the parent window
            self.destroy()

        except sqlite3.IntegrityError:
            messagebox.showerror("Error", f"Username '{new_username}' already exists.", parent=self)
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to update user: {e}", parent=self)


class UserManagementPage(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("User Management")
        self.geometry("800x600") # Wider to show password
        self.configure(bg=styles.COLOR_BACKGROUND)
        
        self.transient(parent)
        self.grab_set()

        self._create_widgets()
        self._load_users()

    def _create_widgets(self):
        add_user_lf = tk.LabelFrame(self, text="Add New User", font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        add_user_lf.pack(padx=20, pady=10, fill="x")
        add_user_lf.columnconfigure(1, weight=1)

        tk.Label(add_user_lf, text="Username:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.username_entry = tk.Entry(add_user_lf, font=styles.FONT_BODY)
        self.username_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)

        tk.Label(add_user_lf, text="Password:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.password_entry = tk.Entry(add_user_lf, font=styles.FONT_BODY, show="*")
        self.password_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=5)

        tk.Label(add_user_lf, text="Role:", font=styles.FONT_BODY, bg=styles.COLOR_SURFACE).grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.role_var = tk.StringVar(value="Employee")
        role_combo = ttk.Combobox(add_user_lf, textvariable=self.role_var, values=["Admin", "Employee"], state="readonly", font=styles.FONT_BODY)
        role_combo.grid(row=2, column=1, sticky="ew", padx=5, pady=5)

        tk.Button(add_user_lf, text="Add User", command=self._add_user, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_GREEN, fg="white").grid(row=3, column=1, sticky="e", padx=5, pady=10)

        users_lf = tk.LabelFrame(self, text="Existing Users", font=styles.FONT_HEADER, bg=styles.COLOR_SURFACE, padx=15, pady=10)
        users_lf.pack(padx=20, pady=10, fill="both", expand=True)
        users_lf.rowconfigure(0, weight=1); users_lf.columnconfigure(0, weight=1)

        # Updated columns
        self.users_tree = ttk.Treeview(users_lf, columns=("Username", "Password", "Role"), show="headings")
        self.users_tree.grid(row=0, column=0, sticky="nsew")

        self.users_tree.heading("Username", text="Username"); self.users_tree.column("Username", width=150)
        self.users_tree.heading("Password", text="Password (Hashed)"); self.users_tree.column("Password", width=350)
        self.users_tree.heading("Role", text="Role"); self.users_tree.column("Role", width=100, anchor="center")

        scrollbar = ttk.Scrollbar(users_lf, orient="vertical", command=self.users_tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.users_tree.configure(yscrollcommand=scrollbar.set)
        
        button_frame = tk.Frame(self, bg=styles.COLOR_BACKGROUND)
        button_frame.pack(pady=10)

        edit_btn = tk.Button(button_frame, text="Edit Selected", command=self._edit_user, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_BLUE, fg="white")
        edit_btn.pack(side="left", padx=10)
        
        delete_btn = tk.Button(button_frame, text="Delete Selected", command=self._delete_user, font=styles.FONT_BODY_BOLD, bg=styles.COLOR_ACCENT_RED, fg="white")
        delete_btn.pack(side="left", padx=10)

    def _load_users(self):
        for item in self.users_tree.get_children():
            self.users_tree.delete(item)
        
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                cursor = conn.cursor()
                # Select id as well, to be used for editing/deleting
                cursor.execute("SELECT id, username, password, role FROM users ORDER BY username")
                for row in cursor.fetchall():
                    # Use the database id as the unique iid for the treeview item
                    user_id, username, password, role = row
                    self.users_tree.insert("", "end", iid=user_id, values=(username, password, role))
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to load users: {e}", parent=self)

    def _add_user(self):
        # This function remains the same
        username = self.username_entry.get().strip().upper()
        password = self.password_entry.get()
        role = self.role_var.get()
        if not username or not password:
            messagebox.showwarning("Input Error", "Username and Password cannot be empty.", parent=self)
            return
        hashed_pwd = hashlib.sha256(password.encode('utf-8')).hexdigest()
        try:
            with sqlite3.connect(styles.DB_PATH) as conn:
                conn.cursor().execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (username, hashed_pwd, role))
            messagebox.showinfo("Success", f"User '{username}' added successfully.", parent=self)
            self.username_entry.delete(0, tk.END); self.password_entry.delete(0, tk.END)
            self._load_users()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", f"Username '{username}' already exists.", parent=self)
        except sqlite3.Error as e:
            messagebox.showerror("Database Error", f"Failed to add user: {e}", parent=self)

    def _edit_user(self):
        selected_item = self.users_tree.selection()
        if not selected_item:
            messagebox.showwarning("No Selection", "Please select a user to edit.", parent=self)
            return
        
        user_id = selected_item[0]
        username = self.users_tree.item(user_id, 'values')[0]

        # --- MODIFICATION: Prevent editing of core users ---
        if username.upper() in ['JOHN', 'RUBAN']:
            messagebox.showerror("Action Not Allowed", f"The user '{username}' is a system-protected account and cannot be edited.", parent=self)
            return
        # --- END MODIFICATION ---

        # Open the edit dialog for other users
        EditUserDialog(self, user_id, username)

    def _delete_user(self):
        selected_item = self.users_tree.selection()
        if not selected_item:
            messagebox.showwarning("No Selection", "Please select a user to delete.", parent=self)
            return

        user_id = selected_item[0]
        username = self.users_tree.item(user_id, 'values')[0]

        # --- MODIFICATION: Protect both users from deletion ---
        if username.upper() in ['JOHN', 'RUBAN']:
            messagebox.showerror("Action Not Allowed", f"The user '{username}' is a system-protected account and cannot be deleted.", parent=self)
            return
        # --- END MODIFICATION ---

        if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete the user '{username}'?", parent=self):
            try:
                with sqlite3.connect(styles.DB_PATH) as conn:
                    conn.cursor().execute("DELETE FROM users WHERE id = ?", (user_id,))
                messagebox.showinfo("Success", f"User '{username}' deleted.", parent=self)
                self._load_users()
            except sqlite3.Error as e:
                messagebox.showerror("Database Error", f"Failed to delete user: {e}", parent=self)