"""mini-sql-rdbms/rdbms/persistence.py
Data persistence layer for JSON file storage. Implements:
- Persistence: Handles loading and saving databases, tables, and user credentials
Stores databases in separate directories under data/ folder. Each database folder
contains table JSON files. User credentials stored in data/users.json with bcrypt hashes.
Supports initialization of default users and database/table file management.
"""

import json
import os
from typing import Dict, List, Optional
from rdbms.database import Database, Table, Column, DatabaseManager


class Persistence:
    DATA_DIR = "data"

    def __init__(self):
        if not os.path.exists(self.DATA_DIR):
            os.makedirs(self.DATA_DIR)

    def load_users(self) -> List[Dict]:
        filepath = os.path.join(self.DATA_DIR, "users.json")

        if not os.path.exists(filepath):
            return []

        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except:
            return []

    def save_users(self, users_data: List[Dict]) -> bool:
        filepath = os.path.join(self.DATA_DIR, "users.json")

        try:
            with open(filepath, "w") as f:
                json.dump(users_data, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving users: {e}")
            return False

    def delete_table_file(self, table_name: str, db_name: str = "default") -> bool:
        db_dir = os.path.join(self.DATA_DIR, db_name)
        filepath = os.path.join(db_dir, f"{table_name}.json")

        try:
            if os.path.exists(filepath):
                os.remove(filepath)
            return True
        except Exception as e:
            print(f"Error deleting table {table_name}: {e}")
            return False

    def load_databases(self, db_manager: DatabaseManager) -> None:
        """Load all databases and tables from disk"""
        for db_name in os.listdir(self.DATA_DIR):
            db_path = os.path.join(self.DATA_DIR, db_name)
            if os.path.isdir(db_path) and db_name != "users.json":
                db_manager.create_database(db_name)
                db = db_manager.get_database(db_name)
                
                for filename in os.listdir(db_path):
                    if filename.endswith(".json"):
                        table_name = filename[:-5]
                        self.load_table(db, table_name, db_name)

    def save_databases(self, db_manager: DatabaseManager) -> bool:
        """Save all databases and tables to disk"""
        try:
            for db_name in db_manager.list_databases():
                db = db_manager.get_database(db_name)
                if db:
                    for table in db.tables.values():
                        self.save_table(table, db_name)
            return True
        except Exception as e:
            print(f"Error saving databases: {e}")
            return False

    def save_table(self, table: Table, db_name: str = "default") -> bool:
        db_dir = os.path.join(self.DATA_DIR, db_name)
        
        if not os.path.exists(db_dir):
            os.makedirs(db_dir)
        
        filepath = os.path.join(db_dir, f"{table.name}.json")

        try:
            with open(filepath, "w") as f:
                json.dump(table.to_dict(), f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving table {table.name}: {e}")
            return False

    def load_table(self, db: Database, table_name: str, db_name: str = "default") -> Optional[Table]:
        db_dir = os.path.join(self.DATA_DIR, db_name)
        filepath = os.path.join(db_dir, f"{table_name}.json")

        if not os.path.exists(filepath):
            return None

        try:
            with open(filepath, "r") as f:
                data = json.load(f)

            columns = [
                Column(
                    col["name"],
                    col["data_type"],
                    col.get("primary_key", False),
                    col.get("unique", False),
                    col.get("nullable", True)
                )
                for col in data["columns"]
            ]

            table = Table(table_name, columns)
            table.rows = data.get("rows", [])
            db.tables[table_name] = table

            return table
        except Exception as e:
            print(f"Error loading table {table_name}: {e}")
            return None

    def initialize_default_data(self, auth_manager) -> None:
        users_file = os.path.join(self.DATA_DIR, "users.json")

        if not os.path.exists(users_file):
            auth_manager.create_user("admin", "admin123", "admin")
            self.save_users(auth_manager.get_all_users())
