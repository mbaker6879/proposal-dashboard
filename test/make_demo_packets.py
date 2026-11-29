"""Fictional proposal packets for the Proposal Dashboard demo workspace.
Every page is watermarked DEMO. Operators, addresses, people, wells and figures are invented."""
import json, sys, datetime as dt
from reportlab import rl_config
rl_config.pageCompression = 1
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

OPS = {
 'Sandhill Crane Operating': ('Sandhill Crane Operating, LLC', 'Demo address only, Midland, Texas', 'R. Hale, Senior Landman (fictional)'),
 'Mesquite Flats Energy': ('Mesquite Flats Energy, LP', 'Demo address only, Midland, Texas', 'C. Ortega, Land Manager (fictional)'),
 'Lone Windmill Operating': ('Lone Windmill Operating Company', 'Demo address only, Midland, Texas', 'J. Pruitt, Landman (fictional)'),
 'Two Forks Petroleum': ('Two Forks Petroleum, LLC', 'Demo address only, Midland, Texas', 'M. Vance, Land Supervisor (fictional)'),
}
WI = {'Demo Minerals I, LLC': 0.0125, 'Demo Minerals II, LLC': 0.009375, 'Demo Royalty Partners, LP': 0.015625}
FORM = {'Bluestem': 'Wolfcamp A', 'Coyote': 'Lower Spraberry', 'Harper': 'Wolfcamp B', 'Antelope': 'Jo Mill'}

ss = getSampleStyleSheet()
H = ParagraphStyle('h', parent=ss['Title'], fontName='Helvetica-Bold', fontSize=15, alignment=0, spaceAfter=2)
SUB = ParagraphStyle('s', parent=ss['Normal'], fontName='Helvetica', fontSize=9, textColor=colors.HexColor('#555555'))
B = ParagraphStyle('b', parent=ss['Normal'], fontName='Helvetica', fontSize=10.5, leading=14.5, spaceAfter=7)
SH = ParagraphStyle('sh', parent=B, fontName='Helvetica-Bold', fontSize=11.5, spaceBefore=6)


def money(x): return '${:,.0f}'.format(x)
def longdate(s): d = dt.date.fromisoformat(s); return d.strftime('%B %-d, %Y')


def wm(c, d):
    c.saveState(); c.setFont('Helvetica-Bold', 64); c.setFillColor(colors.Color(0.82, 0.2, 0.18, alpha=0.12))
    c.translate(4.25 * inch, 5.5 * inch); c.rotate(35); c.drawCentredString(0, 0, 'DEMO  FICTIONAL'); c.restoreState()
    c.saveState(); c.setFont('Helvetica', 7.5); c.setFillColor(colors.HexColor('#777777'))
    c.drawString(0.75 * inch, 0.5 * inch, 'Demonstration document for the Proposal Dashboard. All companies, people, wells, locations and figures are fictional.')
    c.drawRightString(7.75 * inch, 0.5 * inch, f'Page {d.page}'); c.restoreState()


def afe_lines(r):
    t = int(r['afe'])
    if r['type'] == 'Workover':
        parts = [('Workover rig and crew', .34), ('Downhole equipment and materials', .38), ('Services (wireline, fishing, chemicals)', .14), ('Supervision and overhead', .05), ('Contingency (10%)', .09)]
    else:
        parts = [('Drilling, intangible', .27), ('Drilling, tangible (casing, wellhead)', .07), ('Completion, intangible (stimulation)', .44), ('Completion, tangible (tubing, artificial lift)', .06), ('Facilities and flowlines', .10), ('Contingency', .06)]
    out, acc = [], 0
    for i, (n, f) in enumerate(parts):
        v = t - acc if i == len(parts) - 1 else round(t * f, -2)
        acc += v; out.append((n, v))
    return out


def packet(r, path):
    op, addr, signer = OPS[r['operator']]
    wi = WI.get(r['entity'], 0.0125)
    form = next((v for k, v in FORM.items() if r['well'].startswith(k)), 'Wolfcamp A')
    rig = r.get('rig') in (True, 'true')
    wo = r['type'] == 'Workover'
    days = '48 hours' if rig else f"thirty ({r['period']}) days"
    doc = SimpleDocTemplate(path, pagesize=letter, leftMargin=.75 * inch, rightMargin=.75 * inch, topMargin=.7 * inch, bottomMargin=.8 * inch,
                            title=f"DEMO proposal packet: {r['well']}", author=f'{op} (fictional)')
    s = []
    # page 1 letter
    s += [Paragraph(op.upper(), H), Paragraph(addr + ' &nbsp;|&nbsp; Fictional operator for demonstration', SUB), Spacer(1, 16)]
    s += [Paragraph(longdate(r['received']) if True else '', B), Paragraph('<b>Via certified mail</b>', B)]
    s += [Paragraph(f"{r['entity']}<br/>Attn: Land Department<br/>Demo address only", B), Spacer(1, 4)]
    what = 'Proposed Workover Operation' if wo else ('Proposal to Drill (Rig on Location)' if rig else 'Well Proposal and Election to Participate')
    s += [Paragraph(f"<b>Re: {what}<br/>{r['well']}<br/>{r['county']} County, Texas (demo legal description: Section 14, Block 37, fictional survey)</b>", B)]
    s += [Paragraph('Dear Working Interest Owner:', B)]
    if wo:
        body = (f"{op} (\"Operator\"), as operator under the Joint Operating Agreement covering the referenced lease, proposes the following operation on the "
                f"<b>{r['well']}</b>. The well has shown declining production and the proposed work is expected to restore it. The enclosed Authority for "
                f"Expenditure (AFE) estimates the total cost at <b>{money(int(r['afe']))}</b> (8/8ths).")
        body2 = ("Please indicate your election on the enclosed ballot and return one signed copy, with a signed AFE if you elect to participate, "
                 f"within {days} of receipt. A party that fails to respond within that period is deemed to have elected not to participate, as provided in the "
                 "Joint Operating Agreement. Operator intends to proceed with the operation regardless of the elections received.")
    else:
        body = (f"{op} (\"Operator\") proposes to drill the <b>{r['well']}</b>, a horizontal well targeting the {form} formation with an approximate "
                f"lateral length of 10,000 feet and a total measured depth of approximately 19,500 feet. The enclosed Authority for Expenditure (AFE) estimates "
                f"the total cost to drill, complete and equip the well at <b>{money(int(r['afe']))}</b> (8/8ths).")
        if rig:
            body += ' A drilling rig is currently on location.'
        body2 = (f"Your records reflect a working interest of {wi:.6f} in the proposed unit, for an estimated share of {money(int(r['afe']) * wi)}. "
                 f"Please indicate your election on the enclosed ballot and return one signed copy within {days} of receipt. Failure to respond within that "
                 "period will be deemed an election not to participate, and the non-consent provisions of the Joint Operating Agreement will apply.")
    s += [Paragraph(body, B), Paragraph(body2, B)]
    s += [Paragraph('Should you have questions regarding this proposal, please contact the undersigned. We appreciate your prompt attention.', B), Spacer(1, 10)]
    s += [Paragraph('Sincerely,', B), Spacer(1, 18), Paragraph(signer, B), Paragraph('Enclosures: Authority for Expenditure; Election Ballot', SUB)]
    s.append(PageBreak())
    # page 2 AFE
    s += [Paragraph('AUTHORITY FOR EXPENDITURE', H), Paragraph(f"{op} (fictional) &nbsp;|&nbsp; AFE No. DEMO-{abs(hash(r['well'])) % 90000 + 10000}", SUB), Spacer(1, 12)]
    info = [['Well', r['well']], ['County', f"{r['county']} County, Texas"], ['Operation', 'Workover' if wo else f'Drill and complete, horizontal ({form})'],
            ['AFE date', longdate(r['received'])], ['Owner', r['entity']], ['Owner working interest', f'{wi:.6f} (demo)']]
    t = Table(info, colWidths=[1.9 * inch, 5.1 * inch])
    t.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 10), ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LINEBELOW', (0, -1), (-1, -1), .5, colors.grey)]))
    s += [t, Spacer(1, 14)]
    rows = [['Category', 'Gross (8/8ths)', 'Owner share']]
    for n, v in afe_lines(r): rows.append([n, money(v), money(v * wi)])
    rows.append(['Total estimated cost', money(int(r['afe'])), money(int(r['afe']) * wi)])
    t2 = Table(rows, colWidths=[3.9 * inch, 1.6 * inch, 1.5 * inch])
    t2.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 10), ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10), ('FONT', (0, -1), (-1, -1), 'Helvetica-Bold', 10),
                            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e9e9e4')),
                            ('LINEABOVE', (0, -1), (-1, -1), 1, colors.black), ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('TOPPADDING', (0, 0), (-1, -1), 5),
                            ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f6f6f3')])]))
    s += [t2, Spacer(1, 14)]
    s += [Paragraph('This AFE is an estimate only. Each participating party will be billed its share of actual costs incurred. Approval of this AFE does not limit '
                    'the costs of the operation to the amounts shown.', SUB), Spacer(1, 26)]
    sig = Table([['Approved by owner:', '', 'Date:', ''], ['', 'Signature, title', '', '']], colWidths=[1.4 * inch, 3.1 * inch, .6 * inch, 1.9 * inch])
    sig.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 10), ('LINEBELOW', (1, 0), (1, 0), .7, colors.black), ('LINEBELOW', (3, 0), (3, 0), .7, colors.black),
                             ('FONT', (1, 1), (1, 1), 'Helvetica', 8), ('TEXTCOLOR', (1, 1), (1, 1), colors.grey)]))
    s += [sig, PageBreak()]
    # page 3 ballot
    s += [Paragraph('ELECTION BALLOT', H), Paragraph(f"{r['well']} &nbsp;|&nbsp; {r['county']} County, Texas &nbsp;|&nbsp; {op} (fictional)", SUB), Spacer(1, 12)]
    s += [Paragraph(f"Owner: <b>{r['entity']}</b> &nbsp;&nbsp; Working interest: <b>{wi:.6f}</b> (demo)", B),
          Paragraph(f"Response due within <b>{days}</b> of receipt.", B), Spacer(1, 6)]
    opts = [('ELECTS TO PARTICIPATE', f"in the proposed {'operation' if wo else 'well'} and returns a signed AFE.")]
    opts.append(('ELECTS NOT TO PARTICIPATE', 'and understands that the non-consent provisions of the Joint Operating Agreement apply (demo: 300% recovery penalty).'))
    if not wo: opts.append(('ELECTS TO DISCUSS A SALE OR ASSIGNMENT', 'of its interest in lieu of participating. Operator will contact the owner.'))
    for a, b in opts:
        bx = Table([['', Paragraph(f'<b>{a}</b> {b}', B)]], colWidths=[.35 * inch, 6.65 * inch])
        bx.setStyle(TableStyle([('BOX', (0, 0), (0, 0), 1, colors.black), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (1, 0), (1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
        s += [bx, Spacer(1, 10)]
    s += [Spacer(1, 22)]
    sig2 = Table([['By:', '', 'Date:', ''], ['', 'Name and title', '', '']], colWidths=[.5 * inch, 4 * inch, .6 * inch, 1.9 * inch])
    sig2.setStyle(TableStyle([('FONT', (0, 0), (-1, -1), 'Helvetica', 10), ('LINEBELOW', (1, 0), (1, 0), .7, colors.black), ('LINEBELOW', (3, 0), (3, 0), .7, colors.black),
                              ('FONT', (1, 1), (1, 1), 'Helvetica', 8), ('TEXTCOLOR', (1, 1), (1, 1), colors.grey)]))
    s += [sig2, Spacer(1, 18), Paragraph('Return one signed copy to the Operator at the address shown on the proposal letter (demo address only).', SUB)]
    doc.build(s, onFirstPage=wm, onLaterPages=wm)


if __name__ == '__main__':
    recs = json.load(open(sys.argv[1]))
    for r in recs:
        packet(r, f"{sys.argv[2]}/{r['id']}.pdf")
    print('built', len(recs))
