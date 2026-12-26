# -*- coding: utf-8 -*-
"""Email the DS review page through Jarvis Mailer (the lab account's Apps Script; _Jarvis/app/mailer/Code.js). Only an
address on the mailer's own list can receive it; the address must also be in mail.json's lab list.

The deployed mailer has NO attachments: on 12-18 it answered ok/sent 1 and silently dropped the page. So the page goes
on GitHub and the email carries the link (--link). Without --link the script refuses, unless --attach is given after
the attachment deploy of Code.js has been confirmed.

    python -I send_review.py <page.html> <address> --link <github url> [--dry]
"""
import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

MAIL = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Jarvis', 'weekly', 'mail.json')

TEXT = """Hi,

Attached: the DS review page (one HTML file, opens in Chrome, Edge, Firefox or Safari; no internet needed).

What is in it:
- Recordings: every recording Sexton uses from our lab ({n}). For each, the DS separation figure (all DSs, DS1, DS2,
  where each DS's sinks sit, cells), and Sexton's probe placement on the atlas. The probe is drawn at its true length
  (64 x 20 um = 1.26 mm) with the DS CSD beside it on the same depth scale.
  Three quick calls per recording (Sexton's placement right or wrong, the DS call, the DS1/DS2 split) and notes.
  To correct a placement, drag the orange line (move it, or drag its bottom end to tilt it) or type the numbers.
- KCNT1: where it started: the seven recordings from your 12-17 picture, before and now, with a call and notes for each.
- Latest report: what every figure now does, the DS1/DS2 split, the DS sheet comparison, what happens with your feedback.

Your answers save in the browser as you go. When you are done, click "Save a copy with my feedback" (top right) and
reply with that file attached. The smaller .json download works too.

Your placements on our WT baseline recordings can become Sexton v4's training labels (leave-mice-out); mutant and CNO
days only score it.

Jarvis
"""

LINK_TEXT = """Hi,

Last night's email said the DS review page was attached, but the attachment did not come through (Jarvis Mailer cannot
send attachments yet). Here it is on GitHub instead:

{link}

GitHub will not show a file this big, so on that page click "Download raw file" (the download arrow at the top right
of the file box). Then open the downloaded DS_review_2026-12-18.html in Chrome, Edge, Firefox or Safari. No internet is
needed after that, and nothing you enter goes back to GitHub.

What is in it:
- Recordings: every recording Sexton uses from our lab ({n}). For each, the DS separation figure (all DSs, DS1, DS2,
  where each DS's sinks sit, cells), and Sexton's probe placement on the atlas. The probe is drawn at its true length
  (64 x 20 um = 1.26 mm) with the DS CSD beside it on the same depth scale.
  Three quick calls per recording (Sexton's placement right or wrong, the DS call, the DS1/DS2 split) and notes.
  To correct a placement, drag the orange line (move it, or drag its bottom end to tilt it) or type the numbers.
- KCNT1: where it started: the seven recordings from your 12-17 picture, before and now, with a call and notes for each.
- Latest report: what every figure now does, the DS1/DS2 split, the DS sheet comparison, what happens with your feedback.

Your answers save in the browser as you go (keep opening the same downloaded file). When you are done, click
"Save a copy with my feedback" (top right) and send that file back. The smaller .json download works too.

Your placements on our WT baseline recordings can become Sexton v4's training labels (leave-mice-out); mutant and CNO
days only score it.

Jarvis
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('page')
    ap.add_argument('to')
    ap.add_argument('--link', default='')
    ap.add_argument('--attach', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    if not a.link and not a.attach:
        raise SystemExit('the deployed mailer drops attachments: put the page on GitHub and pass --link <url>')
    cfg = json.load(open(MAIL, encoding='utf-8'))
    lab = {x.lower(): x for x in cfg.get('lab') or []}
    if a.to.lower() not in lab:
        raise SystemExit('that address is not on the lab list in mail.json')
    raw = open(a.page, 'rb').read()
    m = re.search(rb'"made":"[^"]*","n":(\d+)', raw)
    n = int(m.group(1)) if m else 0
    body = {'kind': 'weekly_email', 'secret': cfg['secret'], 'to': [lab[a.to.lower()]], 'html': ''}
    if a.link:
        body['subject'] = 'DS review page: download link (the attachment did not come through)'
        body['text'] = LINK_TEXT.format(n=n, link=a.link)
        print('link %s, page %.1f MB, %d recordings' % (a.link, len(raw) / 1e6, n))
    else:
        body['subject'] = 'DS review: Sexton placements and DS separation (for your feedback)'
        body['text'] = TEXT.format(n=n)
        body['attachments'] = [{'name': os.path.basename(a.page), 'type': 'text/html',
                                'b64': base64.b64encode(raw).decode('ascii')}]
        print('attachment %.1f MB, %d recordings' % (len(raw) / 1e6, n))
    if a.dry:
        print(body['subject'])
        print(body['text'])
    if a.dry:
        return
    req = urllib.request.Request(cfg['url'], data=json.dumps(body).encode('utf-8'),
                                 headers={'Content-Type': 'text/plain;charset=utf-8'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            text = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        raise SystemExit('the mailer answered %s %s' % (e.code, e.reason))
    try:
        got = json.loads(text)
    except ValueError:
        raise SystemExit('the mailer did not answer with JSON: %s' % re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text))[:300])
    print(json.dumps({k: got.get(k) for k in ('ok', 'sent', 'quota', 'error')}))
    if not got.get('ok'):
        sys.exit(1)


if __name__ == '__main__':
    main()
