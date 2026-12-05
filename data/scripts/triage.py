"""Mishig triage v3: orders Level 2 requests by URGENCY only (DRAFT rules).

- data/triage_config.json is the SINGLE source of truth: rules, allowed values and
  the minimum response are all read from it. Change the JSON and behaviour changes.
- Only fields named in urgency_rules can change the band; accused, evidence and
  support can never be used (refused at load time).
- Skipped answers (missing or None) are fine and are never treated as danger.
- Invalid values are REJECTED with ValueError (the service answers 422); they are
  never silently turned into a lower band.
- No score, no credibility field. Every band gets the same minimum response.
Rules must be approved by Marta and a safeguarding professional before real use.
"""
import functools
import json
import pathlib

CONFIG_PATH = pathlib.Path(__file__).resolve().parents[1] / 'data' / 'triage_config.json'
BAND_ORDER = ('IMMEDIATE', 'HIGH', 'MEDIUM')  # checked in this order; otherwise STANDARD


@functools.lru_cache(maxsize=None)
def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load_config(path=CONFIG_PATH):
    return _load(str(path))


def allowed_values(cfg):
    return {q['id']: {o['value'] for o in q['options']} for q in cfg['questions']}


def check_config(cfg):
    allowed = allowed_values(cfg)
    banned = set(cfg['never_used_for_ordering'])
    for band, rule in cfg['urgency_rules'].items():
        if band == 'STANDARD':
            continue
        for field, values in rule.items():
            if field in banned:
                raise ValueError(f'{field} may never be used for ordering')
            if field not in allowed or not set(values) <= allowed[field]:
                raise ValueError(f'rule for {band} uses unknown field or value: {field}')


def validate(answers, cfg):
    if answers is None:
        return {}
    if not isinstance(answers, dict):
        raise ValueError('answers must be an object')
    allowed = allowed_values(cfg)
    for field, value in answers.items():
        if field in allowed and value is not None:
            if not isinstance(value, str) or value not in allowed[field]:
                raise ValueError(f'invalid value for {field}')
    return answers  # unknown fields are ignored, never used, never returned


def triage(answers, config=None):
    cfg = config if config is not None else load_config()
    check_config(cfg)
    a = validate(answers, cfg)
    band = 'STANDARD'  # includes skipped answers
    for name in BAND_ORDER:
        rule = cfg['urgency_rules'][name]
        if any(a.get(field) in values for field, values in rule.items()):
            band = name
            break
    show = list(cfg['minimum_response_for_every_band'])
    if band == 'IMMEDIATE':
        show = ['emergency_text'] + show  # emergency text always first
    return {
        'band': band,
        'show': show,
        # routing info for the case officer; never affects band or access
        'routing': {'support': a.get('support'),
                    'evidence_available': a.get('evidence') == 'yes'},
    }
