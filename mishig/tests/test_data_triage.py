import copy, itertools, json, pathlib
import pytest
from triage import triage

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / 'data' / 'triage_config.json').read_text(encoding='utf-8'))
YNS = ('yes', 'no', 'not_sure', None)


def test_danger_yes_or_not_sure_always_immediate_with_emergency_first():
    for d in ('yes', 'not_sure'):
        r = triage({'danger_now': d, 'ongoing': 'no', 'accused': 'other'})
        assert r['band'] == 'IMMEDIATE'
        assert r['show'][0] == 'emergency_text'


def test_skipping_is_not_danger():
    assert triage({})['band'] == 'STANDARD'
    assert triage({'danger_now': None})['band'] == 'STANDARD'
    assert triage(None)['band'] == 'STANDARD'


def test_urgency_bands():
    assert triage({'danger_now': 'no', 'ongoing': 'yes'})['band'] == 'HIGH'
    assert triage({'danger_now': 'no', 'ongoing': 'not_sure'})['band'] == 'MEDIUM'
    assert triage({'danger_now': 'no', 'ongoing': 'no'})['band'] == 'STANDARD'


def test_accused_evidence_support_never_change_band_or_response():
    for d, o in itertools.product(YNS, YNS):
        base = triage({'danger_now': d, 'ongoing': o})
        for acc, ev, sup in itertools.product(
                ('staff', 'student', 'other', 'prefer_not_to_say', None),
                ('yes', 'no', 'not_sure', None),
                ('both', 'lawyer', 'counselling', 'not_sure', None)):
            r = triage({'danger_now': d, 'ongoing': o, 'accused': acc, 'evidence': ev, 'support': sup})
            assert r['band'] == base['band']
            assert r['show'] == base['show']


def test_every_band_gets_same_minimum_response():
    required = set(CFG['minimum_response_for_every_band'])
    for a in ({}, {'ongoing': 'yes'}, {'ongoing': 'not_sure'}, {'danger_now': 'yes'}):
        assert required <= set(triage(a)['show'])


def test_no_score_or_credibility_in_output():
    r = triage({'danger_now': 'no', 'ongoing': 'yes', 'accused': 'staff', 'evidence': 'yes'})
    assert set(r) == {'band', 'show', 'routing'}
    assert set(r['routing']) == {'support', 'evidence_available'}
    assert r['band'] in {'IMMEDIATE', 'HIGH', 'MEDIUM', 'STANDARD'}


def test_config_is_the_single_source_of_truth():
    cfg = copy.deepcopy(CFG)
    cfg['urgency_rules']['MEDIUM'] = {'ongoing': ['no']}  # changed rule in the JSON...
    assert triage({'ongoing': 'no'}, cfg)['band'] == 'MEDIUM'  # ...changes behaviour
    assert triage({'ongoing': 'no'})['band'] == 'STANDARD'     # default config unchanged
    assert CFG['never_used_for_ordering'] == ['accused', 'evidence', 'support']
    assert CFG['skipping_is_not_danger'] is True
    assert 'scoring' not in CFG


def test_rules_on_accused_evidence_support_are_refused():
    for field, val in (('accused', 'staff'), ('evidence', 'yes'), ('support', 'both')):
        cfg = copy.deepcopy(CFG)
        cfg['urgency_rules']['HIGH'] = {field: [val]}
        with pytest.raises(ValueError):
            triage({}, cfg)


def test_invalid_values_are_rejected_not_silently_standard():
    bad_inputs = [{'danger_now': 'maybe'}, {'ongoing': 'invalid_value'}, {'danger_now': 1},
                  {'support': ['both']}, {'accused': 'boss'}, {'evidence': True}, 'yes', [1, 2]]
    for bad in bad_inputs:
        with pytest.raises(ValueError):
            triage(bad)


def test_unknown_fields_ignored_and_never_returned():
    r = triage({'danger_now': 'no', 'name': 'Test Person', 'phone': '0911000000'})
    assert 'test person' not in json.dumps(r).lower() and '0911000000' not in json.dumps(r)
    assert r['band'] == 'STANDARD'


def test_config_questions_optional_and_no_identity_question():
    ids = [q['id'] for q in CFG['questions']]
    assert ids == ['danger_now', 'ongoing', 'accused', 'evidence', 'support']
    assert all(q['optional'] for q in CFG['questions'])
    uses = {q['id']: q['use'] for q in CFG['questions']}
    assert uses['danger_now'] == 'urgency' and uses['ongoing'] == 'urgency'
    assert all(uses[k] != 'urgency' for k in ('accused', 'evidence', 'support'))


def test_all_three_languages_on_every_question_and_option():
    for q in CFG['questions']:
        assert all(q['text'].get(l) for l in ('en', 'am', 'om'))
        for o in q['options']:
            assert all(o.get(l) for l in ('en', 'am', 'om'))
