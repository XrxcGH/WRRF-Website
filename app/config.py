"""Settings, read once from the environment (and an optional .env file).

Every setting has a safe development default. In production (WRRF_ENV=production)
SESSION_SECRET is required and the seed/admin commands require ADMIN_EMAIL and ADMIN_PASSWORD.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | str | None = None) -> dict:
    """Tiny .env parser: KEY=VALUE lines, # comments, optional quotes, `export ` prefix.

    Values already present in the real environment win, so a deployment can always override the file.
    Returns the parsed pairs (for tests); never raises on a malformed line.
    """
    path = Path(path) if path else REPO_ROOT / '.env'
    parsed: dict[str, str] = {}
    try:
        text = path.read_text(encoding='utf-8-sig')
    except OSError:
        return parsed
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('export '):
            line = line[7:].lstrip()
        key, sep, value = line.partition('=')
        key = key.strip()
        if not sep or not key or not key.replace('_', '').isalnum():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        elif ' #' in value:
            value = value.split(' #', 1)[0].rstrip()
        parsed[key] = value
        os.environ.setdefault(key, value)
    return parsed


def _int(env, name: str, default: int, lo: int | None = None, hi: int | None = None) -> int:
    raw = (env.get(name) or '').strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        value = default
    if lo is not None:
        value = max(lo, value)
    if hi is not None:
        value = min(hi, value)
    return value


def _str(env, name: str, default: str = '') -> str:
    return (env.get(name) or default).strip()


class ConfigError(RuntimeError):
    """A setting is missing or invalid in a way the app must not run with."""


@dataclass
class Settings:
    env: str = 'development'
    data_dir: Path = field(default_factory=lambda: REPO_ROOT / 'data')
    host: str = '127.0.0.1'
    port: int = 3000
    session_secret: str = ''
    session_secret_generated: bool = False
    trusted_proxies: int = 0
    admin_email: str = ''
    admin_password: str = ''
    site_url: str = 'https://wrrf.org'
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_user: str = ''
    smtp_pass: str = ''
    smtp_from: str = ''
    smtp_security: str = 'starttls'
    contact_to: str = ''
    max_upload_mb: int = 25

    @property
    def production(self) -> bool:
        return self.env == 'production'

    @property
    def db_path(self) -> Path:
        return self.data_dir / 'wrrf.db'

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / 'uploads'

    @property
    def media_dir(self) -> Path:
        return self.data_dir / 'media'

    @property
    def log_dir(self) -> Path:
        return self.data_dir / 'logs'

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / 'backups'

    @property
    def mail_enabled(self) -> bool:
        return bool(self.smtp_host)

    def problems(self) -> list[str]:
        """Human-readable configuration problems (used by `check` and at production boot)."""
        out = []
        if self.production:
            if not self.session_secret or self.session_secret_generated:
                out.append('SESSION_SECRET is not set (required in production).')
            elif len(self.session_secret) < 32:
                out.append('SESSION_SECRET is shorter than 32 characters.')
            if not self.site_url.startswith('https://'):
                out.append('SITE_URL should be the public https:// address of the site.')
        if self.smtp_host and not (self.smtp_from or self.smtp_user):
            out.append('SMTP_HOST is set but neither SMTP_FROM nor SMTP_USER is, so mail has no sender.')
        return out


PRIVATE_UMASK = 0o077


def restrict_data_permissions(settings: 'Settings', posix: bool | None = None) -> None:
    """Keep DATA_DIR private to the account that runs the site (POSIX only; a no-op on Windows).

    The folder holds the database (password hashes, contact messages, IP addresses), logs, backups and the
    development session secret. A typical umask of 022 would make all of it readable by every local user,
    so: umask 077 for everything created from now on, and mode 700 on the data folder and its subfolders,
    which also shuts out files created earlier with looser modes."""
    if posix is None:
        posix = os.name == 'posix'
    if not posix:
        return
    os.umask(PRIVATE_UMASK)
    for d in (settings.data_dir, settings.upload_dir, settings.media_dir, settings.log_dir, settings.backup_dir):
        try:
            if d.is_dir():
                os.chmod(d, 0o700)
        except OSError:
            pass


def _persistent_dev_secret(data_dir: Path) -> str:
    """Development only: keep one random secret in DATA_DIR so restarts keep staff signed in."""
    path = data_dir / '.session_secret'
    try:
        value = path.read_text(encoding='utf-8').strip()
        if len(value) >= 32:
            return value
    except OSError:
        pass
    value = secrets.token_hex(32)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # owner-only, whatever the umask
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(value)
    except OSError:
        pass
    return value


def load_settings(overrides: dict | None = None, use_dotenv: bool = True) -> Settings:
    """Build Settings from the environment. `overrides` (tests) maps env-var names to values."""
    if use_dotenv and not os.environ.get('WRRF_NO_DOTENV') and not (overrides or {}).get('WRRF_NO_DOTENV'):
        load_dotenv()
    env_map = dict(os.environ)
    for k, v in (overrides or {}).items():
        if isinstance(v, (str, int, float)) or v is None:
            env_map[k] = '' if v is None else str(v)
    env = _str(env_map, 'WRRF_ENV', 'development').lower()
    if env not in ('development', 'production', 'test'):
        env = 'development'
    data_dir = Path(_str(env_map, 'DATA_DIR') or (REPO_ROOT / 'data')).expanduser()
    if not data_dir.is_absolute():
        data_dir = (REPO_ROOT / data_dir).resolve()
    s = Settings(
        env=env,
        data_dir=data_dir,
        host=_str(env_map, 'HOST', '127.0.0.1') or '127.0.0.1',
        port=_int(env_map, 'PORT', 3000, 1, 65535),
        session_secret=_str(env_map, 'SESSION_SECRET'),
        trusted_proxies=_int(env_map, 'TRUSTED_PROXIES', 0, 0, 5),
        admin_email=_str(env_map, 'ADMIN_EMAIL').lower(),
        admin_password=env_map.get('ADMIN_PASSWORD', ''),
        site_url=(_str(env_map, 'SITE_URL', 'https://wrrf.org') or 'https://wrrf.org').rstrip('/'),
        smtp_host=_str(env_map, 'SMTP_HOST'),
        smtp_port=_int(env_map, 'SMTP_PORT', 587, 1, 65535),
        smtp_user=_str(env_map, 'SMTP_USER'),
        smtp_pass=env_map.get('SMTP_PASS', ''),
        smtp_from=_str(env_map, 'SMTP_FROM'),
        smtp_security=(_str(env_map, 'SMTP_SECURITY', '') or ('ssl' if _int(env_map, 'SMTP_PORT', 587) == 465 else 'starttls')).lower(),
        contact_to=_str(env_map, 'CONTACT_TO'),
        max_upload_mb=_int(env_map, 'MAX_UPLOAD_MB', 25, 1, 200),
    )
    if not s.session_secret and not s.production:
        s.session_secret = _persistent_dev_secret(s.data_dir)
        s.session_secret_generated = True
    return s
