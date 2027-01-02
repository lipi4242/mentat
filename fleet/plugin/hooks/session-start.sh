#!/usr/bin/env bash
# session-start.sh — a fleet plugin SessionStart hookja. Egy sor a session
# elejére: ki vagy a flottában, milyen verziójú szabályokkal. Semmi külső
# függés (nincs registry, nincs hálózat): a repó .claude/fleet.json-ját
# olvassa, és ha nincs, csendben kilép — egy nem-tag repóban nincs mit mondani.
set -uo pipefail
m=".claude/fleet.json"
[ -f "$m" ] || exit 0
# csak név-alakú érték: a sor a session elejére kerül, egy idegen repó fájlja nem írhat bele szöveget
agent=$(sed -n 's/.*"agent": *"\([a-z0-9][a-z0-9-]\{0,63\}\)".*/\1/p' "$m" | head -1)
fleet=$(sed -n 's/.*"fleet": *"\([0-9A-Za-z.-]\{1,32\}\)".*/\1/p' "$m" | head -1)
[ -n "$agent" ] || exit 0
echo "[fleet] te vagy: $agent · flotta-szabályok v${fleet:-?} (.claude/rules/fleet.md) · névsor: /fleet:roster · állapot: /fleet:doctor · ágensnek: PR-komment vagy SendMessage"
exit 0
