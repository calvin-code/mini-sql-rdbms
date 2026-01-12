"""mini-sql-rdbms/web/__init__.py
Flask web application factory and configuration. Implements:
- create_app(): Factory function that initializes Flask app with session management,
  security headers (CSRF, XSS, clickjacking protection), and route registration
Configures HttpOnly cookies, SameSite CSRF protection, 1-hour session timeout,
and content security policies. Returns a fully configured Flask app instance.
"""

from flask import Flask
from flask_session import Session
from web.routes import register_routes
import os


def create_app(db=None, auth=None, parser=None, persistence=None):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_folder = os.path.join(base_dir, "web", "templates")
    static_folder = os.path.join(base_dir, "web", "static")
    app = Flask(__name__, template_folder=template_folder, static_folder=static_folder)
    
    # Security: Use a strong secret key in production (read from environment)
    secret_key = os.environ.get("SECRET_KEY", "mini-sql-rdbms-secret-key-change-in-production")
    app.secret_key = secret_key

    # Session configuration
    app.config["SESSION_TYPE"] = "filesystem"
    app.config["SESSION_PERMANENT"] = True
    app.config["PERMANENT_SESSION_LIFETIME"] = 3600  # 1 hour
    app.config["SESSION_COOKIE_SECURE"] = False  # Set to True in production with HTTPS
    app.config["SESSION_COOKIE_HTTPONLY"] = True  # Prevent JavaScript access
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # CSRF protection

    # Security headers and JSON config
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

    # Initialize session management
    Session(app)
    
    # Add security headers
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"  # Prevent MIME type sniffing
        response.headers["X-Frame-Options"] = "SAMEORIGIN"  # Clickjacking protection
        response.headers["X-XSS-Protection"] = "1; mode=block"  # XSS protection
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';"
        return response

    register_routes(app, db, auth, parser, persistence)

    return app
