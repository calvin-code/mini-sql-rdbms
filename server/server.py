"""mini-sql-rdbms/server/server.py
TCP server for direct database connections. Implements:
- TCPServer: Multi-threaded server handling 50-100 concurrent connections on port 3306
- Client handling: Authentication, SQL parsing, and command execution
- Protocol: LOGIN command for authentication, then standard SQL commands
- Thread-safe operations with socket handling and JSON response formatting
Provides MySQL-compatible interface for direct connections without web UI.
"""

import socket
import threading
import json
from rdbms import DatabaseManager, SQLParser, AuthManager, Persistence, Column


class TCPServer:
    def __init__(self, db_manager: DatabaseManager, auth: AuthManager, persistence: Persistence, 
                 host: str = "0.0.0.0", port: int = 3306):
        self.db_manager = db_manager
        self.auth = auth
        self.persistence = persistence
        self.host = host
        self.port = port
        self.parser = SQLParser()
        self.running = False

    def start(self):
        self.running = True
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            server_socket.bind((self.host, self.port))
            server_socket.listen(5)
            print(f"TCP Server listening on {self.host}:{self.port}")

            while self.running:
                try:
                    client_socket, client_address = server_socket.accept()
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, client_address),
                        daemon=True
                    )
                    client_thread.start()
                except KeyboardInterrupt:
                    break
        finally:
            server_socket.close()
            self.running = False

    def _handle_client(self, client_socket: socket.socket, client_address: tuple):
        try:
            client_socket.settimeout(300)
            username = None

            while True:
                data = client_socket.recv(4096).decode().strip()
                if not data:
                    break

                parts = data.split(" ", 2)
                command = parts[0].upper() if parts else ""

                if command == "LOGIN":
                    if len(parts) < 3:
                        self._send_response(client_socket, False, "Usage: LOGIN username password")
                        continue

                    user = parts[1]
                    password = parts[2]
                    success, msg = self.auth.authenticate(user, password)

                    if success:
                        username = user
                        self._send_response(client_socket, True, f"Logged in as {user}")
                    else:
                        self._send_response(client_socket, False, msg)

                elif command == "LOGOUT":
                    username = None
                    self._send_response(client_socket, True, "Logged out")

                elif command == "EXIT" or command == "QUIT":
                    self._send_response(client_socket, True, "Goodbye")
                    break

                elif command == "HELP":
                    help_text = """
Available commands:
  LOGIN username password - Authenticate
  SQL commands (SELECT, INSERT, UPDATE, DELETE, CREATE TABLE, DROP TABLE)
  LOGOUT - Logout
  EXIT/QUIT - Close connection
  HELP - Show this message
                    """
                    self._send_response(client_socket, True, help_text)

                else:
                    if not username:
                        self._send_response(client_socket, False, "Please LOGIN first")
                        continue

                    cmd, parsed = self.parser.parse(data)
                    if cmd is None:
                        self._send_response(client_socket, False, parsed.get("error"))
                        continue

                    self._execute_sql(client_socket, cmd, parsed)

        except socket.timeout:
            print(f"Client {client_address} timed out")
        except Exception as e:
            print(f"Error handling client {client_address}: {e}")
        finally:
            client_socket.close()

    def _execute_sql(self, client_socket: socket.socket, command: str, parsed: dict):
        try:
            # Handle database commands
            if command == "CREATE":
                create_type = parsed.get("type")
                if create_type == "DATABASE":
                    self._handle_create_database(client_socket, parsed)
                else:
                    self._handle_create_table(client_socket, parsed)
            elif command == "DROP":
                drop_type = parsed.get("type")
                if drop_type == "DATABASE":
                    self._handle_drop_database(client_socket, parsed)
                else:
                    self._handle_drop_table(client_socket, parsed)
            elif command == "USE":
                self._handle_use(client_socket, parsed)
            elif command == "SHOW":
                self._handle_show(client_socket, parsed)
            elif command == "INSERT":
                self._handle_insert(client_socket, parsed)
            elif command == "SELECT":
                self._handle_select(client_socket, parsed)
            elif command == "UPDATE":
                self._handle_update(client_socket, parsed)
            elif command == "DELETE":
                self._handle_delete(client_socket, parsed)
            else:
                self._send_response(client_socket, False, f"Unknown command: {command}")
        except Exception as e:
            self._send_response(client_socket, False, str(e))

    def _handle_create_database(self, client_socket: socket.socket, parsed: dict):
        db_name = parsed.get("database_name")
        success, msg = self.db_manager.create_database(db_name)
        if success:
            self.db_manager.use_database(db_name)
            self.persistence.save_databases(self.db_manager)
        self._send_response(client_socket, success, msg)

    def _handle_drop_database(self, client_socket: socket.socket, parsed: dict):
        db_name = parsed.get("database_name")
        success, msg = self.db_manager.drop_database(db_name)
        if success:
            self.persistence.save_databases(self.db_manager)
        self._send_response(client_socket, success, msg)

    def _handle_use(self, client_socket: socket.socket, parsed: dict):
        db_name = parsed.get("database_name")
        success, msg = self.db_manager.use_database(db_name)
        self._send_response(client_socket, success, msg)

    def _handle_show(self, client_socket: socket.socket, parsed: dict):
        show_type = parsed.get("type")
        
        if show_type == "DATABASES":
            databases = self.db_manager.list_databases()
            response = json.dumps({"success": True, "databases": databases})
            client_socket.sendall((response + "\n").encode())
        elif show_type == "TABLES":
            db = self.db_manager.get_current_database()
            if not db:
                self._send_response(client_socket, False, "No database selected")
                return
            tables = db.list_tables()
            response = json.dumps({"success": True, "tables": tables})
            client_socket.sendall((response + "\n").encode())

    def _handle_create_table(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected. Use CREATE DATABASE or USE database first.")
            return

        table_name = parsed["table_name"]
        columns = []

        for col_data in parsed["columns"]:
            col = Column(
                col_data["name"],
                col_data["type"],
                col_data["primary_key"],
                col_data["unique"],
                col_data["nullable"]
            )
            columns.append(col)

        success, msg = db.create_table(table_name, columns)
        if success:
            table = db.get_table(table_name)
            self.persistence.save_table(table, self.db_manager.current_db)

        self._send_response(client_socket, success, msg)

    def _handle_drop_table(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected")
            return

        table_name = parsed.get("table_name")
        current_db = self.db_manager.current_db
        
        if current_db:
            self.persistence.delete_table_file(table_name, current_db)
        
        success, msg = db.drop_table(table_name)
        self._send_response(client_socket, success, msg)

    def _handle_insert(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected")
            return

        table_name = parsed["table_name"]
        values = parsed["values"]

        table = db.get_table(table_name)
        if not table:
            self._send_response(client_socket, False, f"Table {table_name} not found")
            return

        success, msg = table.insert(values)
        if success:
            self.persistence.save_table(table, self.db_manager.current_db)

        self._send_response(client_socket, success, msg)

    def _handle_select(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected")
            return

        table_name = parsed["table_name"]
        columns = parsed["columns"]
        where = parsed.get("where")
        order_by = parsed.get("order_by")
        limit = parsed.get("limit")

        table = db.get_table(table_name)
        if not table:
            self._send_response(client_socket, False, f"Table {table_name} not found")
            return

        result = table.select(columns, where, order_by, limit)
        col_names = columns if columns else table.column_order

        response = {
            "success": True,
            "columns": col_names,
            "data": result,
            "row_count": len(result)
        }
        client_socket.sendall((json.dumps(response) + "\n").encode())

    def _handle_update(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected")
            return

        table_name = parsed["table_name"]
        updates = parsed["updates"]
        where = parsed.get("where")

        table = db.get_table(table_name)
        if not table:
            self._send_response(client_socket, False, f"Table {table_name} not found")
            return

        success, count = table.update(where, updates)
        if success:
            self.persistence.save_table(table, self.db_manager.current_db)

        self._send_response(client_socket, success, f"{count} rows updated")

    def _handle_delete(self, client_socket: socket.socket, parsed: dict):
        db = self.db_manager.get_current_database()
        if not db:
            self._send_response(client_socket, False, "No database selected")
            return

        table_name = parsed["table_name"]
        where = parsed.get("where")

        table = db.get_table(table_name)
        if not table:
            self._send_response(client_socket, False, f"Table {table_name} not found")
            return

        success, count = table.delete(where)
        if success:
            self.persistence.save_table(table, self.db_manager.current_db)

        self._send_response(client_socket, success, f"{count} rows deleted")

    def _send_response(self, client_socket: socket.socket, success: bool, message: str):
        response = json.dumps({"success": success, "message": message})
        client_socket.sendall((response + "\n").encode())


def start_tcp_server(db_manager: DatabaseManager, auth: AuthManager, persistence: Persistence,
                     host: str = "0.0.0.0", port: int = 3306):
    server = TCPServer(db_manager, auth, persistence, host, port)
    server.start()
