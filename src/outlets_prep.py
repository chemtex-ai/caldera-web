# -*- coding: utf-8 -*-
"""Legacy route: turn a workbook extract into the PUBLIC-SAFE outlet list.

Superseded by outlets_pull.py, which reads the ERP directly and joins on
retail_id instead of on names. Kept for the case where only a spreadsheet is
available. The cleaning rules live in outlets_clean.py so the two routes
cannot drift apart.

Usage:  python3 outlets_prep.py <workbook.xlsx> [sheet]
Keep the workbook OUTSIDE this repository: it carries volumes and licence
numbers, and this repository is public.
"""
import sys, pathlib
import openpyxl
import outlets_clean as clean
from outlets_pull import write

if len(sys.argv) < 2:
    sys.exit(__doc__)
src = pathlib.Path(sys.argv[1])
sheet = sys.argv[2] if len(sys.argv) > 2 else 'All outlets'

ws = openpyxl.load_workbook(src, data_only=True)[sheet]
hdr = [c.value for c in ws[1]]
rows = [dict(zip(hdr, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]

recs = []
for r in rows:
    rec = clean.to_public(r['Outlet Name'], r['Zone'], r['Outlet Type'], r['Format'], r.get('Area'))
    rec['retail_id'] = r.get('Retail ID', '')
    recs.append(rec)

write(recs, f'workbook {src.name}')
