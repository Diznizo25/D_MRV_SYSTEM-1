"""
JWT authentication and role-based access control for DMRV FastAPI app.
Roles: ngo, validator, admin
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from typing import Optional

# Secret key for JWT (should be set securely in production)
SECRET_KEY = "your-secret-key"
ALGORITHM = "HS256"

# OAuth2 scheme for FastAPI
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token", auto_error=False)

# Example user DB (replace with real DB in production)
USERS_DB = {
    "ngo_user": {"username": "ngo_user", "role": "ngo"},
    "validator_user": {"username": "validator_user", "role": "validator"},
    "admin_user": {"username": "admin_user", "role": "admin"},
}

class TokenData:
    def __init__(self, username: str, role: str):
        self.username = username
        self.role = role

def get_current_user(token: str = Depends(oauth2_scheme)) -> TokenData:
    if token is None:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None or role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )
        return TokenData(username=username, role=role)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

def require_role(required_role: str):
    def role_checker(user: TokenData = Depends(get_current_user)):
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        if user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {required_role} role",
            )
        return user
    return role_checker

def require_roles(roles: list):
    def role_checker(user: TokenData = Depends(get_current_user)):
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {roles}",
            )
        return user
    return role_checker
