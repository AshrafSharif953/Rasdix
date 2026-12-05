"""Local accounts and roles.

Everything stays on the machine: a small JSON file of users, passwords stored only as a PBKDF2 hash with a per-user
salt. No cloud, no email, no secret in the repository. If no users file exists the app opens without a login, so a
fresh clone works immediately; the first account is created from the sign-in screen.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from . import paths

def _users_path() -> Path:
    """The accounts file, outside the program folder so an update cannot take it with it."""
    env = os.environ.get("RASDIX_USERS")
    if env:
        return Path(env)
    return paths.migrate("users.json", paths.data_dir() / "users.json")


USERS_PATH = _users_path()
ROLES = ("admin", "analyst", "viewer")
ITERATIONS = 200_000

# what each role may do. Keeping it in one table means a page cannot quietly allow more than its role.
PERMISSIONS = {
    "admin": {"upload", "clean", "report", "export", "users", "settings"},
    "analyst": {"upload", "clean", "report", "export"},
    "viewer": {"report"},
}


@dataclass
class User:
    name: str
    role: str
    salt: str
    digest: str

    def public(self) -> dict:
        return {"name": self.name, "role": self.role}


def _hash(password: str, salt: str, iterations: int = ITERATIONS) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations).hex()


def _read(path: Path | None = None) -> dict:
    p = Path(path or USERS_PATH)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(users: dict, path: Path | None = None) -> None:
    p = Path(path or USERS_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")
    paths.replace_with_retry(tmp, p)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def has_users(path: Path | None = None) -> bool:
    return bool(_read(path))


def users(path: Path | None = None) -> list[dict]:
    return [{"name": n, "role": u.get("role", "viewer")} for n, u in _read(path).items()]


def create_user(name: str, password: str, role: str = "analyst", path: Path | None = None) -> User:
    name = (name or "").strip()
    if not name:
        raise ValueError("name_required")
    if len(password or "") < 8:
        raise ValueError("password_too_short")
    if role not in ROLES:
        raise ValueError("bad_role")
    data = _read(path)
    if name in data:
        raise ValueError("user_exists")
    salt = secrets.token_hex(16)
    data[name] = {"role": role, "salt": salt, "digest": _hash(password, salt), "iterations": ITERATIONS}
    _write(data, path)
    return User(name, role, salt, data[name]["digest"])


def check_password(name: str, password: str, path: Path | None = None) -> User | None:
    data = _read(path)
    rec = data.get((name or "").strip())
    if not rec:
        return None
    digest = _hash(password or "", rec.get("salt", ""), int(rec.get("iterations", ITERATIONS)))
    if not hmac.compare_digest(digest, rec.get("digest", "")):
        return None
    return User((name or "").strip(), rec.get("role", "viewer"), rec.get("salt", ""), digest)


def change_password(name: str, new_password: str, path: Path | None = None) -> bool:
    data = _read(path)
    rec = data.get((name or "").strip())
    if not rec:
        return False
    if len(new_password or "") < 8:
        raise ValueError("password_too_short")
    salt = secrets.token_hex(16)
    rec.update(salt=salt, digest=_hash(new_password, salt), iterations=ITERATIONS)
    data[(name or "").strip()] = rec
    _write(data, path)
    return True


def set_role(name: str, role: str, path: Path | None = None) -> bool:
    if role not in ROLES:
        raise ValueError("bad_role")
    data = _read(path)
    if name not in data:
        return False
    data[name]["role"] = role
    _write(data, path)
    return True


def delete_user(name: str, path: Path | None = None) -> bool:
    data = _read(path)
    if name not in data:
        return False
    admins = [n for n, u in data.items() if u.get("role") == "admin"]
    if data[name].get("role") == "admin" and len(admins) <= 1:
        raise ValueError("last_admin")          # never lock everyone out of user management
    del data[name]
    _write(data, path)
    return True


def can(role: str | None, action: str) -> bool:
    """No accounts at all means a fresh clone: everything is allowed, as before."""
    if not role:
        return True
    return action in PERMISSIONS.get(role, set())
