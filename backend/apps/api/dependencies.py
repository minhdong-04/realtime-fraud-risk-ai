"""
{
    module : dependencies.py
    desc   : Tiêm phụ thuộc FastAPI (Dependency Injection) và phân quyền RBAC.
}
"""

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.core.security import TokenValidationError, decode_access_token
from backend.core.settings import settings
from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models.orm_models import UserORM

SECRET_KEY = settings.jwt_secret
ALGORITHM = settings.jwt_algorithm

security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> UserORM:
    """Xác thực JWT token từ Authorization Header và lấy thông tin người dùng tương ứng."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Thiếu Authorization Token xác thực")

    try:
        claims = decode_access_token(credentials.credentials, settings)
    except TokenValidationError:
        raise HTTPException(status_code=401, detail="Không thể xác thực thông tin đăng nhập")

    user = db.query(UserORM).filter_by(email=claims.subject).first()
    if not user:
        raise HTTPException(status_code=401, detail="Không thể xác thực thông tin đăng nhập")
    return user


def roles_required(*allowed_roles: str):
    """Dependency FastAPI kiểm tra role người dùng (BR-11 RBAC)."""
    def checker(current_user: UserORM = Depends(get_current_user)) -> UserORM:
        if current_user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail=f"Vai trò {current_user.role} không có quyền gọi endpoint này")
        return current_user
    return checker
