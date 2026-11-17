"""Skeptic check: which child tags does a SUBJECT in the local EDR UO.xml carry (first N records)?"""
import sys, zipfile, collections, xml.etree.ElementTree as ET
SRC = r"C:/Users/markc/Downloads/ukraine/data/bronze/edr/UO.zip"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 30000
tags = collections.Counter(); n = 0; sample_addr = None
with zipfile.ZipFile(SRC) as z:
    print("zip members:", [(i.filename, i.file_size) for i in z.infolist()])
    with z.open("UO.xml") as fh:
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "SUBJECT":
                continue
            for c in el:
                tags[c.tag] += 1
                if sample_addr is None and "ADDR" in c.tag.upper():
                    sample_addr = (c.tag, (c.text or "")[:60])
            n += 1
            el.clear()
            if n >= N:
                break
print("subjects scanned:", n)
print("child tags:", dict(tags))
print("address-like tag sample:", sample_addr)
