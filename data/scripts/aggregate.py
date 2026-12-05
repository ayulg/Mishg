"""Mishig anonymized dashboard: aggregate counts only, small-number suppression.
Allowed columns: week, band, service, language. Synthetic data only.

Privacy rules (draft, confirm with Marta and organizers):
 1. Any cell under K=5 is shown as 'under 5'.
 2. If exactly one cell in a table is suppressed, the next-smallest cell is also
    suppressed (complementary suppression) so it cannot be recovered from a known total.
 3. Totals are hidden if any table in the published set has a suppressed cell.
 4. Only allowed columns and allowed value formats are accepted (no free text).
 5. Requested grouping columns must be on the allowed list.
 6. publish_set() protects a SET of tables: if a fine table (e.g. week x band) hides
    exactly one cell in a group whose coarse total (e.g. band) is published, the coarse
    cell is hidden too, repeated until nothing can be recovered by subtraction.
KNOWN LIMITS: repeated queries over time and tables built outside publish_set() are not
covered. Marta should review the full reporting design before any real data is used.
"""
import re
import sys
import pandas as pd

K = 5
ALLOWED = {'week', 'band', 'service', 'language'}
VALUES = {
    'band': {'IMMEDIATE', 'HIGH', 'MEDIUM', 'STANDARD'},
    'service': {'counselling', 'legal_aid', 'shelter', 'one_stop_centre'},
    'language': {'am', 'om', 'en'},
}
WEEK_RE = re.compile(r'^\d{4}-W\d{2}$')


def check_input(df):
    extra = set(df.columns) - ALLOWED
    if extra:
        raise ValueError('columns not allowed on the dashboard: ' + ', '.join(sorted(extra)))
    for col, allowed in VALUES.items():
        if col in df.columns and not set(df[col].dropna().unique()) <= allowed:
            raise ValueError('unexpected values in column ' + col)
    if 'week' in df.columns and not df['week'].astype(str).map(lambda w: bool(WEEK_RE.match(w))).all():
        raise ValueError('week must look like 2026-W49')


def check_by(by):
    if isinstance(by, str):
        by = [by]
    by = list(by)
    if not by or len(set(by)) != len(by) or not set(by) <= ALLOWED:
        raise ValueError('grouping columns must be a non-empty, non-repeating subset of: '
                         + ', '.join(sorted(ALLOWED)))
    return by


def aggregate(df, by):
    by = check_by(by)
    check_input(df)
    out = df.groupby(by).size().reset_index(name='count')
    out['count'] = out['count'].astype(object)
    small = out['count'] < K
    if small.sum() == 1:
        rest = out.loc[~small, 'count']
        if len(rest):
            small = small.copy()
            small.loc[rest.astype(int).idxmin()] = True
    out.loc[small, 'count'] = 'under 5'
    return out


def publish_set(df, bys):
    """Build several tables and hide any cell that subtraction between them could recover."""
    bys = [check_by(b) for b in bys]
    tables = [aggregate(df, b) for b in bys]
    changed = True
    while changed:
        changed = False
        for ci, coarse_by in enumerate(bys):
            for fi, fine_by in enumerate(bys):
                if ci == fi or not set(coarse_by) < set(fine_by):
                    continue
                fine, coarse = tables[fi], tables[ci]
                for idx, row in coarse.iterrows():
                    if row['count'] == 'under 5':
                        continue
                    mask = pd.Series(True, index=fine.index)
                    for c in coarse_by:
                        mask &= fine[c] == row[c]
                    if (fine.loc[mask, 'count'] == 'under 5').sum() == 1:
                        tables[ci].at[idx, 'count'] = 'under 5'
                        changed = True
    return tables


def safe_total(tables):
    """Total only if no table in the published set has a suppressed cell."""
    if isinstance(tables, pd.DataFrame):
        tables = [tables]
    if any((t['count'] == 'under 5').any() for t in tables):
        return 'hidden'
    return int(tables[0]['count'].sum())


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'data/synthetic_requests.csv'
    df = pd.read_csv(path)
    tables = publish_set(df, (['band'], ['service'], ['language'], ['week', 'band']))
    for t in tables:
        print(t.to_string(index=False), '\n')
    print('Total:', safe_total(tables))
