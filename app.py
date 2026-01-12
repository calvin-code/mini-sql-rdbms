"""mini-sql-rdbms/app.py
Application entry point. Initializes the database manager, authentication manager,
and persistence layer. Starts both the Flask web server (port 5000) and the TCP
server (port 3306) for handling concurrent database connections.
"""

import threading
from rdbms import DatabaseManager, AuthManager, SQLParser, Persistence
from web import create_app
from server import start_tcp_server


def main():
    # Initialize database components
    db_manager = DatabaseManager()
    auth = AuthManager()
    parser = SQLParser()
    persistence = Persistence()
    
    # Load existing data
    persistence.load_databases(db_manager)
    users = persistence.load_users()
    auth.load_users(users)
    
    # Create default admin user if no users exist
    if not auth.user_exists("admin"):
        persistence.initialize_default_data(auth)
        persistence.save_users(auth.get_all_users())
        print("Created default admin user: admin / admin123")
    
    # Create default database if no databases exist
    if not db_manager.list_databases():
        db_manager.create_database("default")
        db_manager.use_database("default")
        persistence.save_databases(db_manager)
        print("Created default database")
    
    # Start TCP server in background thread
    # tcp_thread = threading.Thread(
    #     target=start_tcp_server,
    #     args=(db_manager, auth, persistence),
    #     kwargs={"host": "0.0.0.0", "port": 3306},
    #     daemon=True
    # )
    # tcp_thread.start()
    # print("TCP server started on 0.0.0.0:3306")
    
    # Create and start Flask web app
    flask_app = create_app(db_manager, auth, parser, persistence)
    
    print("Flask web app starting on http://localhost:5000")
    print("Open browser: http://localhost:5000")
    print("Login with: admin / admin123")
    
    try:
        flask_app.run(host="0.0.0.0", port=5000, debug=False)
    except KeyboardInterrupt:
        print("\nShutting down...")


if __name__ == "__main__":
    main()
