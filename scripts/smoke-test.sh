#!/usr/bin/env bash
# Startet das Docker-Image und prüft, ob die API antwortet. Aufruf: scripts/smoke-test.sh <image>
set -euo pipefail

image="${1:?Image fehlt, zum Beispiel: scripts/smoke-test.sh finma-rag}"
url="http://127.0.0.1:8001"

container="$(docker run --detach --publish 127.0.0.1:8001:8000 "$image")"
trap 'docker rm --force "$container" >/dev/null' EXIT

for _ in $(seq 1 30); do
  if curl --silent --fail "$url/health" >/dev/null; then
    break
  fi
  sleep 1
done

if ! curl --silent --fail "$url/health"; then
  echo "Die API antwortet nicht. Ausgabe des Containers:" >&2
  docker logs "$container" >&2
  exit 1
fi
echo

# Eine ungültige Anfrage muss abgewiesen werden, ohne dass ein Modell geladen wird.
status="$(curl --silent --output /dev/null --write-out '%{http_code}' \
  --header 'Content-Type: application/json' --data '{"question": ""}' "$url/ask")"
if [[ "$status" != "422" ]]; then
  echo "Erwartet war Status 422 für eine leere Frage, erhalten: $status" >&2
  exit 1
fi
echo "Smoke-Test bestanden"
