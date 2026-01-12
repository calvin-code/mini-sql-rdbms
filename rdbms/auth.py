"""mini-sql-rdbms/rdbms/auth.py
Authentication and role-based access control (RBAC) system. Implements:
- User: User object storing credentials, role (admin/user), and login timestamps
- AuthManager: User management with bcrypt password hashing, authentication,
  permission checking, and user data serialization
Enforces role-based permissions: admins have full access, regular users can SELECT only.
"""

import bcrypt
from typing import Dict, Optional, List
from datetime import datetime


class User:
    def __init__(self, username: str, password_hash: str, role: str = "user", created_at: str = None):
        self.username = username
        self.password_hash = password_hash
        self.role = role  # admin or user
        self.created_at = created_at or datetime.now().isoformat()
        self.last_login = None

    def to_dict(self) -> Dict:
        return {
            "username": self.username,
            "password_hash": self.password_hash,
            "role": self.role,
            "created_at": self.created_at,
            "last_login": self.last_login
        }


class AuthManager:
    def __init__(self):
        self.users: Dict[str, User] = {}
    
    def has_permission(self, username: str, action: str) -> bool:
        """Check if user has permission for action. Admins can do everything."""
        if username not in self.users:
            return False
        user = self.users[username]
        if user.role == "admin":
            return True
        # Non-admin users can execute SELECT, but not CREATE/DROP
        if action in ["SELECT"]:
            return True
        return False

    def hash_password(self, password: str) -> str:
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode(), salt).decode()

    def verify_password(self, password: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode(), password_hash.encode())
        except:
            return False

    def create_user(self, username: str, password: str, role: str = "user") -> tuple[bool, str]:
        if username in self.users:
            return False, f"User {username} already exists"
        
        if not username or len(username) < 3:
            return False, "Username must be at least 3 characters"
        
        if not password or len(password) < 6:
            return False, "Password must be at least 6 characters"

        password_hash = self.hash_password(password)
        self.users[username] = User(username, password_hash, role)
        return True, f"User {username} created successfully"

    def authenticate(self, username: str, password: str) -> tuple[bool, str]:
        if username not in self.users:
            return False, "Invalid username or password"

        user = self.users[username]
        if self.verify_password(password, user.password_hash):
            user.last_login = datetime.now().isoformat()
            return True, "Authentication successful"

        return False, "Invalid username or password"
    
    def get_user_role(self, username: str) -> Optional[str]:
        """Get user role (admin or user)"""
        if username not in self.users:
            return None
        return self.users[username].role

    def user_exists(self, username: str) -> bool:
        return username in self.users

    def get_user(self, username: str) -> Optional[User]:
        return self.users.get(username)

    def load_users(self, users_data: List[Dict]) -> None:
        self.users.clear()
        for user_data in users_data:
            user = User(
                user_data["username"], 
                user_data["password_hash"],
                user_data.get("role", "user"),
                user_data.get("created_at"),
            )
            user.last_login = user_data.get("last_login")
            self.users[user.username] = user

    def get_all_users(self) -> List[Dict]:
        return [user.to_dict() for user in self.users.values()]
