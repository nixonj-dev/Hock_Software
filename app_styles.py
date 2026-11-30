import os
import sys

# --- APPLICATION FONT STYLES ---
FONT_TITLE = ("Arial", 28, "bold")
FONT_HERO = ("Arial", 38, "bold")
FONT_CLOCK_TIME = ("Courier", 28, "bold")
FONT_CLOCK_DATE = ("Arial", 12)
FONT_HEADER = ("Arial", 14, "bold")
FONT_BODY_BOLD = ("Arial", 12, "bold")
FONT_BODY = ("Arial", 11)
FONT_SMALL = ("Arial", 10)

# --- APPLICATION COLOR PALETTE ---
COLOR_BACKGROUND = "#e6edee"
COLOR_SURFACE = "#ebedf0" 
COLOR_PRIMARY_TEXT = "#2c3e50"
COLOR_SECONDARY_TEXT = "#566573"
COLOR_ACCENT_BLUE = "#007bff"
COLOR_ACCENT_GREEN = "#28a745"
COLOR_ACCENT_RED = "#dc3545"
COLOR_ACCENT_GRAY = "#36AEB7"
COLOR_SELECTION_BORDER = "#0056b3" 

# NEW: Added for modern button styling
COLOR_GOLD_ACCENT = "#FFD700"
COLOR_GOLD_ACCENT_LIGHT = "#FAFAD2"
MODERN_BUTTON_SELECTED = "#27ae60" # A modern green color
COLOR_BUTTON_SELECTED = "#27ae60" # A modern green color
MODERN_BUTTON_UNSELECTED_BG = "#ecf0f1"
MODERN_BUTTON_UNSELECTED_FG = "#7f8c8d"
COLOR_HIGHLIGHT_BG = "#d4e6f1" 

# --- GLOBAL FILE PATHS (PyInstaller-Aware) ---
def get_base_path():
    """ Get absolute path to the app's folder, works for dev and for PyInstaller. """
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))

# Use the function to define the permanent paths
BASE_DIR = get_base_path()
DB_PATH = os.path.join(BASE_DIR, 'users.db')

import os
import json
import sqlite3

def load_json_with_db_fallback(json_filename, default_data=None):
    """
    1. PRIMARY: Reads from the local JSON file if it exists and is valid.
       Also syncs that JSON data into the database so the DB is always up to date.
    2. FALLBACK: If the JSON file is missing or corrupted, loads the data from
       the SQLite 'global_settings' table and restores the local JSON file automatically.
    """
    if default_data is None:
        default_data = {}

    base_dir = os.path.dirname(os.path.abspath(DB_PATH))
    file_path = json_filename if os.path.isabs(json_filename) else os.path.join(base_dir, os.path.basename(json_filename))
    setting_key = f"json_sync_{os.path.basename(file_path)}"

    # 1. Try Primary Source: Local JSON File
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Ensure the database also has the latest copy from the JSON file
            _save_to_db_only(setting_key, data)
            return data
        except Exception as e:
            print(f"JSON read warning for {file_path}, falling back to DB: {e}")

    # 2. Fallback Source: SQLite Database ('global_settings' table)
    try:
        with sqlite3.connect(DB_PATH, timeout=30.0) as conn:
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
            cur.execute("SELECT setting_value FROM global_settings WHERE setting_key = ?", (setting_key,))
            row = cur.fetchone()
            if row and row[0]:
                db_data = json.loads(row[0])
                # Restore the missing/corrupted JSON file from the database copy
                try:
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(db_data, f, indent=4, ensure_ascii=False)
                except Exception:
                    pass
                return db_data
    except Exception as e:
        print(f"DB fallback read error for {setting_key}: {e}")

    return default_data.copy() if isinstance(default_data, dict) else default_data


def _save_to_db_only(setting_key, data):
    """Internal helper to save JSON payload into global_settings if changed."""
    try:
        payload_str = json.dumps(data, ensure_ascii=False)
        with sqlite3.connect(DB_PATH, timeout=30.0) as conn:
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS global_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT)")
            cur.execute("SELECT setting_value FROM global_settings WHERE setting_key = ?", (setting_key,))
            row = cur.fetchone()
            if not row or row[0] != payload_str:
                cur.execute(
                    "INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)",
                    (setting_key, payload_str)
                )
                conn.commit()
    except Exception as e:
        print(f"DB sync warning for {setting_key}: {e}")


def save_json_and_db(json_filename, data):
    """
    Saves data to BOTH the local JSON file (Primary) AND the SQLite database (Backup).
    """
    base_dir = os.path.dirname(os.path.abspath(DB_PATH))
    file_path = json_filename if os.path.isabs(json_filename) else os.path.join(base_dir, os.path.basename(json_filename))
    setting_key = f"json_sync_{os.path.basename(file_path)}"

    # 1. Save to Primary JSON File
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving JSON file {file_path}: {e}")

    # 2. Save to SQLite Database
    _save_to_db_only(setting_key, data)
    return True