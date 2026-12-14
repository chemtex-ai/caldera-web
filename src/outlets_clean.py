# -*- coding: utf-8 -*-
"""Shared rules that turn an internal outlet record into a public-safe one.

Both source paths use this module, so the workbook route and the ERP route
cannot drift apart. Nothing here touches a data source; it is pure functions
only, which also means importing it has no side effects.
"""
import re, collections

# The site groups outlets into these buckets. Keys are matched as substrings
# against the ERP zone string, which looks like
#   "North 24-Parganas > Bidhannagar Excise District - Greater Kolkata"
ZONE = {
    'Kolkata (South)': 'South Kolkata', 'Kolkata(North)': 'North Kolkata',
    'Kolkata (North)': 'North Kolkata', 'Kolkata (Central)': 'Central Kolkata',
    'Bidhannagar Excise District': 'Salt Lake & Bidhannagar',
    'Alipur Excise District': 'Alipore', 'Barrackpore Excise District': 'Barrackpore',
    'Baruipur Excise District': 'Baruipur', 'Diamond Harbour Excise District': 'Diamond Harbour',
    'Howrah Industrial': 'Howrah', 'Nadia': 'Nadia',
    'North 24-Parganas (Rural)': 'North 24-Parganas', 'WB-Siliguri': 'Siliguri',
}

# Siliguri sits across Darjeeling and Jalpaiguri districts, so the ERP zone
# cannot place it: "Jalpaiguri > Jalpaiguri" covers both Siliguri and Dhupguri
# sixty kilometres away. These localities are matched on the outlet's own area
# field and win over the zone, which also rescues outlets whose zone is simply
# wrong. Anything not listed here falls through to the zone map and, failing
# that, to human review - a guess would send someone to the wrong town.
SILIGURI = ('siliguri', 'matigara', 'matighara', 'pradhan nagar', 'sevoke',
            'champasari', 'dabgram', 'njp', 'new jalpaiguri', 'bagdogra',
            'salugara', 'naxalbari', 'mittal bus terminus', 'hill cart',
            'hakimpara', 'khalpara', 'uttorayon', 'jalpai more')
# "City Centre" is deliberately NOT here: it names a mall in Siliguri, in
# Durgapur and in Salt Lake, and matching it put a Salt Lake outlet in
# Siliguri. An outlet it would have caught goes to review instead.

TYPE = {'OnShop – Stand Alone': 'Bar & Restaurant', 'OnShop – Social Club': 'Club',
        'OffShop - Retail': 'Wine Shop', 'OffShop – Modern Trade': 'Supermarket'}

LEGAL = re.compile(r'\s*\b(a unit of.*|pvt\.?\s*ltd\.?|private limited|pvt\.?|ltd\.?|limited|llp)\b\s*', re.I)
# Licence-register suffixes: "FL Off Shop", "C.S. Shop", "CS Shop No.-1".
# The dotted forms are written every which way, so the dots and spaces are
# all optional, and a trailing shop number goes with it.
SHOPY = re.compile(r'\s*\b(f\s*\.?\s*l\s*\.?\s*(off|on)\s*shop|floff\s*shop|c\s*\.?\s*s\s*\.?\s*shop|csshop|off\s*shop|on\s*shop)\b\.?\s*((no)?\s*\.?\s*-?\s*\d+)?', re.I)
KEEPUP = {'AM', 'PM', 'BBQ', 'KFC', 'TGI', 'JW', 'ITC', 'PDK', 'SN', 'BT'}
LOWER = {'and', 'the', 'of', 'cum', 'by', 'at', 'in', 'on', 'for', 'a', 'an'}


def titlecase(n):
    out = []
    for w in n.split():
        core = re.sub(r'[^A-Za-z]', '', w)
        if core.lower() in LOWER and out: out.append(core.lower())
        elif core.upper() in KEEPUP or (len(core) <= 3 and w.isupper() and core.lower() not in LOWER): out.append(w.upper())
        elif w.isupper() or w.islower(): out.append(w.capitalize())
        else: out.append(w)
    return ' '.join(out)


def clean_name(n):
    n = str(n).strip()
    n = re.sub(r'^\s*m\s*/\s*s\b\.?[\s\-]*', '', n, flags=re.I)   # drop the Messrs trade prefix
    n = LEGAL.sub(' ', n); n = SHOPY.sub(' ', n)
    n = re.sub(r'\(\s*\)|\[\s*\]', ' ', n)      # brackets left empty by the strip above
    n = re.sub(r'\s+([,;.])', r'\1', n)           # no space before punctuation
    n = re.sub(r'[,;]\s*$', '', n)
    n = re.sub(r'\s{2,}', ' ', n).strip(' ,-.')
    return titlecase(n)


def area(z, raw_area=None):
    a = str(raw_area or '').lower()
    if any(t in a for t in SILIGURI): return 'Siliguri'
    z = str(z or '')
    for k, v in ZONE.items():
        if k in z: return v
    return ''


# Words that mark a name as a venue or a shop front rather than a person or a
# legal entity. The runbook holds back personal names on purpose: publishing an
# individual's name as a shop front is unhelpful to a customer and a privacy
# question worth taking consciously.
VENUE = re.compile(r'\b(?:bar|restaurant|resto|hotel|cafe|caf\u00e9|club|lounge|kitchen|pub|resort|'
                   r'retail|stores?|departmental|plaza|malls?|spencers?|bevco|paragon|grill|brew|'
                   r'inn|dhaba|bhavan|bhawan|house|garden|point|corner|centre|center|market|'
                   r'wines?|liquor|beverages?|spirits?|cellar|counter|outlet|shop|greens?|'
                   r'city|empire|palace|basket|institute|penthouse|floatel|games)\b', re.I)

# "M/s" is the Messrs trade prefix and is used for firms as readily as for
# people, so it proves nothing. Only a personal honorific does.
HONORIFIC = re.compile(r'^\s*(smt|sri|shri|mr|mrs|ms|dr)\b\.?\s', re.I)
ENTITY = re.compile(r'\b(law\s*&?\s*company|enterprises?|hospitality|ventures?|traders?|agenc(y|ies))\b', re.I)

# Municipal and revenue references that identify a plot, not a shop front:
# "K.M.C. Ward No. 96", "Chandpur GP", "Mouza Doperia", "J.L. No. 121".
ADMIN = re.compile(r'\b(ward\s*no|k\.?\s*m\.?\s*c\.?|gram\s*panchayat|g\.?\s*p\.?|'
                   r'mouza|mouja|j\.?\s*l\.?\s*no|khatian|kh\s*no)\b', re.I)

# Telling "Monalisha Mallick" from "Golden Empire" by shape alone does not
# work: most bars here are also two capitalised words. A surname in the last
# position is the one signal that is both narrow and explainable, so that is
# what we use. Anything this misses stays publishable, which is the safer
# direction to err for a list whose purpose is helping people find the beer.
SURNAMES = {
    'das','dutta','dutt','ghosh','mallick','malik','paul','pal','sen','sengupta','dasgupta',
    'patra','roy','ray','saha','bose','basu','chatterjee','chattopadhyay','banerjee',
    'bandyopadhyay','mukherjee','mukhopadhyay','bhattacharjee','bhattacharya','chakraborty',
    'chakrabarti','goswami','halder','haldar','mondal','mandal','biswas','sarkar','seal',
    'nandi','naskar','adhikari','majumdar','mazumdar','kar','dey','de','bera','jana','maity',
    'ganguly','gangopadhyay','lahiri','mitra','singh','gupta','agarwal','agarwala','shaw',
    'sharma','yadav','prasad','mahato','rajak','pandey','tiwari','mishra','jha','khan',
}


def name_needs_review(raw_name, cleaned):
    """True when the name looks like a person or a legal entity rather than a
    trading name a customer would recognise."""
    if HONORIFIC.search(str(raw_name)): return True
    if ADMIN.search(cleaned): return True
    if VENUE.search(cleaned): return False            # a venue word settles it
    if ENTITY.search(cleaned): return True
    toks = cleaned.replace('.', ' ').split()
    if 2 <= len(toks) <= 4 and toks[-1].lower() in SURNAMES: return True
    return False


def to_public(raw_name, zone, outlet_type, fmt, raw_area=None):
    """One internal record -> one public record, with review reasons attached.

    fmt is 'Keg' | 'Bottle' | 'Both'. Only four fields ever reach the site:
    name, area, venue type, and whether it serves on tap, by the pint or both.
    """
    nm, ar = clean_name(raw_name), area(zone, raw_area)
    review = []
    if not ar: review.append('area missing')
    if re.match(r'^\s*[\d/]', str(raw_name)): review.append('address as name')
    if len(nm) < 4: review.append('name too short')
    if name_needs_review(raw_name, nm): review.append('personal or licence-register name')
    return {'name': nm, 'raw': str(raw_name).strip(), 'area': ar,
            'type': TYPE.get(outlet_type, ''),
            'tap': fmt in ('Keg', 'Both'), 'pint': fmt in ('Bottle', 'Both'),
            'review': review}


def split(records):
    """-> (publishable, needs_review). A chain name with no area cannot be told
    apart from its siblings, so those are held back as duplicates."""
    ok = [o for o in records if not o['review']]
    seen = collections.Counter(o['name'].upper() for o in ok)
    for o in ok:
        if seen[o['name'].upper()] > 1 and not o['area']: o['review'].append('duplicate chain')
    ok = [o for o in ok if not o['review']]
    return ok, [o for o in records if o['review']]


def report(records, ok, source):
    out = [f"source rows        : {len(records)}  ({source})",
           f"publishable now    : {len(ok)}",
           f"  on tap           : {sum(1 for o in ok if o['tap'])}",
           f"  on pint          : {sum(1 for o in ok if o['pint'])}",
           f"needs human review : {len(records) - len(ok)}", "", "areas:"]
    for k, v in collections.Counter(o['area'] for o in ok).most_common():
        out.append(f"  {k:26s} {v}")
    return "\n".join(out)
