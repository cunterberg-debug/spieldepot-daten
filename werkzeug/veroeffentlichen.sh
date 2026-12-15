#!/bin/bash
# Baut depot.json aus den gespeicherten Dashboard-Collections und lädt sie über die GitHub-API hoch.
# Aufruf: GH_SCHLUESSEL=<Token> bash veroeffentlichen.sh <ordner mit data/depot/...>
set -euo pipefail
: "${GH_SCHLUESSEL:?GH_SCHLUESSEL fehlt}"
EXPORT_DIR="$1"
API="https://api.github.com/repos/cunterberg-debug/spieldepot-daten/contents"
H=(-H "Authorization: Bearer $GH_SCHLUESSEL" -H "X-GitHub-Api-Version: 2022-11-28")
W=$(mktemp -d)
mkdir -p "$W/werkzeug"

# Aktuelles Export-Skript aus dem Repository holen und ausführen
curl -sSf "${H[@]}" -H "Accept: application/vnd.github.raw+json" "$API/werkzeug/export.py" -o "$W/werkzeug/export.py"
python3 "$W/werkzeug/export.py" "$EXPORT_DIR"

# Aktuelle Version von depot.json abfragen und neue Fassung hochladen
SHA=$(curl -sSf "${H[@]}" "$API/depot.json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["sha"])')
STAND=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["stand"])' "$W/depot.json")
python3 - "$W/depot.json" "$SHA" "$STAND" > "$W/body.json" <<'PY'
import base64, json, sys
datei, sha, stand = sys.argv[1:4]
print(json.dumps({
    "message": f"Depotstand {stand}",
    "content": base64.b64encode(open(datei, "rb").read()).decode(),
    "sha": sha,
    "committer": {"name": "Claude", "email": "claude@anthropic.com"},
}))
PY
curl -sSf -X PUT "${H[@]}" -H "Content-Type: application/json" "$API/depot.json" --data @"$W/body.json" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("Hochgeladen, Commit", d["commit"]["sha"][:7])'
