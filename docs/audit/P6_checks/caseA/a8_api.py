import sys; sys.stdout.reconfigure(encoding="utf-8")
import json, sys, glob, os
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
    t = json.load(open(f, encoding="utf-8"))["data"]
    print("=====", t.get("tenderID"), t.get("procurementMethodType"), t.get("procurementMethodRationale", "")[:600] if t.get("procurementMethodRationale") else "")
    print("title:", t.get("title"))
    print("cause:", t.get("cause"), "| causeDescription:", (t.get("causeDescription") or "")[:500])
    print("buyer:", t["procuringEntity"]["identifier"]["id"], t["procuringEntity"].get("name"))
    print("value:", t.get("value"))
    for it in t.get("items", []):
        print("item:", it.get("classification", {}).get("id"), (it.get("description") or "")[:300], "| addr:", (it.get("deliveryAddress") or {}).get("locality"))
    for a in t.get("awards", []):
        s = a["suppliers"][0]
        print("award:", a.get("status"), a.get("value", {}).get("amount"), s["identifier"]["id"], s.get("name"), (s.get("address") or {}).get("locality"))
    for c in t.get("contracts", []):
        print("contract:", c.get("status"), c.get("contractNumber"), c.get("dateSigned"), c.get("value", {}).get("amount"), "period", c.get("period"))
    print("funders/milestones:", [m.get("title") for m in t.get("milestones", [])][:3])
