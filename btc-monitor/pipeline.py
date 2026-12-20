"""Ingestion -> edges/graph -> wallet features -> Isolation Forest -> risk score + reasons."""
import numpy as np, pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

REQUIRED = ["timestamp", "txid", "input_addresses", "output_addresses", "input_amounts", "output_amounts"]

def split(x):
    return list(x) if isinstance(x, (list, tuple)) else str(x).split(";")

def load(path):
    p = path.lower()
    df = pd.read_json(path) if p.endswith(".json") else pd.read_xml(path) if p.endswith(".xml") else pd.read_csv(path)
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss:
        raise ValueError(f"Missing required columns: {', '.join(miss)}")
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp", "txid"]).drop_duplicates("txid")
    for c in ["src_ip", "dst_ip", "geo_country"]:
        if c not in df: df[c] = "unknown"
    return df

def build_edges(df):
    rows = []
    for r in df.itertuples():
        outs, amts = split(r.output_addresses), [float(a) for a in split(r.output_amounts)]
        for i in split(r.input_addresses):
            for o, a in zip(outs, amts):
                rows.append((r.txid, r.timestamp.timestamp(), i.strip(), o.strip(), a, r.src_ip))
    return pd.DataFrame(rows, columns=["txid", "t", "src", "dst", "amt", "ip"])

def burst(ts, w=600):
    ts = np.sort(ts)
    return int((np.searchsorted(ts, ts + w) - np.arange(len(ts))).max())

def features(e):
    s, r = e.groupby("src"), e.groupby("dst")
    f = pd.DataFrame(index=pd.Index(sorted(set(e.src) | set(e.dst))))
    f["tx_sent"], f["tx_recv"] = s.size(), r.size()
    f["total_sent"], f["total_recv"] = s.amt.sum(), r.amt.sum()
    f["out_degree"], f["in_degree"] = s.dst.nunique(), r.src.nunique()
    f["n_ips"] = s.ip.nunique()
    f = f.fillna(0)
    f["pass_ratio"] = np.minimum(f.total_sent, f.total_recv) / np.maximum(np.maximum(f.total_sent, f.total_recv), 1e-9)
    ev = pd.concat([e[["src", "t"]].set_axis(["w", "t"], axis=1), e[["dst", "t"]].set_axis(["w", "t"], axis=1)])
    f["burst_10min"] = ev.groupby("w").t.apply(lambda x: burst(x.values))
    rt = {k: np.sort(v.t.values) for k, v in r}
    def ff(w):  # sends that happen within 10 min of receiving funds = rapid pass-through
        if w not in rt: return 0
        st = e.loc[e.src == w, "t"].values
        idx = np.searchsorted(rt[w], st, "right")
        ok = idx > 0
        return int((st[ok] - rt[w][idx[ok] - 1] <= 600).sum())
    f["fast_forward"] = [ff(w) if f.at[w, "tx_sent"] and w in rt else 0 for w in f.index]
    return f

LABELS = {"tx_sent": "Outgoing transfers", "tx_recv": "Incoming transfers", "total_sent": "BTC sent",
          "total_recv": "BTC received", "out_degree": "Distinct recipients", "in_degree": "Distinct senders",
          "n_ips": "IP addresses used", "pass_ratio": "Received-to-sent balance (pass-through)",
          "burst_10min": "Transfers within a 10-minute window", "fast_forward": "Sends within 10 min of receiving funds"}

def score(f):
    L = np.log1p(f.values)
    X = StandardScaler().fit_transform(L)
    raw = -IsolationForest(n_estimators=300, random_state=42).fit(X).score_samples(X)
    risk = 100 * (raw - raw.min()) / (raw.max() - raw.min() + 1e-9)
    med = np.median(L, axis=0); mad = np.median(np.abs(L - med), axis=0)
    z = (L - med) / np.maximum(1.4826 * mad, 0.5)
    out = []
    for i, w in enumerate(f.index):
        reasons = [(z[i, j], f"{LABELS[c]}: {f.iloc[i, j]:.4g} (typical {np.expm1(med[j]):.3g})")
                   for j, c in enumerate(f.columns) if z[i, j] > 3]
        reasons = [t for _, t in sorted(reasons, reverse=True)[:5]] or ["Unusual combination of features (statistical outlier)"]
        out.append(dict(wallet=w, risk=round(float(risk[i]), 1),
                        severity="High" if risk[i] >= 70 else "Medium" if risk[i] >= 40 else "Low", reasons=reasons))
    return pd.DataFrame(out).sort_values("risk", ascending=False).reset_index(drop=True)

def analyze(path):
    df = load(path); e = build_edges(df); f = features(e)
    return dict(df=df, edges=e, features=f, alerts=score(f))
