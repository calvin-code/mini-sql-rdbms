"""mini-sql-rdbms/rdbms/database.py
Core data structures for the relational database engine. Implements:
- Column: Field definition with type validation and constraints (PRIMARY KEY, UNIQUE, NOT NULL)
- Table: Table object with row management (insert, select, update, delete, join operations)
- Database: Single database containing tables
- DatabaseManager: Multi-database support managing multiple databases
Supports data types: INT, TEXT, REAL, BOOLEAN with automatic validation.
"""

from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime


class Column:
    def __init__(self, name: str, data_type: str, primary_key: bool = False,
                 unique: bool = False, nullable: bool = True):
        self.name = name
        self.data_type = data_type.upper()
        self.primary_key = primary_key
        self.unique = unique
        self.nullable = nullable

    def validate(self, value: Any) -> bool:
        if value is None:
            return self.nullable
        if self.data_type == "INT":
            return isinstance(value, int)
        elif self.data_type == "TEXT":
            return isinstance(value, str)
        elif self.data_type == "REAL":
            return isinstance(value, (int, float))
        elif self.data_type == "BOOLEAN":
            return isinstance(value, bool)
        return True

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "data_type": self.data_type,
            "primary_key": self.primary_key,
            "unique": self.unique,
            "nullable": self.nullable
        }


class Table:
    def __init__(self, name: str, columns: List[Column]):
        self.name = name
        self.columns = {col.name: col for col in columns}
        self.column_order = [col.name for col in columns]
        self.rows: List[Dict[str, Any]] = []
        self.primary_key_col = next((col for col in columns if col.primary_key), None)

    def insert(self, values: List[Any]) -> Tuple[bool, str]:
        if len(values) != len(self.column_order):
            return False, f"Expected {len(self.column_order)} values, got {len(values)}"

        row = {}
        for col_name, value in zip(self.column_order, values):
            col = self.columns[col_name]

            if not col.validate(value):
                return False, f"Invalid type for column {col_name}: {type(value).__name__}"

            if col.primary_key and value is None:
                return False, f"Primary key {col_name} cannot be null"

            if col.unique and value is not None:
                if any(r.get(col_name) == value for r in self.rows):
                    return False, f"Duplicate value for unique column {col_name}"

            row[col_name] = value

        self.rows.append(row)
        return True, "Row inserted successfully"

    def select(self, columns: Optional[List[str]] = None,
               where_condition: Optional[Dict] = None,
               order_by: Optional[str] = None,
               limit: Optional[int] = None) -> List[Dict]:

        if columns is None:
            columns = self.column_order

        result = self.rows

        if where_condition:
            result = self._filter_rows(result, where_condition)

        if order_by:
            reverse = order_by.startswith("-")
            col = order_by.lstrip("-")
            if col in self.columns:
                result = sorted(result, key=lambda r: r.get(col, None) or 0, reverse=reverse)

        if limit:
            result = result[:limit]

        return [{col: row.get(col) for col in columns if col in self.columns} for row in result]

    def update(self, where_condition: Dict, updates: Dict) -> Tuple[bool, int]:
        filtered = self._filter_rows(self.rows, where_condition)

        if not filtered:
            return True, 0

        for col_name, value in updates.items():
            if col_name not in self.columns:
                return False, 0

            col = self.columns[col_name]
            if not col.validate(value):
                return False, 0

        count = 0
        for row in self.rows:
            if row in filtered:
                for col_name, value in updates.items():
                    row[col_name] = value
                count += 1

        return True, count

    def delete(self, where_condition: Dict) -> Tuple[bool, int]:
        initial_count = len(self.rows)
        self.rows = [row for row in self.rows if row not in self._filter_rows(self.rows, where_condition)]
        return True, initial_count - len(self.rows)

    def join(self, other_table: 'Table', on: Tuple[str, str],
             join_type: str = "INNER") -> List[Dict]:
        my_col, other_col = on
        result = []

        for my_row in self.rows:
            for other_row in other_table.rows:
                if my_row.get(my_col) == other_row.get(other_col):
                    combined = {f"{self.name}_{k}": v for k, v in my_row.items()}
                    combined.update({f"{other_table.name}_{k}": v for k, v in other_row.items()})
                    result.append(combined)

        return result

    def _filter_rows(self, rows: List[Dict], condition: Dict) -> List[Dict]:
        if not condition:
            return rows

        col = condition.get("column")
        operator = condition.get("operator", "=")
        value = condition.get("value")

        if col not in self.columns:
            return rows

        filtered = []
        for row in rows:
            row_val = row.get(col)
            if self._compare(row_val, operator, value):
                filtered.append(row)

        return filtered

    def _compare(self, row_val: Any, operator: str, value: Any) -> bool:
        if operator == "=":
            return row_val == value
        elif operator == "!=":
            return row_val != value
        elif operator == ">":
            return row_val > value if row_val is not None else False
        elif operator == "<":
            return row_val < value if row_val is not None else False
        elif operator == ">=":
            return row_val >= value if row_val is not None else False
        elif operator == "<=":
            return row_val <= value if row_val is not None else False
        return True

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "columns": [self.columns[name].to_dict() for name in self.column_order],
            "rows": self.rows
        }


class Database:
    def __init__(self):
        self.tables: Dict[str, Table] = {}

    def create_table(self, name: str, columns: List[Column]) -> Tuple[bool, str]:
        if name in self.tables:
            return False, f"Table {name} already exists"

        self.tables[name] = Table(name, columns)
        return True, f"Table {name} created successfully"

    def drop_table(self, name: str) -> Tuple[bool, str]:
        if name not in self.tables:
            return False, f"Table {name} does not exist"

        del self.tables[name]
        return True, f"Table {name} dropped successfully"

    def get_table(self, name: str) -> Optional[Table]:
        return self.tables.get(name)

    def list_tables(self) -> List[str]:
        return list(self.tables.keys())

    def get_all_data(self) -> Dict[str, Dict]:
        return {name: table.to_dict() for name, table in self.tables.items()}


class DatabaseManager:
    """Manages multiple databases"""
    def __init__(self):
        self.databases: Dict[str, Database] = {}
        self.current_db: Optional[str] = None

    def create_database(self, name: str) -> Tuple[bool, str]:
        if name in self.databases:
            return False, f"Database {name} already exists"
        if not name or len(name) < 1:
            return False, "Database name cannot be empty"
        
        self.databases[name] = Database()
        return True, f"Database {name} created successfully"

    def drop_database(self, name: str) -> Tuple[bool, str]:
        if name not in self.databases:
            return False, f"Database {name} does not exist"
        
        del self.databases[name]
        if self.current_db == name:
            self.current_db = None
        return True, f"Database {name} dropped successfully"

    def use_database(self, name: str) -> Tuple[bool, str]:
        if name not in self.databases:
            return False, f"Database {name} does not exist"
        
        self.current_db = name
        return True, f"Using database {name}"

    def list_databases(self) -> List[str]:
        return list(self.databases.keys())

    def get_current_database(self) -> Optional[Database]:
        if self.current_db and self.current_db in self.databases:
            return self.databases[self.current_db]
        return None

    def get_database(self, name: str) -> Optional[Database]:
        return self.databases.get(name)

    def get_all_databases_data(self) -> Dict[str, Dict]:
        return {name: db.get_all_data() for name, db in self.databases.items()}

