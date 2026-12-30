"""app/groups.py: the Google Admin SDK Directory API provider, tested with a fake HTTP session (no network, no Google
libraries needed), plus its setup checks and the optional-dependency handling."""
from __future__ import annotations

from pathlib import Path

import pytest

from app import groups

ROOT = Path(__file__).resolve().parent.parent


class Resp:
    def __init__(self, status, data=None):
        self.status_code = status
        self._data = data or {}

    def json(self):
        return self._data


class Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, json=None, timeout=None):
        self.calls.append(('POST', url, json, timeout))
        return self.responses.pop(0)

    def get(self, url, timeout=None):
        self.calls.append(('GET', url, None, timeout))
        return self.responses.pop(0)


@pytest.fixture
def key_file(tmp_path):
    f = tmp_path / 'sa.json'
    f.write_text('{}', encoding='utf-8')
    return str(f)


def test_members_insert_request_shape(key_file):
    s = Session(Resp(200, {'email': 'a@example.net'}))
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org', session=s)
    assert p.problems() == []
    assert p.add_member('news@wrrf.org', 'a@example.net') == 'added'
    method, url, body, timeout = s.calls[0]
    assert method == 'POST'
    assert url == 'https://admin.googleapis.com/admin/directory/v1/groups/news@wrrf.org/members'
    assert body == {'email': 'a@example.net', 'role': 'MEMBER', 'delivery_settings': 'ALL_MAIL'}
    assert timeout == groups.TIMEOUT


def test_existing_member_is_not_an_error(key_file):
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org', session=Session(Resp(409, {'error': {'message': 'Member already exists.'}})))
    assert p.add_member('news@wrrf.org', 'a@example.net') == 'exists'


@pytest.mark.parametrize('status', [400, 403, 404, 500])
def test_refusals_raise_with_googles_reason(key_file, status):
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org',
                                 session=Session(Resp(status, {'error': {'message': 'Not Authorized to access this resource/api'}})))
    with pytest.raises(groups.GroupsError) as exc:
        p.add_member('news@wrrf.org', 'a@example.net')
    assert str(status) in str(exc.value) and 'Not Authorized' in str(exc.value)


def test_network_errors_become_groups_errors(key_file):
    class Broken(Session):
        def post(self, *a, **k):
            raise ConnectionError('down')
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org', session=Broken())
    with pytest.raises(groups.GroupsError):
        p.add_member('news@wrrf.org', 'a@example.net')


def test_group_check_uses_groups_get(key_file):
    s = Session(Resp(200, {'email': 'news@wrrf.org', 'name': 'WRRF News'}))
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org', session=s)
    assert p.get_group('news@wrrf.org') == {'name': 'WRRF News', 'email': 'news@wrrf.org'}
    assert s.calls[0][:2] == ('GET', 'https://admin.googleapis.com/admin/directory/v1/groups/news@wrrf.org')


def test_setup_problems_name_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(groups, 'missing_packages', lambda: ['google-auth'])
    p = groups.DirectoryProvider('', '')
    text = ' '.join(p.problems())
    assert groups.ENV_KEY_FILE in text and groups.ENV_ADMIN in text and 'google-auth' in text
    p = groups.DirectoryProvider(str(tmp_path / 'missing.json'), 'admin@wrrf.org')
    assert any('readable file' in x for x in p.problems())
    with pytest.raises(groups.GroupsError):
        p.add_member('news@wrrf.org', 'a@example.net')


def test_missing_optional_packages_give_a_clear_error(key_file, monkeypatch):
    monkeypatch.setattr(groups, 'missing_packages', lambda: ['google-auth', 'requests'])
    p = groups.DirectoryProvider(key_file, 'admin@wrrf.org')
    with pytest.raises(groups.GroupsError) as exc:
        p.add_member('news@wrrf.org', 'a@example.net')
    assert 'requirements-optional.txt' in str(exc.value)


def test_settings_come_from_the_environment_only(monkeypatch):
    monkeypatch.setenv(groups.ENV_KEY_FILE, '/srv/keys/sa.json')
    monkeypatch.setenv(groups.ENV_ADMIN, 'groups-admin@wrrf.org')
    assert groups.env_settings({}) == {'key_file': '/srv/keys/sa.json', 'admin_email': 'groups-admin@wrrf.org'}
    from app import content
    assert not any('service_account' in b['key'] for b in content.CONTENT_BLOCKS), 'never a content block'


def test_google_libraries_are_never_imported_at_module_level():
    text = (ROOT / 'app' / 'groups.py').read_text(encoding='utf-8')
    top = [ln for ln in text.splitlines() if ln.startswith(('import ', 'from '))]
    assert not any('google' in ln or 'requests' in ln for ln in top), top


def test_optional_requirements_are_pinned_and_documented():
    text = (ROOT / 'requirements-optional.txt').read_text(encoding='utf-8')
    pins = [ln.split('#')[0].strip() for ln in text.splitlines() if ln.strip() and not ln.startswith('#')]
    assert pins and all('==' in p for p in pins), pins
    assert any(p.startswith('google-auth==') for p in pins) and any(p.startswith('requests==') for p in pins)
    runtime = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    assert 'google' not in runtime.lower(), 'the Google libraries stay optional'


def test_fake_provider_records_and_fails_on_request():
    f = groups.FakeProvider()
    assert f.add_member('G@x.org', 'A@y.org') == 'added' and f.add_member('g@x.org', 'a@y.org') == 'exists'
    f.fail = True
    with pytest.raises(groups.GroupsError):
        f.add_member('g@x.org', 'b@y.org')
