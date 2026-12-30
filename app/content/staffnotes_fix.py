"""Old staff-note defaults retired by the staff visual pass (finding FVSC-22, 2026-11-12).

This module defines no blocks. Its SUPERSEDED table lists the exact defaults that the pass replaced, so a database row
that still holds one moves to the new default at boot even if a staff save marked it edited (rows nobody touched move
anyway; app/migrations/000_base.py). Rows staff actually reworded keep their words.

Why the old words went (owner COPY STANDARDS: Title Case for the names of pages): the notes that only signed-in staff
see named the staff page "Website content"; its menu label and page title are "Website Content".
"""

SUPERSEDED = {
    'calgames_host_preview': [
        'Staff preview: visitors cannot see this band until it is published in Website content, CalGames.',
    ],
    'merch_store_missing': [
        'The store link is empty. Add it under Website content, Merch.',
    ],
    'resources_preview_note': [
        'Preview for staff: visitors do not see this section until it is published in Website content.',
    ],
    'staff_preview_note': [
        'Preview for staff: visitors do not see this section until it is published in Website content.',
    ],
    'sponsor_preview_note': [
        'Preview for staff: visitors do not see this section until it is published in Website content.',
    ],
}
