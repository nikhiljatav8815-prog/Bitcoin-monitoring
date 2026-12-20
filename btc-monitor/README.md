# Bitcoin Traffic Monitor (offline, Linux)
Setup:   pip install -r requirements.txt
Data:    python generate_data.py      # creates data/sample.csv + data/truth.json
Eval:    python evaluate.py           # precision/recall on injected suspicious wallets
Run:     python app.py                # open http://localhost:5000
Upload your own CSV/JSON/XML with: timestamp, txid, input_addresses, output_addresses,
input_amounts, output_amounts (+ optional src_ip, dst_ip, geo_country). Multiple addresses use ';'.
Pipeline: pipeline.py (ingest -> edges -> features -> Isolation Forest -> risk + reasons).
Alerts are investigative leads, not findings of guilt.
