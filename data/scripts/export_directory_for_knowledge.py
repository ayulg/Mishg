"""Controlled export: verified, approved directory rows -> DRAFT knowledge records
for Ayantu to review. A row is exported only if status == approved AND the whole row
passes row_problems(). Exported records always have approved=False (Ayantu approves).
Record fields follow the knowledge_base.json fields listed in the team review
(id, topic, language, question, answer, keywords, source_name, source_url, approved);
confirm the exact schema with Ayantu. English only until am/om names are reviewed."""
import csv
import datetime
import json
import re
import sys

COLUMNS = ['id', 'service_type', 'name_en', 'name_am', 'name_om', 'region', 'city', 'address',
           'phone', 'hours', 'languages', 'cost', 'source_url', 'last_verified', 'verified_by', 'status']
SERVICE_TYPES = {'one_stop_centre', 'legal_aid', 'shelter', 'counselling'}
MUST_BE_VERIFIED = ('id', 'name_en', 'city', 'phone', 'address', 'source_url', 'last_verified', 'verified_by')
URL_RE = re.compile(r'^https?://[^\s/]+\.[^\s/]+\S*$')


def load_rows(path='data/service_directory.csv'):
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError('service_directory.csv is missing columns: ' + ', '.join(missing))
        return list(reader)


def row_problems(r):
    """Everything that stops an APPROVED row from being shown or exported."""
    p = []
    if r.get('service_type') not in SERVICE_TYPES:
        p.append('service_type must be one of ' + ', '.join(sorted(SERVICE_TYPES)))
    conf_ok = r.get('service_type') in ('shelter', 'counselling')
    address = (r.get('address') or '').strip()
    confidential = address.startswith('CONFIDENTIAL')
    if confidential and not conf_ok:
        p.append('only shelter/counselling rows may use a CONFIDENTIAL address')
    for k in MUST_BE_VERIFIED:
        if k == 'address' and confidential and conf_ok:
            continue  # referral-only shelter: address deliberately not published
        v = (r.get(k) or '').strip()
        if not v:
            p.append(f'{k} is empty')
        elif 'unverified' in v.lower():
            p.append(f'{k} is unverified')
    lv = (r.get('last_verified') or '').strip()
    if lv and 'unverified' not in lv.lower():
        try:
            datetime.date.fromisoformat(lv)
        except ValueError:
            p.append('last_verified must be a real date like 2026-12-05')
    urls = [u.strip() for u in (r.get('source_url') or '').split(';') if u.strip()]
    if not urls or not all(URL_RE.match(u) for u in urls):
        p.append('source_url must be one or more http(s) URLs separated by ;')
    return p


def check_directory(path='data/service_directory.csv'):
    """Whole-file check used by validate_data.py: schema, duplicate ids, approved rows."""
    problems = []
    rows = load_rows(path)
    seen = set()
    for r in rows:
        if r['id'] in seen:
            problems.append(f"{r['id']}: duplicate id")
        seen.add(r['id'])
        if r['status'] not in ('draft', 'approved'):
            problems.append(f"{r['id']}: status must be draft or approved")
        if r['status'] == 'approved':
            problems += [f"{r['id']}: {x}" for x in row_problems(r)]
    return problems


def export(path='data/service_directory.csv'):
    out = []
    for r in load_rows(path):
        if r['status'] != 'approved' or row_problems(r):
            continue
        answer = f"{r['name_en']}, {r['city']}. Phone: {r['phone']}. Address: {r['address']}."
        hours = (r['hours'] or '').strip()
        if hours and 'unverified' not in hours.lower():
            answer += f' Hours: {hours}.'
        out.append({'id': f"dir-{r['id']}-en", 'topic': r['service_type'], 'language': 'en',
                    'question': f"How can I contact {r['name_en']}?", 'answer': answer,
                    'keywords': [r['service_type'], r['name_en'], r['city']],
                    'source_name': r['name_en'], 'source_url': r['source_url'].split(';')[0].strip(),
                    'approved': False})
    return out


if __name__ == '__main__':
    json.dump(export(*sys.argv[1:2]), sys.stdout, ensure_ascii=False, indent=2)
    print()
