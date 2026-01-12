"""mini-sql-rdbms/server/__init__.py
Package initialization for the TCP server module. Exports:
- TCPServer: Multi-threaded TCP server class for handling database connections
- start_tcp_server(): Function to start the TCP server with database and auth components
Listens on port 3306 with MySQL-compatible protocol for direct socket connections.
"""

from server.server import TCPServer, start_tcp_server

__all__ = ["TCPServer", "start_tcp_server"]
