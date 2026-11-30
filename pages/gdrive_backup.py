import os
import datetime
import zipfile
import shutil
import tempfile
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

# Defines the permissions your app will request.
SCOPES = ['https://www.googleapis.com/auth/drive.file']
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.json'

class GoogleDriveBackup:
    """A class to handle backing up a file and cleaning up old backups."""

    def __init__(self):
        self.creds = None
        self.drive_service = None

    def authenticate(self):
        """Handles the user authentication flow."""
        if os.path.exists(TOKEN_FILE):
            self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                if not os.path.exists(CREDENTIALS_FILE):
                    raise FileNotFoundError(
                        f"Error: '{CREDENTIALS_FILE}' not found. Please follow the setup steps to download it."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                self.creds = flow.run_local_server(port=0)
            
            with open(TOKEN_FILE, 'w') as token:
                token.write(self.creds.to_json())

        self.drive_service = build('drive', 'v3', credentials=self.creds)
        return True

    def _get_or_create_folder_id(self, folder_name):
        """Finds a folder by name. If it doesn't exist, it creates it."""
        try:
            query = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}' and trashed=false"
            response = self.drive_service.files().list(q=query, spaces='drive', fields='files(id, name)').execute()
            
            if response.get('files'):
                return response.get('files')[0].get('id')
            else:
                file_metadata = {'name': folder_name, 'mimeType': 'application/vnd.google-apps.folder'}
                folder = self.drive_service.files().create(body=file_metadata, fields='id').execute()
                return folder.get('id')
        except HttpError as error:
            print(f"An error occurred while finding/creating the folder: {error}")
            return None

    def delete_old_backups(self, folder_id, days_to_keep=30):
        """Deletes files in the specified folder older than 'days_to_keep'."""
        if not folder_id:
            return

        print(f"Checking for backups older than {days_to_keep} days to delete...")
        try:
            cutoff_date = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_to_keep)

            query = f"'{folder_id}' in parents and trashed=false"
            response = self.drive_service.files().list(q=query, spaces='drive', fields='files(id, name, createdTime)').execute()
            
            files_to_delete = []
            for file in response.get('files', []):
                created_time_str = file.get('createdTime')
                if created_time_str:
                    created_time = datetime.datetime.fromisoformat(created_time_str.replace('Z', '+00:00'))
                    if created_time < cutoff_date:
                        files_to_delete.append(file)

            if not files_to_delete:
                print("No old backups found to delete.")
                return

            print(f"Found {len(files_to_delete)} old backups. Deleting...")
            
            # Safe, one-by-one deletion
            for file in files_to_delete:
                file_id = file.get('id')
                try:
                    self.drive_service.files().delete(fileId=file_id).execute()
                except HttpError as e:
                    print(f"Failed to delete old file {file_id}: {e}")
            
            print("Old backups deleted successfully.")
        
        except Exception as e:
            print(f"An unexpected error occurred during cleanup: {e}")

    def backup_database(self, local_db_path, folder_name="HockShop Backups"):
        """
        Main backup function. Authenticates, safely copies the DB, zips it, 
        uploads to Google Drive, and cleans up.
        """
        if not self.drive_service:
            if not self.authenticate():
                return None, "Authentication failed."

        folder_id = self._get_or_create_folder_id(folder_name)
        if not folder_id:
            return None, "Could not find or create the backup folder in Google Drive."

        timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        # Safe directory configuration using system temp directory
        temp_dir = tempfile.gettempdir()
        temp_db_path = os.path.join(temp_dir, f"temp_backup_{timestamp}.db")
        zip_file_name = f"HockShop-Backup-{timestamp}.zip"
        zip_file_path = os.path.join(temp_dir, zip_file_name)
        
        try:
            print("Creating a safe temporary copy of the database...")
            shutil.copy2(local_db_path, temp_db_path)

            print("Compressing the database...")
            with zipfile.ZipFile(zip_file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(temp_db_path, arcname=f"HockShop-Backup-{timestamp}.db")
        except Exception as e:
            return None, f"Failed to compress database: {e}"

        file_metadata = {'name': zip_file_name, 'parents': [folder_id]}
        
        media = MediaFileUpload(
            zip_file_path, 
            mimetype='application/zip', 
            resumable=True, 
            chunksize=5 * 1024 * 1024 
        )
        
        try:
            print(f"Uploading compressed backup: {zip_file_name}...")
            file = self.drive_service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            ).execute()
            print("Upload successful.")

            # Clean up old backup records on Drive
            self.delete_old_backups(folder_id)
            
            # Clean up local temporary copies
            if os.path.exists(temp_db_path):
                os.remove(temp_db_path)
            if os.path.exists(zip_file_path):
                os.remove(zip_file_path)
            
            return zip_file_name, None
            
        except HttpError as error:
            # Enforce cleanup even during network/API failures
            if os.path.exists(temp_db_path):
                os.remove(temp_db_path)
            if os.path.exists(zip_file_path):
                os.remove(zip_file_path)
                
            return None, f"An error occurred during upload: {error}"