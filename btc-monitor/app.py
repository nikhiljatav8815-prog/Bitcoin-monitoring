import os
from flask import Flask, jsonify, request, render_template
from pipeline import analyze

app = Flask(__name__); S = {}
os.makedirs("uploads", exist_ok=True)

def run(path):
    S.clear(); S.update(analyze(path))

if os.path.exists("data/sample.csv"): run("data/sample.csv")

@app.route("/")
def index(): return render_template("index.html")

@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    if f is None or not f.filename:
        return jsonify(error="Choose a CSV, JSON or XML file."), 400
    path = os.path.join("uploads", os.path.basename(f.filename))
    f.save(path)
    try:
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
