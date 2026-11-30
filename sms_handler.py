# File: sms_handler.py
import requests
from requests.auth import HTTPBasicAuth
import time
import threading
from gateway_config import load_gateway_config, is_configured

class ADB_SMS_Sender:
    def __init__(self):
        self._reload_config()

    def _reload_config(self):
        """Reloads latest saved connection details (call after settings change)."""
        cfg = load_gateway_config()
        if cfg:
            self.gateway_ip = cfg.get("ip", "")
            self.gateway_port = cfg.get("port", "8080")
            self.username = cfg.get("username", "")
            self.password = cfg.get("password", "")
        else:
            self.gateway_ip = ""
            self.gateway_port = "8080"
            self.username = ""
            self.password = ""

    def check_device(self):
        if not is_configured():
            return False
        try:
            url = f"http://{self.gateway_ip}:{self.gateway_port}/health"
            r = requests.get(url, timeout=5)
            return r.status_code == 200
        except Exception as e:
            print(f"Gateway check failed: {e}")
            return False

    def _format_message(self, template, data_row):
        """
        Replaces ANY {placeholder} in the template using whatever keys
        exist in data_row (works with every column shown in the search page).
        """
        try:
            message = template
            for key, value in data_row.items():
                if key is None:
                    continue
                placeholder = "{" + str(key) + "}"
                if placeholder in message:
                    message = message.replace(placeholder, "" if value is None else str(value))
            return message
        except Exception as e:
            print(f"Error formatting message: {e}")
            return template

    def send_sms(self, phone_no, message):
        if not is_configured():
            print("SMS Gateway not configured yet. Please set it up first.")
            return False

        if not phone_no or len(str(phone_no)) < 10:
            return False

        phone_no = str(phone_no).replace(" ", "").strip()
        if not phone_no.startswith("+"):
            phone_no = "+91" + phone_no

        url = f"http://{self.gateway_ip}:{self.gateway_port}/message"

        try:
            response = requests.post(
                url,
                json={"textMessage": {"text": message}, "phoneNumbers": [phone_no]},
                auth=HTTPBasicAuth(self.username, self.password),
                timeout=10
            )
            return response.status_code in (200, 201, 202)
        except Exception as e:
            print(f"Failed to send to {phone_no}: {e}")
            return False

    def send_bulk_dynamic(self, recipients_data, template_message, progress_callback=None, success_callback=None):
        if not is_configured():
            print("SMS Gateway not configured yet.")
            return

        def run():
            count = 0
            total = len(recipients_data)
            for data in recipients_data:
                phone = data.get('phone', '')
                custom_message = self._format_message(template_message, data)
                success = self.send_sms(phone, custom_message)

                if success:
                    count += 1
                    if success_callback:
                        try:
                            success_callback(data, custom_message)
                        except Exception as e:
                            print(f"Error saving remark: {e}")

                if progress_callback:
                    progress_callback(count, total)

                time.sleep(1)

        threading.Thread(target=run, daemon=True).start()