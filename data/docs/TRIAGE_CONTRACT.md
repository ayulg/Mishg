# Mishig triage contract (DRAFT - one config, one implementation)

Owner of questions and config: Nejat (`data/triage_config.json`).
Executes the rules: the single shared backend triage service (owner to be confirmed: Hasu or Marta).
Reviewers before real use: Marta + a safeguarding or support professional.
Ayantu's separate triage implementation is removed after migration; the assistant calls the shared API.

## Request (all fields optional; a missing field is NOT danger)
`danger_now`: yes | no | not_sure
`ongoing`: yes | no | not_sure
`accused`: staff | student | other | prefer_not_to_say   (context only, never used for ordering)
`evidence`: yes | no | not_sure                          (routing only)
`support`: counselling | lawyer | both | not_sure        (routing only)

## Errors
Any value outside the allowed list (or a non-object body) is rejected with HTTP 422. It is never turned into STANDARD.
Unknown fields are ignored and never returned.

## One implementation
The rules live only in `data/triage_config.json`. `scripts/triage.py` reads them (and refuses rules on accused/evidence/support).
The shared backend should import it or reimplement it reading the same file, and must pass `tests/test_triage_service_contract.py`.

## Response
```
{"band": "IMMEDIATE|HIGH|MEDIUM|STANDARD",
 "show": ["emergency_text"?, "acknowledgement", "safety_information", "service_directory", "choice_of_next_step"],
 "routing": {"support": "...", "evidence_available": true|false}}
```
No score. No credibility field. Same minimum response for every band.

## Urgency rules (draft)
IMMEDIATE: danger_now is yes or not_sure (emergency text first).
HIGH: ongoing = yes. MEDIUM: ongoing = not_sure. STANDARD: everything else, including skipped answers.
A band only sets the order a case officer sees requests in; it never limits what a person is shown.

## Open for the team
- Question IDs: this contract uses danger_now/ongoing/accused/evidence/support. Ayantu's old q1_safe...q6_want IDs retire after migration.
- Whether to keep the `accused` question at all (safeguarding reviewer to decide).
