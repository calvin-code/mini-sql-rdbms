from flask import render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import re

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

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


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

            if not username or not password:
                return render_template("login.html", error="Username and password required")

            success, msg = auth.authenticate(username, password)
            if success:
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

        if not sql:
            return jsonify({"success": False, "error": "Empty SQL statement"})

        if not prevent_sql_injection(sql):
            return jsonify({"success": False, "error": "Suspicious SQL pattern detected"})

        try:
            command, parsed = parser.parse(sql)

            if command is None:
                return jsonify({"success": False, "error": parsed.get("error", "Parse error")})

            # Handle database commands
            if command == "CREATE":
                return _handle_create(db_manager, parsed, persistence, auth, username)
            elif command == "DROP":
                return _handle_drop(db_manager, parsed, persistence, auth, username)
            elif command == "USE":
                return _handle_use(db_manager, parsed)
            elif command == "SHOW":
                return _handle_show(db_manager, parsed)
            
            # For table operations, need current database
            db = db_manager.get_current_database()
            if not db:
                return jsonify({"success": False, "error": "No database selected. Use CREATE DATABASE or USE database first."})

            # Check permissions for table operations
            if command in ["CREATE", "DROP", "INSERT", "UPDATE", "DELETE"]:
                user_role = auth.get_user_role(username)
                if user_role != "admin":
                    return jsonify({"success": False, "error": f"Permission denied for {command}"}), 403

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
    """Handle CREATE DATABASE or CREATE TABLE"""
    from rdbms import Column
    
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
    """Handle DROP DATABASE or DROP TABLE"""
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
    """Handle SELECT"""
    table_name = parsed["table_name"]
    columns = parsed.get("columns")
    where = parsed.get("where")
    order_by = parsed.get("order_by")
    limit = parsed.get("limit")
    
    table = db.get_table(table_name)
    if not table:
        return jsonify({"success": False, "error": f"Table {table_name} not found"})
    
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


