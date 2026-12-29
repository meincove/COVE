#!/usr/bin/env bash
# Benchmarks each line of eval/runs.txt: "<label> [ENV=value ...]". Django has to be running on 8001.
set -euo pipefail
cd "$(dirname "$0")/.."
results=()
while read -r label settings; do
  [ -z "$label" ] && continue
  env $settings python -m uvicorn app.main:app --port 8000 --log-level warning > "/tmp/ai-$label.log" 2>&1 &
  server=$!
  for _ in $(seq 60); do curl -sf http://127.0.0.1:8000/healthz > /dev/null && break; sleep 1; done
  echo "== $label"
  python eval/benchmark.py --label "$label" --out "/tmp/$label.json"
  results+=("/tmp/$label.json")
  kill "$server"; wait "$server" 2> /dev/null || true
done < eval/runs.txt
python eval/benchmark.py --compare "${results[@]}" > /tmp/benchmark.md
