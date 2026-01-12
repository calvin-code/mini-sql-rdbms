"""mini-sql-rdbms/rdbms/__init__.py
Package initialization for the core database engine. Exports all public classes:
Database (schema management), Table (row operations), Column (field definition),
DatabaseManager (multi-database support), AuthManager (user authentication and RBAC), 
User (user credentials), SQLParser (query parsing and execution), and Persistence 
(JSON file storage).
"""

from rdbms.database import Database, Table, Column, DatabaseManager
from rdbms.auth import AuthManager, User
from rdbms.sql_parser import SQLParser
from rdbms.persistence import Persistence

__all__ = [
    "Database",
    "Table",
    "Column",
    "DatabaseManager",
    "AuthManager",
    "User",
    "SQLParser",
    "Persistence"
]
