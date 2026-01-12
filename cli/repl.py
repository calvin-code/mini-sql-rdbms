"""mini-sql-rdbms/cli/repl.py
Command-line REPL client for the Mini-SQL RDBMS. Implements:
- CLIClient: Interactive shell for executing SQL and database commands
- Features: Socket connection, authentication, table formatting, command history
- Commands: SQL execution, HELP, LOGIN, LOGOUT, EXIT/QUIT
Connects to TCP server on port 3306 and provides formatted result output.
"""

import socket
import json
import sys
import argparse
from getpass import getpass


class CLIClient:
    def __init__(self, host: str = "localhost", port: int = 3306, 
                 username: str = "", password: str = ""):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.socket = None
        self.authenticated = False

    def connect(self) -> bool:
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            print(f"Connected to {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            return False

    def authenticate(self) -> bool:
        if not self.socket:
            print("Not connected to server")
            return False

        if not self.username:
            self.username = input("Username: ")

        if not self.password:
            self.password = getpass("Password: ")

        login_cmd = f"LOGIN {self.username} {self.password}"
        self.socket.sendall((login_cmd + "\n").encode())

        response = self._receive_response()
        if response and response.get("success"):
            self.authenticated = True
            print(response.get("message", "Logged in successfully"))
            return True
        else:
            print(f"Authentication failed: {response.get('message', 'Unknown error')}")
            return False

    def run_repl(self):
        if not self.authenticated:
            print("Not authenticated")
            return

        print("\nSQL REPL - Type 'exit' or 'quit' to close, 'help' for commands")
        print("=" * 60)

        while True:
            try:
                sql = input("\nsql> ").strip()

                if not sql:
                    continue

                if sql.lower() in ("exit", "quit"):
                    print("Goodbye!")
                    break

                if sql.lower() == "help":
                    print(self._get_help())
                    continue

                self.socket.sendall((sql + "\n").encode())
                response = self._receive_response()

                if response:
                    if response.get("success"):
                        if "columns" in response:
                            self._print_table(response.get("columns", []), 
                                             response.get("data", []))
                            print(f"\n{response.get('row_count', 0)} row(s)")
                        else:
                            print(response.get("message", "OK"))
                    else:
                        print(f"Error: {response.get('message', 'Unknown error')}")

            except KeyboardInterrupt:
                print("\nInterrupted")
                break
            except Exception as e:
                print(f"Error: {e}")

        self.close()

    def _receive_response(self) -> dict:
        try:
            data = self.socket.recv(4096).decode().strip()
            if not data:
                return None
            return json.loads(data)
        except:
            return None

    def _print_table(self, columns: list, rows: list):
        if not columns:
            return

        col_widths = [len(str(col)) for col in columns]

        for row in rows:
            for i, col in enumerate(columns):
                val_len = len(str(row.get(col, "NULL")))
                col_widths[i] = max(col_widths[i], val_len)

        header = " | ".join(str(col).ljust(col_widths[i]) for i, col in enumerate(columns))
        separator = "-" * len(header)

        print("\n" + header)
        print(separator)

        for row in rows:
            values = [str(row.get(col, "NULL")).ljust(col_widths[i]) 
                     for i, col in enumerate(columns)]
            print(" | ".join(values))

    def _get_help(self) -> str:
        return """
SQL Commands:
  CREATE TABLE name (id INT PRIMARY KEY, col TEXT);
  INSERT INTO name VALUES (1, 'value');
  SELECT * FROM name WHERE id = 1;
  UPDATE name SET col='new' WHERE id = 1;
  DELETE FROM name WHERE id = 1;
  DROP TABLE name;

Other Commands:
  HELP - Show this help
  LOGIN username password - Authenticate as different user
  LOGOUT - Logout
  EXIT/QUIT - Close connection
        """

    def close(self):
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


def main():
    parser = argparse.ArgumentParser(description="Mini-SQL RDBMS CLI Client")
    parser.add_argument("--host", default="localhost", help="Server host (default: localhost)")
    parser.add_argument("--port", type=int, default=3306, help="Server port (default: 3306)")
    parser.add_argument("--user", "-u", default="", help="Username")
    parser.add_argument("--password", "-p", default="", help="Password")

    args = parser.parse_args()

    client = CLIClient(args.host, args.port, args.user, args.password)

    if not client.connect():
        sys.exit(1)

    if not client.authenticate():
        sys.exit(1)

    client.run_repl()


if __name__ == "__main__":
    main()
