import sys, json, glob, os
sys.stdout.reconfigure(encoding="utf-8")
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
    t = json.load(open(f, encoding="utf-8"))["data"]
    print("==", t.get("tenderID"), "| buyer", t["procuringEntity"]["identifier"]["id"], "| cause", t.get("cause"))
    print("   title:", (t.get("title") or "")[:220])
    for c in t.get("contracts", []):
        print("   contract:", c.get("status"), c.get("contractNumber"), (c.get("dateSigned") or "")[:10], c.get("value", {}).get("amount"))
