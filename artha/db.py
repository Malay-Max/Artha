import os
import sqlite3
from contextlib import closing
from pathlib import Path

def get_db_path() -> str:
    return os.environ.get("ARTHA_DB_PATH", "data/artha.db")

def get_db() -> sqlite3.Connection:
    db_path = get_db_path()
    
    # Ensure parent directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    
    # WAL mode and foreign keys ON
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    
    return conn

def seed_categories(conn: sqlite3.Connection):
    cursor = conn.cursor()
    
    # Check if categories table is empty
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] > 0:
        return
        
    income_categories = [
        ("Salary", "💰"),
        ("Freelance", "💻"),
        ("Interest", "📈"),
        ("Dividends", "📊"),
        ("Cashback / Rewards", "🎁"),
        ("Other Income", "💵")
    ]
    
    for name, icon in income_categories:
        cursor.execute("INSERT INTO categories (name, type, icon) VALUES (?, 'income', ?)", (name, icon))
        
    expense_hierarchy = {
        ("Housing", "🏠"): ["Rent", "Maintenance", "Home Supplies"],
        ("Food", "🍔"): ["Groceries", "Dining Out", "Delivery (Swiggy/Zomato)", "Chai / Coffee / Snacks"],
        ("Transport", "🚗"): ["Fuel", "Ola / Uber", "Metro / Bus", "Parking / Toll"],
        ("Bills & Utilities", "📱"): ["Electricity", "Mobile Recharge", "Internet / Broadband", "Water", "Gas"],
        ("Shopping", "🛍️"): ["Clothing", "Electronics", "Amazon / Flipkart"],
        ("Health", "⚕️"): ["Medicine", "Doctor / Hospital", "Health Insurance"],
        ("Education", "📚"): ["Courses / Books", "Subscriptions"],
        ("Entertainment", "🎬"): ["Movies / OTT", "Gaming", "Outings"],
        ("Financial", "🏦"): ["EMI", "SIP / Mutual Fund", "Insurance Premium", "Credit Card Payment", "Loan Repayment"],
        ("Gifts & Donations", "🎁"): [],
        ("Travel", "✈️"): [],
        ("Miscellaneous", "🧩"): []
    }
    
    for (parent_name, icon), children in expense_hierarchy.items():
        cursor.execute("INSERT INTO categories (name, type, icon) VALUES (?, 'expense', ?)", (parent_name, icon))
        parent_id = cursor.lastrowid
        for child_name in children:
            cursor.execute("INSERT INTO categories (name, type, parent_id) VALUES (?, 'expense', ?)", (child_name, parent_id))
            
    conn.commit()

def init_db():
    with closing(get_db()) as conn:
        cursor = conn.cursor()
        
        # accounts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('bank','credit_card','cash','digital_wallet')),
                balance REAL DEFAULT 0,
                currency TEXT DEFAULT 'INR',
                credit_limit REAL,
                bank_name TEXT,
                last_four TEXT,
                color TEXT,
                is_primary INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        
        # categories
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('income','expense')),
                parent_id INTEGER REFERENCES categories(id),
                icon TEXT
            )
        """)
        
        # transactions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('income','expense','transfer')),
                description TEXT NOT NULL,
                category_id INTEGER REFERENCES categories(id),
                account_id INTEGER NOT NULL REFERENCES accounts(id),
                to_account_id INTEGER REFERENCES accounts(id),
                date TEXT NOT NULL,
                notes TEXT,
                import_hash TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        
        # tags
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        
        # transaction_tags
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transaction_tags (
                transaction_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
                tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                PRIMARY KEY(transaction_id, tag_id)
            )
        """)
        
        # budgets
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER REFERENCES categories(id),
                monthly_limit REAL NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                UNIQUE(category_id, month, year)
            )
        """)
        
        # people
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                notes TEXT
            )
        """)
        
        # debts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL REFERENCES people(id),
                amount REAL NOT NULL,
                description TEXT NOT NULL,
                transaction_id INTEGER REFERENCES transactions(id),
                date TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('split','settlement','manual'))
            )
        """)
        
        # recurring
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recurring (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                amount REAL NOT NULL,
                category_id INTEGER REFERENCES categories(id),
                account_id INTEGER REFERENCES accounts(id),
                frequency TEXT NOT NULL CHECK(frequency IN ('monthly','weekly','yearly','custom')),
                frequency_days INTEGER,
                next_due TEXT NOT NULL,
                auto_log INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1
            )
        """)
        
        conn.commit()
        
        # Seed default categories
        seed_categories(conn)
