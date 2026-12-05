import pandas as pd
import pytest
from aggregate import aggregate, safe_total


def df_of(rows):
    return pd.DataFrame(rows, columns=['week', 'band', 'service', 'language'])


def make_df():
    return df_of([('2026-W49', 'HIGH', 'legal_aid', 'am')] * 7 +
                 [('2026-W49', 'MEDIUM', 'counselling', 'om')] * 3 +
                 [('2026-W49', 'STANDARD', 'shelter', 'en')] * 9)


def test_counts_under_5_are_suppressed():
    t = aggregate(make_df(), ['band'])
    d = dict(zip(t['band'], t['count']))
    assert d['MEDIUM'] == 'under 5'


def test_complementary_suppression_when_single_cell_hidden():
    t = aggregate(make_df(), ['band'])
    d = dict(zip(t['band'], t['count']))
    # MEDIUM (3) hidden, so the next-smallest (HIGH, 7) is hidden too
    assert d['HIGH'] == 'under 5'
    assert d['STANDARD'] == 9


def test_no_complementary_suppression_when_nothing_small():
    df = make_df()
    df = df[df['band'] != 'MEDIUM']
    t = aggregate(df, ['band'])
    assert list(t['count']) == [7, 9]


def test_total_hidden_if_any_table_in_set_is_suppressed():
    df = make_df()
    t_band = aggregate(df, ['band'])
    t_lang = aggregate(df[df['band'] != 'MEDIUM'], ['language'])
    assert safe_total([t_lang]) == 16
    assert safe_total([t_lang, t_band]) == 'hidden'


def test_identifying_columns_rejected():
    df = make_df()
    for col in ('phone', 'name', 'notes', 'timestamp', 'department', 'evidence'):
        bad = df.copy()
        bad[col] = 'x'
        with pytest.raises(ValueError):
            aggregate(bad, ['band'])


def test_free_text_values_rejected():
    df = make_df()
    df.loc[0, 'language'] = 'Abebe from Law dept'
    with pytest.raises(ValueError):
        aggregate(df, ['language'])


def test_exact_timestamp_in_week_rejected():
    df = make_df()
    df.loc[0, 'week'] = '2026-12-05 08:33:12'
    with pytest.raises(ValueError):
        aggregate(df, ['week'])


def test_suppressed_cells_are_not_numbers():
    t = aggregate(make_df(), ['band'])
    for v in t['count']:
        assert v == 'under 5' or isinstance(v, int)


from aggregate import publish_set


def test_grouping_columns_validated():
    for bad in (['phone'], [], ['band', 'band'], ['band', 'name']):
        with pytest.raises(ValueError):
            aggregate(make_df(), bad)


def _two_week_df():
    return df_of([('2026-W48', 'HIGH', 'legal_aid', 'am')] * 3 +
                 [('2026-W49', 'HIGH', 'legal_aid', 'am')] * 12 +
                 [('2026-W48', 'STANDARD', 'counselling', 'en')] * 8 +
                 [('2026-W49', 'STANDARD', 'counselling', 'en')] * 9)


def test_naive_tables_leak_by_subtraction_but_publish_set_does_not():
    df = _two_week_df()
    # separately published, the band total (15) minus the visible W49 cell (12) gives the hidden 3
    naive_band = aggregate(df, ['band'])
    assert dict(zip(naive_band['band'], naive_band['count']))['HIGH'] == 15
    band, week_band = publish_set(df, (['band'], ['week', 'band']))
    assert dict(zip(band['band'], band['count']))['HIGH'] == 'under 5'


def test_publish_set_leaves_safe_tables_untouched():
    df = make_df()
    df = df[df['band'] != 'MEDIUM']
    band, lang = publish_set(df, (['band'], ['language']))
    assert list(band['count']) == [7, 9] and list(lang['count']) == [7, 9]


def test_publish_set_total_hidden_when_anything_suppressed():
    tables = publish_set(_two_week_df(), (['band'], ['week', 'band']))
    assert safe_total(tables) == 'hidden'
