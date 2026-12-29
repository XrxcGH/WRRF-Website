"""Quality gate: every Jinja template compiles, and everything a template pulls in resolves.

* each file under app/templates compiles with the real environment (unknown filters, bad syntax and unbalanced
  blocks fail here instead of on the first visit to the page);
* every {% extends %}, {% include %}, {% import %} and {% from ... import ... %} names a template that exists, and
  each imported macro (or top-level {% set %} name) exists in it;
* every url_for('endpoint') written in a template names a real endpoint;
* no template is an orphan (nothing renders, includes or extends it), so dead files do not pile up.

All checks are static: nothing here renders a page.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from jinja2 import meta, nodes

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / 'app' / 'templates'


def _names(app) -> list[str]:
    return sorted(n for n in app.jinja_env.list_templates() if (TEMPLATES / n).is_file())


@pytest.fixture(scope='module')
def tpl_app(tmp_path_factory):
    """One app for the whole module (compiling does not touch the database)."""
    from app import create_app
    from app.config import load_settings
    from conftest import base_env
    d = tmp_path_factory.mktemp('tpl-data')
    app = create_app(settings=load_settings(base_env(d), use_dotenv=False))
    return app


def test_the_template_folder_is_not_empty(tpl_app):
    names = _names(tpl_app)
    assert len(names) > 40
    assert 'layout.html' in names and 'partials/ui.html' in names


def test_every_template_compiles(tpl_app):
    broken = []
    for name in _names(tpl_app):
        try:
            tpl_app.jinja_env.get_template(name)
        except Exception as exc:   # TemplateSyntaxError, TemplateAssertionError (unknown filter or test)
            broken.append(f'{name}: {type(exc).__name__}: {exc}')
    assert not broken, '\n'.join(broken)


def _ast(app, name: str):
    source = (TEMPLATES / name).read_text(encoding='utf-8')
    return app.jinja_env.parse(source, name)


def test_every_referenced_template_exists(tpl_app):
    missing = []
    existing = set(tpl_app.jinja_env.list_templates())
    for name in _names(tpl_app):
        for ref in meta.find_referenced_templates(_ast(tpl_app, name)):
            if ref is None:          # a dynamic name such as {% include page_partial %}: nothing to check statically
                continue
            if ref not in existing:
                missing.append(f'{name} -> {ref}')
    assert not missing, '\n'.join(missing)


def _exports(app, name: str) -> set[str]:
    """Macros and top-level {% set %} names an importer can use."""
    tree = _ast(app, name)
    out = {m.name for m in tree.find_all(nodes.Macro)}
    for assign in tree.body:
        if isinstance(assign, nodes.Assign) and isinstance(assign.target, nodes.Name):
            out.add(assign.target.name)
    for block in tree.find_all(nodes.Block):   # a child template's macros live at top level too
        out.update(m.name for m in block.find_all(nodes.Macro))
    return out


def test_every_imported_name_exists_in_its_template(tpl_app):
    problems = []
    cache: dict[str, set[str]] = {}
    for name in _names(tpl_app):
        for node in _ast(tpl_app, name).find_all(nodes.FromImport):
            if not isinstance(node.template, nodes.Const):
                continue
            target = node.template.value
            if not (TEMPLATES / target).is_file():
                continue              # the missing-file test reports it
            exports = cache.setdefault(target, _exports(tpl_app, target))
            for item in node.names:
                wanted = item[0] if isinstance(item, tuple) else item
                if wanted.startswith('_'):
                    # Jinja refuses to import private names: that is itself a bug worth catching
                    problems.append(f'{name}: cannot import private name {wanted} from {target}')
                elif wanted not in exports:
                    problems.append(f'{name}: {target} has no macro or variable {wanted!r}')
    assert not problems, '\n'.join(problems)


def test_url_for_names_a_real_endpoint(tpl_app):
    endpoints = {r.endpoint for r in tpl_app.url_map.iter_rules()}
    problems = []
    for name in _names(tpl_app):
        text = (TEMPLATES / name).read_text(encoding='utf-8')
        for ep in re.findall(r"""url_for\(\s*['"]([A-Za-z0-9_.]+)['"]""", text):
            if ep not in endpoints:
                problems.append(f'{name}: url_for({ep!r}) matches no endpoint')
    assert not problems, '\n'.join(problems)


# Built ahead of the pages that will include it. Remove an entry here once its first page uses it.
ORPHAN_OK = {'partials/preview-notice.html'}   # hidden-until-ready pages (app/features.py) include it at the top


def test_no_orphan_templates(tpl_app):
    """A page template must be rendered by a route; a partial must be included or imported by something."""
    py_text = '\n'.join(p.read_text(encoding='utf-8') for p in (ROOT / 'app').rglob('*.py'))
    referenced: set[str] = set()
    for name in _names(tpl_app):
        for ref in meta.find_referenced_templates(_ast(tpl_app, name)):
            if ref:
                referenced.add(ref)
    orphans = []
    for name in _names(tpl_app):
        if name in referenced or name == 'layout.html' or name in ORPHAN_OK:
            continue
        # routes name templates as strings: 'pages/x.html', or build the name from a slug
        stem = name.rsplit('/', 1)[-1]
        if name in py_text or f"'{stem}'" in py_text or f'"{stem}"' in py_text:
            continue
        # templates picked from a pattern such as f'errors/{code}.html' or 'pages/%s.html'
        folder = name.split('/')[0]
        if folder == 'errors' or re.search(rf"""['"]{re.escape(folder)}/[^'"]*(\{{|%s)""", py_text):
            continue
        orphans.append(name)
    assert not orphans, 'templates nothing renders, includes or extends: ' + ', '.join(orphans)


def _extends(app, name: str) -> str | None:
    node = next(iter(_ast(app, name).find_all(nodes.Extends)), None)
    return node.template.value if node is not None and isinstance(node.template, nodes.Const) else None


def test_pages_extend_the_layout(tpl_app):
    """Every page template (not a partial or a parts file) reaches layout.html through its {% extends %} chain, so
    the header, skip link, footer and trademark notice cannot go missing from one page."""
    off = []
    for name in _names(tpl_app):
        if not name.startswith(('pages/', 'errors/', 'auth/')) or Path(name).name.startswith('_'):
            continue
        seen, cur = set(), name
        while cur and cur != 'layout.html' and cur not in seen:
            seen.add(cur)
            cur = _extends(tpl_app, cur) if (TEMPLATES / cur).is_file() else None
        if cur != 'layout.html':
            off.append(name)
    assert not off, 'templates that do not extend layout.html: ' + ', '.join(off)
