# File: gateway_settings_window.py
import tkinter as tk
from tkinter import ttk, messagebox
import requests
from requests.auth import HTTPBasicAuth
from gateway_config import save_gateway_config, load_gateway_config

class GatewaySettingsWindow(tk.Toplevel):
    def __init__(self, parent, on_saved=None):
        super().__init__(parent)
        self.title("SMS Gateway Connection Settings")
        self.geometry("420x360")
        self.resizable(False, False)
        self.on_saved = on_saved
        self.grab_set()

        existing = load_gateway_config() or {}

        pad = {"padx": 10, "pady": 6}

        tk.Label(self, text="Connect Your Mobile (SMS Gateway App)",
                 font=("Arial", 12, "bold")).pack(pady=(15, 10))

        form = tk.Frame(self)
        form.pack(fill="x", padx=10)

        tk.Label(form, text="Phone IP Address:").grid(row=0, column=0, sticky="w", **pad)
        self.ip_var = tk.StringVar(value=existing.get("ip", ""))
        tk.Entry(form, textvariable=self.ip_var, width=25).grid(row=0, column=1, **pad)

        tk.Label(form, text="Port:").grid(row=1, column=0, sticky="w", **pad)
        self.port_var = tk.StringVar(value=existing.get("port", "8080"))
        tk.Entry(form, textvariable=self.port_var, width=25).grid(row=1, column=1, **pad)

        tk.Label(form, text="Username:").grid(row=2, column=0, sticky="w", **pad)
        self.user_var = tk.StringVar(value=existing.get("username", ""))
        tk.Entry(form, textvariable=self.user_var, width=25).grid(row=2, column=1, **pad)

        tk.Label(form, text="Password:").grid(row=3, column=0, sticky="w", **pad)
        self.pass_var = tk.StringVar(value=existing.get("password", ""))
        tk.Entry(form, textvariable=self.pass_var, width=25, show="*").grid(row=3, column=1, **pad)

        self.status_label = tk.Label(self, text="", fg="blue")
        self.status_label.pack(pady=(10, 0))

        btn_frame = tk.Frame(self)
        btn_frame.pack(pady=20)

        tk.Button(btn_frame, text="Test Connection", width=15,
                  command=self._test_connection).grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="Save & Close", width=15, bg="#4CAF50", fg="white",
                  command=self._save).grid(row=0, column=1, padx=5)

        tk.Label(self, text="Find these details in the SMS Gateway app\n"
                             "on your phone under 'Local Server'.",
                 fg="gray", font=("Arial", 9)).pack(pady=(10, 0))

    def _test_connection(self):
        ip = self.ip_var.get().strip()
        port = self.port_var.get().strip()
        user = self.user_var.get().strip()
        pw = self.pass_var.get().strip()

        if not ip or not port or not user or not pw:
            self.status_label.config(text="Please fill all fields.", fg="red")
            return

        self.status_label.config(text="Testing...", fg="blue")
        self.update_idletasks()

        try:
            url = f"http://{ip}:{port}/health"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                self.status_label.config(text="✅ Connected successfully!", fg="green")
            else:
                self.status_label.config(text=f"❌ Server responded with {r.status_code}", fg="red")
        except Exception as e:
            self.status_label.config(text=f"❌ Connection failed: {e}", fg="red")

    def _save(self):
        ip = self.ip_var.get().strip()
        port = self.port_var.get().strip()
        user = self.user_var.get().strip()
        pw = self.pass_var.get().strip()

        if not ip or not port or not user or not pw:
            messagebox.showerror("Missing Info", "Please fill in all fields before saving.")
            return

        save_gateway_config(ip, port, user, pw)
        messagebox.showinfo("Saved", "Mobile connection details saved successfully.")

        if self.on_saved:
            self.on_saved()

        self.destroy()