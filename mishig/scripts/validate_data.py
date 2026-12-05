"""Validate Mishig data files before every commit.
  python scripts/validate_data.py            -> checks structure; BLOCKED items only warn
  python scripts/validate_data.py --release  -> ALSO fails if anything is blocked, empty,
                                                 or still marked UNVERIFIED (permission to publish)
"""
import json
import sys

from export_directory_for_knowledge import check_directory
from triage import check_config, load_config

release = '--release' in sys.argv
ok = True

# 1. service directory
for problem in check_directory('data/service_directory.csv'):
    print('directory:', problem)
    ok = False

if release:
    from export_directory_for_knowledge import load_rows
    if not any(r['status'] == 'approved' for r in load_rows('data/service_directory.csv')):
        print('release blocked: no approved directory rows (nothing verified to show survivors)')
        ok = False

# 2. fixed text
with open('shared/fixed_text.json', encoding='utf-8') as f:
    data = json.load(f)
for key, v in data.items():
    for lang in ('en', 'am', 'om'):
        if not v.get(lang):
            print('empty text (fill before demo):', key, lang)
            if release:
                ok = False
    if not v.get('review'):
        print('missing review marker:', key)
        ok = False
    if v.get('blocked_until'):
        print('BLOCKED (do not publish):', key, '-', v['blocked_until'])
        if release:
            ok = False
    if release and str(v.get('review', '')).startswith('UNVERIFIED'):
        print('release blocked, still unverified:', key)
        ok = False

# 3. triage config
with open('data/triage_config.json', encoding='utf-8') as f:
    raw = f.read().lower()
for bad in ('credib', 'fake', 'unlikely', 'false_report'):
    if bad in raw:
        print('forbidden word in triage_config.json:', bad)
        ok = False
cfg = json.loads(raw)
if 'scoring' in cfg or 'score' in raw.replace('score_', ''):
    print('triage_config.json: no scoring allowed (urgency only)')
    ok = False
try:
    check_config(load_config())
except ValueError as e:
    print('triage_config.json:', e)
    ok = False
if release and 'draft' in str(load_config().get('status', '')).lower():
    print('release blocked: triage rules are still DRAFT (need Marta + safeguarding approval)')
    ok = False

sys.exit(0 if ok else 1)
