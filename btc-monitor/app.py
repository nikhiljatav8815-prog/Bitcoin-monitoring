import os
from tempfile import TemporaryDirectory
from pathlib import Path
from flask import Flask, jsonify, request, render_template
from pipeline import analyze

app = Flask(__name__); S = {}

def run(path):
    result = analyze(path)
    S.clear(); S.update(result)

sample = Path(__file__).resolve().parent / "data" / "sample.csv"
if sample.is_file(): run(str(sample))

@app.route("/")
def index(): return render_template("index.html")

@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    if f is None or not f.filename:
        return jsonify(error="Choose a CSV, JSON or XML file."), 400
    ext = Path(f.filename).suffix.lower()
    if ext not in {".csv", ".json", ".xml"}:
        return jsonify(error="Choose a CSV, JSON or XML file."), 400
    try:
        with TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "dataset" + ext)
            f.save(path)
            run(path)
    except Exception as ex:
        return jsonify(error=str(ex)), 400
    return jsonify(ok=True, wallets=len(S["alerts"]))

@app.get("/api/alerts")
def alerts():
    a = S.get("alerts")
    if a is None: return jsonify([])
    sev = request.args.get("severity")
    if sev: a = a[a.severity == sev]
    return jsonify(a.head(200).to_dict("records"))

@app.get("/api/wallet/<w>")
def wallet(w):
    e, a = S["edges"], S["alerts"].set_index("wallet")
    sub = e[(e.src == w) | (e.dst == w)]
    ag = sub.groupby(["src", "dst"]).amt.agg(["sum", "size"]).reset_index().head(40)
    nodes = sorted(set(ag.src) | set(ag.dst) | {w})
    return jsonify(
        nodes=[dict(id=n, risk=float(a.risk.get(n, 0))) for n in nodes],
        edges=[dict(s=r.src, t=r.dst, amt=round(r._3, 3), n=int(r.size)) for r in ag.rename(columns={"sum": "_3"}).itertuples()],
        txs=sub.sort_values("t").head(50).assign(amt=lambda d: d.amt.round(4))[["txid", "src", "dst", "amt", "ip"]].to_dict("records"),
        reasons=a.reasons.get(w, []), risk=float(a.risk.get(w, 0)))

if __name__ == "__main__": app.run(debug=False, port=5000)
