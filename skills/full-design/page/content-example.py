# content-example.py: every block kind a design review page supports, as data for build.py.
# Copy this file to <the piece's page folder>/content.py and write your content in English;
# beside it goes privacy.txt listing patterns the page must never contain.
# Image paths are absolute or relative to the page folder. **bold** and `code` work in any text.
# IDs (parts, marks, switches) use lowercase letters, digits, and -, unique per page and round.
# Every section with marks or a choice must include a sheet so save status has a place to show.

TITLE = 'Component Design · Interface Redesign'
SEARCH = 'What this review sheet shows and what decisions it requests, in one sentence.'
EYEBROW = 'App · Redesign · Component · 1 Jan'
H1 = 'Component Design'
LEAD = 'Scope and time estimate: ten minutes, two decisions, and one open question. All data is synthetic. Marks save automatically.'
THREE = []  # up to three intro columns under the lead: [('Heading', ['paragraph', ...]), ...]
FOOT = 'Component design review · private page'
REC = 'Recommended'  # label shown on the recommended choice option
DRAFTS = 'plan-piece:'  # localStorage key prefix for browser drafts

SECS = [
    dict(id='changes', titulo='What changes', sub='First: what differs from what you previously approved.', blocks=[
        ('lead', 'One-sentence verdict for this section.'),
        ('vision', '"Exact owner requirement, verbatim."'),
        ('p', 'Supporting explanation paragraph.'),
        ('h', 'Subheading inside the section'),
        ('ul', ['First point', 'Second point']),
        ('ol', ['Step one', 'Step two']),
        ('contra', 'Not verified / known weak points', ['One known weak point stated explicitly']),
        ('diffs', 'Key differences', [('Item', 'previously X; now Y')]),
        ('note', 'Short secondary note.'),
        ('pair', 'Before and after', [('Before', 'a.png', 'Previous view. Synthetic data.'), ('After', 'b.png', 'Proposed view. Synthetic data.')]),
        ('marks', 'Proposals', 'One discrete decision per row.', [('changes-ok', 'Approve this component layout.')]),
        ('sheet', 'Your review note', ['What is missing or superfluous?'], 'Anything else', 'Free-text note'),
    ]),
    dict(id='zone', titulo='Layout zone', sub='', blocks=[
        ('fig', 'a.png', 'Standalone figure. Synthetic data.'),  # optional 4th arg: width percentage (20..100)
        ('compare', 'together', 'Two or three side by side', [('Light', 'a.png', 'Day theme.'), ('Dark', 'b.png', 'Night theme.')]),
        ('switch', 'widths', 'How does it adapt to viewport width?', 'In place', [('Wide', 'a.png', 'Desktop width.'), ('Narrow', 'b.png', 'Mobile width.')], 0),
    ]),
    dict(id='signoff', titulo='Open questions and sign-off', sub='', blocks=[
        ('choice', 'p1-shape', 'Which option?', 'Recommended option and what would change it.', [('a', 'Option A, shown above.'), ('b', 'Option B, lighter alternative.')], 'a'),
        ('choice', 'approval', 'Sign-off', 'What your approval triggers.', [('a', 'Approve for build'), ('b', 'Revise first')], None),
        ('sheet', 'Final notes', [], 'Anything to add', ''),
    ]),
]
