import csv, os, tempfile
import pytest
from export_directory_for_knowledge import export, check_directory, load_rows, row_problems

COLS = 'id,service_type,name_en,name_am,name_om,region,city,address,phone,hours,languages,cost,source_url,last_verified,verified_by,status'.split(',')


def write(rows):
    fd, path = tempfile.mkstemp(suffix='.csv')
    with os.fdopen(fd, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({**{c: 'UNVERIFIED' for c in COLS}, **r})
    return path


GOOD = dict(id='T1', service_type='counselling', name_en='Test Centre', city='Testville', address='1 Test St',
            phone='000-TEST', hours='UNVERIFIED', source_url='https://example.org', last_verified='2026-12-05',
            verified_by='Nejat', status='approved')


def test_draft_rows_never_exported():
    assert export(write([{**GOOD, 'status': 'draft'}])) == []


def test_approved_row_with_unverified_field_not_exported():
    assert export(write([{**GOOD, 'phone': 'UNVERIFIED'}])) == []
    assert export(write([{**GOOD, 'source_url': ''}])) == []


def test_verified_row_exported_as_draft_knowledge_without_unverified_hours():
    out = export(write([GOOD]))
    assert len(out) == 1
    assert out[0]['approved'] is False
    assert 'UNVERIFIED' not in out[0]['answer']


def test_real_directory_exports_nothing_yet():
    assert export() == []


def test_confidential_shelter_can_be_exported_without_street_address():
    shelter = {**GOOD, 'service_type': 'shelter', 'address': 'CONFIDENTIAL - referral only (location not public)'}
    out = export(write([shelter]))
    assert len(out) == 1 and 'CONFIDENTIAL' in out[0]['answer']


def test_confidential_address_not_allowed_for_other_types():
    legal = {**GOOD, 'service_type': 'legal_aid', 'address': 'CONFIDENTIAL - referral only'}
    assert export(write([legal])) == []


def test_unverified_check_is_case_insensitive():
    assert export(write([{**GOOD, 'phone': 'Unverified'}])) == []
    assert export(write([{**GOOD, 'address': 'unverified - ask'}])) == []


def test_bad_date_and_bad_urls_rejected():
    assert export(write([{**GOOD, 'last_verified': '05/12/2026'}])) == []
    assert export(write([{**GOOD, 'last_verified': '2026-13-45'}])) == []
    assert export(write([{**GOOD, 'source_url': 'example.org'}])) == []
    assert export(write([{**GOOD, 'source_url': 'https://example.org ; not a url'}])) == []


def test_multiple_valid_urls_allowed_and_first_exported():
    out = export(write([{**GOOD, 'source_url': 'https://example.org/a ; https://example.org/b'}]))
    assert out[0]['source_url'] == 'https://example.org/a'


def test_blank_or_missing_core_fields_rejected():
    for k in ('name_en', 'city', 'id', 'verified_by'):
        assert export(write([{**GOOD, k: ''}])) == [], k
    assert row_problems({**GOOD, 'service_type': 'clinic'})


def test_missing_columns_rejected():
    fd, path = tempfile.mkstemp(suffix='.csv')
    with os.fdopen(fd, 'w', newline='', encoding='utf-8') as f:
        f.write('id,service_type,name_en\nX,shelter,Test\n')
    with pytest.raises(ValueError):
        load_rows(path)


def test_duplicate_ids_and_bad_status_found_by_check_directory():
    problems = check_directory(write([GOOD, {**GOOD}, {**GOOD, 'id': 'T2', 'status': 'maybe'}]))
    assert any('duplicate id' in p for p in problems)
    assert any('status must be' in p for p in problems)
