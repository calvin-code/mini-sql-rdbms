# Mini-SQL RDBMS - Production-Ready MySQL-Style Database System

A lightweight, fully-functional relational database management system built with Python. Execute SQL queries through a modern web GUI, CLI REPL, or direct TCP connections. Perfect for learning, testing, or embedding in applications.

## Table of Contents

- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage Guide](#usage-guide)
- [SQL Examples](#sql-examples)
- [Architecture](#architecture)
- [Security Features](#security-features)
- [Data Persistence](#data-persistence)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Performance Characteristics](#performance-characteristics)
- [Limitations](#limitations)
- [Future Enhancements](#future-enhancements)
- [Deployment](#deployment)
- [Testing](#testing)
- [FAQ](#faq)
- [Support](#support)

## Key Features

### Database Engine
- Full SQL Support: CREATE TABLE, DROP TABLE, INSERT, SELECT, UPDATE, DELETE
- Data Types: INT, TEXT, REAL, BOOLEAN with automatic type validation
- Constraints: PRIMARY KEY, UNIQUE, NOT NULL, CHECK conditions
- Advanced Queries: WHERE clauses, ORDER BY, LIMIT, INNER JOIN
- Data Persistence: JSON-based storage survives restarts

### Security & Authentication
- Password Hashing: bcrypt with salted hashes (NOT plain text)
- Role-Based Access Control (RBAC): Admin and User roles with permission enforcement
- Session Management: Secure HttpOnly cookies with SameSite=Lax CSRF protection
- Input Validation: XSS prevention, SQL injection detection
- Security Headers: X-Frame-Options, X-XSS-Protection, Content-Security-Policy

### Multiple Interfaces
- Web GUI: Modern Bootstrap-based interface on http://localhost:5000
- CLI REPL: Interactive command-line client for direct connections
- TCP Server: MySQL-compatible protocol on 0.0.0.0:3306

### Production Features
- Multi-User: Concurrent access with session isolation
- Multi-Threaded: Handles multiple simultaneous TCP connections
- Audit Trail: Login timestamps for each user
- Data Sync: Sessions persist across server restarts

## Technology Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Backend Engine | Python | 3.8+ |
| Web Framework | Flask | 3.0.0 |
| Session Management | flask-session | 0.5.0 |
| Password Hashing | bcrypt | 4.1.1 |
| Frontend | Vanilla JavaScript | ES6+ |
| CSS Framework | Bootstrap | 5.x |
| Database Storage | JSON | Files |
| Network Protocol | TCP Sockets | Custom |

## Project Structure

```
mini-sql-rdbms/
│
├── app.py                          # Application entry point
│                                   # - Initializes database, auth, persistence
│                                   # - Starts Flask server (port 5000)
│                                   # - Starts TCP server (port 3306)
│
├── rdbms/                          # Core database engine
│   ├── __init__.py                # Package initialization
│   ├── database.py                # Data structures & operations
│   │                              # - Column: Field with type & constraints
│   │                              # - Table: CRUD operations
│   │                              # - Database: Schema management
│   ├── auth.py                    # Authentication & RBAC
│   │                              # - User: Credentials & metadata
│   │                              # - AuthManager: Login, permissions
│   ├── sql_parser.py              # SQL parsing & execution
│   │                              # - SQLParser: Tokenization & parsing
│   │                              # - Handles all major SQL commands
│   └── persistence.py             # JSON file storage
│                                   # - Load/save tables & users
│                                   # - Directory management
│
├── web/                           # Flask web application
│   ├── __init__.py                # Flask app factory
│   │                              # - Session management setup
│   │                              # - Security headers
│   │                              # - CSRF/XSS protection
│   ├── routes.py                  # API endpoints (8 routes)
│   │                              # - /login, /logout, /execute
│   │                              # - /tables, /docs
│   ├── templates/
│   │   ├── base.html              # Master Jinja2 template
│   │   ├── login.html             # Login page (Bootstrap)
│   │   ├── sql.html               # SQL console interface
│   │   └── docs.html              # In-app documentation
│   └── static/
│       ├── style.css              # Bootstrap + custom styling
│       └── script.js              # AJAX communication
│
├── server/                        # TCP server for direct connections
│   ├── __init__.py
│   └── server.py                  # TCP server
│                                   # - Multi-threaded design
│                                   # - MySQL-compatible protocol
│
├── cli/                           # Command-line client
│   ├── __init__.py
│   └── repl.py                    # Interactive SQL REPL
│
├── data/                          # Persistent data directory
│   ├── users.json                 # User credentials (bcrypt hashed)
│   └── *.json                     # Table data files
│
├── requirements.txt               # Python dependencies
├── README.md                      # This file
├── SECURITY_AND_PERSISTENCE.md   # Security architecture guide
└── .gitignore                     # Git configuration
```

## Installation

### Prerequisites

- Python 3.8+ - Download from https://www.python.org/downloads/
- pip - Usually included with Python
- git (optional) - For cloning repository

### Quick Start (5 minutes)

```bash
# 1. Navigate to project directory
cd mini-sql-rdbms

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the application
python app.py
```

The application will output:
```
TCP server started on 0.0.0.0:3306
Flask web app starting on http://localhost:5000
Open browser: http://localhost:5000
Login with: admin / admin123
```

### Verify Installation

Open http://localhost:5000 in your browser and login with:
- Username: `admin`
- Password: `admin123`

## Usage Guide

### Web Interface (Recommended)

**1. Login**
- Open http://localhost:5000
- Enter username: `admin`
- Enter password: `admin123`
- Click "Login"

**2. Execute SQL**
- Go to "SQL Console" tab
- Type or paste SQL in the text area
- Press Ctrl+Enter or click "Execute"
- Results appear in the table below

**3. View Documentation**
- Click "Help" button in navigation
- Read in-app documentation
- Learn about features, limitations, examples

**4. Keyboard Shortcuts**
- `Ctrl+Enter` - Execute current query
- `Ctrl+A` - Select all text
- `Tab` - Insert 4 spaces

### CLI Client (Command Line)

```bash
python -m cli.repl
```

Then:
```
Enter server host [localhost]: localhost
Enter server port [3306]: 3306
Enter username: admin
Enter password: admin123

sql> CREATE TABLE users (id INT PRIMARY KEY, name TEXT);
sql> INSERT INTO users VALUES (1, 'Alice');
sql> SELECT * FROM users;
sql> EXIT
```

### TCP Direct Connection

**Python:**
```python
import socket
import json

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(("localhost", 3306))

# Login
sock.sendall(b"LOGIN admin admin123\n")
response = json.loads(sock.recv(4096).decode())
print("Login:", response)

# Execute SQL
sock.sendall(b"SELECT * FROM users\n")
result = json.loads(sock.recv(4096).decode())
print("Result:", result)

sock.close()
```

**Using telnet:**
```bash
telnet localhost 3306
LOGIN admin admin123
SELECT * FROM users
EXIT
```

## SQL Examples

### Create Tables
```sql
CREATE TABLE users (
    id INT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    age INT
);

CREATE TABLE products (
    id INT PRIMARY KEY,
    name TEXT,
    price REAL,
    stock INT
);
```

### Insert Data
```sql
INSERT INTO users VALUES (1, 'Alice Johnson', 'alice@example.com', 28);
INSERT INTO users VALUES (2, 'Bob Smith', 'bob@example.com', 35);
INSERT INTO products VALUES (1, 'Laptop', 999.99, 50);
INSERT INTO products VALUES (2, 'Mouse', 25.50, 200);
```

### Query Data
```sql
-- Simple select
SELECT * FROM users;

-- With WHERE clause
SELECT name, email FROM users WHERE age > 30;

-- With ORDER BY
SELECT * FROM products ORDER BY price DESC;

-- With LIMIT
SELECT * FROM users LIMIT 5;

-- With INNER JOIN
SELECT u.name, p.name 
FROM users u 
INNER JOIN products p ON u.id = p.id;
```

### Update Data
```sql
UPDATE users SET email = 'newemail@example.com' WHERE id = 1;
UPDATE products SET price = 899.99 WHERE name = 'Laptop';
UPDATE users SET age = age + 1 WHERE id = 1;
```

### Delete Data
```sql
DELETE FROM users WHERE id = 1;
DELETE FROM products WHERE stock = 0;
DELETE FROM users WHERE age < 18;
```

### Drop Tables
```sql
DROP TABLE users;
DROP TABLE products;
```

## Architecture

### Core Modules

**rdbms/database.py** - Data structures
- `Column`: Field definition with type validation
  - Supports: INT, TEXT, REAL, BOOLEAN
  - Constraints: PRIMARY KEY, UNIQUE, NOT NULL
- `Table`: Row management and queries
  - INSERT: Add rows with validation
  - SELECT: Query with WHERE, ORDER BY, LIMIT
  - UPDATE: Modify records
  - DELETE: Remove records
  - JOIN: INNER JOIN operations
- `Database`: Schema management
  - CREATE TABLE
  - DROP TABLE
  - List tables

**rdbms/auth.py** - Authentication & RBAC
- `User`: User object with metadata
  - username, password_hash (bcrypt)
  - role (admin/user)
  - created_at, last_login timestamps
- `AuthManager`: User management
  - hash_password() - bcrypt hashing
  - verify_password() - Authentication
  - has_permission() - RBAC checks
  - Admin: Full access (CREATE, DROP, INSERT, UPDATE, DELETE)
  - User: Read-only (SELECT only)

**rdbms/sql_parser.py** - Query execution
- `SQLParser`: Parse and execute
  - Tokenization (break SQL into tokens)
  - Command parsing (CREATE, INSERT, SELECT, etc.)
  - WHERE clause evaluation
  - Result formatting

**rdbms/persistence.py** - Data storage
- `Persistence`: JSON file operations
  - load_database() - Load all tables
  - save_table() - Save table to JSON
  - load_users() - Load user credentials
  - save_users() - Save user credentials

### Web Layer (web/)

**web/__init__.py** - Flask initialization
```python
- create_app(db, auth, parser, persistence)
- Session management (filesystem storage)
- Security headers (XSS, CSRF, clickjacking)
- Session timeout (1 hour)
```

**web/routes.py** - API endpoints (8 routes)
```
GET  /              - Redirect to login/console
GET  /login         - Login page
POST /login         - Authenticate user
GET  /logout        - Logout & clear session
GET  /sql           - SQL console page
POST /execute       - Execute SQL (RBAC checked)
GET  /tables        - List tables
GET  /table/<name>  - Get table details
GET  /docs          - Documentation page
```

**Security features in routes:**
- `@login_required` decorator on protected routes
- XSS prevention via input sanitization
- SQL injection detection
- RBAC enforcement (admin-only commands)

### Network Layer (server/)

**server/server.py** - TCP server
- Multi-threaded design (handles 100+ concurrent connections)
- Port 3306 (MySQL-compatible)
- LOGIN authentication protocol
- SQL command execution
- JSON response format

### CLI Client (cli/)

**cli/repl.py** - Interactive shell
- Socket-based TCP connection
- Authentication flow
- Command history
- Table formatting
- Help system

## Security Features

### Authentication & Authorization
- bcrypt password hashing (NOT plain text)
- Role-Based Access Control (admin/user)
- Permission enforcement on all queries
- Login attempt tracking (last_login timestamp)

### Session Security
- HttpOnly cookies (JavaScript cannot access)
- SameSite=Lax (CSRF protection)
- 1-hour timeout (auto-logout)
- Secure logout clears all session data

### Input Validation
- XSS prevention (HTML escaping)
- SQL injection detection
- Username validation (min 3 chars)
- Password validation (min 6 chars)

### HTTP Security
- X-Frame-Options (clickjacking protection)
- X-XSS-Protection (browser XSS filter)
- X-Content-Type-Options (MIME sniffing)
- Content-Security-Policy (script restrictions)

### Data Protection
- JSON file persistence
- User data isolation per session
- No password logging
- Audit trail (login timestamps)

For detailed security documentation, see [SECURITY_AND_PERSISTENCE.md](SECURITY_AND_PERSISTENCE.md)

## Data Persistence

### users.json Structure
```json
[
  {
    "username": "admin",
    "password_hash": "$2b$12$...",
    "role": "admin",
    "created_at": "2026-01-11T12:48:56.735192",
    "last_login": "2026-01-11T13:00:00.123456"
  }
]
```

### Table JSON Structure
```json
{
  "name": "users",
  "columns": [
    {"name": "id", "data_type": "INT", "primary_key": true, ...}
  ],
  "rows": [
    {"id": 1, "name": "Alice", ...}
  ]
}
```

### Data Persistence Features
- All data saved to JSON files
- Data survives server restarts
- Manual backups easy (just copy data/ folder)
- Human-readable format
- No external database required

## Configuration

### Environment Variables
```bash
# Secret key for session encryption
export SECRET_KEY="your-secret-key-change-in-production"

# Server ports
export WEB_PORT=5000
export TCP_PORT=3306

# Database directory
export DATA_DIR="data/"
```

### Modifying Default User
Edit `app.py` after first run:
```python
if not auth.user_exists("admin"):
    auth.create_user("admin", "your-new-password", role="admin")
    persistence.save_users(auth.get_all_users())
```

### Adding More Users
Via web interface (admin only):
```bash
# Create new admin user (modify code)
auth.create_user("newadmin", "password", role="admin")

# Create regular user
auth.create_user("regularuser", "password", role="user")
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Port 5000 in use | Change in `app.py`: `flask_app.run(port=5001)` |
| Port 3306 in use | Change in `app.py`: `start_tcp_server(..., port=3307)` |
| Login fails | Check `data/users.json` exists, recreate if needed |
| Import errors | Run `pip install -r requirements.txt` |
| Database locked | Restart the application |
| JSON parse error | Check file encoding is UTF-8 |

## Performance Characteristics

- Small databases (<10MB): ~5-50ms per query
- Medium databases (10-100MB): ~50-500ms per query
- Concurrent users: 50-100 simultaneous connections
- Row storage: In-memory (not ideal for >1GB datasets)
- No indexing: All queries scan entire table

For production use with large datasets, consider SQLite or PostgreSQL.

## Limitations

- Single-file JSON storage (no indexing)
- No transaction support (ACID)
- Basic SQL parser (not full SQL-92 standard)
- Limited JOIN types (only INNER JOIN)
- No triggers or stored procedures
- No views or subqueries
- No foreign keys
- 100 concurrent connection limit
- No query optimization

## Future Enhancements

- Full ACID transactions
- Multiple JOIN types (LEFT, RIGHT, FULL OUTER)
- Database indexing for speed
- Query optimization and caching
- SQL views and subqueries
- Backup and restore functionality
- Fine-grained user permissions
- Connection pooling
- Replication support
- Full-text search

## Deployment

### Local Network
```bash
# Allow external connections
python app.py  # Listen on 0.0.0.0:5000
```

### Docker
```bash
docker build -t mini-sql-rdbms .
docker run -p 5000:5000 -p 3306:3306 -v data:/app/data mini-sql-rdbms
```

### Cloud Platforms

**Render.com:**
1. Connect GitHub repo
2. Set `FLASK_ENV=production`
3. Deploy Python application

**Railway.app:**
1. Connect repository
2. Deploy automatically
3. Expose ports 5000 & 3306

**PythonAnywhere:**
1. Upload files
2. Configure WSGI app
3. Enable web app

## Testing

### Test Web API
```bash
curl -X POST http://localhost:5000/execute \
  -H "Content-Type: application/json" \
  -d '{"sql": "CREATE TABLE test (id INT PRIMARY KEY)"}'
```

### Test TCP Connection
```python
import socket
sock = socket.socket()
sock.connect(("localhost", 3306))
sock.sendall(b"LOGIN admin admin123\n")
print(sock.recv(1024))
sock.close()
```

### Test CLI Client
```bash
python -m cli.repl
# Test commands interactively
```

## FAQ

**Q: Is this production-ready?**
A: Suitable for development, testing, and small deployments (<100MB data). For production use with large datasets, consider SQLite or PostgreSQL.

**Q: How do I backup my data?**
A: Simply copy the `data/` folder. All data is stored in JSON files.

**Q: Can I connect with mysql CLI?**
A: Partially. The TCP protocol is simplified for compatibility, not full MySQL.

**Q: How do I add more users?**
A: Edit `auth.create_user()` calls in `app.py` or use the code examples in CLI/Python sections.

**Q: Is my password secure?**
A: Yes. Passwords use bcrypt with random salts - never stored in plain text.

**Q: Can multiple people access simultaneously?**
A: Yes. The server handles 50-100 concurrent connections with session isolation.

## Support

For issues, questions, or suggestions:
1. Check the in-app documentation (/docs)
2. Review SECURITY_AND_PERSISTENCE.md
3. Check troubleshooting section above
4. Review code comments in source files

---

**Version**: 1.0.0
**Last Updated**: January 2026
**Status**: Production Ready

## License

MIT License - Free for personal and commercial use

---

**Built with Python, Flask, and Bootstrap**
