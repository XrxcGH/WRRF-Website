"""`backup --dest` never writes a copy (password hashes, messages) where the web server can serve it."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from conftest import base_env

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def seeded(data_dir, monkeypatch):
    from app.cli import main
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    assert main(['seed']) == 0
    return data_dir


def _link(link: Path, target: Path) -> None:
    """A symbolic link, or on Windows without the privilege a directory junction; skips when neither works."""
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except (OSError, NotImplementedError):
        pass
    if os.name == 'nt':
        import subprocess
        done = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], capture_output=True)
        if done.returncode == 0:
            return
    pytest.skip('cannot create a symbolic link or junction here')


def _refused(main, capsys, *args) -> str:
    assert main(['backup', *args]) == 2
    err = capsys.readouterr().err
    assert err.startswith('Refused:') and 'password hash' in err
    return err


def test_dest_under_public_is_refused_and_nothing_is_written(seeded, capsys):
    from app.cli import main
    target = ROOT / 'public' / 'assets' / 'bk-test-never-created'
    _refused(main, capsys, '--dest', str(target))
    assert not target.exists()
    other = ROOT / 'public' / 'bk-test-never-created'
    _refused(main, capsys, str(other))     # the positional form too
    assert not other.exists()


def test_dest_equal_to_a_served_folder_is_refused(seeded, capsys):
    from app.cli import main
    _refused(main, capsys, '--dest', str(ROOT / 'public' / 'assets'))
    (seeded / 'media').mkdir(exist_ok=True)
    _refused(main, capsys, '--dest', str(seeded / 'media'))


def test_dest_under_media_is_refused(seeded, capsys):
    from app.cli import main
    target = seeded / 'media' / 'nested' / 'bk'
    err = _refused(main, capsys, '--dest', str(target))
    assert 'media folder' in err
    assert not target.exists()


def test_dot_dot_escape_into_public_is_refused(seeded, tmp_path, capsys):
    from app.cli import main
    rel = os.path.relpath(ROOT / 'public' / 'assets' / 'bk-escape', tmp_path / 'a' / 'b')
    sneaky = tmp_path / 'a' / 'b' / rel          # looks like it is under tmp_path, resolves into public/
    assert '..' in str(sneaky)
    _refused(main, capsys, '--dest', str(sneaky))
    assert not (ROOT / 'public' / 'assets' / 'bk-escape').exists()


def test_symlink_into_public_is_refused(seeded, tmp_path, capsys):
    from app.cli import main
    link = tmp_path / 'innocent'
    _link(link, ROOT / 'public')
    _refused(main, capsys, '--dest', str(link / 'bk'))
    assert not (ROOT / 'public' / 'bk').exists()


def test_symlink_into_media_is_refused(seeded, tmp_path, capsys):
    from app.cli import main
    (seeded / 'media').mkdir(exist_ok=True)
    link = tmp_path / 'looks-fine'
    _link(link, seeded / 'media')
    _refused(main, capsys, '--dest', str(link))


def test_make_backup_itself_refuses(seeded):
    """The guard is in make_backup, so no other caller can bypass the command."""
    from app.config import load_settings
    from app.verify import UnsafeDestination, make_backup
    with pytest.raises(UnsafeDestination):
        make_backup(load_settings(), ROOT / 'public' / 'assets' / 'bk-test-never-created')
    assert not (ROOT / 'public' / 'assets' / 'bk-test-never-created').exists()


def test_safe_destinations_still_work(seeded, tmp_path, capsys):
    from app.cli import main
    assert main(['backup', '--dest', str(tmp_path / 'outside')]) == 0
    assert (tmp_path / 'outside' / 'manifest.json').is_file()
    assert main(['backup', '--dest', str(seeded / 'backups' / 'wrrf-manual')]) == 0
    assert main(['backup']) == 0
