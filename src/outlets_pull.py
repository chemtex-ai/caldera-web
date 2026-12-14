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
import os, sys, re, json, pathlib, argparse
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
select o.retail_id, o.party_name, o.zone, o.area, o.outlet_type,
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
        rec = clean.to_public(r['party_name'], r['zone'], r['outlet_type'], r['fmt'], r.get('area'))
        rec['retail_id'] = r['retail_id']   # review queue only; never reaches the site
        recs.append(rec)
    return recs


def overrides():
    f = HERE / 'data' / 'outlets_overrides.json'
    if not f.exists(): return {'hold': {}, 'name': {}}
    o = json.loads(f.read_text(encoding='utf-8'))
    return {'hold': o.get('hold', {}), 'name': o.get('name', {}), 'area': o.get('area', {})}


def key(rec):
    """Merge key. retail_id is the stable identifier but it is an excise
    registration number, so it never reaches the published file; name plus
    area is stable enough for a list that only ever grows."""
    return (re.sub(r'[^a-z0-9]', '', rec['name'].lower()), rec['area'])


def write(recs, source):
    """The published list is CUMULATIVE. A refresh adds outlets and refreshes
    the details of ones already listed; it never drops a listing just because
    an outlet has not reordered lately. A bar working through a December
    delivery is still somewhere a customer can find the beer in February.

    The only way off the list is an explicit entry in outlets_overrides.json,
    which is a human decision with a reason attached.
    """
    ov = overrides()
    for o in recs:
        rid = o.get('retail_id', '')
        if rid in ov['name']: o['name'] = ov['name'][rid]
        if rid in ov['area']:
            o['area'] = ov['area'][rid]
            o['review'] = [r for r in o['review'] if r != 'area missing']
        if rid in ov['hold']: o['review'].append('held: ' + ov['hold'][rid])
    ok, review = clean.split(recs)

    data = HERE / 'data'
    data.mkdir(exist_ok=True)
    existing = []
    f = data / 'outlets_public.json'
    if f.exists():
        existing = json.loads(f.read_text(encoding='utf-8'))

    # The existing list is kept VERBATIM. It legitimately holds several entries
    # that share a name and an area - nine Spencers Retail branches in South
    # Kolkata, for one - so a key-based merge would silently collapse them.
    # Nothing is ever lost: we only append keys that are not already present,
    # and refresh details where a key is unambiguous on both sides.
    from collections import Counter
    have = Counter(key(o) for o in existing)
    fresh = {}
    for o in ok:
        rec = {k: o[k] for k in ('name', 'area', 'type', 'tap', 'pint')}
        fresh.setdefault(key(rec), []).append(rec)

    public, updated, added = [], [], []
    for o in existing:
        k = key(o)
        cand = fresh.get(k, [])
        if have[k] == 1 and len(cand) == 1 and cand[0] != o:
            public.append(cand[0]); updated.append(cand[0]['name'])
        else:
            public.append(dict(o))          # ambiguous or unchanged: leave it alone
    for k, recs_ in fresh.items():
        if k not in have:
            public.extend(recs_); added.extend(r['name'] for r in recs_)

    held_names = {o['name'] for o in review if any(r.startswith('held:') for r in o['review'])}
    removed = [o['name'] for o in public if o['name'] in held_names]
    public = [o for o in public if o['name'] not in held_names]

    public = sorted(public, key=lambda o: (o['area'], o['name']))
    f.write_text(json.dumps(public, ensure_ascii=False, indent=1), encoding='utf-8')
    (HERE / 'outlets_review.json').write_text(
        json.dumps(review, ensure_ascii=False, indent=1), encoding='utf-8')

    print(clean.report(recs, ok, source))
    print(f"\nlisting was      : {len(existing)}")
    print(f"  added          : {len(added)}")
    print(f"  details updated: {len(updated)}")
    print(f"  held (override): {len(removed)}")
    print(f"listing now      : {len(public)}")
    if added:   print("\nADDED: " + ", ".join(sorted(added)))
    if removed: print("HELD : " + ", ".join(sorted(removed)))
    return public, review


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=180,
                    help='sale window that counts as currently available (default 180: a bottle keeps six months, so stock bought inside that window may still be on the shelf)')
    a = ap.parse_args()
    dsn = os.environ.get('CALDERA_ERP_DSN')
    if not dsn:
        sys.exit('CALDERA_ERP_DSN is not set. Export the ERP connection string first;\n'
                 'never commit it to this repository, which is public.')
    write(build(fetch(dsn, a.days)), f'Caldera ERP, last {a.days} days')
