import pandas as pd
b = pd.read_csv("C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str})
print(len(b), b.buyer_id.nunique(), b.favoured.sum(), b[b.favoured].buyer_id.nunique())
print("buyer_id len", b.buyer_id.str.len().value_counts().to_dict())
print("edrpou len", b.edrpou.str.len().value_counts().to_dict())
f = b[b.favoured]
print("fav buyer len", f.buyer_id.str.len().value_counts().to_dict(), "fav edrpou len", f.edrpou.str.len().value_counts().to_dict())
print(f.kind.value_counts().to_dict(), b.drop_duplicates("buyer_id").kind.value_counts().to_dict())
print("fav supplier distinct", f.edrpou.nunique())
print(f[["bids","wins","expected","ratio"]].describe().round(2).to_string())
