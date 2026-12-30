"""python -m app mail-test: masked settings, exact failure classes, synchronous test send. No real mail server."""
from __future__ import annotations

import smtplib
import socket
import ssl

import pytest

from conftest import base_env

SECRET = 'app-password-do-not-print'


class FakeSMTP:
    sent = []
    fail_login = False
    instances = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port = host, port
        self.calls = []
        FakeSMTP.instances.append(self)

    def ehlo(self):
        self.calls.append('ehlo')

    def starttls(self, context=None):
        self.calls.append('starttls')

    def login(self, user, password):
        self.calls.append('login')
        if FakeSMTP.fail_login:
            raise smtplib.SMTPAuthenticationError(535, b'5.7.8 Username and Password not accepted')

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)

    def quit(self):
        self.calls.append('quit')

    def close(self):
        self.calls.append('close')


@pytest.fixture
def mail_env(data_dir, monkeypatch):
    for k, v in base_env(data_dir, SMTP_HOST='smtp.example.test', SMTP_PORT='587', SMTP_USER='website@example.test',
                         SMTP_PASS=SECRET, SMTP_FROM='website@example.test').items():
        monkeypatch.setenv(k, v)
    FakeSMTP.sent, FakeSMTP.instances, FakeSMTP.fail_login = [], [], False
    monkeypatch.setattr(smtplib, 'SMTP', FakeSMTP)
    monkeypatch.setattr(smtplib, 'SMTP_SSL', FakeSMTP)
    return data_dir


def test_not_configured_exits_2(data_dir, monkeypatch, capsys):
    from app.cli import main
    for k, v in base_env(data_dir).items():
        monkeypatch.setenv(k, v)
    assert main(['mail-test']) == 2
    assert 'Mail is disabled' in capsys.readouterr().out


def test_connects_signs_in_and_masks_the_password(mail_env, capsys):
    from app.cli import main
    assert main(['mail-test']) == 0
    out = capsys.readouterr().out
    assert SECRET not in out
    assert f'set ({len(SECRET)} characters, hidden)' in out
    assert FakeSMTP.instances[-1].calls == ['ehlo', 'starttls', 'ehlo', 'login', 'quit']
    assert not FakeSMTP.sent and 'OK' in out


def test_send_delivers_one_message_synchronously(mail_env, capsys):
    from app.cli import main
    assert main(['mail-test', '--send', 'officer@example.test']) == 0
    assert len(FakeSMTP.sent) == 1
    msg = FakeSMTP.sent[0]
    assert msg['To'] == 'officer@example.test' and 'mail-test' in msg['Subject']
    assert 'test message sent to officer@example.test' in capsys.readouterr().out


def test_bad_address_is_refused(mail_env):
    from app.cli import main
    assert main(['mail-test', '--send', 'not-an-address']) == 2
    assert not FakeSMTP.instances


def test_auth_failure_is_named(mail_env, capsys):
    from app.cli import main
    FakeSMTP.fail_login = True
    assert main(['mail-test']) == 1
    out = capsys.readouterr().out
    assert 'FAILED (auth)' in out and 'app password' in out and SECRET not in out
    assert 'close' in FakeSMTP.instances[-1].calls


@pytest.mark.parametrize('exc, kind', [
    (smtplib.SMTPAuthenticationError(535, b'no'), 'auth'),
    (ssl.SSLError('wrong version number'), 'tls'),
    (smtplib.SMTPNotSupportedError('STARTTLS extension not supported by server.'), 'tls'),
    (socket.timeout('timed out'), 'timeout'),
    (TimeoutError(), 'timeout'),
    (ConnectionRefusedError(), 'refused'),
    (socket.gaierror(11001, 'getaddrinfo failed'), 'dns'),
    (smtplib.SMTPRecipientsRefused({}), 'recipient'),
    (smtplib.SMTPSenderRefused(550, b'no', 'x@y'), 'sender'),
    (smtplib.SMTPServerDisconnected('gone'), 'protocol'),
    (OSError('network down'), 'network'),
    (ValueError('odd'), 'unknown'),
])
def test_failure_classes(exc, kind):
    from app.cli import FAILURE_HELP, smtp_failure_class
    assert smtp_failure_class(exc) == kind
    assert FAILURE_HELP[kind]
