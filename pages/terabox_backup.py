# File: pages/terabox_backup.py

import shutil
import os
import datetime
import glob

CONFIG_FILE = 'terabox_path.txt'

class TeraBoxBackup:
    def __init__(self):
        self.backup_folder = self._load_backup_path()

    def _load_backup_path(self):
        """Reads the TeraBox folder path from a simple config file."""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                return f.read().strip()
        return None

    def save_backup_path(self, path):
        """Saves the user-selected path to the config file."""
        with open(CONFIG_FILE, 'w') as f:
            f.write(path)
        self.backup_folder = path

    def delete_old_backups(self, days_to_keep=30):
        """Deletes files in the local TeraBox folder older than 'days_to_keep'."""
        if not self.backup_folder or not os.path.exists(self.backup_folder):
            return

        print(f"Cleaning up TeraBox backups older than {days_to_keep} days...")
        cutoff_time = datetime.datetime.now().timestamp() - (days_to_keep * 86400)

        # Pattern to match backup files: HockShop-Backup-*.db
        search_pattern = os.path.join(self.backup_folder, "HockShop-Backup-*.db")
        
        for file_path in glob.glob(search_pattern):
            try:
                # Check creation/modification time
                if os.path.getmtime(file_path) < cutoff_time:
                    print(f"Deleting old local backup: {file_path}")
                    os.remove(file_path)
            except Exception as e:
                print(f"Error deleting {file_path}: {e}")

    def backup_database(self, local_db_path):
        """Copies the database to the TeraBox sync folder."""
        if not self.backup_folder:
            return None, "Skipped (Not Configured)"
        
        if not os.path.exists(self.backup_folder):
            return None, f"Folder not found: {self.backup_folder}"

        try:
            timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            file_name = f"HockShop-Backup-{timestamp}.db"
            destination = os.path.join(self.backup_folder, file_name)
            
            print(f"Copying backup to TeraBox folder: {destination}")
            shutil.copy2(local_db_path, destination)
            
            # Clean up old files
            self.delete_old_backups()
            
            return file_name, None # Success
        except Exception as e:
            return None, f"Copy failed: {e}"