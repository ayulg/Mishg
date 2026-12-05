"""Contract test for the SHARED triage service (for Ayantu and the backend owner).

Run against the real service once it exists:
    $env:TRIAGE_URL = "http://127.0.0.1:8000/api/triage"      # PowerShell
    python -m pytest tests/test_triage_service_contract.py -q
Without TRIAGE_URL the tests are skipped. docs/TRIAGE_CONTRACT.md is the spec.
Uses only the standard library (no extra install)."""
import json
import os
import urllib.error
import urllib.request

import pytest

URL = os.environ.get('TRIAGE_URL')
pytestmark = pytest.mark.skipif(not URL, reason='set TRIAGE_URL to test the shared triage service')

BANDS = {'IMMEDIATE', 'HIGH', 'MEDIUM', 'STANDARD'}
MINIMUM = {'acknowledgement', 'safety_information', 'service_directory', 'choice_of_next_step'}


def call(payload):
    req = urllib.request.Request(URL, data=json.dumps(payload).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, None


def flat_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k.lower()
            yield from flat_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from flat_keys(v)


def test_response_shape():
    status, body = call({'danger_now': 'no', 'ongoing': 'yes'})
    assert status == 200
    assert body['band'] in BANDS
    assert isinstance(body['show'], list)
    assert set(body['routing']) == {'support', 'evidence_available'}


def test_no_score_or_credibility_anywhere_in_response():
    _, body = call({'danger_now': 'no', 'ongoing': 'yes', 'accused': 'staff', 'evidence': 'yes'})
    banned = ('score', 'credib', 'fake', 'false', 'unlikely', 'level_id')
    for key in flat_keys(body):
        assert not any(b in key for b in banned), key


def test_danger_yes_or_not_sure_is_immediate_with_emergency_first():
    for v in ('yes', 'not_sure'):
        _, body = call({'danger_now': v})
        assert body['band'] == 'IMMEDIATE'
        assert body['show'][0] == 'emergency_text'


def test_skipping_questions_is_never_danger():
    for payload in ({}, {'danger_now': None}, {'ongoing': None, 'support': None}):
        status, body = call(payload)
        assert status == 200
        assert body['band'] == 'STANDARD'


def test_urgency_rules():
    assert call({'danger_now': 'no', 'ongoing': 'yes'})[1]['band'] == 'HIGH'
    assert call({'danger_now': 'no', 'ongoing': 'not_sure'})[1]['band'] == 'MEDIUM'
    assert call({'danger_now': 'no', 'ongoing': 'no'})[1]['band'] == 'STANDARD'


def test_accused_evidence_support_never_change_band_or_response():
    base = call({'danger_now': 'no', 'ongoing': 'yes'})[1]
    for acc in ('staff', 'student', 'other', 'prefer_not_to_say'):
        for ev in ('yes', 'no', 'not_sure'):
            for sup in ('both', 'lawyer', 'counselling', 'not_sure'):
                body = call({'danger_now': 'no', 'ongoing': 'yes', 'accused': acc,
                             'evidence': ev, 'support': sup})[1]
                assert body['band'] == base['band']
                assert body['show'] == base['show']


def test_every_band_gets_the_same_minimum_response():
    for payload in ({}, {'ongoing': 'yes'}, {'ongoing': 'not_sure'}, {'danger_now': 'yes'}):
        assert MINIMUM <= set(call(payload)[1]['show'])


def test_invalid_input_is_rejected_cleanly_not_a_server_error():
    for payload in ({'danger_now': 'maybe'}, {'ongoing': 123}, {'support': ['x']}):
        status, _ = call(payload)
        assert status in (400, 422), (payload, status)


def test_identifying_fields_are_not_echoed_back():
    _, body = call({'danger_now': 'no', 'name': 'Test Person', 'phone': '0911000000', 'notes': 'free text'})
    text = json.dumps(body).lower()
    for leaked in ('test person', '0911000000', 'free text'):
        assert leaked not in text
