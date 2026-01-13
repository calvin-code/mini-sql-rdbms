from flask import render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import re
from datetime import datetime, timedelta

# Track login attempts for rate limiting
_login_attempts = {}

def sanitize_input(user_input):
    """Remove potentially dangerous characters"""
    return re.sub(r'[^\w\s]', '', user_input)

def prevent_sql_injection(sql):
    """Basic SQL injection prevention - very relaxed for admin use"""
    # Only block obvious multi-statement attacks with semicolons at the end
    # Allow DROP, DELETE, CREATE as these are legitimate admin commands
    dangerous_patterns = [
        r";\s*\w+",  # Multiple statements (semicolon followed by more SQL)
        r"--\s*\w+",  # SQL comments with code after
    ]
    for pattern in dangerous_patterns:
        if re.search(pattern, sql, re.IGNORECASE):
            return False
    return True


def log_audit_event(username, action, details, success=True):
    """Log security audit events for compliance and monitoring"""
    timestamp = datetime.now().isoformat()
    status = "SUCCESS" if success else "FAILURE"
    # This could be extended to write to actual audit logs
    print(f"[AUDIT] {timestamp} | User: {username} | Action: {action} | Status: {status} | Details: {details}")

def login_required(f):
    """Decorator to require user authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(auth_manager):
    """Decorator to require admin role for endpoint access"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "username" not in session:
                return redirect(url_for("login"))
            
            username = session.get("username")
            user_role = auth_manager.get_user_role(username)
            
            if user_role != "admin":
                if request.is_json:
                    return jsonify({"success": False, "error": "Admin access required"}), 403
                return redirect(url_for("login"))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def register_routes(app, db_manager, auth, parser, persistence):
    """Register Flask routes"""

    @app.route("/")
    def index():
        if "username" in session:
            return redirect(url_for("sql_console"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            
            # Rate limiting: prevent brute force attacks
            client_ip = request.remote_addr
            now = datetime.now()
            
            if client_ip in _login_attempts:
                attempts, last_attempt = _login_attempts[client_ip]
                # Reset after 15 minutes
                if now - last_attempt > timedelta(minutes=15):
                    _login_attempts[client_ip] = (0, now)
                elif attempts >= 5:
                    return render_template("login.html", error="Too many login attempts. Please try again in 15 minutes.")
                else:
                    _login_attempts[client_ip] = (attempts + 1, now)
            else:
                _login_attempts[client_ip] = (1, now)

            if not username or not password:
                return render_template("login.html", error="Username and password required")

            success, msg = auth.authenticate(username, password)
            if success:
                # Clear login attempts on successful login
                _login_attempts.pop(client_ip, None)
                
                session["username"] = sanitize_input(username)
                session.permanent = True
                app.permanent_session_lifetime = 3600
                persistence.save_users(auth.get_all_users())
                return redirect(url_for("sql_console"))
            else:
                return render_template("login.html", error=msg)

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.pop("username", None)
        return redirect(url_for("login"))

    @app.route("/sql")
    @login_required
    def sql_console():
        return render_template("sql.html", username=session.get("username"))

    @app.route("/cli")
    @login_required
    def cli_interface():
        return render_template("cli.html", username=session.get("username"))

    @app.route("/users")
    @login_required
    def users_management():
        return render_template("users.html", username=session.get("username"))

    @app.route("/docs")
    @login_required
    def documentation():
        return render_template("docs.html", username=session.get("username"))

    @app.route("/databases", methods=["GET"])
    @login_required
    def get_databases():
        databases = db_manager.list_databases()
        current = db_manager.current_db
        return jsonify({"success": True, "databases": databases, "current": current})

    @app.route("/tables", methods=["GET"])
    @login_required
    def list_tables():
        db = db_manager.get_current_database()
        if not db:
            return jsonify({"success": False, "error": "No database selected"})
        
        tables = db.list_tables()
        return jsonify({"success": True, "tables": tables})

    @app.route("/execute", methods=["POST"])
    @login_required
    def execute_sql():
        data = request.get_json()
        sql = data.get("sql", "").strip()
        username = session.get("username")
        
        # Security: Validate session is valid (user still exists)
        if not auth.user_exists(username):
            session.pop("username", None)
            log_audit_event(username, "EXECUTE_SQL", "Session invalid", success=False)
            return jsonify({"success": False, "error": "Session invalid - user not found"}), 401

        if not sql:
            return jsonify({"success": False, "error": "Empty SQL statement"})

        if not prevent_sql_injection(sql):
            log_audit_event(username, "EXECUTE_SQL", f"SQL injection detected: {sql[:100]}", success=False)
            return jsonify({"success": False, "error": "Suspicious SQL pattern detected"})

        try:
            command, parsed = parser.parse(sql)

            if command is None:
                log_audit_event(username, "PARSE_SQL", f"Parse error: {sql[:100]}", success=False)
                return jsonify({"success": False, "error": parsed.get("error", "Parse error")})

            # Handle database commands
            if command == "CREATE":
                log_audit_event(username, "CREATE", parsed.get("type", "UNKNOWN"))
                return _handle_create(db_manager, parsed, persistence, auth, username)
            elif command == "DROP":
                log_audit_event(username, "DROP", parsed.get("type", "UNKNOWN"))
                return _handle_drop(db_manager, parsed, persistence, auth, username)
            elif command == "USE":
                log_audit_event(username, "USE_DB", parsed.get("database_name", "UNKNOWN"))
                return _handle_use(db_manager, parsed)
            elif command == "SHOW":
                return _handle_show(db_manager, parsed)
            
            # For table operations, need current database
            db = db_manager.get_current_database()
            if not db:
                return jsonify({"success": False, "error": "No database selected. Use CREATE DATABASE or USE database first."})

            # Authorization: only admins can modify data/schema or perform writes
            if command in ["INSERT", "UPDATE", "DELETE"]:
                user_role = auth.get_user_role(username)
                if user_role != "admin":
                    log_audit_event(username, "UNAUTHORIZED_" + command, "Non-admin attempted write operation", success=False)
                    return jsonify({"success": False, "error": f"Permission denied: only admin can execute {command}"}), 403
            
            # Log write operations
            if command in ["INSERT", "UPDATE", "DELETE"]:
                log_audit_event(username, command, f"Table: {parsed.get('table_name', 'UNKNOWN')}")

            if command == "INSERT":
                return _handle_insert(db, parsed, persistence, db_manager)
            elif command == "SELECT":
                return _handle_select(db, parsed)
            elif command == "UPDATE":
                return _handle_update(db, parsed, persistence, db_manager)
            elif command == "DELETE":
                return _handle_delete(db, parsed, persistence, db_manager)
            elif command == "DESCRIBE":
                return _handle_describe(db_manager, parsed)
            else:
                return jsonify({"success": False, "error": f"Unsupported command: {command}"})

        except Exception as e:
            return jsonify({"success": False, "error": str(e)})


def _handle_create(db_manager, parsed, persistence, auth, username):
    """Handle CREATE DATABASE or CREATE TABLE - ADMIN ONLY"""
    from rdbms import Column
    
    # Authorization check: only admins can create databases/tables
    user_role = auth.get_user_role(username)
    if user_role != "admin":
        return jsonify({"success": False, "error": "Permission denied: only admin can create databases/tables"}), 403
    
    create_type = parsed.get("type")
    
    if create_type == "DATABASE":
        db_name = parsed.get("database_name")
        success, msg = db_manager.create_database(db_name)
        if success:
            db_manager.use_database(db_name)
            persistence.save_databases(db_manager)
        return jsonify({"success": success, "message": msg})
    
    elif create_type == "TABLE":
        db = db_manager.get_current_database()
        if not db:
            return jsonify({"success": False, "error": "No database selected"})
        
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
            current_db = db_manager.current_db
            persistence.save_table(table, current_db)
        
        return jsonify({"success": success, "message": msg})


def _handle_drop(db_manager, parsed, persistence, auth, username):
    """Handle DROP DATABASE or DROP TABLE - ADMIN ONLY"""
    # Authorization check: only admins can drop databases/tables
    user_role = auth.get_user_role(username)
    if user_role != "admin":
        return jsonify({"success": False, "error": "Permission denied: only admin can drop databases/tables"}), 403
    
    drop_type = parsed.get("type")
    
    if drop_type == "DATABASE":
        db_name = parsed.get("database_name")
        success, msg = db_manager.drop_database(db_name)
        if success:
            persistence.save_databases(db_manager)
        return jsonify({"success": success, "message": msg})
    
    elif drop_type == "TABLE":
        db = db_manager.get_current_database()
        if not db:
            return jsonify({"success": False, "error": "No database selected"})
        
        table_name = parsed.get("table_name")
        current_db = db_manager.current_db
        
        if current_db:
            persistence.delete_table_file(table_name, current_db)
        
        success, msg = db.drop_table(table_name)
        return jsonify({"success": success, "message": msg})


def _handle_use(db_manager, parsed):
    """Handle USE database"""
    db_name = parsed.get("database_name")
    success, msg = db_manager.use_database(db_name)
    return jsonify({"success": success, "message": msg})


def _handle_show(db_manager, parsed):
    """Handle SHOW DATABASES or SHOW TABLES"""
    show_type = parsed.get("type")
    
    if show_type == "DATABASES":
        databases = db_manager.list_databases()
        return jsonify({
            "success": True,
            "columns": ["Database"],
            "data": [{"Database": db} for db in databases],
            "rows": [{"Database": db} for db in databases],
            "row_count": len(databases)
        })
    
    elif show_type == "TABLES":
        db = db_manager.get_current_database()
        if not db:
            return jsonify({"success": False, "error": "No database selected. Use CREATE DATABASE or USE database first."})
        
        tables = db.list_tables()
        return jsonify({
            "success": True,
            "columns": ["Table"],
            "data": [{"Table": t} for t in tables],
            "rows": [{"Table": t} for t in tables],
            "row_count": len(tables)
        })


def _handle_insert(db, parsed, persistence, db_manager):
    """Handle INSERT"""
    table_name = parsed["table_name"]
    values = parsed["values"]
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
    success, msg = table.insert(values)
    
    if success:
        persistence.save_table(table, db_manager.current_db)
    
    return jsonify({"success": success, "message": msg})


def _handle_select(db, parsed):
    """Handle SELECT with optional JOIN support"""
    table_name = parsed["table_name"]
    columns = parsed.get("columns")
    where = parsed.get("where")
    order_by = parsed.get("order_by")
    limit = parsed.get("limit")
    join_clause = parsed.get("join")
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
    # Handle JOIN if present
    if join_clause:
        other_table_name = join_clause.get("table")
        other_table = db.get_table(other_table_name)
        if not other_table:
            return jsonify({"success": False, "error": f"Table {other_table_name} not found in JOIN"})
        
        on_left = join_clause.get("on_left")
        on_right = join_clause.get("on_right")
        join_type = join_clause.get("type", "INNER")
        
        # Parse table.column format if present
        if "." in on_left:
            _, on_left = on_left.split(".", 1)
        if "." in on_right:
            _, on_right = on_right.split(".", 1)
        
        result = table.join(other_table, (on_left, on_right), join_type)
        col_names = columns if columns else list(result[0].keys()) if result else []
        
        return jsonify({
            "success": True,
            "columns": col_names,
            "data": result,
            "row_count": len(result),
            "join_info": f"{join_type} JOIN {other_table_name} ON {on_left}={on_right}"
        })
    
    result = table.select(columns, where, order_by, limit)
    col_names = columns if columns else table.column_order
    
    return jsonify({
        "success": True,
        "columns": col_names,
        "data": result,
        "row_count": len(result)
    })


def _handle_update(db, parsed, persistence, db_manager):
    """Handle UPDATE"""
    table_name = parsed["table_name"]
    updates = parsed["updates"]
    where = parsed.get("where")
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
    success, count = table.update(where, updates)
    
    if success:
        persistence.save_table(table, db_manager.current_db)
    
    return jsonify({
        "success": success,
        "message": f"{count} rows updated" if success else "Update failed"
    })


def _handle_delete(db, parsed, persistence, db_manager):
    """Handle DELETE"""
    table_name = parsed["table_name"]
    where = parsed.get("where")
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
    success, count = table.delete(where)
    
    if success:
        persistence.save_table(table, db_manager.current_db)
    
    return jsonify({
        "success": success,
        "message": f"{count} rows deleted" if success else "Delete failed"
    })


def _handle_describe(db_manager, parsed):
    """Handle DESCRIBE command - show table structure"""
    if not db_manager.current_db:
        return jsonify({"success": False, "error": "No database selected"})
    
    table_name = parsed["table_name"]
    db = db_manager.get_database(db_manager.current_db)
    if not db:
        return jsonify({"success": False, "error": f"Database {db_manager.current_db} not found"})
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
    # Build MySQL-style DESCRIBE output
    columns = []
    for col_name, col_def in table.columns.items():
        col_info = {
            "Field": col_name,
            "Type": col_def.data_type.upper(),
            "Null": "NO" if col_def.not_null else "YES",
            "Key": "PRI" if col_def.primary_key else "",
            "Default": col_def.default_value if col_def.default_value is not None else None,
            "Extra": "auto_increment" if col_def.auto_increment else ""
        }
        columns.append(col_info)
    
    return jsonify({
        "success": True,
        "message": f"Table {table_name} structure",
        "data": columns
    })


