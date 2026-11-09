import hashlib
import os
import re
import sys
from sqlalchemy import text

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.database import engine


def clean_nama_akademis(nama: str) -> str:
    """Hapus sapaan gender (Bapak/Ibu/Pak/Bu/Sdr dsb) dan kembalikan nama profesional akademis."""
    if not nama:
        return ""
    pattern = r"^(bapak\s*/\s*ibu|bapak|ibu|pak|bu|bpk\.?|sdr\.?|sdri\.?|saudara|saudari)\s+"
    cleaned = re.sub(pattern, "", nama.strip(), flags=re.IGNORECASE)
    return cleaned.strip()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def login_user(username: str, password: str):
    pwd_hash = hash_password(password)
    with engine.connect() as conn:
        user = conn.execute(
            text(
                """
                SELECT id_user, username, nama_lengkap, email, is_active
                FROM USERS
                WHERE username = :u AND password = :p AND is_active = TRUE
                """
            ),
            {"u": username.strip(), "p": pwd_hash},
        ).fetchone()

        if not user:
            return None

        user_id = user.id_user

        roles = conn.execute(
            text(
                """
                SELECT r.nama_role
                FROM ROLES r
                JOIN USER_ROLES ur ON r.id_role = ur.id_role
                WHERE ur.id_user = :uid
                """
            ),
            {"uid": user_id},
        ).scalars().all()

        permissions = conn.execute(
            text(
                """
                SELECT DISTINCT p.nama_permission
                FROM PERMISSIONS p
                JOIN ROLE_PERMISSIONS rp ON p.id_permission = rp.id_permission
                JOIN USER_ROLES ur ON rp.id_role = ur.id_role
                WHERE ur.id_user = :uid
                """
            ),
            {"uid": user_id},
        ).scalars().all()

        return {
            "id_user": user.id_user,
            "username": user.username,
            "nama_lengkap": user.nama_lengkap,
            "email": user.email,
            "role": roles[0] if roles else None,
            "roles": list(roles),
            "permissions": list(permissions),
        }


def check_permission(user_id: str, permission_name: str) -> bool:
    with engine.connect() as conn:
        # ponytail: bypass cepat untuk admin tanpa traversal tabel RBAC kompleks
        is_admin = conn.execute(
            text(
                """
                SELECT 1 FROM USER_ROLES ur
                JOIN ROLES r ON ur.id_role = r.id_role
                WHERE ur.id_user = :uid AND r.nama_role = 'Admin'
                LIMIT 1
                """
            ),
            {"uid": user_id},
        ).fetchone()
        if is_admin:
            return True

        has_perm = conn.execute(
            text(
                """
                SELECT 1
                FROM PERMISSIONS p
                JOIN ROLE_PERMISSIONS rp ON p.id_permission = rp.id_permission
                JOIN USER_ROLES ur ON rp.id_role = ur.id_role
                WHERE ur.id_user = :uid AND p.nama_permission = :perm
                LIMIT 1
                """
            ),
            {"uid": user_id, "perm": permission_name},
        ).fetchone()
        return bool(has_perm)
