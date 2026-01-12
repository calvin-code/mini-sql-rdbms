"""mini-sql-rdbms/cli/__init__.py
Package initialization for the command-line interface module. Exports:
- CLIClient: Interactive REPL client for connecting to the TCP server
Provides a command-line interface for executing SQL and database operations.
"""

from cli.repl import CLIClient

__all__ = ["CLIClient"]
