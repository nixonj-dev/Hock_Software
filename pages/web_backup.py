import requests
import os
import sqlite3
import zipfile
import tempfile

class WebBackup:
    """Creates a consistent DB snapshot, compresses it, and uploads to your website."""

    def __init__(self):
        self.upload_url = "https://nixon932006.pythonanywhere.com/upload"
        self.secret = "hockshop_secure_upload_key_8271"

    def backup_database(self, local_db_path, folder_name=""):
        if not os.path.exists(local_db_path):
            return None, "Local database file not found."

        temp_dir = tempfile.gettempdir()
        snapshot_path = os.path.join(temp_dir, "latest_snapshot.db")
        zip_path = os.path.join(temp_dir, "latest_backup.zip")

        # Step 1: Take a guaranteed-consistent snapshot using SQLite's own backup API
        # (safe even if the main app still has the DB open)
        try:
            if os.path.exists(snapshot_path):
                os.remove(snapshot_path)

            source_conn = sqlite3.connect(local_db_path)
            dest_conn = sqlite3.connect(snapshot_path)
            with dest_conn:
                source_conn.backup(dest_conn)
            source_conn.close()
            dest_conn.close()
        except Exception as e:
            return None, f"Failed to snapshot database: {e}"

        # Step 2: Verify the snapshot is actually a valid, readable database
        try:
            check_conn = sqlite3.connect(snapshot_path)
            check_conn.execute("PRAGMA integrity_check").fetchone()
            check_conn.close()
        except Exception as e:
            return None, f"Snapshot failed integrity check: {e}"

        # Step 3: Compress the verified snapshot
        try:
            if os.path.exists(zip_path):
                os.remove(zip_path)
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zipf:
                zipf.write(snapshot_path, arcname="latest.db")
        except Exception as e:
            return None, f"Failed to compress database: {e}"

        # Step 4: Upload
        try:
            with open(zip_path, "rb") as f:
                response = requests.post(
                    self.upload_url,
                    files={"file": f},
                    headers={"X-Upload-Secret": self.secret},
                    timeout=120
                )

            for p in (snapshot_path, zip_path):
                if os.path.exists(p):
                    os.remove(p)

            if response.status_code == 200:
                return "latest.db", None
            else:
                return None, f"Upload failed ({response.status_code}): {response.text}"

        except Exception as e:
            for p in (snapshot_path, zip_path):
                if os.path.exists(p):
                    os.remove(p)
            return None, f"Web backup failed: {e}"