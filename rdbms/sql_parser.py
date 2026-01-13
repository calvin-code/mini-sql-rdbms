"""mini-sql-rdbms/rdbms/sql_parser.py
SQL parser and query execution engine. Implements:
- SQLParser: Tokenizes and parses SQL statements into command structures
Supports commands: CREATE TABLE, INSERT INTO, SELECT, UPDATE, DELETE, DROP TABLE
Handles WHERE clauses, ORDER BY, LIMIT, and INNER JOIN operations.
Provides structured output for query execution by other components.
"""

from typing import Dict, List, Optional, Tuple
from rdbms.database import Column


class SQLParser:
    def __init__(self):
        self.sql = ""
        self.tokens = []
        self.pos = 0

    def parse(self, sql: str) -> Tuple[str, Dict]:
        self.sql = sql.strip()
        self.tokens = self._tokenize(self.sql)
        self.pos = 0

        if not self.tokens:
            return None, {"error": "Empty SQL statement"}

        command = self.tokens[0].upper()

        if command == "CREATE":
            return self._parse_create()
        elif command == "INSERT":
            return self._parse_insert()
        elif command == "SELECT":
            return self._parse_select()
        elif command == "UPDATE":
            return self._parse_update()
        elif command == "DELETE":
            return self._parse_delete()
        elif command == "DROP":
            return self._parse_drop()
        elif command == "USE":
            return self._parse_use()
        elif command == "SHOW":
            return self._parse_show()
        elif command == "DESCRIBE":
            return self._parse_describe()
        elif command == "DESC":
            return self._parse_describe()
        else:
            return None, {"error": f"Unknown command: {command}"}

    def _tokenize(self, sql: str) -> List[str]:
        tokens = []
        current = ""
        in_quotes = False
        quote_char = None

        for char in sql:
            if char in ("'", '"') and not in_quotes:
                in_quotes = True
                quote_char = char
                current += char
            elif char == quote_char and in_quotes:
                in_quotes = False
                current += char
            elif char in (" ", "\t", "\n", ",", "(", ")", ";") and not in_quotes:
                if current:
                    tokens.append(current)
                    current = ""
                if char in ("(", ",", ")"):
                    tokens.append(char)
            else:
                current += char

        if current:
            tokens.append(current)

        return tokens

    def _peek(self, offset: int = 0) -> Optional[str]:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else None

    def _consume(self) -> Optional[str]:
        token = self._peek()
        self.pos += 1
        return token

    def _expect(self, expected: str) -> bool:
        if self._peek() and self._peek().upper() == expected.upper():
            self._consume()
            return True
        return False

    def _parse_create(self) -> Tuple[str, Dict]:
        self._consume()

        next_keyword = self._peek()
        if not next_keyword:
            return None, {"error": "Expected DATABASE or TABLE after CREATE"}
        
        if next_keyword.upper() == "DATABASE":
            self._consume()
            db_name = self._consume()
            if not db_name:
                return None, {"error": "Expected database name after CREATE DATABASE"}
            return "CREATE", {"type": "DATABASE", "database_name": db_name}
        
        elif next_keyword.upper() == "TABLE":
            self._consume()
            table_name = self._consume()
            if not table_name or self._peek() != "(":
                return None, {"error": "Invalid CREATE TABLE syntax"}

            self._consume()

            columns = []
            while self._peek() != ")":
                col_name = self._consume()
                col_type = self._consume()

                primary_key = False
                unique = False
                nullable = True

                while self._peek() and self._peek() != "," and self._peek() != ")":
                    keyword = self._peek().upper()
                    if keyword == "PRIMARY":
                        self._consume()
                        if self._expect("KEY"):
                            primary_key = True
                    elif keyword == "UNIQUE":
                        self._consume()
                        unique = True
                    elif keyword == "NOT":
                        self._consume()
                        if self._expect("NULL"):
                            nullable = False
                    else:
                        break

                columns.append({
                    "name": col_name,
                    "type": col_type,
                    "primary_key": primary_key,
                    "unique": unique,
                    "nullable": nullable
                })

                if self._peek() == ",":
                    self._consume()

            self._expect(")")

            return "CREATE", {
                "type": "TABLE",
                "table_name": table_name,
                "columns": columns
            }
        else:
            return None, {"error": f"Invalid CREATE command: {next_keyword}"}

    def _parse_insert(self) -> Tuple[str, Dict]:
        self._consume()

        if not self._expect("INTO"):
            return None, {"error": "Expected INTO after INSERT"}

        table_name = self._consume()

        if not self._expect("VALUES"):
            return None, {"error": "Expected VALUES in INSERT"}

        if self._peek() != "(":
            return None, {"error": "Expected ( after VALUES"}

        self._consume()

        values = []
        while self._peek() != ")":
            val = self._consume()
            if val.startswith("'") or val.startswith('"'):
                val = val.strip("'\"")
            elif val.upper() in ("TRUE", "FALSE"):
                val = val.upper() == "TRUE"
            elif val.upper() == "NULL":
                val = None
            else:
                try:
                    val = int(val)
                except:
                    try:
                        val = float(val)
                    except:
                        pass

            values.append(val)

            if self._peek() == ",":
                self._consume()

        self._expect(")")

        return "INSERT", {
            "table_name": table_name,
            "values": values
        }

    def _parse_select(self) -> Tuple[str, Dict]:
        self._consume()

        columns = []
        if self._peek() == "*":
            self._consume()
            columns = None
        else:
            while self._peek() and self._peek().upper() not in ("FROM", "WHERE", "ORDER", "LIMIT"):
                col = self._consume()
                columns.append(col)
                if self._peek() == ",":
                    self._consume()

        if not self._expect("FROM"):
            return None, {"error": "Expected FROM in SELECT"}

        table_name = self._consume()
        
        # Parse JOIN if present
        join_clause = None
        if self._peek() and self._peek().upper() in ("JOIN", "INNER", "LEFT", "RIGHT", "CROSS"):
            join_clause = self._parse_join()

        where_condition = None
        if self._peek() and self._peek().upper() == "WHERE":
            self._consume()
            where_condition = self._parse_where()

        order_by = None
        if self._peek() and self._peek().upper() == "ORDER":
            self._consume()
            if self._expect("BY"):
                order_by = self._consume()

        limit = None
        if self._peek() and self._peek().upper() == "LIMIT":
            self._consume()
            limit = int(self._consume())

        return "SELECT", {
            "columns": columns,
            "table_name": table_name,
            "join": join_clause,
            "where": where_condition,
            "order_by": order_by,
            "limit": limit
        }

    def _parse_update(self) -> Tuple[str, Dict]:
        self._consume()

        table_name = self._consume()

        if not self._expect("SET"):
            return None, {"error": "Expected SET in UPDATE"}

        updates = {}
        while self._peek() and self._peek().upper() != "WHERE":
            col = self._consume()
            if not self._expect("="):
                return None, {"error": f"Expected = after {col}"}

            val = self._consume()
            if val.startswith("'") or val.startswith('"'):
                val = val.strip("'\"")
            else:
                try:
                    val = int(val)
                except:
                    try:
                        val = float(val)
                    except:
                        pass

            updates[col] = val

            if self._peek() == ",":
                self._consume()

        where_condition = None
        if self._peek() and self._peek().upper() == "WHERE":
            self._consume()
            where_condition = self._parse_where()

        return "UPDATE", {
            "table_name": table_name,
            "updates": updates,
            "where": where_condition
        }

    def _parse_delete(self) -> Tuple[str, Dict]:
        self._consume()

        if not self._expect("FROM"):
            return None, {"error": "Expected FROM in DELETE"}

        table_name = self._consume()

        where_condition = None
        if self._peek() and self._peek().upper() == "WHERE":
            self._consume()
            where_condition = self._parse_where()

        return "DELETE", {
            "table_name": table_name,
            "where": where_condition
        }

    def _parse_drop(self) -> Tuple[str, Dict]:
        self._consume()

        next_keyword = self._peek()
        if not next_keyword:
            return None, {"error": "Expected DATABASE or TABLE after DROP"}
        
        if next_keyword.upper() == "DATABASE":
            self._consume()
            db_name = self._consume()
            if not db_name:
                return None, {"error": "Expected database name after DROP DATABASE"}
            return "DROP", {"type": "DATABASE", "database_name": db_name}
        
        elif next_keyword.upper() == "TABLE":
            self._consume()
            table_name = self._consume()
            if not table_name:
                return None, {"error": "Expected table name after DROP TABLE"}
            return "DROP", {"type": "TABLE", "table_name": table_name}
        
        else:
            return None, {"error": f"Invalid DROP command: {next_keyword}"}

    def _parse_where(self) -> Dict:
        col = self._consume()
        operator = self._consume()

        val = self._consume()
        if val.startswith("'") or val.startswith('"'):
            val = val.strip("'\"")
        else:
            try:
                val = int(val)
            except:
                try:
                    val = float(val)
                except:
                    pass

        return {
            "column": col,
            "operator": operator,
            "value": val
        }
    def _parse_use(self) -> Tuple[str, Dict]:
        self._consume()  # consume USE
        
        db_name = self._consume()
        if not db_name:
            return None, {"error": "Expected database name after USE"}
        
        return "USE", {"database_name": db_name}

    def _parse_show(self) -> Tuple[str, Dict]:
        self._consume()  # consume SHOW
        
        what = self._peek()
        if not what:
            return None, {"error": "Expected DATABASES or TABLES after SHOW"}
        
        what_upper = what.upper()
        if what_upper == "DATABASES":
            self._consume()
            return "SHOW", {"type": "DATABASES"}
        elif what_upper == "TABLES":
            self._consume()
            return "SHOW", {"type": "TABLES"}
        else:
            return None, {"error": f"Invalid SHOW command: {what}"}

    def _parse_describe(self) -> Tuple[str, Dict]:
        """Parse DESCRIBE table_name or DESC table_name - shows table structure"""
        self._consume()  # consume DESCRIBE or DESC
        
        table_name = self._consume()
        if not table_name:
            return None, {"error": "Expected table name after DESCRIBE"}
        
        return "DESCRIBE", {"table_name": table_name}

    def _parse_join(self) -> Dict:
        """Parse JOIN clause: [INNER|LEFT|RIGHT|CROSS] JOIN table ON condition"""
        join_type = "INNER"
        
        if self._peek() and self._peek().upper() in ("INNER", "LEFT", "RIGHT", "CROSS"):
            join_type = self._consume().upper()
        
        if not self._expect("JOIN"):
            return None
        
        other_table = self._consume()
        if not other_table:
            return None
        
        if not self._expect("ON"):
            return None
        
        # Parse ON condition: table1.col = table2.col
        left_col = self._consume()  # could be table.col or col
        if not self._expect("="):
            return None
        right_col = self._consume()  # could be table.col or col
        
        return {
            "type": join_type,
            "table": other_table,
            "on_left": left_col,
            "on_right": right_col
        }