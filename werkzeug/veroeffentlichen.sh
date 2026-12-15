#!/bin/bash
# Baut depot.json aus den gespeicherten Dashboard-Collections und lädt sie per git push hoch.
# Aufruf: GH_SCHLUESSEL=<Token> bash veroeffentlichen.sh <ordner mit data/depot/...>
# (Die GitHub-API ist in den Claude-Umgebungen nur lesend erreichbar, Schreiben geht nur per git push.)
set -euo pipefail
: "${GH_SCHLUESSEL:?GH_SCHLUESSEL fehlt}"
EXPORT_DIR="$1"
W=$(mktemp -d)
verbergen() { sed "s/${GH_SCHLUESSEL}/***/g"; }

git -c credential.helper= clone -q --depth 1 \
  "https://x-access-token:${GH_SCHLUESSEL}@github.com/cunterberg-debug/spieldepot-daten" "$W/repo" 2>&1 | verbergen
cd "$W/repo"
python3 werkzeug/export.py "$EXPORT_DIR"

if git diff --quiet -- depot.json; then
  echo "depot.json unverändert, nichts hochzuladen."
  exit 0
fi
STAND=$(python3 -c 'import json; print(json.load(open("depot.json"))["stand"])')
git config user.name "Claude"
git config user.email "claude@anthropic.com"
git add depot.json
git commit -q -m "Depotstand ${STAND}"
git -c credential.helper= -c push.negotiate=true push -q origin HEAD 2>&1 | verbergen
echo "Hochgeladen: $(git log --oneline -1)"
