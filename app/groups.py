"""Adding a confirmed person to a Google Group (the automated mailing-list mode, app/routes/lists.py).

The site talks to Google through one small provider interface so tests (and a future switch of provider) never
touch Google:

    provider.add_member(group_address, email) -> 'added' | 'exists'     (raises GroupsError on any failure)
    provider.get_group(group_address)        -> dict (name, email)       (used by the staff connection check)
    provider.problems()                      -> list of human-readable setup problems ([] = ready)

DirectoryProvider calls the Google Admin SDK Directory API (members.insert, groups.get) with a service account
that has domain-wide delegation, acting as a Workspace user who may manage groups. It is configured only by
environment variables, never by content blocks or files in the repository:

    GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE   path to the service account's JSON key, outside the repository
    GOOGLE_GROUPS_ADMIN_EMAIL            the Workspace user the service account acts as (Groups Admin role)

The Google client libraries are an OPTIONAL dependency (requirements-optional.txt: google-auth and requests).
They are imported only when the provider is used, so the site runs without them; `problems()` names the missing
package instead. Tests put a FakeProvider in app.config['GROUPS_PROVIDER'].
"""
from __future__ import annotations

import importlib.util
import logging
import os
from urllib.parse import quote

log = logging.getLogger('wrrf.groups')

SCOPES = ('https://www.googleapis.com/auth/admin.directory.group.member',
          'https://www.googleapis.com/auth/admin.directory.group.readonly')
API = 'https://admin.googleapis.com/admin/directory/v1/groups/'
TIMEOUT = 15
ENV_KEY_FILE = 'GOOGLE_GROUPS_SERVICE_ACCOUNT_FILE'
ENV_ADMIN = 'GOOGLE_GROUPS_ADMIN_EMAIL'
OPTIONAL_PACKAGES = (('google.oauth2', 'google-auth'), ('requests', 'requests'))


class GroupsError(RuntimeError):
    """Anything that stopped a member from being added (configuration, network, or Google refused)."""


class MissingDependency(GroupsError):
    pass


def missing_packages() -> list[str]:
    """pip names of the optional packages that are not installed."""
    out = []
    for module, pip_name in OPTIONAL_PACKAGES:
        try:
            found = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            found = False
        if not found:
            out.append(pip_name)
    return out


def env_settings(config=None) -> dict:
    """The two settings, from app.config when set there (tests), else the environment (and .env)."""
    config = config or {}
    return {
        'key_file': (config.get(ENV_KEY_FILE) or os.environ.get(ENV_KEY_FILE) or '').strip(),
        'admin_email': (config.get(ENV_ADMIN) or os.environ.get(ENV_ADMIN) or '').strip(),
    }


class DirectoryProvider:
    """Google Admin SDK Directory API through a service account with domain-wide delegation."""

    name = 'Google Admin SDK Directory API'

    def __init__(self, key_file: str, admin_email: str, session=None):
        self.key_file = key_file
        self.admin_email = admin_email
        self._session = session          # an AuthorizedSession-like object (tests pass a fake one)

    def problems(self) -> list[str]:
        out = []
        if not self.key_file:
            out.append(f'{ENV_KEY_FILE} is not set.')
        elif not os.path.isfile(self.key_file):
            out.append(f'{ENV_KEY_FILE} does not point at a readable file.')
        if not self.admin_email or '@' not in self.admin_email:
            out.append(f'{ENV_ADMIN} is not set to a Workspace user address.')
        if self._session is None:
            missing = missing_packages()
            if missing:
                out.append('The optional packages are not installed: ' + ', '.join(missing)
                           + ' (python -m pip install -r requirements-optional.txt).')
        return out

    def _http(self):
        if self._session is not None:
            return self._session
        missing = missing_packages()
        if missing:
            raise MissingDependency('Install the optional packages first: ' + ', '.join(missing)
                                    + ' (python -m pip install -r requirements-optional.txt).')
        try:
            from google.auth.transport.requests import AuthorizedSession
            from google.oauth2 import service_account
        except ImportError as exc:   # pragma: no cover - find_spec said yes but the import failed
            raise MissingDependency(f'The Google client libraries could not be imported: {exc}') from exc
        try:
            creds = service_account.Credentials.from_service_account_file(
                self.key_file, scopes=list(SCOPES), subject=self.admin_email)
        except (OSError, ValueError) as exc:
            raise GroupsError(f'The service account key could not be read: {exc.__class__.__name__}') from exc
        self._session = AuthorizedSession(creds)
        return self._session

    @staticmethod
    def _reason(resp) -> str:
        try:
            data = resp.json()
            return str(((data or {}).get('error') or {}).get('message') or '')[:200]
        except Exception:
            return ''

    def add_member(self, group_address: str, email: str) -> str:
        if self.problems():
            raise GroupsError('The Google Groups connection is not set up: ' + ' '.join(self.problems()))
        url = API + quote(group_address, safe='@') + '/members'
        try:
            resp = self._http().post(url, json={'email': email, 'role': 'MEMBER', 'delivery_settings': 'ALL_MAIL'},
                                     timeout=TIMEOUT)
        except GroupsError:
            raise
        except Exception as exc:
            raise GroupsError(f'Google could not be reached: {exc.__class__.__name__}') from exc
        if resp.status_code in (200, 201):
            return 'added'
        if resp.status_code == 409:          # "Member already exists."
            return 'exists'
        raise GroupsError(f'Google refused the request (HTTP {resp.status_code}): {self._reason(resp)}'.rstrip(': '))

    def get_group(self, group_address: str) -> dict:
        if self.problems():
            raise GroupsError('The Google Groups connection is not set up: ' + ' '.join(self.problems()))
        try:
            resp = self._http().get(API + quote(group_address, safe='@'), timeout=TIMEOUT)
        except GroupsError:
            raise
        except Exception as exc:
            raise GroupsError(f'Google could not be reached: {exc.__class__.__name__}') from exc
        if resp.status_code != 200:
            raise GroupsError(f'Google refused the request (HTTP {resp.status_code}): {self._reason(resp)}'.rstrip(': '))
        data = resp.json() or {}
        return {'name': str(data.get('name') or ''), 'email': str(data.get('email') or group_address)}


class FakeProvider:
    """In-memory stand-in for tests and local demos: records members, can be told to fail."""

    name = 'Test provider'

    def __init__(self, fail: bool = False, groups=None):
        self.fail = fail
        self.members: dict[str, set] = {}
        self.calls: list[tuple[str, str]] = []
        self.groups = set(groups or ())

    def problems(self) -> list[str]:
        return []

    def add_member(self, group_address: str, email: str) -> str:
        self.calls.append((group_address, email))
        if self.fail:
            raise GroupsError('Test provider set to fail.')
        bucket = self.members.setdefault(group_address.lower(), set())
        if email.lower() in bucket:
            return 'exists'
        bucket.add(email.lower())
        return 'added'

    def get_group(self, group_address: str) -> dict:
        if self.fail or (self.groups and group_address.lower() not in self.groups):
            raise GroupsError('Google refused the request (HTTP 404): Resource Not Found: groupKey')
        return {'name': group_address.split('@')[0], 'email': group_address}


def get_provider(app):
    """The provider for this app: an injected one (tests), else the Directory API provider."""
    injected = app.config.get('GROUPS_PROVIDER')
    if injected is not None:
        return injected
    s = env_settings(app.config)
    return DirectoryProvider(s['key_file'], s['admin_email'])
