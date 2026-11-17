import sys; sys.stdout.reconfigure(encoding="utf-8")
import json, glob, os
base = r"C:/Users/markc/AppData/Local/Temp/claude/02565c090ca90910/fe028409-cd57-4d8d-b7cb-1c8b02f852a0/scratchpad/peter_check/caseA/api"
for f in sorted(glob.glob(base + "/*.json")):
    d = json.load(open(f, encoding="utf-8"))
    d = d.get("data", d)
    pe = d.get("procuringEntity", {})
    print("\n==", os.path.basename(f), d.get("tenderID"), d.get("procurementMethodType"), d.get("status"), d.get("dateCreated", d.get("date")))
    print(" buyer:", pe.get("identifier", {}).get("id"), pe.get("name"), "| contact:", pe.get("contactPoint", {}).get("name"))
    print(" title:", (d.get("title") or "")[:200])
    print(" value:", d.get("value"))
    print(" rationale:", (d.get("procurementMethodRationale") or "")[:300])
    for it in d.get("items", [])[:3]:
        print(" item:", it.get("classification", {}).get("id"), (it.get("description") or "")[:150], it.get("quantity"), it.get("unit", {}).get("name"))
    for c in d.get("contracts", [])[:3]:
        sups = [(s.get("identifier", {}).get("id"), s.get("name")) for s in c.get("suppliers", [])]
        print(" contract:", c.get("status"), c.get("value"), sups, c.get("dateSigned"))
    for a in d.get("awards", [])[:2]:
        sups = [(s.get("identifier", {}).get("id"), s.get("name"), s.get("contactPoint", {}).get("name")) for s in a.get("suppliers", [])]
        print(" award:", a.get("status"), a.get("value"), sups)
