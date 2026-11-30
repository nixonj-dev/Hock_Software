# File: pages/dropbox_backup.py

import os
import datetime
import zipfile
import dropbox
from dropbox.exceptions import ApiError

# --- IMPORTANT: Paste your Dropbox App Credentials Here ---
APP_KEY = 'r0lcbmui2gmlmq9'
APP_SECRET = '5stl1n1s2g1llpu'
REFRESH_TOKEN = 'Xu_IjS9SoS4AAAAAAAAAAZ8x_lGINbtD8TpBAIqd6eo4-eUGmUqTe97Lu1VVYvrg'

class DropboxBackup:
    """A class to handle compressing, uploading, and managing backups in Dropbox."""

    def __init__(self):
        # Authenticate with Dropbox using the refresh token.
        # This allows the library to automatically handle generating new tokens forever!
        self.dbx = dropbox.Dropbox(
            app_key=APP_KEY,
            app_secret=APP_SECRET,
            oauth2_refresh_token=REFRESH_TOKEN
        )

    def delete_old_backups(self, folder_path, days_to_keep=30):
        """Deletes files in the Dropbox folder older than 'days_to_keep'."""
        print(f"Checking for backups older than {days_to_keep} days...")
        cutoff_date = datetime.datetime.utcnow() - datetime.timedelta(days=days_to_keep)
        
        try:
            # List all files in the backup folder
            result = self.dbx.files_list_folder(folder_path)
            for entry in result.entries:
                # Check if it is a file (not a folder)
                if isinstance(entry, dropbox.files.FileMetadata):
                    # Compare the file's modified date to our cutoff date
                    if entry.server_modified < cutoff_date:
                        print(f"Deleting old backup: {entry.name}")
                        self.dbx.files_delete_v2(entry.path_lower)
        except ApiError as e:
            print(f"Could not check or delete old backups: {e}")

    def backup_database(self, local_db_path, folder_name=""):
        """
        Main backup function. Zips the database, uploads it, and cleans up old ones.
        """
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        zip_file_name = f"HockShop-Backup-{timestamp}.zip"
        zip_file_path = f"{local_db_path}.zip"
        
        # Dropbox paths must start with a slash. Empty string means root of the App Folder.
        dropbox_destination_path = f"/{zip_file_name}"

        # 1. Compress the database into a ZIP file locally
        try:
            print("Compressing database...")
            with zipfile.ZipFile(zip_file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Store the DB inside the zip with a nice name
                zipf.write(local_db_path, arcname=f"HockShop-Backup-{timestamp}.db")
        except Exception as e:
            return None, f"Failed to compress the database: {e}"

        # 2. Upload the compressed ZIP file to Dropbox
        try:
            print(f"Uploading {zip_file_name} to Dropbox...")
            with open(zip_file_path, 'rb') as f:
                self.dbx.files_upload(
                    f.read(), 
                    dropbox_destination_path, 
                    mode=dropbox.files.WriteMode('overwrite')
                )
            print("Upload successful!")

            # 3. Clean up older backups on Dropbox
            self.delete_old_backups(folder_name)

            # 4. Delete the temporary local ZIP file
            if os.path.exists(zip_file_path):
                os.remove(zip_file_path)

            return zip_file_name, None

        except ApiError as err:
            # Always clean up the local ZIP file even if upload fails
            if os.path.exists(zip_file_path):
                os.remove(zip_file_path)
            return None, f"Dropbox upload failed: {err}"
        except Exception as e:
            if os.path.exists(zip_file_path):
                os.remove(zip_file_path)
            return None, f"An unexpected error occurred: {e}"