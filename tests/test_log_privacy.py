"""The Privacy page says the logs hold the pages requested, so what a visitor types must not reach them."""
import logging

import pytest

import app.routes.resources as resources


def _boom(*a, **k):
    raise RuntimeError('index broken')


@pytest.mark.parametrize('broken', [False, True])
def test_search_terms_stay_out_of_the_logs(make_app, caplog, monkeypatch, broken):
    c = make_app().test_client()
    for name in ('wrrf', 'app'):          # these loggers do not pass records up to caplog
        monkeypatch.setattr(logging.getLogger(name), 'propagate', True)
    if broken:
        monkeypatch.setattr(resources, 'run_search', _boom)
        monkeypatch.setattr(resources, 'run_suggest', _boom)
    with caplog.at_level(logging.INFO):
        c.get('/search?q=zebraterm')
        c.get('/search/suggest?q=zebraterm')
    lines = [r.getMessage() for r in caplog.records if r.name == 'wrrf.access']
    assert any('GET /search ' in x for x in lines) and any('GET /search/suggest ' in x for x in lines)
    if broken:
        assert 'search failed' in caplog.text and 'suggestions failed' in caplog.text
    assert 'zebraterm' not in caplog.text
