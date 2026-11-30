# File: gateway_config.py
import json
import os
import app_styles as styles

# Force JSON to save in the exact same folder as the database/exe
BASE_DIR = os.path.dirname(os.path.abspath(styles.DB_PATH))
CONFIG_FILE = os.path.join(BASE_DIR, "sms_gateway_config.json")


def save_gateway_config(ip, port, username, password):
    """Saves SMS gateway config to both sms_gateway_config.json (Primary) and SQLite DB (Backup)."""
    data = {
        "ip": ip.strip(),
        "port": str(port).strip(),
        "username": username.strip(),
        "password": password.strip()
    }
    return styles.save_json_and_db(CONFIG_FILE, data)


def load_gateway_config():
    """Loads SMS gateway config from sms_gateway_config.json first, falling back to SQLite DB if missing."""
    data = styles.load_json_with_db_fallback(CONFIG_FILE, None)
    if isinstance(data, dict) and data:
        return data
    return None


def is_configured():
    cfg = load_gateway_config()
    return bool(cfg and cfg.get("ip") and cfg.get("username") and cfg.get("password"))