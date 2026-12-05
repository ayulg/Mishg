# Mishig data notes (Nejat) - prototype, not a production service

Python version used: fill in after running `py --version` (match Ayantu's).

## Verification status
| Item | Status |
|---|---|
| Triage rules (urgency only, no score) | DRAFT v2 - review by Marta and a safeguarding/support professional; see TRIAGE_CONTRACT.md |
| service_directory.csv | 6 rows filled from web sources on 2026-12-05, ALL still draft: nobody has called or visited. Nothing may be shown to survivors until a human confirms each row |
| Hotline 7711 | EWLA/Ethio Telecom toll-free GBV hotline: described by UNFPA Ethiopia and Addis Fortune. In fixed_text.json, marked UNVERIFIED until a test call |
| Hotline 991 | Police; listed on the AAU Legal Aid page only. In fixed_text.json, marked UNVERIFIED |
| Hotline 8797 | NOT a GBV line: UN Ethiopia and ENA describe it as the national anti-trafficking hotline. Left out of GBV text; ask the team why it was in the plan |
| Hotlines 8844, 9043 | No source found. Left out |
| Amharic text | Needs native-speaker review (Nejat can review) |
| Afaan Oromo text and test questions | Needs review by a native Afaan Oromo speaker - drafts only, not final |
| Suppression (under 5 + complementary suppression) | Draft - confirm with Marta and organizers; cross-table differencing is a known limit |
| consent_level1 text | BLOCKED - do not publish until Marta confirms access control guarantees it |
| Revenue model | Every number is an ASSUMPTION; market size/prices UNVERIFIED |
| Dashboard data | Synthetic only (data/synthetic_requests.csv) |

## Open items
- Confirm backend owner: infographic says Hasu, project plan says Marta.
- Verify directory entries at official sources; record source_url and last_verified.
- Find a native Afaan Oromo reviewer.
- Check existing repo files (triage/, data/sample_requests.csv, shared/fixed_text.json) before copying these in; do not overwrite teammates' files.
- Confirm triage_config.json matches Kenean's intake form.
- Level 1 wording in consent text needs legal/privacy/security review.
- Agree the single triage contract (docs/TRIAGE_CONTRACT.md) with Ayantu, Hasu/Marta and Kenean.
- Directory rows reach Ayantu's knowledge base only through scripts/export_directory_for_knowledge.py (approved + fully verified rows, exported as approved=false drafts).
- Shared requirements.txt (pytest, pandas, openpyxl) should be merged into the project one.

## Directory sources found (2026-12-05, web only)
- SD-001 Gandhi Memorial Hospital One Stop Centre: phone sources disagree (+251 91 072 1145 on the AAU Legal Aid page and NOMORE; +251 91 972 1145 on Safeguarding Support Hub; hospital line 011 551 8185). Call to confirm; address comes from directory sites, not the hospital's own page.
- SD-002 EWLA: phone and "Mexico, Kirkos Subcity" from ewla-et.org; free legal aid for women and girls per the site; hotline 7711 per UNFPA Ethiopia.
- SD-003 AAU Center for Human Rights: address and phone from AAU's legal aid site listing.
- SD-004/005 AWSAD: shelter location is confidential, so the address field says CONFIDENTIAL - referral only (validator allows this only for shelter and counselling rows). Phone +251 11 667 2290 appears only on the AAU page and aggregator sites.
- SD-006 Wolkite University Women, Social Affairs and Mainstreaming office: official page found, but no phone, and counselling scope is unconfirmed.

## Deliberately NOT added
- Ministry of Justice free legal aid "011-123-4567": looks like a placeholder number on the AAU page. Verify with the Ministry directly.
- Alegnta 6388: reported suspended in 2020 (UN Women).
- Hotline 8044 (Marie Stopes): only seen in a news article; not verified.

## To make a row "approved"
Call or visit, then fill phone, address, hours, languages, cost, last_verified (real date), verified_by (your name). Then `python scripts/validate_data.py` must pass for that row.

## Triage service contract test
`tests/test_triage_service_contract.py` (set TRIAGE_URL to run). `tests/mock_triage_server.py` is a reference server for trying it first.

## v4 changes (from the second team review)
- Triage rejects invalid values (422) and reads all rules from triage_config.json.
- Export and validation: full schema check, case-insensitive UNVERIFIED, real dates, http(s) URLs, duplicate ids, verified_by required for approved rows.
- Dashboard: grouping columns validated; publish_set() hides cells recoverable by subtraction across tables.
- `validate_data.py --release` is the publish gate; the normal run only warns about blocked items.
- Still needed from others: Ayantu confirms the knowledge_base.json schema; Hasu/Marta agree who runs the shared triage API; Marta reviews privacy design; native-speaker review of am/om text.
