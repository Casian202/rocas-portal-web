#!/usr/bin/env python3
"""Verificare baza aris-generator-web: zero branding/data business in cod (pe langa _reference)."""
import os, re, sys
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED=("docs/","templates/_reference/","backend/tests/README","frontend/node_modules/")
SKIP_FILES=("README.md","scripts/verify_base.py")
pat=re.compile(r'aquatim|aquaflow|aquakeys|scada|caiet|aquameet|base44|unsplash|Timișoara|webcon\.',re.I)
bad=[]
for root,_,fs in os.walk(BASE):
    if ".git" in root.split(os.sep): continue
    for fn in fs:
        p=os.path.join(root,fn); rel=os.path.relpath(p,BASE)
        if rel.startswith(ALLOWED) or rel in SKIP_FILES: continue
        try: t=open(p,encoding='utf-8',errors='replace').read()
        except: continue
        m=pat.findall(t)
        if m: bad.append((rel,len(m),sorted(set(x.lower() for x in m))))
if bad:
    print("FAIL: leaks de business in baza:"); [print("  -",x) for x in bad]; sys.exit(1)
print("PASS: base curata (zero leaks business).")
