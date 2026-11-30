import sqlite3
import hashlib
import app_styles as styles  # Use the global path

def setup_database():
    """
    Initializes the SQLite database at the correct path from app_styles.
    Creates all necessary tables IF THEY DON'T EXIST, inserts a default admin user,
    and populates helper tables if they're empty.
    """
    conn = sqlite3.connect(styles.DB_PATH)
    cursor = conn.cursor()
    print(f"Connecting to database at: {styles.DB_PATH}")
    print("Creating tables if they do not exist...")

    def add_column_if_not_exists(table_name, column_name, column_type, default_value=None):
        try:
            # Add default clause if provided
            default_clause = f" DEFAULT {default_value}" if default_value is not None else ""
            cursor.execute(f'ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}{default_clause}')
            print(f"Added column '{column_name}' to table '{table_name}'.")
        except sqlite3.OperationalError as e:
            if 'duplicate column name' in str(e):
                pass  # Column already exists, which is fine
            else:
                raise e

  # --- Update the 'users' table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    # Safely add the 'role' column with a default value
    add_column_if_not_exists(
        'users',
        "role",
        "TEXT NOT NULL CHECK (role IN ('Admin', 'Employee')) DEFAULT 'Admin'"
    )
    print("Checked/Created 'users' table with 'role' column.")

    # --- Ensure the default admin user is correctly configured ---
    try:
        # Admin User
        admin_password = 'JOHN9787782533123'
        hashed_password = hashlib.sha256(admin_password.encode('utf-8')).hexdigest()
        
        # Insert the admin user if they don't exist
        cursor.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)", 
                       ('JOHN', hashed_password, 'Admin'))
                       
        # Ensure the existing ADMIN user has the 'Admin' role
        cursor.execute("UPDATE users SET role = 'Admin' WHERE username = 'JOHN'")

        # Employee User
        employee_password = 'RUBAN'
        hashed_employee_password = hashlib.sha256(employee_password.encode('utf-8')).hexdigest()
        
        # Insert the 'RUBAN' user if they don't exist
        cursor.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)",
                       ('RUBAN', hashed_employee_password, 'Employee'))
        
        # --- ADD THIS LINE TO ENFORCE THE ROLE ---
        cursor.execute("UPDATE users SET role = 'Employee' WHERE username = 'RUBAN'")

    except sqlite3.Error as e:
        print(f"Could not insert or update default user: {e}")

    # --- Create all Loan Tables ---
    loan_tables = ["gold_loan", "silver_loan", "BigLoanGold", "BigLoanSilver","BoxLoanGold", "BoxLoanSilver"]
    for table in loan_tables:
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS {table} (
               id INTEGER PRIMARY KEY AUTOINCREMENT, form_no TEXT UNIQUE NOT NULL, loan_date TEXT NOT NULL,
                due_date TEXT NOT NULL, name TEXT NOT NULL, address TEXT NOT NULL,
                post TEXT, pincode TEXT, phone TEXT, aadhaar TEXT, items TEXT NOT NULL, total_items INTEGER,
                total_weight TEXT, value_amount REAL, original_amount REAL, present_amount REAL,
                total_given_amount REAL, paper_amount REAL, one_month_interest REAL, total_days INTEGER,
                total_month_count REAL, due_month_count REAL, present_month_count REAL, due_amount_month REAL,
                due_details_all TEXT, close_total_interest REAL, close_total_in_amount REAL, status TEXT,
                notes TEXT, extra_closing_amount REAL, closing_date TEXT, created_at TEXT, updated_at TEXT,
                CusPhoto BLOB, ItemPhoto BLOB, District TEXT, StateName TEXT,
                LoanPaymentType TEXT, ClosingPaymentDetails TEXT,
                father_name TEXT, 
                relation_type TEXT,
                relation_name TEXT,
                ClosingCusPhoto BLOB,
                ReceiptPhoto BLOB,
                remarks TEXT
            )
        ''')
        # Safely add new columns for relation type/name for backward compatibility
        add_column_if_not_exists(table, "relation_type", "TEXT")
        add_column_if_not_exists(table, "relation_name", "TEXT")
        add_column_if_not_exists(table, "ClosingCusPhoto", "BLOB")
        add_column_if_not_exists(table, "ReceiptPhoto", "BLOB")
        add_column_if_not_exists(table, "remarks", "TEXT")
        add_column_if_not_exists(table, "remarks", "TEXT")
        add_column_if_not_exists(table, "last_sms_date", "TEXT")
        add_column_if_not_exists(table, "TEMP_LOAN_DETAILS", "TEXT")
        # --- NEW: Add this line ---
        add_column_if_not_exists(table, "sale_amount", "REAL")
        # --- Add this line to create the card_given column ---
        add_column_if_not_exists(table, "card_given", "INTEGER DEFAULT 1")
        add_column_if_not_exists(table, "card_lost", "INTEGER DEFAULT 0")
        add_column_if_not_exists(table, "lost_bond_attached", "INTEGER DEFAULT 0")

        # --- Create a new table for manageable closing remarks ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS closing_remarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remark_text TEXT UNIQUE NOT NULL
        )
    ''')

     # --- NEW: Create the sales log table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sales_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receipt_no TEXT UNIQUE NOT NULL,
            sale_date TEXT NOT NULL,
            name TEXT NOT NULL,
            father_name TEXT,
            address TEXT,
            phone TEXT,
            aadhaar TEXT,
            District TEXT,
            StateName TEXT,
            Post TEXT,
            Pincode TEXT,
            items TEXT NOT NULL,
            total_items INTEGER,
            total_weight REAL,
            sale_price REAL,
            paper_charge REAL,
            total_received_amount REAL,
            payment_details TEXT,
            CusPhoto BLOB,
            ItemPhoto BLOB,
            created_at TEXT,
            note TEXT,
            updated_at TEXT -- <<< ADD THIS LINE
        )
    ''')
    print("Checked/Created 'sales_log' table.")


    # --- Create Capital & Transaction Tables ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS capital_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT NOT NULL, transaction_time TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
            amount REAL NOT NULL CHECK (amount > 0), description TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS MainCapitalAccount (
            id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT NOT NULL, transaction_time TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
            amount REAL NOT NULL CHECK (amount > 0), description TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS GpayCapitalAccount (
            id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT NOT NULL, transaction_time TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
            amount REAL NOT NULL CHECK (amount > 0), description TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS GpayAccount (
            id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT NOT NULL, transaction_time TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Incoming', 'Outgoing')),
            amount REAL NOT NULL CHECK (amount > 0), description TEXT, related_form_no TEXT
        )
    ''')

    # --- Find the FinalTally table and add a new column to it ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS FinalTally (
            id INTEGER PRIMARY KEY AUTOINCREMENT, tally_date TEXT UNIQUE NOT NULL,
            total_new_loan INTEGER NOT NULL, total_closed_loan INTEGER NOT NULL,
            total_outer_loan INTEGER NOT NULL, total_outer_released INTEGER NOT NULL,
            capital_by_system REAL NOT NULL, capital_by_owner REAL NOT NULL,
            final_tally_amount REAL NOT NULL, updated_at TEXT NOT NULL, gpay_by_system REAL DEFAULT 0 
        )
    ''')
    add_column_if_not_exists('FinalTally', 'total_sales', 'INTEGER NOT NULL DEFAULT 0')
    add_column_if_not_exists('FinalTally', 'total_temp_loans', 'INTEGER NOT NULL DEFAULT 0')
    add_column_if_not_exists('FinalTally', 'total_temp_loans_closed', 'INTEGER NOT NULL DEFAULT 0')
    # ### MODIFIED START: Add a column to store the denomination breakdown ###
    add_column_if_not_exists('FinalTally', 'denomination_details', 'TEXT')
    # ### MODIFIED END ###
    
    # ### NEW TABLES START: Add these two new tables for the calculator ###
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS DenominationTypes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            type TEXT NOT NULL CHECK (type IN ('count', 'direct'))
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS DenominationTally (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tally_date TEXT NOT NULL,
            description TEXT NOT NULL,
            entry_value REAL NOT NULL,
            UNIQUE(tally_date, description)
        )
    ''')
    # ### NEW TABLES END ###

    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaction_descriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL CHECK (type IN ('Cash', 'GPay')),
            description TEXT NOT NULL, UNIQUE(type, description)
        )
    ''')
    # This is the LOG table. It just records historical events.
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outer_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_date TEXT NOT NULL,
            transaction_time TEXT NOT NULL,
            place_name TEXT NOT NULL,
            loan_nos TEXT NOT NULL,
            outer_amount REAL NOT NULL,
            transaction_type TEXT NOT NULL, 
            capital_type TEXT NOT NULL,
            outer_loan_no TEXT
        )
    ''')
    add_column_if_not_exists('outer_transactions', 'interest', 'REAL DEFAULT 0')
    add_column_if_not_exists('outer_transactions', 'outer_loan_status', 'TEXT')
    add_column_if_not_exists('outer_transactions', 'outer_loan_closing_date', 'TEXT')
    add_column_if_not_exists('outer_transactions', 'doc_charge', 'REAL DEFAULT 0')

    print("Checked/Created 'outer_transactions' log table.")

    # 1. Create a table to store Global Settings in the DB
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS global_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    ''')
    # ### NEW: Create Daily Reasons Table ###
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_reasons (
            tally_date TEXT UNIQUE PRIMARY KEY,
            reason_text TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    ''')
    print("Checked/Created 'daily_reasons' table.")

    # 2. Add 'applied_rates' column to ALL loan tables to store the specific rates for that loan
    loan_tables = [
        "gold_loan", "silver_loan", 
        "BigLoanGold", "BigLoanSilver", 
        "BoxLoanGold", "BoxLoanSilver"
    ]
    for table in loan_tables:
        add_column_if_not_exists(table, 'applied_rates', 'TEXT')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS temp_loans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_date TEXT NOT NULL,
            transaction_time TEXT NOT NULL,
            loan_no TEXT,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
            serial_no TEXT UNIQUE, phone_no TEXT, status TEXT,closing_date TEXT
        )
    ''')
    add_column_if_not_exists('temp_loans', 'closing_date', 'TEXT')
    add_column_if_not_exists('temp_loans', 'address', 'TEXT')
    # Ensure the temp_loans table has the payment_mode column
    add_column_if_not_exists('temp_loans', 'payment_mode', 'TEXT', default_value="'Cash'")
    try:
        cursor.execute("SELECT payment_mode FROM temp_loans LIMIT 1")
    except sqlite3.OperationalError:
        print("Adding 'payment_mode' column to temp_loans table...")
        cursor.execute("ALTER TABLE temp_loans ADD COLUMN payment_mode TEXT DEFAULT 'Cash'")
    # -------------------------------

    print("Checked/Created 'temp_loans' table.")

    # ... existing code for transaction_descriptions table ...

    # --- NEW: Create Sub-Descriptions Table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaction_sub_descriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            parent_description TEXT NOT NULL,
            sub_description TEXT NOT NULL,
            UNIQUE(type, parent_description, sub_description)
        )
    ''')
    print("Checked/Created 'transaction_sub_descriptions' table.")
    
    # --- NEW: Create Transaction Categories Table (Main & Sub) ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaction_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_type TEXT NOT NULL,   -- 'Cash' or 'GPay'
            main_category TEXT NOT NULL,
            sub_category TEXT NOT NULL
        )
    ''')
    print("Checked/Created 'transaction_categories' table.")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS post_insert (
            id INTEGER PRIMARY KEY AUTOINCREMENT, OfficeName TEXT, Pincode TEXT, District TEXT, StateName TEXT
        )
    ''')
    # --- Modified: outer_loan_places now only stores the place name ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outer_loan_places (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            place_name TEXT UNIQUE NOT NULL
        )
    ''')
    print("Checked/Created 'outer_loan_places' table.")

    # --- NEW: Table to store date-based rates for each place ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outer_loan_rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            place_name TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            interest_rate REAL NOT NULL,
            doc_charge_rate REAL NOT NULL,
            UNIQUE(place_name, effective_date),
            FOREIGN KEY(place_name) REFERENCES outer_loan_places(place_name) ON DELETE CASCADE
        )
    ''')
    print("Checked/Created 'outer_loan_rates' table.")

    # --- Create settings_history table (Fixes the missing table error) ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            effective_date DATE,
            entry_settings TEXT,
            due_settings TEXT,
            close_settings TEXT,
            created_at TIMESTAMP
        )
    ''')
    print("Checked/Created 'settings_history' table.")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS loan_verification (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            form_no TEXT NOT NULL,
            verification_date TEXT NOT NULL,
            verified INTEGER DEFAULT 0,
            UNIQUE(form_no, verification_date)
        )
    """)

    # --- One-time Data Migration ---
    # This tries to move old rates from outer_loan_places to outer_loan_rates
    try:
        # Check if the old columns exist before trying to read from them
        cursor.execute("PRAGMA table_info(outer_loan_places)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'interest_rate' in columns and 'doc_charge_rate' in columns:
            print("Running one-time migration for outer loan rates...")
            cursor.execute("SELECT place_name, interest_rate, doc_charge_rate FROM outer_loan_places")
            old_data = cursor.fetchall()
            
            migration_data = []
            for row in old_data:
                # We add existing rates with a very old effective date
                migration_data.append((row[0], '01/01/2020', row[1], row[2]))
            
            if migration_data:
                cursor.executemany("""
                    INSERT OR IGNORE INTO outer_loan_rates 
                    (place_name, effective_date, interest_rate, doc_charge_rate) 
                    VALUES (?, ?, ?, ?)
                """, migration_data)
                print(f"Migrated {len(migration_data)} old rates to new outer_loan_rates table.")
            
            # Now, drop the old columns. This might fail if views depend on it,
            # but it's the correct step.
            try:
                # We can't properly "drop" columns, so we rebuild the table
                # (This is advanced, so for now we just try to add a flag)
                add_column_if_not_exists('outer_loan_places', 'migrated_rates', 'INTEGER DEFAULT 1')
                print("Old rate columns will no longer be used.")
            except Exception as e:
                print(f"Could not finalize migration: {e}")
        
    except sqlite3.Error as e:
        print(f"Migration check failed (this is normal if columns are already gone): {e}")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS item_name (
            id INTEGER PRIMARY KEY AUTOINCREMENT, item_type TEXT NOT NULL, name TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS interest_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, log_date TEXT NOT NULL, log_time TEXT NOT NULL,
            related_form_no TEXT, source TEXT NOT NULL, amount REAL NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS address (
            id INTEGER PRIMARY KEY AUTOINCREMENT, street_name TEXT UNIQUE NOT NULL
        )
    ''')
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gold_rates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rate_date TEXT NOT NULL,
        rate_key TEXT NOT NULL,
        rate_value REAL NOT NULL,
        UNIQUE(rate_date, rate_key)
    )
    """)

    # Modify OuterCapitalAccount and OuterCapitalTally tables for per-place tracking
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS OuterCapitalAccount (
            id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT NOT NULL, transaction_time TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Credit', 'Debit')),
            amount REAL NOT NULL CHECK (amount > 0), description TEXT
        )
    ''')
    add_column_if_not_exists('OuterCapitalAccount', 'place_name', "TEXT NOT NULL", "'Default'")
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS OuterCapitalTally (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tally_date TEXT NOT NULL,
        closing_balance REAL NOT NULL
    )
    ''')
    add_column_if_not_exists('OuterCapitalTally', 'place_name', "TEXT NOT NULL", "'Default'")
    
    # --- THIS IS THE FIX ---
    # This command adds the UNIQUE rule to the table.
    # It will only run once.
    cursor.execute('''
        CREATE UNIQUE INDEX IF NOT EXISTS idx_tally_date_place
        ON OuterCapitalTally (tally_date, place_name)
    ''')
    # --- END OF FIX ---

    # --- NEW: Create the application configuration table ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS app_config (
            config_key TEXT PRIMARY KEY,
            series_prefix TEXT NOT NULL,
            last_number INTEGER NOT NULL
        )
    ''')
    print("Checked/Created 'app_config' table.")
    
    print("All tables checked/created successfully.")

    try:
        admin_password = 'JOHN9787782533123'
        hashed_password = hashlib.sha256(admin_password.encode('utf-8')).hexdigest()
        cursor.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", ('JOHN', hashed_password))
    except sqlite3.Error as e:
        print(f"Could not insert default user: {e}")

    # --- Populate 'item_name' table if it is empty ---
    cursor.execute("SELECT COUNT(*) FROM item_name")
    if cursor.fetchone()[0] == 0:
        print("Populating 'item_name' table with default items...")
        gold_items = [
            ('Gold', 'கசை மோதிரம்'),
            ('Gold', 'tv மோதிரம்'),
            ('Gold', 'கம்மி மோதிரம்'),
            ('Gold', 'பேபி மோதிரம்'),
            ('Gold', 'சுத்து மோதிரம்'),
            ('Gold', 'வளையம்'),
            ('Gold', 'கை செயின்'),
            ('Gold', 'செயின்'),
            ('Gold', 'முறுக்கு செயின்'),
            ('Gold', 'இலை தோடு'),
            ('Gold', 'விசிறி தோடு'),
            ('Gold', 'விளக்கு மூக்கு செயின்'),
            ('Gold', 'கல் பேசரி'),
            ('Gold', 'மயில் பேசரி'),
            ('Gold', 'அன்ன பேசரி'),
            ('Gold', 'ஜிமிக்கி'),
            ('Gold', 'ஆரம்'),
            ('Gold', 'நெக்லஸ்'),
            ('Gold', 'டாலர் செயின்'),
            ('Gold', 'டெல்லி செயின்'),
            ('Gold', 'மம்மி தோடு'),
            ('Gold', 'தோடு ஆட்டம்'),
            ('Gold', 'சொக்கம் 999'),
            ('Gold', 'கசை தோடு'),
            ('Gold', 'தோடு ஜிமிக்கி'),
            ('Gold', 'சிலுவை டாலர் செயின்'),
            ('Gold', 'முகப்பு செயின்'),
            ('Gold', 'கல் தோடு'),
            ('Gold', 'காது குண்டு ஆட்டம்'),
            ('Gold', 'மாதா காசு'),
            ('Gold', 'லெட்சுமி காசு'),
            ('Gold', 'மாங்கா காசு'),
            ('Gold', 'மணி (அரக்கு உள்பட )'),
            ('Gold', 'குழாய் (செப்பு தகடு உள்பட )'),
            ('Gold', 'பட்டை தாயிது'),
            ('Gold', 'உருட்டு தாயிதu'),
            ('Gold', 'மாட்டால்'),
            ('Gold', 'சைடு மாட்டால்'),
            ('Gold', 'தூள் உருப்படி'),
            ('Gold', 'டப்ஸ்'),
            ('Gold', 'டாலர்'),
            ('Gold', 'ஆட்டம்'),
            ('Gold', 'வளையல்'),
            ('Gold', 'காயின்'),
            ('Gold', '(திருகு இல்லை )'),
            ('Gold', '(நெளிந்தது )'),
            ('Gold', '(நூல் உள்பட )')
        ]
        silver_items = [
            ('Silver', 'காயின்'),
            ('Silver', 'கட்டி'),
            ('Silver', '(ஆறுந்தது)'),
            ('Silver', '(நூல் உள்பட )'),
            ('Silver', 'குஷ்பு கொலுசு'),
            ('Silver', 'செயின் கொலுசு'),
            ('Silver', 'பேபி கொலுசு'),
            ('Silver', 'டிசைன் கொலுசு'),
            ('Silver', 'ஜால்ரா கொலுசு'),
            ('Silver', 'அரணா கொடி'),
            ('Silver', 'முத்து அரணா'),
            ('Silver', 'முகப்பு அரணா கொடி'),
            ('Silver', 'காப்பு'),
            ('Silver', 'மெட்டி'),
            ('Silver', 'மோதிரம்'),
            ('Silver', 'டம்லர்'),
            ('Silver', 'வளையம்'),
            ('Silver', 'கை செயின்'),
            ('Silver', 'செயின்')
        ]
        cursor.executemany("INSERT INTO item_name (item_type, name) VALUES (?, ?)", gold_items)
        cursor.executemany("INSERT INTO item_name (item_type, name) VALUES (?, ?)", silver_items)

    # --- Populate 'post_insert' table if it is empty (NEW) ---
    cursor.execute("SELECT COUNT(*) FROM post_insert")
    count = cursor.fetchone()[0]
    if count == 0:
        print("Populating 'post_insert' table with postal data...")
        postal_data = [
    ('ஏ.ஏ. கல்லூரி', '621201', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஏ.புதுப்பட்டி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அபிநிமங்கலம்', '621007', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அடவத்தூர்', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அதலூர்', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அதிகாரம்', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நிர்வாக அலுவலகம்(பெல்)', '620014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அகலங்கநல்லூர்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அழகாகவுண்டன்பட்டி', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அழகாபுரி', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அழகரை', '621209', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அழகியமணவாளம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலம்பாடி', '621722', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலம்பாக்கம்', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலங்குடி மகானம்', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலத்துடையன்பட்டி', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலத்தூர்', '620011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அலிப்பட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அல்லூர்', '620101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆலந்துறைப்பூர்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அமாயபுரம்', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அம்பிகாபுரம்', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அம்பில்', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அம்மன்குடி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அம்மாபட்டி', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆமூர்', '621221', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அனம்பட்டி', '621312', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆண்டநல்லூர்', '639101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அங்கரை', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அங்கியம்', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அணியாப்பூர்', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அண்ணாநகர்', '620026', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அப்பநல்லூர்', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆராய்ச்சி', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆரங்கூர்', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அரசலூர்', '621203', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அரசங்குடி', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அரியமங்கலம்', '620010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அரியாவூர்', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அரியூர்', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆசூர்', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆதிகுடி', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆவரம்பட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அயன்பொருவை', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அய்யம்பாளையம்', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அய்யம்பட்டி', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பி.மேட்டூர்', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாதர்பேட்டை', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாலகிருஷ்ணம்பட்டி', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாலசமுத்திரம்', '621203', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாரதிதாசன் பல்கலைக்கழகம்', '620024', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பீமாநகர்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிக்ஷண்டார்கோயில்', '621216', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொதிகலன் திட்டம் - டிஆர்', '620014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சி செக்டார் (பெல்) - டிஆர்', '620014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சி.அய்யம்பாளையம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செட்டியாபட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சின்னகொடுந்துறை', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சின்னபள்ளிபாளையம்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சித்தானந்தம்', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சோழங்கநல்லூர்', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணிக்கூண்டு', '620008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கிராஃபோர்டு காலனி', '620012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தேவனூர்', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தேவரப்பம்பட்டி', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தேவிமங்கலம்', '621112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எடமலைப்பட்டி புதூர்', '620012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எடங்கமங்கலம்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எடுமலை', '621007', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இளமணம்', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இளங்காக்குறிச்சி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எண்டபுலி', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இராகுடி', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஈசனகோரை', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எட்டரை', '639103', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எவூர்', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாத்திமாநகர்', '620012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிர்கா கீழையூர்', '621312', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்மலை', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்மலை சந்தை', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்மலை வடக்கு', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோவிந்தபுரம்', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குணசீலம்', '621204', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குண்டூர்', '620007', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஹாப் டவுன்ஷிப்', '620025', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இக்கரைக்கோசிகுறிச்சி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இனாம்குளத்தூர் ஆர்.எஸ்.', '621303', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இனாம் பொன்னம்பலபட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இனாம் புலியூர்', '639103', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தொழிற்பேட்டை காலனி', '620010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('இருங்களூர்', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஐயம்பாளையம்', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜடமங்கலம்', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜெயின் நகர்', '620014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜமால் முகமது கல்லூரி', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜம்புமடை', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜம்புநாதபுரம்', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜெயங்கொண்டம்', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஜியாபுரம்', '639101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கே.கே.நகர்', '620021', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கே.பாளையம்', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கே.பெரியபட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கே.சாத்தனூர்', '620021', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காடுவெட்டி', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கலிங்கமுடையான்பட்டி', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கலிங்கபட்டி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காளியம்பட்டி', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்லடிப்பட்டி', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்லகம்', '621653', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்லக்குடி வடக்கு', '621652', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்லக்குடி டிஆர்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்லுப்பட்டி', '621304', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்பாளையம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கல்பட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கமலாபுரம்', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காமராஜநகர்', '620010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காமராஜபுரம் (பெல்)', '620014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கம்பரம்பேட்டை', '620101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கானகிளியநல்லூர்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காஞ்சனாயக்கன்பட்டி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கன்னக்குடி', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கண்ணனூர்', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கன்னிவடுகபட்டி', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கன்னுடையான்பட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கண்ணுத்து', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காரைப்பட்டி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கரட்டம்பட்டி', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கார்குடி', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கரிக்காலி', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கரியமாணிக்கம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கருமாகவுண்டன்பட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கருமலை', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கருங்குளம்', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கருப்பூர் (மணப்பாறை)', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காத்தானம்பட்டி', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காட்டுக்குளம்', '621009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காட்டுப்புதூர்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காட்டூர் புவலூர்', '621706', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கீழரசூர்', '621653', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காஜாமலை காலனி', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('காஜநகர்', '620023', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கிடாரம்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கீழக்கல்கண்டார்கோட்டை', '620011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கீழகுன்னுப்பட்டி', '621004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கீழகுறிச்சி', '620011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கிளியநல்லூர்', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கினத்தூர்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கிராமம்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொடியாலம்', '639115', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொடும்பபட்டி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொளக்குடி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோனலை', '621132', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோனப்பம்பட்டி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொண்டையம்பேட்டை', '620005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொன்னகுடி', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கூத்தப்பார்', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொப்பம்பட்டி', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொப்பு', '639103', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோத்தம்பட்டி', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோட்டையூர்', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொட்டப்பாளையம்', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கொட்டத்தூர்', '621004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோவந்தகுறிச்சி', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோவதக்குடி', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோவில்பட்டி', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கோவிலூர்', '621715', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குளிமணி', '639103', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குமாரவாடி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குமாரவயலூர்', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குமுளூர்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குஞ்சரம்', '607201', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('குறிச்சி', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('கூத்தூர்', '621216', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('லால்குடி', '621601', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எம்.புதுப்பட்டி', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('எம்.புதூர்', '621203', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மகாதேவி', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மலை அடிவாரம்', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மலையாண்டிப்பட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மல்லியம்பட்டு', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மால்வாய்', '621652', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மால்வாய் கண்ணனூர்', '621652', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மாம்பறை', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணச்சநல்லூர்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணச்சநல்லூர் வடக்கு', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணக்கால்', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணலோடை', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மானமேடு', '621209', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணப்பாறை', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணப்பாறை ஆர்.எஸ்', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மங்கலம்', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணிகண்டம்', '620012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மணியங்குறிச்சி', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மஞ்சம்பட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மன்னார்புரம்', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மந்துறை', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மராடி', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மருதூர்', '621112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மருங்காபுரி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மருதண்டக்குறிச்சி', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மருவத்தூர்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மயிலிப்பட்டி', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேக்குடி', '639101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேலக்கல்கண்டார்கோட்டை', '620011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேலபெருங்காவூர்', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேலரசூர்', '621652', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேலவளடி', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேலூர்', '620006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேட்டுப்பாளையம்', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மேட்டுப்பட்டி', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மின்னத்தம்பட்டி', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மோகவனூர்', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மூவானூர்', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முல்லாள்', '621706', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முருக்குர்', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முருங்கை', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முருங்கை களத்தூர்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முசிறி', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முத்தலவாரப்பட்டி', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முத்தப்புடையன்பட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முத்தரசநல்லூர்', '620101', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('முத்தியம்பாளையம்', '621004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('என்.பூலம்பட்டி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாச்சிலிப்பட்டி', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நடுப்பட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நடுவலூர்', '621004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாகையநல்லூர்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாகலாபுரம்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாகமாணிக்கன்பட்டி', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாகமங்கலம்', '620012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாகநல்லூர்', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நகர்', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நல்லம்பிள்ளை', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நடராஜபுரம்', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாதம் பாலசமுத்திரம்', '621127', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாதமங்குடி', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாவல்பட்டு', '620016', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நாவலூர்கோட்டப்பட்டு', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நெடுங்கூர்', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நீலியம்பட்டி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நெய்குப்பை', '621111', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நெய்வேலி', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நெட்டவேலம்பட்டி', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நோச்சியம்', '621216', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('நுங்கவரம்', '639110', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஓடையாளம்புதூர்', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஒட்டம்பட்டி', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஒக்கரை', '621022', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஓமந்தூர்', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆயுதத் தொழிற்சாலை வளாகம் - டிஆர்', '620016', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பி & டி காலனி', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பச்சைப்பெருமாள்பட்டி', '621015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பகலவாடி', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாகனூர்', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பைத்தம்பாறை', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாலக்கரை', '620008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாலகுறிச்சி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பழங்காநங்குடி', '620025', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பழையகோட்டை', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பழையபாளையம்', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பள்ளக்காடு', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பல்லபுரம்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பள்ளிவிடை', '621112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பழுவஞ்சி', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பன்னங்கொம்பு', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பன்னிப்பட்டி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பாப்பாக்குறிச்சி காட்டூர்', '620019', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பத்தாளப்பேட்டை', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பேரஹம்பி', '621104', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பேரமங்கலம்', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெரியவர்சிலி', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெரிய ஆணைக்கரைப்பட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெரியகுருக்கை', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெரியமங்கலம்', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெருகுமணி', '639115', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெருமாள்பாளையம்', '621016', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பேரூர்', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெருவளநல்லூர்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெருவளப்பூர்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பெட்டவாய்த்தலை', '639112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிடாரமங்கலம்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிள்ளைபாளையம்', '621210', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிள்ளுப்பட்டி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிராண்பட்டி (மணப்பாறை)', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பிராட்டியூர்', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொய்கைப்பட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்மலைப்பட்டி', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்னகர்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்னையார் அணை', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்னையா பள்ளி கட்டிடங்கள்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொன்னுசங்கம்பட்டி', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பூலாஞ்சேரி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பூனம்பாளையம்', '621009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பூசாரிப்பட்டி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொரத்தக்குடி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பொத்தமேட்டுப்பட்டி', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை (வையம்பட்டி)', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை', '639112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புதூர்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புதூர் உத்தமனூர்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புதூர்பாளையம்', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புக்கத்துறை', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புலங்குளத்துப்பட்டி', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புலிவலம்', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புள்ளம்பாடி', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புஞ்சை சங்கேந்தி', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புறத்தாக்குடி', '621111', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புஷ்பநகர்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புத்தனாம்பட்டி', '621007', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புத்தநத்தம்', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('புத்தூர்', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('பூவலூர்', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஆர்.வளவனூர்', '621111', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ராஜம்பாளையம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ராமலிங்கநகர் தெற்கு', '620017', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ராம்ஜீநகர்', '620009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ரஞ்சிதபுரம்', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ரெட்டியாபட்டி', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ரெட்டிமாங்குடி', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மண்டல பொறியியல் கல்லூரி .', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ரெங்கநகர்', '620006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('மலைக்கோட்டை', '620002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சலைன் நகர்', '620003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சமயபுரம்', '621112', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சமுத்திரம்', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சங்கம்பட்டி', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சத்தமங்கலம்', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செல்லிபாளையம்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செம்புலிச்சம்பட்டி', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சேனப்பநல்லூர்', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செங்கரையூர்', '621702', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செங்காட்டுப்பட்டி', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சென்னக்கரை', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('செந்தண்ணீர்புரம்', '620004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சேர்குடி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சேர்வைக்காரன்பட்டி', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சேவல்பட்டி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சேவலூர்', '621306', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஷானமங்கலம்', '621104', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிக்கத்தம்பூர்', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிலைப்பிள்ளையார்புதூர்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சில்லக்குடி', '621653', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிங்கலாண்டபுரம்', '621014', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிரத்தோப்பு', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிர்கார்பாளையம்', '620010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுகமணி', '639115', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுகம்பூர்', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுகனூர்', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுகளப்பூர்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுமயங்குடி', '621706', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுநாவலூர்', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிறுபத்தூர்', '621009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சித்தம்பூர்', '621204', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிற்றாலரை', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சிவன்கோயில்', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சோபனாபுரம்', '621018', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சோமரம்பேட்டை', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சொரத்தூர்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீநிவாசநகர்', '620005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீநிவாசநல்லூர்', '621209', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீராமசமுத்திரம்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீரங்கம்', '620006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீரங்கம் வடக்கு', '620006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஸ்ரீரங்கம் மேற்கு', '620006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சுப்பிரமணியபுரம்', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சுண்டைக்காய்', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சுந்தரராஜநகர்', '620020', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சூரம்பட்டி', '621208', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('சூரியூர்', '620025', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி,புதுப்பட்டி', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.பாதர்பேட்டை', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.இடையபட்டி', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.முருங்கப்பட்டி', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.நரசிங்கபுரம்', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.ரெங்கநாதபுரம்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.சாத்தனூர்', '621004', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டி.வளையூர்', '621104', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாடக்கவுண்டன்பட்டி', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தப்பாய்', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாத்தமங்கலம்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தென்னூர்', '620017', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தென்னூர் கிழக்கு', '620017', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தெப்பக்குளம்', '620002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தச்சங்குறிச்சி', '621712', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாளக்குடி', '621216', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாளமலைப்பட்டி', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாழம்பாடி மங்கப்பட்டி புதூர்', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாண்டலை', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாண்டலைப்புதூர்', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தண்ணீர்பள்ளம்', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாத்தையங்கார்பேட்டை', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தவளவீரன்பட்டி', '621311', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தாயனூர்', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தென்னூர் (மணப்பாறை)', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தேத்தூர்', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தியாகேசராலை', '621312', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தில்லை நகர்', '620018', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தின்னக்கோணம்', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தின்னனூர்', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தின்னியம்', '621706', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருமங்கலம்', '621703', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருநாராயணபுரம்', '621203', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருத்தலையூர்', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவாசி', '621216', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவெங்கிமலை', '621209', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவெறும்பூர்', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தோளூர்ப்பட்டி', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தொப்பநாயக்கன்பட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தொட்டியம்', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தொட்டியபட்டி', '621305', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துளையானாத்தம்', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தும்பலம்', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துவாக்குடி', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துவாக்குடிமலை', '620022', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துவரங்குறிச்சி', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி விமான நிலையம்', '620007', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி ஆட்சியரகம்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி கண்டோன்மென்ட்', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி கிழக்கு', '620008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி கோட்டை', '620008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி ஆர்.எஸ்.', '620001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருச்சிராப்பள்ளி டவுன்ஹால்', '620002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருமானமேடு', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருநெடுங்குளம்', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருநெல்லிப்பட்டி', '621310', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருப்பஞ்சிலி', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருப்பத்தூர்', '621105', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருப்பாறைத்துறை', '639115', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருத்தியமலை', '621006', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவளர்சோலை', '620005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவானைக்கோவில்', '620005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('திருவெள்ளறை', '621009', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('தொடையூர்', '621213', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('டாப் செங்காட்டுப்பட்டி', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துறையூர்', '621010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துறையூர் பேருந்து நிலையம்', '621010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('துறையூர் விரிவாக்கம்', '621010', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உன்னியூர்', '621207', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உப்பிலியாபுரம்', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உரக்கரை', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உத்தமசேரி', '620005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உய்யக்கொண்டான் திருமலை', '620102', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வி.பெரியபட்டி', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வடமலைப்பட்டி', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வடுகர்பேட்டை', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வையம்பட்டி', '621315', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வாழையெழுப்பு', '621205', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளையூர்', '621005', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளலடி', '621218', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளநாடு', '621308', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வலசிராமணி', '621214', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளவந்தான்கோட்டை', '620015', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளவந்தி', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வளையாப்பட்டி (மணப்பாறை)', '621302', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வல்லம்', '621710', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வண்டலைக்குடலூர்', '621711', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வரதராஜபுரம்', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வரகுப்பை', '621651', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வத்தலை கூடலூர்', '621204', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வீரமாச்சம்பட்டி', '621206', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வீரமணிபட்டி', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வேலக்கநத்தம்', '621217', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெள்ளாளபட்டி', '621211', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வேலூர்', '621104', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வேலூர்-அய்யம்பாளையம்', '621202', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெங்கடத்தனுர்', '621002', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெங்கை குறிச்சி', '621307', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெங்கூர்', '620013', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெங்கடாசலபுரம்', '621011', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('வெங்கடேசபுரம்', '621008', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('விரகாலூர்', '621722', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('விசாலாட்சி அம்மாள் சமுத்திரம்', '621001', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('விஸ்வாம்பல்சமுத்திரம்', '621003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('விரிசெட்டிப்பாளையம்', '621012', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உறையூர்', '620003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('உறையூர் பஜார்', '620003', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('யாகபுரம்', '621314', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('ஏலூர்பட்டி', '621215', 'திருச்சிராப்பள்ளி', 'தமிழ்நாடு'),
    ('அம்புக்கோயில்', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆடம்பூர்', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அதானக்கோட்டை', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அகரப்பட்டி', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அக்காச்சிப்பட்டி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆலங்குடி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆலவயல்', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அலிஞ்சியெந்தல்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆலியாநிலை', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அமரடக்கி', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அமரசிம்மேந்திரபுரம்', '614805', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அம்பலபுரம்', '622005', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அம்மாசத்திரம்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அம்மாபட்டினம்', '614617', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆணைவயல்', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆண்டக்குளம்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அன்னவாசல்', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அறந்தாங்கி', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அறந்தாங்கி கோட்டை', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அரசமலை', '622402', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அரசனகரிப்பட்டினம்', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அரசர்குளம்', '614801', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆரியப்பட்டி', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அரிமளம்', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அற்புதபுரம்', '622506', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆத்தங்கரைப்பட்டி', '614902', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆதனூர்', '622503', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அட்டங்குடி', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('அத்தானி', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆவணத்தான்கோட்டை', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆவூர்', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆயிங்குடி', '614801', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பயமறியானெந்தல்', '614619', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புவனேஸ்வரி நகர்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பிராமணவயல்', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('காவேரி நகர்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சிதம்பரவிடுதி', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சித்தன்னவாசல்', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சொக்கநாதப்பட்டி', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இடையாத்தூர்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இடையாத்திமங்கலம்', '614620', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஈகணிவயல்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('எண்ணை', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('எரசநாயக்கன்பட்டி', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('எருக்கலக்கோட்டை', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கணபதிபுரம்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கந்தர்வகோட்டை', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('காந்திநகர்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கணேஷ் நகர்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கூடலூர்', '622412', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இருதயபுரம்', '622505', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இடையாத்தூர்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இடையூர்', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இலுப்பூர்', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இரந்திரப்பட்டி', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('இரும்பநாடு', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஜெகதாப்பட்டினம்', '614619', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கே.ராசியாமங்கலம்', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கடம்பட்டி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கடைக்குடி', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கடுக்ககாடு', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கைக்குறிச்சி', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('களபம்', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('களமாவூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கல்லக்கோட்டை', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கல்லூர்-கீழநிலை', '622209', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கம்மங்காடு', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கனடு', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கன்னங்குடி', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கண்ணனூர்', '622409', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('காரைக்கோட்டை', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('காரையூர்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கரகத்திக்கோட்டை', '614619', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கரம்பக்குடி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கருக்காக்குறிச்சி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கருவூர்', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('காசிம்புதுப்பேட்டை', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கட்டுபாவா பள்ளிவாசல்', '622503', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கட்டுமாவடி', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீரமங்கலம்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீரனூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீரத்தூர்', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கேசரப்பட்டி', '622411', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கிளையூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழக்குறிச்சி', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழநிலை', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழநிலை-ராயவரம்', '622209', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழநிலைக்கோட்டை', '622209', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழப்பனையூர்', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கீழத்தண்ணியம்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கிளிக்குடி', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கில்லனூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கில்லுக்கோட்டை', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கொடிவயல்', '614805', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கொடும்பாளூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோமபுரம்', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோனாப்பட்டு', '622503', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கொங்குடி', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கொப்பனாப்பட்டி', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோட்டைகாடு', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோட்டமங்கலம்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோத்திராபட்டி', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோட்டைகாடு', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோட்டைப்பட்டினம்', '614619', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோட்டூர்', '622404', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோவிலூர் (கந்தர்வகோட்டை)', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கோவிலூர் ஆலங்குடி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கிருஷ்ணாஜிப்பட்டினம்', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குடுமியான்மலை', '622104', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளமங்கலம்', '622404', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளந்திரன்பட்டு', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளத்துப்பட்டி', '622507', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளத்தூர்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளத்தூர் கிளி', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குளவாய்ப்பட்டி', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குழிபிறை', '622402', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கும்மங்குடி', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('கும்மங்குளம்', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குண்டகவயல்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குன்னண்டார்கோயில்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குன்னத்தூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குப்பக்குடி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குரும்பூர்', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குருங்கலூர்', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('குருவிக்கொண்டான்பட்டி', '622409', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('எல்.என்.புரம்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('லெம்பலக்குடி', '622412', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('லெட்சுமணப்பட்டி', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மச்சுவாடி', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மதியநல்லூர்', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மலைக்குடிப்பட்டி', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மலையூர்', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மணலூர்', '614620', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மணமேல்குடி', '614620', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மணவிடுதி', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மண்டையூர்', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மாங்காடு', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மங்கலநாடு', '614805', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மாங்கனூர்', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மாங்கோட்டை', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மங்குடி', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மறமடக்கி', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மரவமதுரை', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மருதகோன்விடுதி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மாத்தூர்', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மாத்தூர் தொழிற்பேட்டை', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மட்டங்கல்', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலமேலநிலை', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலநிலைவயல்', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலப்பனையூர்', '622412', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலப்பட்டு', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலசிவபுரி', '622403', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேலத்தண்ணியம்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேமங்கலம்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேப்போடக்குடி', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேற்பனைக்காடு', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மேற்பனைக்காடு மேற்கு', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மீமிசல்', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மீனவேலி', '621305', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மின்னாத்தூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மிரட்டுநிலை', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('மோகனூர்', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முக்கண்ணாமலைப்பட்டி', '622103', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முதலிபட்டி', '622409', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முல்லையூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முல்லங்குறிச்சி', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முள்ளூர்', '622004', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முஸ்லிம் தெரு', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('முத்துக்குடா', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('என்.சண்முகநாதபுரி', '622503', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நாச்சந்துப்பட்டி', '622404', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நகரம்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நகரப்பட்டி', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நக்கக்குடி', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நல்லூர்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நாமணசமுத்திரம்', '622422', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நஞ்சூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நார்த்தாமலை', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நாட்டணிபுரசக்குடி', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நெடுங்குடி', '622209', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நெடுவாசல்', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('நீர்பழனி', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஓடையாளிப்பட்டி', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஒடுகம்பட்டி', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஒடுக்குர்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஒக்கூர் பெருந்தாமரை', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஒலியமங்கலம்', '621308', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஊனையூர்', '622505', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஊனங்குடி', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பி.அழகாபுரி', '622503', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பாதிரக்குடி', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பழையநெரிஞ்சிகுடி', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பழையவனம்', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பள்ளத்திவிடுதி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பல்லவரம்பட்டி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பனங்குடி', '622505', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பனங்குளம்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பனையாப்பட்டி', '622406', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பாண்டிபத்திரம்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பஞ்சாட்டி', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பாரம்பூர்', '622104', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பாதம்பட்டி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெரையூர்', '622422', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெரம்பூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெரியலூர்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெருமாறூர்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெருநாவலூர்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெருங்களூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெருங்குடி', '622506', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பெருஞ்சினை', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பிளவிடுதி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பிளிவலம்', '622507', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பிள்ளைத்தண்ணீர்பந்தல்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பொன்பேத்தி', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பொன்னமராவதி', '622407', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பொன்னன்விடுதி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பூவைமாநகர்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பூவலூர்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பூவரசக்குடி', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பூவத்தக்குடி', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பொறுவை', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('பொய்யாதநல்லூர்', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை கிழக்கு', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை பேருந்து நிலையம்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை ஆட்சியரகம்', '622005', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை தொழிற்பேட்டை', '622004', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டை பொது அலுவலகங்கள்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுக்கோட்டைவிடுதி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுநகர்', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுப்பட்டி', '622408', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதூர்-பிடிகே', '622103', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புதுவக்கோட்டை', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புலியூர்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புல்லன்விடுதி', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புல்வயல்', '622104', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('புத்தம்பூர்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஆர்,பாளகுறிச்சி', '622407', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ரகுநாதபுரம்', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராஜகிரி', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராஜகோபாலபுரம்', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராஜகுளத்தூர்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராஜப்பட்டி', '622004', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராமச்சந்திரபுரம்', '622505', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ரங்கியம்', '622409', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராப்பூசல்', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராராபுரம்', '622404', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராசலிப்பட்டி', '621312', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ரத்னகோட்டை', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ராயவரம்', '622506', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சடையம்பட்டி', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சம்பட்டிவிடுதி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சந்தநாதபுரம்', '622001', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சத்தியமங்கலம்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('செல்லிம்பட்டி', '622403', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('செம்பூதி', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('செங்கலூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('செங்கிடங்கு', '622506', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('செவலூர்', '622402', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சிலட்டூர்', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சிங்கவனம்', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சிப்காட்-பிடிகே', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சித்தகூர்', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சிவபுரம்', '622422', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சூரன்விடுதி', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஸ்ரீநிவாசநகர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சுப்பிரமணியபுரம்', '614805', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சுனையகாடு', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சுண்டம்பட்டி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('சுந்தரம்', '622402', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தாளனூர்', '614621', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தச்சங்குறிச்சி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தஞ்சூர்-டைம்', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தந்தணி', '614622', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தெக்கட்டூர்', '622506', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தெம்மாவூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தெங்காய்தின்னிப்பட்டி', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தென்னூர்', '622401', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தேராவூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருப்புனவாசல்', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தீயத்தூர்', '614629', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தொடையூர்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தொண்டைமானெந்தல்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('தொண்டமானல்லூர்', '622515', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('துளையனூர்', '622507', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருகோகர்ணம்', '622002', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருக்களம்பூர்', '622403', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருக்கட்டளை', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருமலைராயபுரம்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருமணஞ்சேரி', '622302', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருமயம்', '622507', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருநலூர்', '614624', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருபெருந்துறை', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருப்பூர்', '622502', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருவப்பூர்', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('திருவரங்குளம்', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('துவார்', '622301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('உணையூர்', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('உப்பிலியக்குடி', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('உத்குளி', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வி.லட்சுமிபுரம்', '622412', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வடகடு', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வடகட்டுப்பட்டி', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வடவளம்', '622004', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வைத்தூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வளமங்கலம்', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வளரமாணிக்கம்', '622202', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வளவம்பட்டி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வளையாப்பட்டி', '622411', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வல்லத்திரகோட்டை', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வல்லவாரி', '614801', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வம்பன்', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வம்பன் காலனி', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வம்பரம்பட்டி', '622209', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வாணக்கன்காடு', '622304', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வன்னியம்பட்டி', '622003', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வரப்பூர்', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வரப்பட்டு', '622403', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வாதனாக்கோட்டை', '622203', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வாயலோகம்', '622104', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வீரமங்கலம்', '614616', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வீரப்பட்டி', '622103', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேகுப்பட்டி', '622407', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேலடிப்பட்டி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெள்ளாளவிடுதி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெள்ளானூர்', '622501', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெள்ளூர்', '614620', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேலூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேம்பன்பட்டி', '613301', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேம்பனூர்', '622102', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெங்கடகுளம்', '622303', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெண்ணவல்குடி', '622201', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வேந்தன் பட்டி', '622419', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('வெட்டனூர்', '614630', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விச்சூர்', '614617', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விலாத்தூர்', '614618', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விளையாட்டுபட்டி', '622504', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விளாத்துப்பட்டி', '622101', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விராச்சிலை', '622412', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விராலிமலை', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('விராலூர்', '621316', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('யெம்பல்', '622204', 'புதுக்கோட்டை', 'தமிழ்நாடு'),
    ('ஏ.மீனாட்சிவலசு', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆதனூர்', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆலமரத்துப்பட்டி', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆலத்தூர் (குளித்தலை)', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('அம்மாபட்டி', '639203', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆண்டாங்கோயில்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('அப்பிபாளையம்', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('அரவக்குறிச்சி', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('அரியூர்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆதிபாளையம்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('ஆத்தூர்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('செல்லண்டிப்பட்டி', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னதாராபுரம்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னக்கரியம்பட்டி', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னமூக்கனாங்குப்பம்', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னம்பட்டி', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னவங்கலம்பாளையம்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('சின்னியம்பாளையம்', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('சிந்தலவாடி', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('சிந்தாமணிப்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('டி.இடையபட்டி', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('தளவாய்பாளையம்', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('கிழக்கு தவிட்டுப்பாளையம்', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('இளவனூர்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('ஈமூர்', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('காந்தி கிராமம்', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('கணேசபுரம்', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('கூடலூர்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('இரண்யமங்கலம்', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('இன்னுங்கூர்', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('இணுங்கனூர்', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('இசநத்தம்', '639203', 'கரூர்', 'தமிழ்நாடு'),
    ('ஜெகதாபி', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('கே.பிச்சம்பட்டி', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('கே.புதுப்பட்டி', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('கடம்பங்குறிச்சி', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('கடப்பாறை', '639006', 'கரூர்', 'தமிழ்நாடு'),
    ('கடவூர்', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('காகிதபுரம்', '639136', 'கரூர்', 'தமிழ்நாடு'),
    ('கக்கவாடி', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('காளையாப்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('கல்லடை', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('கல்லை', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('கனக்குவேலம்பட்டி', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('கணியாளம்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('கருப்பையம்பாளையம்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('கருநெல்லிவலசு', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('கருப்பப்பிள்ளைப்புதூர்', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('கருப்பத்தூர்', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('கருப்பூர்', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('கரூர்', '639001', 'கரூர்', 'தமிழ்நாடு'),
    ('கரூர் ஆர்.எஸ்.', '639001', 'கரூர்', 'தமிழ்நாடு'),
    ('கரூர் மேற்கு', '639001', 'கரூர்', 'தமிழ்நாடு'),
    ('கருவேப்பநாயக்கன்பேட்டை', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('கர்வாழி', '638151', 'கரூர்', 'தமிழ்நாடு'),
    ('காத்தலப்பட்டி', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('காட்டளை', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('கட்டம்புதூர்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('கட்டுமுன்னூர்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('காவல்காரன்பட்டி', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('கழுகூர்', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('கீழவெளியூர்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('கீரனூர்', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('கீழசக்கரக்கோட்டை', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('கோடந்தூர்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('கூனம்பட்டி', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('கோசூர்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('கொட்டப்பட்டி', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('கோவகுளம்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('கோவிலூர்', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('கோயம்பள்ளி', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('கிருஷ்ணராயபுரம்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('குளித்தலை', '639104', 'கரூர்', 'தமிழ்நாடு'),
    ('குளித்தலை பஜார்', '639104', 'கரூர்', 'தமிழ்நாடு'),
    ('குளித்தலை பெரியபாலம்', '639104', 'கரூர்', 'தமிழ்நாடு'),
    ('குன்னகவுண்டன்பட்டி', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('குப்பாச்சிபாளையம்', '639116', 'கரூர்', 'தமிழ்நாடு'),
    ('குப்பாச்சிப்பட்டி', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('குப்பம்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('குப்புரெட்டிப்பட்டி', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('குறிச்சி', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('குறிக்காரன்வலசு', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('குறிச்சிக்குளத்துப்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('எல்.என்.சமுத்திரம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('லாலாபேட்டை', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('லிங்கமநாயக்கன்பட்டி', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('மகாதானபுரம்', '639106', 'கரூர்', 'தமிழ்நாடு'),
    ('மலைக்கோவில்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('மணத்தட்டை', '639104', 'கரூர்', 'தமிழ்நாடு'),
    ('மணவாடி', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('மணவாசி', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('மாணிக்கபுரம்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('மஞ்சநாயக்கன்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('மஞ்சப்புலிப்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('மண்மங்கலம்', '639006', 'கரூர்', 'தமிழ்நாடு'),
    ('மருதூர்', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('மத்தகிரி', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('மாவத்தூர்', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('மாயனூர்', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('மேலப்பாளையம்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('மேட்டு மகாதானபுரம்', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('மேட்டு மருதூர்', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('மின்னம்பள்ளி', '639116', 'கரூர்', 'தமிழ்நாடு'),
    ('மொடக்குர்', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('மொஞ்சனூர்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('மூக்கனாங்குறிச்சி', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('மூலப்பட்டி', '639109', 'கரூர்', 'தமிழ்நாடு'),
    ('மூலிமங்கலம்', '639136', 'கரூர்', 'தமிழ்நாடு'),
    ('முடிகனம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('முனையனூர்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('முன்னூர்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('முஷ்டகிநாத்துப்பட்டி', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('முத்தனம்பாளையம்', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('முத்துரெங்கம்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('மயிலம்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('நாச்சலூர்', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('நடந்தை வடக்கு', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('நாடையனூர்', '639117', 'கரூர்', 'தமிழ்நாடு'),
    ('நாகம்பள்ளி', '639109', 'கரூர்', 'தமிழ்நாடு'),
    ('நாகனூர்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('நல்லூர்', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('நம்பகவுண்டனூர்', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('நஞ்சைக்காளக்குறிச்சி', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('நஞ்சைப்புகளூர்', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('நன்னியூர்', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('நெடுங்கூர்', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('நெய்தலூர்', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('நெய்தலூர் தெற்கு', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('நெரூர்', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('நொய்யல்', '639117', 'கரூர்', 'தமிழ்நாடு'),
    ('பி.உதயப்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('பாண்டிரிப்பட்டி', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('பகநத்தம்', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('பாளையூர்', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('பாலவிடுதி', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('பழையஜெயங்கொண்டம்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('பல்லமருதப்பட்டி', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('பள்ளபாளையம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('பள்ளிப்பட்டி', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('பள்ளிப்பட்டி பஜார்', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('பணிக்கம்பட்டி', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('பஞ்சமாதேவி', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('பஞ்சப்பட்டி', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('பாப்பாக்கப்பட்டி', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('பாப்பநாயக்கன்பட்டி', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('பரளி', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('பரமத்தி (கரூர்)', '639111', 'கரூர்', 'தமிழ்நாடு'),
    ('பசுபதிபாளையம்', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('பவித்திரம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('பெரித்தியமஞ்சுவேலி', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('பெரியமதியகூடலூர்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('பெரியதிருமங்கலம்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('பேத்தாச்சிநகர்', '639203', 'கரூர்', 'தமிழ்நாடு'),
    ('பொண்டலிங்கபுரம்', '638151', 'கரூர்', 'தமிழ்நாடு'),
    ('பொன்னகவுண்டனூர்', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('பூலாம்பாளையம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('பொரணி', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('பொருந்தலூர்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('பொத்தாரவுத்தன்பட்டி', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('பொய்யாமணி', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('புகளூர் சர்க்கரை ஆலை', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('புலியூர்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('புலியூர் சிமெண்ட் தொழிற்சாலை', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('பூனவாசிப்பட்டி', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('பூங்கம்பாடி', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('புஞ்சைக்காளக்குறிச்சி', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('புஞ்சைபுகளூர்', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('புஞ்சைதோட்டக்குறிச்சி', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('புண்ணம்', '639136', 'கரூர்', 'தமிழ்நாடு'),
    ('புண்ணம்சத்திரம்', '639136', 'கரூர்', 'தமிழ்நாடு'),
    ('புத்தூர்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('ராசந்திருமலை', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('ராஜபுரம்', '639201', 'கரூர்', 'தமிழ்நாடு'),
    ('ரக்கம்பட்டி', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('ராமகிருஷ்ணபுரம்', '639001', 'கரூர்', 'தமிழ்நாடு'),
    ('ரெங்காச்சிப்பட்டி', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('ரெங்கமலைப்புதூர்', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('ரெங்கநாதம்பேட்டை', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('ரெங்கநாதபுரம்', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('ரெங்கபாளையம்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('எஸ்.வெள்ளாளப்பட்டி', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('சண்டபாடி', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('சத்தியமங்கலம்', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('சவரிமேடு', '639110', 'கரூர்', 'தமிழ்நாடு'),
    ('செல்லிவலசு', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('சேமங்கி', '639117', 'கரூர்', 'தமிழ்நாடு'),
    ('செம்பியநத்தம்', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('சேனாபிரட்டி', '639004', 'கரூர்', 'தமிழ்நாடு'),
    ('செண்டமங்கலம்', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('செங்கல்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('செங்குந்தபுரம்', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('சேர்வைக்காரன்பட்டி', '621315', 'கரூர்', 'தமிழ்நாடு'),
    ('சேவப்பூர்', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('சிங்கம்பட்டி', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('சிவியம்', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('சோமூர்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('சுக்காலியூர்', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('தென்னிலை', '639206', 'கரூர்', 'தமிழ்நாடு'),
    ('தாழப்பட்டி', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('தாளியம்பட்டி', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('தண்ணீர்ப்பள்ளி', '639107', 'கரூர்', 'தமிழ்நாடு'),
    ('தான்தோணிமலை', '639005', 'கரூர்', 'தமிழ்நாடு'),
    ('தரகாம்பட்டி', '621311', 'கரூர்', 'தமிழ்நாடு'),
    ('தொகைமலை', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('தொக்குபட்டிப்புதூர்', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('தொண்டமங்கினம்', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('தோரணக்கல்பட்டி', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('தும்பிவாடி', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('திம்மாச்சிபுரம்', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('திருக்காம்புலியூர்', '639102', 'கரூர்', 'தமிழ்நாடு'),
    ('திருமணிநிலையூர்', '639003', 'கரூர்', 'தமிழ்நாடு'),
    ('உப்பிடமங்கலம்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('உத்துப்பட்டி', '639202', 'கரூர்', 'தமிழ்நாடு'),
    ('வடசேரி', '621313', 'கரூர்', 'தமிழ்நாடு'),
    ('வடியம்', '639105', 'கரூர்', 'தமிழ்நாடு'),
    ('வைகநல்லூர்', '639120', 'கரூர்', 'தமிழ்நாடு'),
    ('வையாபுரிநகர்', '639001', 'கரூர்', 'தமிழ்நாடு'),
    ('வளையல்காரன்புதூர்', '639108', 'கரூர்', 'தமிழ்நாடு'),
    ('வாங்கல்', '639116', 'கரூர்', 'தமிழ்நாடு'),
    ('வாங்கல் கிழக்கு', '639116', 'கரூர்', 'தமிழ்நாடு'),
    ('வரவணை', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('வரிக்காப்பட்டி', '639109', 'கரூர்', 'தமிழ்நாடு'),
    ('வயலூர்', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('வேடிச்சிபாளையம்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('வீரணம்பட்டி', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('வீரராக்கியம்', '639114', 'கரூர்', 'தமிழ்நாடு'),
    ('வீரியபாளையம்', '639119', 'கரூர்', 'தமிழ்நாடு'),
    ('வேலம்பாடி', '639205', 'கரூர்', 'தமிழ்நாடு'),
    ('வேலஞ்செட்டியூர்', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('வேலாயுதம்பாளையம்', '639117', 'கரூர்', 'தமிழ்நாடு'),
    ('வெள்ளப்பட்டி ஜமீன்', '621301', 'கரூர்', 'தமிழ்நாடு'),
    ('வெள்ளியணை', '639118', 'கரூர்', 'தமிழ்நாடு'),
    ('வெங்கமேடு', '639006', 'கரூர்', 'தமிழ்நாடு'),
    ('வெஞ்சமாங்குடலூர்', '639109', 'கரூர்', 'தமிழ்நாடு'),
    ('வெண்ணமலை', '639006', 'கரூர்', 'தமிழ்நாடு'),
    ('விரிசினாம்பட்டி', '639207', 'கரூர்', 'தமிழ்நாடு'),
    ('வெட்டமங்கலம்', '639117', 'கரூர்', 'தமிழ்நாடு'),
    ('விஸ்வநாதபுரி', '639002', 'கரூர்', 'தமிழ்நாடு'),
    ('மேற்கு ஓராத்தை', '639113', 'கரூர்', 'தமிழ்நாடு'),
    ('ஜமீன் ஆத்தூர்', '639203', 'கரூர்', 'தமிழ்நாடு')
]
        
        cursor.executemany(
            "INSERT INTO post_insert (OfficeName, Pincode, District, StateName) VALUES (?, ?, ?, ?)",
            postal_data
        )
        print(f"Inserted {len(postal_data)} records into 'post_insert' table.")
    else:
        print("'post_insert' table is already populated. Skipping insertion.")

    # --- One-time data migration from old father_name to new columns ---
    print("Checking for data to migrate...")
    for table in loan_tables:
        try:
            # This moves data from father_name to relation_name only where relation_name is empty
            cursor.execute(f"""
                UPDATE {table} 
                SET relation_name = father_name, relation_type = 'Father' 
                WHERE (relation_name IS NULL OR relation_name = '') 
                AND (father_name IS NOT NULL AND father_name != '')
            """)
            if cursor.rowcount > 0:
                print(f"Migrated {cursor.rowcount} records from 'father_name' to new columns in '{table}'.")
        except sqlite3.Error as e:
            print(f"Could not perform data migration for {table} (this is normal if it's a new table or column doesn't exist): {e}")

    # --- Populate description table with default values ---
    cursor.execute("SELECT COUNT(*) FROM transaction_descriptions")
    if cursor.fetchone()[0] == 0:
        print("Populating 'transaction_descriptions' table...")
        cash_desc = [('Cash', d) for d in ["CAPITAL AMOUNT:", "Salary", "Newspaper", "EB Bill", "Tea & Meals", "Donation", "Rent", "Expenses"]]
        gpay_desc = [('GPay', d) for d in ["GPAY CAPITAL ADDED:", "Loan Payment via GPay", "Interest via GPay", "Other Income"]]
        cursor.executemany("INSERT OR IGNORE INTO transaction_descriptions (type, description) VALUES (?, ?)", cash_desc)
        cursor.executemany("INSERT OR IGNORE INTO transaction_descriptions (type, description) VALUES (?, ?)", gpay_desc)

    # ### NEW POPULATION START: Add this section to populate the new table with default values ###
    cursor.execute("SELECT COUNT(*) FROM DenominationTypes")
    if cursor.fetchone()[0] == 0:
        print("Populating 'DenominationTypes' with default values...")
        default_denominations = [
            ('500', 'count'), ('200', 'count'), ('100', 'count'),
            ('50', 'count'), ('20', 'count'), ('10', 'count'),
            ('5', 'count'), ('2', 'count'), ('1', 'count'),
            ('Coins', 'direct'), ('GPay Transfer', 'direct'), ('Cheques', 'direct')
        ]
        cursor.executemany(
            "INSERT INTO DenominationTypes (name, type) VALUES (?, ?)",
            default_denominations
        )

    def setup_audit_log_and_triggers(cursor):
        """
        Creates the 'database_log' table and attaches comprehensive AFTER INSERT,
        AFTER UPDATE, and AFTER DELETE triggers to every table in the database.
        Logs the exact module, specific business reason(s), and column-by-column
        OLD -> NEW value changes with local timestamps.
        """
        # 1. Create / Upgrade the central Audit Log Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS database_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_timestamp TEXT NOT NULL,
                table_name TEXT NOT NULL,
                page_module TEXT,
                action_type TEXT NOT NULL,
                record_id TEXT,
                purpose TEXT NOT NULL,
                exact_changes TEXT,
                old_details TEXT,
                new_details TEXT
            )
        ''')

        # Safely ensure new detail columns exist if database_log was created earlier
        for col_name, col_type in [
            ("page_module", "TEXT"),
            ("exact_changes", "TEXT"),
            ("old_details", "TEXT"),
            ("new_details", "TEXT")
        ]:
            try:
                cursor.execute(f"ALTER TABLE database_log ADD COLUMN {col_name} {col_type}")
            except sqlite3.OperationalError:
                pass

        loan_tables = {
            "gold_loan": ("Gold Loan", "Regular Gold Loan"),
            "silver_loan": ("Silver Loan", "Regular Silver Loan"),
            "BigLoanGold": ("Big Gold Loan", "Big Gold Loan"),
            "BigLoanSilver": ("Big Silver Loan", "Big Silver Loan"),
            "BoxLoanGold": ("Box Gold Loan", "Box Gold Loan"),
            "BoxLoanSilver": ("Box Silver Loan", "Box Silver Loan")
        }

        # Ensure extra tracking columns exist on loan tables before building triggers
        for tbl in loan_tables:
            for col in ("call_history", "letter_history", "applied_rates", "last_sms_date", "TEMP_LOAN_DETAILS", "sale_amount", "card_given", "card_lost", "lost_bond_attached"):
                try:
                    cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} TEXT")
                except sqlite3.OperationalError:
                    pass

        for col in ("call_history", "letter_history"):
            try:
                cursor.execute(f"ALTER TABLE temp_loans ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError:
                pass

        blob_cols = {"CusPhoto", "ItemPhoto", "ClosingCusPhoto", "ReceiptPhoto"}
        skip_diff_cols = {"id", "created_at", "updated_at"}

        def build_col_diff_expressions(table_name):
            """
            Builds SQLite expressions that dynamically check every column in a table
            and output ONLY the columns that actually changed during an UPDATE.
            """
            cursor.execute(f"PRAGMA table_info({table_name})")
            cols = [r[1] for r in cursor.fetchall() if r[1] not in skip_diff_cols]

            diff_parts = []
            old_parts = []
            new_parts = []
            ins_parts = []
            del_parts = []

            for c in cols:
                if c in blob_cols:
                    diff_parts.append(
                        f"(CASE WHEN (OLD.\"{c}\" IS NULL AND NEW.\"{c}\" IS NOT NULL) "
                        f"OR (OLD.\"{c}\" IS NOT NULL AND NEW.\"{c}\" IS NULL) "
                        f"OR (OLD.\"{c}\" != NEW.\"{c}\") "
                        f"THEN '{c}: [Photo Added/Changed] | ' ELSE '' END)"
                    )
                    old_parts.append(
                        f"(CASE WHEN OLD.\"{c}\" IS NOT NEW.\"{c}\" "
                        f"THEN '{c}: ' || (CASE WHEN OLD.\"{c}\" IS NULL THEN 'No Photo' ELSE 'Has Photo' END) || ' | ' ELSE '' END)"
                    )
                    new_parts.append(
                        f"(CASE WHEN OLD.\"{c}\" IS NOT NEW.\"{c}\" "
                        f"THEN '{c}: ' || (CASE WHEN NEW.\"{c}\" IS NULL THEN 'No Photo' ELSE 'Photo Saved' END) || ' | ' ELSE '' END)"
                    )
                elif c.lower() == "aadhaar":
                    diff_parts.append(
                        f"(CASE WHEN COALESCE(CAST(OLD.\"{c}\" AS TEXT), '') != COALESCE(CAST(NEW.\"{c}\" AS TEXT), '') "
                        f"THEN '{c}: [ID Updated] | ' ELSE '' END)"
                    )
                elif c.lower() == "password":
                    diff_parts.append(
                        f"(CASE WHEN COALESCE(CAST(OLD.\"{c}\" AS TEXT), '') != COALESCE(CAST(NEW.\"{c}\" AS TEXT), '') "
                        f"THEN 'password: [Password Hash Updated] | ' ELSE '' END)"
                    )
                else:
                    old_val = f"COALESCE(CAST(OLD.\"{c}\" AS TEXT), 'NULL')"
                    new_val = f"COALESCE(CAST(NEW.\"{c}\" AS TEXT), 'NULL')"
                    diff_parts.append(
                        f"(CASE WHEN {old_val} != {new_val} "
                        f"THEN '{c}: [' || {old_val} || ' -> ' || {new_val} || '] | ' ELSE '' END)"
                    )
                    old_parts.append(
                        f"(CASE WHEN {old_val} != {new_val} "
                        f"THEN '{c}: ' || {old_val} || ' | ' ELSE '' END)"
                    )
                    new_parts.append(
                        f"(CASE WHEN {old_val} != {new_val} "
                        f"THEN '{c}: ' || {new_val} || ' | ' ELSE '' END)"
                    )
                    ins_parts.append(
                        f"(CASE WHEN NEW.\"{c}\" IS NOT NULL AND CAST(NEW.\"{c}\" AS TEXT) != '' "
                        f"THEN '{c}: ' || CAST(NEW.\"{c}\" AS TEXT) || ' | ' ELSE '' END)"
                    )
                    del_parts.append(
                        f"(CASE WHEN OLD.\"{c}\" IS NOT NULL AND CAST(OLD.\"{c}\" AS TEXT) != '' "
                        f"THEN '{c}: ' || CAST(OLD.\"{c}\" AS TEXT) || ' | ' ELSE '' END)"
                    )

            diff_sql = " || ".join(diff_parts) if diff_parts else "'No column diff'"
            old_sql  = " || ".join(old_parts)  if old_parts  else "'-'"
            new_sql  = " || ".join(new_parts)  if new_parts  else "'-'"
            ins_sql  = " || ".join(ins_parts)  if ins_parts  else "'-'"
            del_sql  = " || ".join(del_parts)  if del_parts  else "'-'"

            return diff_sql, old_sql, new_sql, ins_sql, del_sql

        # =========================================================================
        # 2. SPECIFIC TRIGGERS FOR ALL 6 LOAN TABLES
        # =========================================================================
        for tbl, (short_label, full_label) in loan_tables.items():
            diff_sql, old_sql, new_sql, ins_sql, del_sql = build_col_diff_expressions(tbl)

            # --- INSERT (New Loan Disbursed) ---
            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_ins_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_ins_{tbl}
                AFTER INSERT ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{full_label} Entry Page',
                        'INSERT',
                        NEW.form_no,
                        'New {short_label} Disbursed — Form No: ' || NEW.form_no
                        || ' | Customer: ' || NEW.name
                        || ' | Original Amt: ₹' || COALESCE(NEW.original_amount, 0)
                        || ' | Given Amt: ₹' || COALESCE(NEW.total_given_amount, 0)
                        || ' | Weight: ' || COALESCE(NEW.total_weight, '0') || 'g'
                        || ' | 1M Int: ₹' || COALESCE(NEW.one_month_interest, 0)
                        || ' | Doc Charge: ₹' || COALESCE(NEW.paper_amount, 0),
                        'Created New Loan Record (' || NEW.form_no || ')',
                        '-',
                        {ins_sql}
                    );
                END;
            ''')

            # --- UPDATE (Every specific reason combined + exact column changes) ---
            loan_update_reasons_sql = f'''
                TRIM(
                    (CASE WHEN OLD.status IS NOT NEW.status AND NEW.status = 'Closed'
                          THEN '[LOAN CLOSED] Closed on ' || COALESCE(NEW.closing_date, '')
                               || ' (Principal: ₹' || COALESCE(NEW.present_amount, 0)
                               || ', Close Int: ₹' || COALESCE(NEW.close_total_interest, 0)
                               || ', Extra Charge: ₹' || COALESCE(NEW.extra_closing_amount, 0)
                               || ', Total Received: ₹' || COALESCE(NEW.close_total_in_amount, 0) || ') | '
                          ELSE '' END) ||
                    (CASE WHEN OLD.status IS NOT NEW.status AND NEW.status = 'Sold'
                          THEN '[ITEM SOLD] Loan Closed via Auction/Sale on ' || COALESCE(NEW.closing_date, '')
                               || ' (Sale Amt: ₹' || COALESCE(NEW.sale_amount, 0)
                               || ', Total In: ₹' || COALESCE(NEW.close_total_in_amount, 0) || ') | '
                          ELSE '' END) ||
                    (CASE WHEN OLD.status IS NOT NEW.status AND NEW.status = 'Active' AND OLD.status IN ('Closed', 'Sold')
                          THEN '[LOAN RESET] Reset from ' || OLD.status || ' back to Active | '
                          ELSE '' END) ||
                    (CASE WHEN OLD.status IS NOT NEW.status AND NEW.status = 'OverDue'
                          THEN '[OVERDUE] Loan Marked OverDue (Crossed Due Date: ' || COALESCE(NEW.due_date, '') || ') | '
                          ELSE '' END) ||
                    (CASE WHEN OLD.status IS NOT NEW.status AND OLD.status = 'OverDue' AND NEW.status = 'Active'
                          THEN '[ACTIVE RESTORED] Status Restored from OverDue to Active (New Due Date: ' || COALESCE(NEW.due_date, '') || ') | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.due_details_all, '') != COALESCE(NEW.due_details_all, '') AND COALESCE(NEW.present_amount, 0) < COALESCE(OLD.present_amount, 0)
                          THEN '[DUE + PRINCIPAL REDUCED] Principal Reduced from ₹' || COALESCE(OLD.present_amount, 0) || ' to ₹' || COALESCE(NEW.present_amount, 0)
                               || ' (Paid Months: ' || COALESCE(NEW.due_month_count, 0) || ', Total Due Int: ₹' || COALESCE(NEW.due_amount_month, 0) || ') | '
                          WHEN COALESCE(OLD.due_details_all, '') != COALESCE(NEW.due_details_all, '') AND COALESCE(NEW.present_amount, 0) > COALESCE(OLD.present_amount, 0)
                          THEN '[EXTRA LOAN TAKEN] Principal Increased from ₹' || COALESCE(OLD.present_amount, 0) || ' to ₹' || COALESCE(NEW.present_amount, 0) || ' | '
                          WHEN COALESCE(OLD.due_details_all, '') != COALESCE(NEW.due_details_all, '')
                          THEN '[DUE INTEREST PAID] Due Months Updated (' || COALESCE(OLD.due_month_count, 0) || ' -> ' || COALESCE(NEW.due_month_count, 0)
                               || ', Total Due Int: ₹' || COALESCE(NEW.due_amount_month, 0) || ') | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.last_sms_date, '') != COALESCE(NEW.last_sms_date, '')
                          THEN '[SMS/WHATSAPP SENT] Message Sent (' || COALESCE(NEW.last_sms_date, '') || ') | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.call_history, '') != COALESCE(NEW.call_history, '')
                          THEN '[PHONE CALL LOGGED] Call Status Updated in Call & Letter Manager | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.letter_history, '') != COALESCE(NEW.letter_history, '')
                          THEN '[NOTICE LETTER SENT] Auction Notice Letter Printed & Sent | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.TEMP_LOAN_DETAILS, '') != COALESCE(NEW.TEMP_LOAN_DETAILS, '')
                          THEN '[TEMP LOAN LINKED] Temporary Loan Linked/Updated | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.card_given, 1) != COALESCE(NEW.card_given, 1)
                            OR COALESCE(OLD.card_lost, 0) != COALESCE(NEW.card_lost, 0)
                            OR COALESCE(OLD.lost_bond_attached, 0) != COALESCE(NEW.lost_bond_attached, 0)
                          THEN '[CARD/BOND STATUS] Card Given=' || COALESCE(NEW.card_given, 1)
                               || ', Card Lost=' || COALESCE(NEW.card_lost, 0)
                               || ', Lost Bond=' || COALESCE(NEW.lost_bond_attached, 0) || ' | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.name, '') != COALESCE(NEW.name, '')
                            OR COALESCE(OLD.father_name, '') != COALESCE(NEW.father_name, '')
                            OR COALESCE(OLD.address, '') != COALESCE(NEW.address, '')
                            OR COALESCE(OLD.post, '') != COALESCE(NEW.post, '')
                            OR COALESCE(OLD.pincode, '') != COALESCE(NEW.pincode, '')
                            OR COALESCE(OLD.phone, '') != COALESCE(NEW.phone, '')
                          THEN '[CUSTOMER INFO EDITED] Personal/Address/Phone Details Modified | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.items, '') != COALESCE(NEW.items, '')
                            OR COALESCE(OLD.total_weight, '') != COALESCE(NEW.total_weight, '')
                          THEN '[ITEMS EDITED] Ornaments / Weight Updated (' || COALESCE(OLD.total_weight, '0') || 'g -> ' || COALESCE(NEW.total_weight, '0') || 'g) | '
                          ELSE '' END) ||
                    (CASE WHEN COALESCE(OLD.notes, '') != COALESCE(NEW.notes, '')
                            OR COALESCE(OLD.remarks, '') != COALESCE(NEW.remarks, '')
                          THEN '[REMARKS/NOTES] Loan Remarks or Notes Updated | '
                          ELSE '' END) ||
                    (CASE WHEN (OLD.ClosingCusPhoto IS NOT NEW.ClosingCusPhoto) OR (OLD.ReceiptPhoto IS NOT NEW.ReceiptPhoto)
                          THEN '[CLOSING PHOTO] Closing Customer / Receipt Photo Captured | '
                          ELSE '' END)
                )
            '''

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_upd_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_upd_{tbl}
                AFTER UPDATE ON {tbl}
                WHEN ({diff_sql}) != ''
                  AND NOT (
                      OLD.present_month_count IS NOT NEW.present_month_count
                      AND OLD.status IS NEW.status
                      AND OLD.present_amount IS NEW.present_amount
                      AND OLD.due_details_all IS NEW.due_details_all
                      AND OLD.call_history IS NEW.call_history
                      AND OLD.letter_history IS NEW.letter_history
                      AND OLD.last_sms_date IS NEW.last_sms_date
                      AND OLD.remarks IS NEW.remarks
                      AND OLD.notes IS NEW.notes
                      AND OLD.name IS NEW.name
                      AND OLD.phone IS NEW.phone
                      AND OLD.address IS NEW.address
                      AND OLD.items IS NEW.items
                      AND OLD.card_given IS NEW.card_given
                      AND OLD.card_lost IS NEW.card_lost
                      AND OLD.lost_bond_attached IS NEW.lost_bond_attached
                  )
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        CASE
                            WHEN OLD.status IS NOT NEW.status AND NEW.status IN ('Closed', 'Sold') THEN 'Loan Close Page'
                            WHEN COALESCE(OLD.due_details_all, '') != COALESCE(NEW.due_details_all, '') THEN 'Due & Extra Page'
                            WHEN COALESCE(OLD.call_history, '') != COALESCE(NEW.call_history, '')
                              OR COALESCE(OLD.letter_history, '') != COALESCE(NEW.letter_history, '') THEN 'Call & Letter Manager'
                            WHEN COALESCE(OLD.last_sms_date, '') != COALESCE(NEW.last_sms_date, '') THEN 'SMS / WhatsApp Manager'
                            ELSE '{full_label}'
                        END,
                        'UPDATE',
                        NEW.form_no,
                        CASE
                            WHEN ({loan_update_reasons_sql}) != ''
                            THEN ({loan_update_reasons_sql}) || 'Form: ' || NEW.form_no || ' (' || NEW.name || ')'
                            ELSE '[LOAN UPDATED] Modified Loan Record — Form: ' || NEW.form_no || ' (' || NEW.name || ')'
                        END,
                        {diff_sql},
                        {old_sql},
                        {new_sql}
                    );
                END;
            ''')

            # --- DELETE (Loan Deleted) ---
            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_del_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_del_{tbl}
                AFTER DELETE ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{full_label}',
                        'DELETE',
                        OLD.form_no,
                        '[LOAN DELETED] Permanently Deleted {short_label} — Form No: ' || OLD.form_no || ' | Customer: ' || OLD.name || ' | Amt: ₹' || COALESCE(OLD.present_amount, 0),
                        'Deleted Entire Loan Row (' || OLD.form_no || ')',
                        {del_sql},
                        '-'
                    );
                END;
            ''')

        # =========================================================================
        # 3. SPECIFIC TRIGGERS FOR CAPITAL & GPAY TABLES
        # =========================================================================
        capital_tables = {
            "MainCapitalAccount": "Main Cash Capital Account",
            "capital_transactions": "Daily Cash Payments / Capital Log",
            "GpayCapitalAccount": "GPay Capital Account",
            "GpayAccount": "Daily GPay Account Log",
            "OuterCapitalAccount": "Outer Loan Capital Account"
        }

        for tbl, mod_label in capital_tables.items():
            diff_sql, old_sql, new_sql, ins_sql, del_sql = build_col_diff_expressions(tbl)
            place_expr_new = "(' [Place: ' || NEW.place_name || ']')" if tbl == "OuterCapitalAccount" else "''"
            place_expr_old = "(' [Place: ' || OLD.place_name || ']')" if tbl == "OuterCapitalAccount" else "''"

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_ins_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_ins_{tbl}
                AFTER INSERT ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'INSERT',
                        CAST(NEW.id AS TEXT),
                        CASE
                            WHEN COALESCE(NEW.description, '') = 'Opening Capital'
                                THEN '[OPENING CAPITAL] Opening Cash Capital Set for ' || NEW.transaction_date || ' — ₹' || NEW.amount
                            WHEN COALESCE(NEW.description, '') LIKE 'New Loan%'
                                THEN '[LOAN DISBURSED] ' || NEW.transaction_type || ' ₹' || NEW.amount || ' for ' || NEW.description
                            WHEN COALESCE(NEW.description, '') LIKE 'Loan Closed%'
                                THEN '[LOAN CLOSED] ' || NEW.transaction_type || ' ₹' || NEW.amount || ' from ' || NEW.description
                            WHEN COALESCE(NEW.description, '') LIKE 'Due%' OR COALESCE(NEW.description, '') LIKE 'Extra%'
                                THEN '[DUE / EXTRA] ' || NEW.transaction_type || ' ₹' || NEW.amount || ' — ' || NEW.description
                            WHEN COALESCE(NEW.description, '') LIKE 'REVERSAL%'
                                THEN '[REVERSAL ENTRY] ' || NEW.transaction_type || ' ₹' || NEW.amount || ' — ' || NEW.description
                            WHEN COALESCE(NEW.description, '') LIKE 'Outer%'
                                THEN '[OUTER CAPITAL] ' || NEW.transaction_type || ' ₹' || NEW.amount || ' — ' || NEW.description || {place_expr_new}
                            ELSE '[' || UPPER(NEW.transaction_type) || ' ENTRY] ₹' || NEW.amount || ' — Reason: ' || COALESCE(NEW.description, 'No Description') || {place_expr_new}
                        END,
                        'Added ' || NEW.transaction_type || ' of ₹' || NEW.amount || ' (' || COALESCE(NEW.description, '') || ')',
                        '-',
                        {ins_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_upd_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_upd_{tbl}
                AFTER UPDATE ON {tbl}
                WHEN ({diff_sql}) != ''
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'UPDATE',
                        CAST(NEW.id AS TEXT),
                        '[CAPITAL EDITED] Updated Transaction ID ' || NEW.id || ' (' || COALESCE(NEW.description, '') || ')' || {place_expr_new},
                        {diff_sql},
                        {old_sql},
                        {new_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_del_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_del_{tbl}
                AFTER DELETE ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'DELETE',
                        CAST(OLD.id AS TEXT),
                        '[CAPITAL DELETED] Deleted ' || OLD.transaction_type || ' of ₹' || OLD.amount || ' — Reason: ' || COALESCE(OLD.description, '') || {place_expr_old},
                        'Deleted Transaction ID ' || OLD.id,
                        {del_sql},
                        '-'
                    );
                END;
            ''')

        # =========================================================================
        # 4. SPECIFIC TRIGGERS FOR OUTER LOANS, TEMP LOANS, SALES, TALLY & SETTINGS
        # =========================================================================
        custom_table_configs = {
            "outer_transactions": (
                "Outer Loan & Released Page",
                "COALESCE(NEW.outer_loan_no, CAST(NEW.id AS TEXT))",
                "COALESCE(OLD.outer_loan_no, CAST(OLD.id AS TEXT))",
                "'[OUTER LOAN PLEDGED] Place: ' || NEW.place_name || ' | Outer No: ' || COALESCE(NEW.outer_loan_no, '-') || ' | Main Loans: ' || NEW.loan_nos || ' | Amt: ₹' || NEW.outer_amount || ' (' || NEW.capital_type || ')'",
                '''CASE
                    WHEN OLD.outer_loan_status IS NOT NEW.outer_loan_status AND NEW.outer_loan_status = 'Outer Closed'
                        THEN '[OUTER LOAN RELEASED] Closed at ' || NEW.place_name || ' on ' || COALESCE(NEW.outer_loan_closing_date, '') || ' — Loans: ' || NEW.loan_nos || ' | Int: ₹' || COALESCE(NEW.interest, 0) || ' | Doc: ₹' || COALESCE(NEW.doc_charge, 0)
                    WHEN OLD.outer_loan_status IS NOT NEW.outer_loan_status AND NEW.outer_loan_status = 'Transferred'
                        THEN '[OUTER LOAN TRANSFERRED] Transferred at ' || NEW.place_name || ' on ' || COALESCE(NEW.outer_loan_closing_date, '') || ' — Loans: ' || NEW.loan_nos
                    ELSE '[OUTER LOAN UPDATED] Edited Outer Loan at ' || NEW.place_name || ' — Loans: ' || NEW.loan_nos
                   END''',
                "'[OUTER LOAN DELETED] Deleted Outer Entry at ' || OLD.place_name || ' — Loans: ' || OLD.loan_nos || ' | Amt: ₹' || OLD.outer_amount"
            ),
            "temp_loans": (
                "Temporary Loan Page",
                "COALESCE(NEW.serial_no, CAST(NEW.id AS TEXT))",
                "COALESCE(OLD.serial_no, CAST(OLD.id AS TEXT))",
                "'[TEMP LOAN CREATED] Serial: ' || COALESCE(NEW.serial_no, '') || ' | Customer: ' || NEW.name || ' | Amt: ₹' || NEW.amount || ' (' || COALESCE(NEW.payment_mode, 'Cash') || ')'",
                '''CASE
                    WHEN OLD.status IS NOT NEW.status AND NEW.status = 'Closed'
                        THEN '[TEMP LOAN CLOSED] Closed Serial: ' || COALESCE(NEW.serial_no, '') || ' on ' || COALESCE(NEW.closing_date, '') || ' | Linked Loan: ' || COALESCE(NEW.loan_no, 'None')
                    WHEN COALESCE(OLD.call_history, '') != COALESCE(NEW.call_history, '')
                        THEN '[TEMP LOAN CALL] Call Status Logged for Serial: ' || COALESCE(NEW.serial_no, '')
                    WHEN COALESCE(OLD.letter_history, '') != COALESCE(NEW.letter_history, '')
                        THEN '[TEMP LOAN LETTER] Notice Letter Printed for Serial: ' || COALESCE(NEW.serial_no, '')
                    ELSE '[TEMP LOAN EDITED] Updated Serial: ' || COALESCE(NEW.serial_no, '') || ' (' || NEW.name || ')'
                   END''',
                "'[TEMP LOAN DELETED] Deleted Serial: ' || COALESCE(OLD.serial_no, '') || ' | Customer: ' || OLD.name || ' | Amt: ₹' || OLD.amount"
            ),
            "sales_log": (
                "Gold / Silver Sale Page",
                "NEW.receipt_no",
                "OLD.receipt_no",
                "'[NEW SALE] Receipt: ' || NEW.receipt_no || ' | Customer: ' || NEW.name || ' | Weight: ' || COALESCE(NEW.total_weight, 0) || 'g | Total Received: ₹' || COALESCE(NEW.total_received_amount, 0)",
                "'[SALE UPDATED] Edited Sale Receipt: ' || NEW.receipt_no || ' (' || NEW.name || ')'",
                "'[SALE DELETED] Deleted Sale Receipt: ' || OLD.receipt_no || ' (' || OLD.name || ')'"
            ),
            "FinalTally": (
                "Daily Payments Tally",
                "NEW.tally_date",
                "OLD.tally_date",
                "'[DAILY TALLY SAVED] Date: ' || NEW.tally_date || ' | System Cash: ₹' || NEW.capital_by_system || ' | Owner Cash: ₹' || NEW.capital_by_owner || ' | Final Tally: ₹' || NEW.final_tally_amount || ' | GPay: ₹' || COALESCE(NEW.gpay_by_system, 0)",
                "'[DAILY TALLY UPDATED] Date: ' || NEW.tally_date || ' | System Cash: ₹' || NEW.capital_by_system || ' | Owner Cash: ₹' || NEW.capital_by_owner || ' | Final Tally: ₹' || NEW.final_tally_amount",
                "'[DAILY TALLY DELETED] Deleted Tally for Date: ' || OLD.tally_date"
            ),
            "DenominationTally": (
                "Daily Payments Denomination Calculator",
                "NEW.tally_date || ' - ' || NEW.description",
                "OLD.tally_date || ' - ' || OLD.description",
                "'[DENOMINATION SAVED] Date: ' || NEW.tally_date || ' | Denomination: ' || NEW.description || ' = ' || NEW.entry_value",
                "'[DENOMINATION UPDATED] Date: ' || NEW.tally_date || ' | Denomination: ' || NEW.description || ' (' || OLD.entry_value || ' -> ' || NEW.entry_value || ')'",
                "'[DENOMINATION DELETED] Date: ' || OLD.tally_date || ' | Denomination: ' || OLD.description"
            ),
            "daily_reasons": (
                "Daily Payments Tally Reason",
                "NEW.tally_date",
                "OLD.tally_date",
                "'[TALLY DIFFERENCE REASON] Date: ' || NEW.tally_date || ' — Reason: ' || NEW.reason_text",
                "'[TALLY DIFFERENCE REASON UPDATED] Date: ' || NEW.tally_date || ' — New Reason: ' || NEW.reason_text",
                "'[TALLY DIFFERENCE REASON DELETED] Date: ' || OLD.tally_date"
            ),
            "OuterCapitalTally": (
                "Outer Capital Tally",
                "NEW.tally_date || ' (' || NEW.place_name || ')'",
                "OLD.tally_date || ' (' || OLD.place_name || ')'",
                "'[OUTER TALLY SAVED] Date: ' || NEW.tally_date || ' | Place: ' || NEW.place_name || ' | Closing Balance: ₹' || NEW.closing_balance",
                "'[OUTER TALLY UPDATED] Date: ' || NEW.tally_date || ' | Place: ' || NEW.place_name || ' | Balance: ₹' || OLD.closing_balance || ' -> ₹' || NEW.closing_balance",
                "'[OUTER TALLY DELETED] Date: ' || OLD.tally_date || ' | Place: ' || OLD.place_name"
            ),
            "loan_verification": (
                "Customer Search — Loan Verification",
                "NEW.form_no || ' (' || NEW.verification_date || ')'",
                "OLD.form_no || ' (' || OLD.verification_date || ')'",
                "'[VERIFICATION] Form No: ' || NEW.form_no || ' marked as ' || (CASE WHEN NEW.verified = 1 THEN 'VERIFIED (☑)' ELSE 'NOT VERIFIED (☐)' END) || ' for ' || NEW.verification_date",
                "'[VERIFICATION CHANGED] Form No: ' || NEW.form_no || ' changed to ' || (CASE WHEN NEW.verified = 1 THEN 'VERIFIED (☑)' ELSE 'NOT VERIFIED (☐)' END) || ' for ' || NEW.verification_date",
                "'[VERIFICATION DELETED] Removed Verification for Form No: ' || OLD.form_no"
            ),
            "global_settings": (
                "Master Settings / Quick Note",
                "NEW.setting_key",
                "OLD.setting_key",
                '''CASE
                    WHEN NEW.setting_key = 'shop_quick_note' THEN '[SHOP QUICK NOTE] Quick Note Saved in Sidebar'
                    WHEN NEW.setting_key = 'loan_close_settings' THEN '[CLOSING SETTINGS] Loan Closing Rates / Letter Extra Charge Saved'
                    WHEN NEW.setting_key = 'loan_due_settings' THEN '[DUE SETTINGS] Loan Due Rates & Penalty Settings Saved'
                    WHEN NEW.setting_key = 'loan_settings' THEN '[ENTRY SETTINGS] Loan Entry Rates & Doc Charge Formula Saved'
                    ELSE '[GLOBAL SETTING SAVED] Key: ' || NEW.setting_key
                   END''',
                '''CASE
                    WHEN NEW.setting_key = 'shop_quick_note' THEN '[SHOP QUICK NOTE] Quick Note Edited & Auto-Saved'
                    WHEN NEW.setting_key = 'loan_close_settings' THEN '[CLOSING SETTINGS] Loan Closing Rates / Letter Extra Charge Updated'
                    WHEN NEW.setting_key = 'loan_due_settings' THEN '[DUE SETTINGS] Loan Due Rates & Penalty Settings Updated'
                    WHEN NEW.setting_key = 'loan_settings' THEN '[ENTRY SETTINGS] Loan Entry Rates & Doc Charge Formula Updated'
                    ELSE '[GLOBAL SETTING UPDATED] Key: ' || NEW.setting_key
                   END''',
                "'[GLOBAL SETTING DELETED] Key: ' || OLD.setting_key"
            ),
            "settings_history": (
                "Master Settings — Rate History",
                "COALESCE(NEW.effective_date, CAST(NEW.id AS TEXT))",
                "COALESCE(OLD.effective_date, CAST(OLD.id AS TEXT))",
                "'[RATE HISTORY ADDED] New Interest Rate Schedule Saved for Effective Date: ' || COALESCE(NEW.effective_date, '')",
                "'[RATE HISTORY UPDATED] Interest Rate Schedule Modified for Effective Date: ' || COALESCE(NEW.effective_date, '')",
                "'[RATE HISTORY DELETED] Interest Rate Schedule Deleted for Effective Date: ' || COALESCE(OLD.effective_date, '')"
            ),
            "gold_rates": (
                "Dashboard — Daily Gold & Silver Rates",
                "NEW.rate_date || ' (' || NEW.rate_key || ')'",
                "OLD.rate_date || ' (' || OLD.rate_key || ')'",
                "'[DAILY METAL RATE] Set ' || NEW.rate_key || ' = ₹' || NEW.rate_value || ' on ' || NEW.rate_date",
                "'[DAILY METAL RATE UPDATED] Changed ' || NEW.rate_key || ' from ₹' || OLD.rate_value || ' to ₹' || NEW.rate_value || ' on ' || NEW.rate_date",
                "'[DAILY METAL RATE DELETED] Removed ' || OLD.rate_key || ' for ' || OLD.rate_date"
            ),
            "interest_log": (
                "Interest Income Log",
                "COALESCE(NEW.related_form_no, CAST(NEW.id AS TEXT))",
                "COALESCE(OLD.related_form_no, CAST(OLD.id AS TEXT))",
                "'[INTEREST EARNED] ₹' || NEW.amount || ' from ' || NEW.source || ' — Form No: ' || COALESCE(NEW.related_form_no, '-')",
                "'[INTEREST LOG UPDATED] Form No: ' || COALESCE(NEW.related_form_no, '-') || ' | Amt: ₹' || OLD.amount || ' -> ₹' || NEW.amount",
                "'[INTEREST LOG DELETED] Form No: ' || COALESCE(OLD.related_form_no, '-') || ' | Amt: ₹' || OLD.amount"
            ),
            "outer_loan_rates": (
                "Outer Loan Rate Settings",
                "NEW.place_name || ' (' || NEW.effective_date || ')'",
                "OLD.place_name || ' (' || OLD.effective_date || ')'",
                "'[OUTER RATE SET] Place: ' || NEW.place_name || ' (Effective: ' || NEW.effective_date || ') — Int: ' || NEW.interest_rate || '%, Doc: ' || NEW.doc_charge_rate",
                "'[OUTER RATE UPDATED] Place: ' || NEW.place_name || ' (Effective: ' || NEW.effective_date || ') — Int: ' || OLD.interest_rate || '% -> ' || NEW.interest_rate || '%'",
                "'[OUTER RATE DELETED] Place: ' || OLD.place_name || ' (Effective: ' || OLD.effective_date || ')'"
            ),
            "users": (
                "User Management",
                "NEW.username",
                "OLD.username",
                "'[USER CREATED] Added User: ' || NEW.username || ' with Role: ' || COALESCE(NEW.role, 'Admin')",
                "'[USER UPDATED] Updated Credentials / Role for User: ' || NEW.username || ' (Role: ' || COALESCE(NEW.role, 'Admin') || ')'",
                "'[USER DELETED] Removed User Account: ' || OLD.username"
            ),
            "app_config": (
                "Form Number Series Counter",
                "NEW.config_key",
                "OLD.config_key",
                "'[SERIES INITIALIZED] ' || NEW.config_key || ' initialized at ' || NEW.series_prefix || NEW.last_number",
                "'[SERIES INCREMENTED] ' || NEW.config_key || ' advanced from ' || OLD.series_prefix || OLD.last_number || ' to ' || NEW.series_prefix || NEW.last_number",
                "'[SERIES DELETED] ' || OLD.config_key"
            )
        }

        for tbl, (mod_label, new_id_expr, old_id_expr, ins_purpose, upd_purpose, del_purpose) in custom_table_configs.items():
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,))
            if not cursor.fetchone():
                continue

            diff_sql, old_sql, new_sql, ins_sql, del_sql = build_col_diff_expressions(tbl)

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_ins_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_ins_{tbl}
                AFTER INSERT ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'INSERT',
                        {new_id_expr},
                        {ins_purpose},
                        {ins_sql},
                        '-',
                        {ins_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_upd_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_upd_{tbl}
                AFTER UPDATE ON {tbl}
                WHEN ({diff_sql}) != ''
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'UPDATE',
                        {new_id_expr},
                        {upd_purpose},
                        {diff_sql},
                        {old_sql},
                        {new_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_del_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_del_{tbl}
                AFTER DELETE ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        '{mod_label}',
                        'DELETE',
                        {old_id_expr},
                        {del_purpose},
                        {del_sql},
                        {del_sql},
                        '-'
                    );
                END;
            ''')

        # =========================================================================
        # 5. AUTOMATIC COLUMN-DIFF TRIGGERS FOR ALL REMAINING MASTER/LOOKUP TABLES
        # =========================================================================
        covered = set(loan_tables.keys()) | set(capital_tables.keys()) | set(custom_table_configs.keys()) | {"database_log", "sqlite_sequence"}
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        remaining_tables = [r[0] for r in cursor.fetchall() if r[0] not in covered and not r[0].startswith("sqlite_")]

        for tbl in remaining_tables:
            cursor.execute(f"PRAGMA table_info({tbl})")
            cols = [r[1] for r in cursor.fetchall()]
            if not cols:
                continue
            id_col = cols[0]
            label_col = cols[1] if len(cols) > 1 else cols[0]
            diff_sql, old_sql, new_sql, ins_sql, del_sql = build_col_diff_expressions(tbl)

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_ins_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_ins_{tbl}
                AFTER INSERT ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        'Master Data ({tbl})',
                        'INSERT',
                        CAST(NEW."{id_col}" AS TEXT),
                        '[ADDED IN {tbl.upper()}] New Entry: ' || COALESCE(CAST(NEW."{label_col}" AS TEXT), ''),
                        {ins_sql},
                        '-',
                        {ins_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_upd_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_upd_{tbl}
                AFTER UPDATE ON {tbl}
                WHEN ({diff_sql}) != ''
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        'Master Data ({tbl})',
                        'UPDATE',
                        CAST(NEW."{id_col}" AS TEXT),
                        '[UPDATED IN {tbl.upper()}] Modified Entry: ' || COALESCE(CAST(NEW."{label_col}" AS TEXT), ''),
                        {diff_sql},
                        {old_sql},
                        {new_sql}
                    );
                END;
            ''')

            cursor.execute(f"DROP TRIGGER IF EXISTS trg_log_del_{tbl}")
            cursor.execute(f'''
                CREATE TRIGGER trg_log_del_{tbl}
                AFTER DELETE ON {tbl}
                BEGIN
                    INSERT INTO database_log (
                        log_timestamp, table_name, page_module, action_type,
                        record_id, purpose, exact_changes, old_details, new_details
                    )
                    VALUES (
                        strftime('%d/%m/%Y %H:%M:%S', 'now', 'localtime'),
                        '{tbl}',
                        'Master Data ({tbl})',
                        'DELETE',
                        CAST(OLD."{id_col}" AS TEXT),
                        '[DELETED FROM {tbl.upper()}] Removed Entry: ' || COALESCE(CAST(OLD."{label_col}" AS TEXT), ''),
                        {del_sql},
                        {del_sql},
                        '-'
                    );
                END;
            ''')

        print("Checked/Created 'database_log' with full column-by-column diff & multi-reason triggers.")

    def optimize_database_performance(cursor):
        """
        Commits any pending transaction first, then applies high-speed SQLite PRAGMAs,
        sets a 30-second busy timeout, and creates B-Tree indexes on all tables.
        """
        # 1. CRITICAL FIX: Commit any open transaction BEFORE changing PRAGMA safety levels
        try:
            cursor.connection.commit()
        except Exception:
            pass

        # 2. High-Speed SQLite Engine Settings (Outside of transaction)
        for pragma_sql in [
            "PRAGMA busy_timeout = 30000",   # Wait up to 30s if DB is busy (fixes 'database is locked')
            "PRAGMA journal_mode = WAL",     # Enables concurrent reads & writes
            "PRAGMA synchronous = NORMAL",   # Fast, safe disk sync in WAL mode
            "PRAGMA temp_store = MEMORY",    # Store temporary tables in RAM
            "PRAGMA cache_size = -64000",    # 64 MB RAM Cache
            "PRAGMA mmap_size = 268435456",  # 256 MB Memory-Mapped I/O
        ]:
            try:
                cursor.execute(pragma_sql)
            except sqlite3.Error as e:
                print(f"Skipped {pragma_sql}: {e}")

        # 3. Indexes for all 6 Loan Tables
        loan_tables = [
            "gold_loan", "silver_loan",
            "BigLoanGold", "BigLoanSilver",
            "BoxLoanGold", "BoxLoanSilver"
        ]
        for tbl in loan_tables:
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_status ON {tbl}(status)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_name ON {tbl}(name COLLATE NOCASE)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_phone ON {tbl}(phone)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_father ON {tbl}(father_name COLLATE NOCASE)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_loan_date ON {tbl}(loan_date)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_closing_date ON {tbl}(closing_date)")
            cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_due_date ON {tbl}(due_date)")
            cursor.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{tbl}_ymd_loan_date ON {tbl}("
                f"(substr(loan_date, 7, 4) || substr(loan_date, 4, 2) || substr(loan_date, 1, 2)))"
            )
            cursor.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{tbl}_ymd_close_date ON {tbl}("
                f"(substr(closing_date, 7, 4) || substr(closing_date, 4, 2) || substr(closing_date, 1, 2)))"
            )

        # 4. Indexes for Capital, Outer, Temp, Verification & Sales Tables
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_main_cap_date ON MainCapitalAccount(transaction_date, description)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cap_trans_date ON capital_transactions(transaction_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_gpay_cap_date ON GpayCapitalAccount(transaction_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_gpay_acc_date ON GpayAccount(transaction_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_outer_cap_place ON OuterCapitalAccount(place_name, transaction_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_outer_tx_status ON outer_transactions(outer_loan_status, place_name)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_outer_tx_loannos ON outer_transactions(loan_nos)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_temp_loans_status ON temp_loans(status, serial_no)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_log_date ON sales_log(sale_date, receipt_no)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_verification_date ON loan_verification(verification_date, verified)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_settings_hist_date ON settings_history(effective_date DESC)")

        # 5. Optimize Query Planner Statistics
        try:
            cursor.connection.commit()
            cursor.execute("PRAGMA optimize")
        except Exception:
            pass
                # ### NEW POPULATION END ###

    def sync_all_json_files_with_db(cursor):
        """
        Synchronizes all application JSON files with the 'global_settings' table on startup.
        - Primary: If JSON file exists on disk -> backs it up into the DB.
        - Fallback: If JSON file is missing on disk -> restores it from the DB.
        """
        import os
        import json

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS global_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT
            )
        ''')

        base_dir = os.path.dirname(os.path.abspath(styles.DB_PATH))
        json_files = [
            "config.json",
            "letter_layout.json",
            "treeview_config.json",
            "sms_template.json",
            "search_defaults.json",
            "sms_gateway_config.json"
        ]   

        for fname in json_files:
            fpath = os.path.join(base_dir, fname)
            s_key = f"json_sync_{fname}"

            if os.path.exists(fpath):
                # Primary JSON exists -> Sync into DB
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    payload = json.dumps(data, ensure_ascii=False)
                    cursor.execute("SELECT setting_value FROM global_settings WHERE setting_key = ?", (s_key,))
                    row = cursor.fetchone()
                    if not row or row[0] != payload:
                        cursor.execute(
                            "INSERT OR REPLACE INTO global_settings (setting_key, setting_value) VALUES (?, ?)",
                            (s_key, payload)
                        )
                except Exception as e:
                    print(f"Startup JSON->DB sync warning for {fname}: {e}")
            else:
                # Primary JSON missing -> Restore from DB if available
                try:
                    cursor.execute("SELECT setting_value FROM global_settings WHERE setting_key = ?", (s_key,))
                    row = cursor.fetchone()
                    if row and row[0]:
                        db_data = json.loads(row[0])
                        with open(fpath, "w", encoding="utf-8") as f:
                            json.dump(db_data, f, indent=4, ensure_ascii=False)
                        print(f"Restored missing '{fname}' from database backup.")
                except Exception as e:
                    print(f"Startup DB->JSON restore warning for {fname}: {e}")

    # --- Activate Detailed Database Audit Log Table & Triggers ---
    sync_all_json_files_with_db(cursor)
    setup_audit_log_and_triggers(cursor)
    conn.commit()
    optimize_database_performance(cursor)
    conn.commit()
    conn.close()

if __name__ == '__main__':
    setup_database()