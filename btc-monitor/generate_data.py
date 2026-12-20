"""Creates synthetic Bitcoin P2P/transaction metadata with injected suspicious patterns."""
import json, random
import numpy as np, pandas as pd
rng = np.random.default_rng(1); random.seed(1)
W = [f"bc1q{i:05d}" for i in range(300)]
CC = ["IN", "US", "DE", "RU", "BR", "SG", "NL"]
rows = []

def tx(ts, ins, outs, amts, ip):
    rows.append(dict(timestamp=ts, src_ip=ip, dst_ip=f"185.{random.randint(1,250)}.{random.randint(1,250)}.{random.randint(1,250)}",
        src_port=random.randint(20000, 60000), dst_port=8333, txid=f"tx{len(rows):06d}",
        input_addresses=";".join(ins), output_addresses=";".join(outs),
        input_amounts=f"{sum(amts):.4f}", output_amounts=";".join(f"{a:.4f}" for a in amts),
        geo_country=random.choice(CC), asn=f"AS{random.randint(1000,9999)}"))

start = pd.Timestamp("2026-01-01")
for _ in range(3000):                                   # normal traffic
    a, b = random.sample(W, 2)
    tx(start + pd.Timedelta(seconds=int(rng.integers(0, 3 * 86400))), [a], [b],
       [float(rng.lognormal(-1, 0.8))], f"10.0.{random.randint(0,50)}.{random.randint(1,250)}")

truth = ["bc1qBURST01"]                                 # 1) burst: 300 tx in 20 minutes
t = start + pd.Timedelta(hours=30)
for i in range(300):
    tx(t + pd.Timedelta(seconds=4 * i), ["bc1qBURST01"], [random.choice(W)], [0.01 + 0.005 * (i % 5)], "10.9.9.9")

t = start + pd.Timedelta(hours=50)                      # 2) ransomware -> layering -> cash-out
for v in random.sample(W, 5):
    t += pd.Timedelta(minutes=3); tx(t, [v], ["bc1qRANSOM01"], [6.0], "10.7.7.7")
mules = [f"bc1qMULE{i:02d}" for i in range(6)]
for m in mules:
    t += pd.Timedelta(minutes=2); tx(t, ["bc1qRANSOM01"], [m], [4.9], "10.7.7.7")
for i, m in enumerate(mules):
    t += pd.Timedelta(minutes=2); tx(t, [m], ["bc1qCASHOUT1" if i % 2 else "bc1qCASHOUT2"], [4.8], "10.7.7.8")
truth += ["bc1qRANSOM01", "bc1qCASHOUT1", "bc1qCASHOUT2"] + mules

df = pd.DataFrame(rows).sort_values("timestamp")
df.to_csv("data/sample.csv", index=False)
json.dump(truth, open("data/truth.json", "w"))
print(len(df), "transactions written; injected wallets:", len(truth))
