"""About WRRF, the Board of Directors and Interns (data for app/templates/pages/about.html, board.html, interns.html)."""
from __future__ import annotations

from flask import Blueprint

from .. import db
from ..queries import people
from ..views import render_page

bp = Blueprint('about', __name__)

GOVERNANCE_SLUG = 'governance'   # the "Governing Documents and Policies" folder in the document library
POLICY_LIMIT = 6


def _split_leads(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    leads = [p for p in rows if p.get('is_lead')]
    return leads, [p for p in rows if not p.get('is_lead')]


def governance_documents(limit: int = POLICY_LIMIT) -> list[dict]:
    """Public documents in the governance folder, newest first. Never raises: the page works without them."""
    try:
        return db.all(
            "SELECT d.id, d.title, d.size, d.mime, d.original_name, d.uploaded_at, d.updated_at "
            "FROM documents d JOIN doc_categories c ON c.id = d.category_id "
            "WHERE c.slug = ? AND d.visibility = 'public' AND COALESCE(d.status, 'draft') IN ('adopted', 'filed') "   # drafts never sit under governing documents (#6)
            "ORDER BY d.uploaded_at DESC, d.id DESC LIMIT ?",
            [GOVERNANCE_SLUG, int(limit)])
    except Exception:
        return []


@bp.get('/about')
def index():
    board = people('board')
    interns = people('intern')
    return render_page('pages/about.html', section='about', board=board, interns=interns,
                       policy_docs=governance_documents())


@bp.get('/board')
def board():
    leads, others = _split_leads(people('board'))
    return render_page('pages/board.html', section='about', leads=leads, others=others)


@bp.get('/interns')
def interns():
    leads, others = _split_leads(people('intern'))
    return render_page('pages/interns.html', section='about', leads=leads, others=others)
