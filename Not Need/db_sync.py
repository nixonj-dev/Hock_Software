import sqlite3
import app_styles as styles


def setup_sync_trigger():
    """
    Creates a SQLite TRIGGER on capital_transactions.
    Runs in <1ms every startup (uses IF NOT EXISTS - safe to repeat).
    Once installed, the DB itself guarantees both tables stay in sync.
    """
    try:
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS auto_sync_capital_to_main
                AFTER INSERT ON capital_transactions
                WHEN NEW.description NOT LIKE 'Outer %'
                BEGIN
                    INSERT INTO MainCapitalAccount
                        (transaction_date, transaction_time,
                         transaction_type, amount, description)
                    SELECT
                        NEW.transaction_date,
                        NEW.transaction_time,
                        NEW.transaction_type,
                        NEW.amount,
                        NEW.description
                    WHERE NOT EXISTS (
                        SELECT 1 FROM MainCapitalAccount
                        WHERE transaction_date  = NEW.transaction_date
                          AND transaction_type  = NEW.transaction_type
                          AND amount            = NEW.amount
                          AND description       = NEW.description
                    );
                END;
            """)
            conn.commit()
        print("[db_sync] [OK] Sync trigger is active.")

    except sqlite3.Error as e:
        print(f"[db_sync] [ERROR] Could not create trigger: {e}")


def _is_repair_done():
    """Check if the one-time repair has already been completed."""
    try:
        with sqlite3.connect(styles.DB_PATH) as conn:
            row = conn.execute(
                "SELECT setting_value FROM global_settings WHERE setting_key = 'db_sync_repair_done'"
            ).fetchone()
            return row is not None and row[0] == '1'
    except sqlite3.Error:
        return False


def _mark_repair_done():
    """Save a flag so repair never runs again."""
    try:
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO global_settings (setting_key, setting_value)
                VALUES ('db_sync_repair_done', '1')
            """)
            conn.commit()
    except sqlite3.Error as e:
        print(f"[db_sync] [WARN] Could not save repair flag: {e}")


def repair_all_sync():
    """
    ONE-TIME REPAIR: Scans ALL past dates and fixes any rows in
    capital_transactions missing from MainCapitalAccount.

    Runs in a background thread at startup.
    After the first successful repair it saves a flag to global_settings
    and NEVER scans again - so startup stays fast permanently.
    """
    # --- ONE-TIME CHECK: skip entirely if already repaired ---
    if _is_repair_done():
        print("[db_sync] [OK] Repair already done. Skipping scan.")
        return []

    fixed = []
    try:
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.row_factory = sqlite3.Row

            missing = conn.execute("""
                SELECT
                    ct.transaction_date,
                    ct.transaction_time,
                    ct.transaction_type,
                    ct.amount,
                    ct.description
                FROM capital_transactions ct
                WHERE ct.description NOT LIKE 'Outer %'
                  AND NOT EXISTS (
                      SELECT 1 FROM MainCapitalAccount mc
                      WHERE mc.transaction_date  = ct.transaction_date
                        AND mc.transaction_type  = ct.transaction_type
                        AND mc.amount            = ct.amount
                        AND mc.description       = ct.description
                  )
                ORDER BY ct.transaction_date, ct.transaction_time
            """).fetchall()

            if not missing:
                print("[db_sync] [OK] All records are in sync. Nothing to repair.")
                _mark_repair_done()   # Flag set - will never scan again
                return fixed

            print(f"[db_sync] Found {len(missing)} missing rows. Repairing...")

            for row in missing:
                conn.execute("""
                    INSERT INTO MainCapitalAccount
                        (transaction_date, transaction_time,
                         transaction_type, amount, description)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    row['transaction_date'],
                    row['transaction_time'],
                    row['transaction_type'],
                    row['amount'],
                    row['description']
                ))
                fixed.append({
                    'date':        row['transaction_date'],
                    'type':        row['transaction_type'],
                    'amount':      float(row['amount']),
                    'description': row['description']
                })

            conn.commit()

        print(f"[db_sync] [OK] Repair complete. Fixed {len(fixed)} rows:")
        for item in fixed:
            sign = "+" if item['type'] == 'Credit' else "-"
            print(f"   [{sign}] Rs.{item['amount']:,.2f}  {item['date']}  {item['description']}")

        _mark_repair_done()   # Flag set - will never scan again

    except sqlite3.Error as e:
        print(f"[db_sync] [ERROR] Repair failed: {e}")

    return fixed


def verify_sync(date_str=None):
    """
    OPTIONAL UTILITY: Print a sync report for a specific date
    (or all dates if date_str is None).
    Example:
        import db_sync
        db_sync.verify_sync("19/06/2026")
        db_sync.verify_sync()
    """
    try:
        with sqlite3.connect(styles.DB_PATH) as conn:
            conn.row_factory = sqlite3.Row

            where = "AND ct.transaction_date = ?" if date_str else ""
            params = (date_str,) if date_str else ()

            missing = conn.execute(f"""
                SELECT
                    ct.transaction_date,
                    ct.transaction_type,
                    ct.amount,
                    ct.description
                FROM capital_transactions ct
                WHERE ct.description NOT LIKE 'Outer %'
                  {where}
                  AND NOT EXISTS (
                      SELECT 1 FROM MainCapitalAccount mc
                      WHERE mc.transaction_date  = ct.transaction_date
                        AND mc.transaction_type  = ct.transaction_type
                        AND mc.amount            = ct.amount
                        AND mc.description       = ct.description
                  )
                ORDER BY ct.transaction_date
            """, params).fetchall()

            if not missing:
                label = date_str if date_str else "all dates"
                print(f"[db_sync] [OK] No sync issues found for {label}.")
            else:
                print(f"[db_sync] [WARN] {len(missing)} sync issue(s) found:")
                for r in missing:
                    sign = "+" if r['transaction_type'] == 'Credit' else "-"
                    print(f"   [{sign}] Rs.{float(r['amount']):,.2f}  {r['transaction_date']}  {r['description']}")

    except sqlite3.Error as e:
        print(f"[db_sync] [ERROR] Verify failed: {e}")