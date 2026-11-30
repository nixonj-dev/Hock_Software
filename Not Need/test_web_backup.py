from pages.web_backup import WebBackup
import app_styles as styles

backup = WebBackup()
filename, error = backup.backup_database(styles.DB_PATH)

if error:
    print("FAILED:", error)
else:
    print("SUCCESS:", filename)