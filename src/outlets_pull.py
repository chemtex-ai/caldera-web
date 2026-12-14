# -*- coding: utf-8 -*-
"""Refresh the public outlet list straight from the Caldera ERP.

Replaces the old route of exporting a workbook by hand. Two things improve:
the join is keyed on retail_id rather than on outlet names, and no file
carrying per-outlet volumes or licence numbers ever leaves the ERP.

Usage
-----
    export CALDERA_ERP_DSN='postgresql://user:pass@host:5432/postgres'
    python3 outlets_pull.py [--days 90]

The DSN is read from the environment and is never written to disk. This
repository is public; do not put it in a file here.

Writes src/data/outlets_public.json (committed, public-safe: four fields) and
outlets_review.json (gitignored, the human-review queue).
"""
import os, sys, json, pathlib, argparse
import outlets_clean as clean

HERE = pathlib.Path(__file__).resolve().parent

# An outlet is "available" if it has bought Caldera inside the window. Format
# comes from what it actually bought: kegs mean on tap, bottles mean by the
# pint. Nothing but these columns is selected, so volumes, licence numbers and
# last-sale dates stay in the ERP where they belong.
SQL = """
with per as (
  select ss.outlet_id,
         bool_or(i.is_keg)       as has_keg,
         bool_or(not i.is_keg)   as has_bottle
  from secondary_sales ss
  join items i on i.id = ss.item_id
  where ss.outlet_id is not null
    and ss.sale_date >= current_date - %(days)s
  group by ss.outlet_id
)
select o.retail_id, o.party_name, o.zone, o.outlet_type,
       case when p.has_keg and p.has_bottle then 'Both'
            when p.has_keg then 'Keg' else 'Bottle' end as fmt
from per p
join outlets o on o.id = p.outlet_id
order by o.party_name;
"""


def fetch(dsn, days):
    try:
        import psycopg
        with psycopg.connect(dsn) as cx, cx.cursor() as cur:
            cur.execute(SQL, {'days': days})
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    except ImportError:
        import psycopg2
        with psycopg2.connect(dsn) as cx, cx.cursor() as cur:
            cur.execute(SQL, {'days': days})
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]


def build(rows):
    recs = []
    for r in rows:
        rec = clean.to_public(r['party_name'], r['zone'], r['outlet_type'], r['fmt'])
        rec['retail_id'] = r['retail_id']   # review queue only; never reaches the site
        recs.append(rec)
    return recs


def overrides():
    f = HERE / 'data' / 'outlets_overrides.json'
    if not f.exists(): return {'hold': {}, 'name': {}}
    o = json.loads(f.read_text(encoding='utf-8'))
    return {'hold': o.get('hold', {}), 'name': o.get('name', {})}


def write(recs, source):
    ov = overrides()
    for o in recs:
        rid = o.get('retail_id', '')
        if rid in ov['name']: o['name'] = ov['name'][rid]
        if rid in ov['hold']: o['review'].append('held: ' + ov['hold'][rid])
    ok, review = clean.split(recs)
    public = [{k: o[k] for k in ('name', 'area', 'type', 'tap', 'pint')} for o in ok]
    (HERE / 'data').mkdir(exist_ok=True)
    (HERE / 'data' / 'outlets_public.json').write_text(
        json.dumps(sorted(public, key=lambda o: (o['area'], o['name'])), ensure_ascii=False, indent=1),
        encoding='utf-8')
    (HERE / 'outlets_review.json').write_text(
        json.dumps(review, ensure_ascii=False, indent=1), encoding='utf-8')
    print(clean.report(recs, ok, source))
    return ok, review


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=90,
                    help='sale window that counts as currently available (default 90)')
    a = ap.parse_args()
    dsn = os.environ.get('CALDERA_ERP_DSN')
    if not dsn:
        sys.exit('CALDERA_ERP_DSN is not set. Export the ERP connection string first;\n'
                 'never commit it to this repository, which is public.')
    write(build(fetch(dsn, a.days)), f'Caldera ERP, last {a.days} days')
