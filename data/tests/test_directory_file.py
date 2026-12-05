import csv, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROWS = list(csv.DictReader(open(ROOT / 'data' / 'service_directory.csv', encoding='utf-8-sig')))


def test_all_four_service_types_present():
    assert {r['service_type'] for r in ROWS} == {'one_stop_centre', 'legal_aid', 'shelter', 'counselling'}


def test_every_row_has_source_and_is_draft_until_human_confirmed():
    for r in ROWS:
        assert r['source_url'] and r['source_url'] != 'UNVERIFIED'
        assert r['status'] == 'draft'
        assert 'UNVERIFIED' in r['verified_by']


def test_confidential_shelters_publish_no_street_address():
    for r in ROWS:
        if r['service_type'] == 'shelter':
            assert r['address'].startswith('CONFIDENTIAL')
