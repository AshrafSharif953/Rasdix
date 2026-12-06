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
import time
from dataclasses import dataclass
from pathlib import Path

from . import paths

def _users_path() -> Path:
    """The accounts file, outside the program folder so an update cannot take it with it."""
    env = os.environ.get("WAZNOUN_USERS")
    if env:
        return Path(env)
    return paths.migrate("users.json", paths.data_dir() / "users.json")


USERS_PATH = _users_path()
MAX_FAILS = 5                # wrong passwords in a row before a short stop
FAIL_WINDOW = 15 * 60        # the window those failures are counted in, in seconds
LOCK_SECONDS = 5 * 60        # how long the stop lasts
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


# ---- too many wrong passwords ---------------------------------------------------------------
# Kept in its own small file, not in users.json: a wrong password must not rewrite the accounts
# file, and a locked account is a session fact, not part of the user record.

def _attempts_path() -> Path:
    env = os.environ.get("WAZNOUN_ATTEMPTS")
    if env:
        return Path(env)
    return paths.data_dir() / "login_attempts.json"


def _lock_attempts():
    """One writer at a time. The atomic replace stops a corrupt file, not two readers that both saw
    four failures and both wrote five, which would let the guessing through."""
    path = _attempts_path().with_suffix(".lock")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(20):
            try:
                fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                return path
            except FileExistsError:
                if path.exists() and time.time() - path.stat().st_mtime > 10:
                    path.unlink()          # a lock left by a crash
                    continue
                time.sleep(0.05)
    except OSError:
        return None
    return None


def _unlock(path) -> None:
    try:
        if path is not None:
            path.unlink()
    except OSError:
        pass


def _attempts() -> dict:
    p = _attempts_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_attempts(data: dict) -> None:
    p = _attempts_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        paths.replace_with_retry(tmp, p)
    except OSError:
        pass                     # a machine that cannot write this must still allow a sign-in


def locked_for(name: str, now: float | None = None) -> int:
    """Seconds left on the stop for this name, 0 when it may try now."""
    rec = _attempts().get((name or "").strip().lower()) or {}
    until = float(rec.get("until") or 0)
    now = time.time() if now is None else now
    return max(0, int(round(until - now)))


def login(name: str, password: str, path: Path | None = None) -> tuple[str, User | None]:
    """Sign in, counting wrong passwords. Returns ('ok'|'bad'|'locked', user).

    Five wrong passwords inside fifteen minutes stop that name for five minutes. The count is per
    name on this machine: it is not a defence against someone who can copy the files, it stops the
    obvious guessing at a shared desk.
    """
    key = (name or "").strip().lower()
    now = time.time()
    guard = _lock_attempts()
    try:
        return _login_locked(key, name, password, path, now)
    finally:
        _unlock(guard)


def _login_locked(key: str, name: str, password: str, path: Path | None, now: float) -> tuple[str, User | None]:
    data = _attempts()
    rec = data.get(key) or {"fails": 0, "first": now, "until": 0}
    if rec.get("until") and rec["until"] > now:
        return "locked", None
    user = check_password(name, password, path)
    if user is not None:
        data.pop(key, None)      # a good password clears the count
        _save_attempts(data)
        return "ok", user
    if now - float(rec.get("first") or 0) > FAIL_WINDOW:
        rec = {"fails": 0, "first": now, "until": 0}
    # drop entries that no longer matter, so the file cannot grow for ever
    stale = [k for k, v in data.items()
             if not (v.get("until") or 0) > now and now - float(v.get("first") or 0) > FAIL_WINDOW]
    for k in stale:
        data.pop(k, None)
    rec["fails"] = int(rec.get("fails") or 0) + 1
    if rec["fails"] >= MAX_FAILS:
        rec["until"] = now + LOCK_SECONDS
        rec["fails"] = 0
        rec["first"] = now
    data[key] = rec
    _save_attempts(data)
    return ("locked" if rec.get("until", 0) > now else "bad"), None
