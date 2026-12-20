"""Measures how many injected wallets (data/truth.json) the model ranks at the top."""
import json
from pipeline import analyze
a = analyze("data/sample.csv")["alerts"]; truth = set(json.load(open("data/truth.json")))
for k in (len(truth), 20):
    hit = len(set(a.wallet[:k]) & truth)
    print(f"Top-{k}: precision {hit/k:.2f}  recall {hit/len(truth):.2f}")
print(a.head(8)[["wallet", "risk", "severity"]].to_string(index=False))
