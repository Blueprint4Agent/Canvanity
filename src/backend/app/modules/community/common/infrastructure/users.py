"""회원 조회와 파일 참조 확인에 필요한 users 컬럼만 사용한다."""

from sqlalchemy import JSON, Boolean, Integer, String, column, table

users = table(
    "users",
    column("id", Integer),
    column("name", String(50)),
    column("handle", String(24)),
    column("is_active", Boolean),
    column("profile_photo", JSON),
)
