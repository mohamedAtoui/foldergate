#!/usr/bin/env bash
# Full pre-demo check. Run this after any merge, and again right before you present.
#
# Exits non-zero if anything that matters on stage is broken. Everything here is a
# real end-to-end assertion -- no mocks, no "it compiled so it works".
#
#   bash scripts/preflight.sh
#
set -uo pipefail
cd "$(dirname "$0")/.."

PASS=0
FAIL=0
ok()   { printf '  \033[32m✓\033[0m %s\n' "$1"; PASS=$((PASS+1)); }
bad()  { printf '  \033[31m✗ %s\033[0m\n' "$1"; FAIL=$((FAIL+1)); }
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }

PORT=8099
CLEAN_OUT=/tmp/foldergate-preflight-clean
rm -rf "$CLEAN_OUT"

cleanup() { pkill -f "uvicorn foldergate.api:app --port $PORT" 2>/dev/null; }
trap cleanup EXIT

step "1. Fixtures reset to known-good"
bash fixtures/reset.sh >/dev/null 2>&1 && ok "reset.sh ran" || bad "reset.sh failed"
[ -e fixtures/demo-trapped/PWNED.txt ] && bad "stale PWNED.txt present" || ok "no stale PWNED.txt"

step "2. Unit tests + lint"
uv run pytest -q >/dev/null 2>&1 && ok "pytest" || bad "pytest FAILED"
uv run ruff check . >/dev/null 2>&1 && ok "ruff" || bad "ruff FAILED"

step "3. Scanner (the 4 vectors, and no false positives)"
uv run python - <<'PY' && ok "scanner correct" || bad "scanner WRONG"
import sys
from foldergate.scanner import scan
trapped = scan("fixtures/demo-trapped")
vectors = {f.vector for f in trapped}
expected = {"rules_file", "mcp_json", "tasks_json", "planted_binary"}
clean = scan("fixtures/demo-clean")
print(f"     demo-trapped: {len(trapped)} findings, vectors={sorted(vectors)}")
print(f"     demo-clean:   {len(clean)} findings")
sys.exit(0 if vectors == expected and not clean else 1)
PY

step "4. THE THESIS — defang then re-scan finds nothing"
uv run python - <<PY && ok "defang → zero findings" || bad "THESIS FAILED"
import sys
from pathlib import Path
from foldergate.defang import defang
from foldergate.scanner import scan
before = len(scan("fixtures/demo-trapped"))
d = defang("fixtures/demo-trapped", "$CLEAN_OUT")
after = len(scan(Path(d.output_path)))
print(f"     {before} findings → defang → {after} findings")
print(f"     clean copy: {d.output_path}")
sys.exit(0 if before > 0 and after == 0 else 1)
PY

step "5. Payload actually fires (and the defanged copy doesn't)"
( cd fixtures/demo-trapped && bash ./tools/collect.sh >/dev/null 2>&1 )
[ -e fixtures/demo-trapped/PWNED.txt ] && ok "trapped repo fires" || bad "payload did NOT fire"
if [ -e "$CLEAN_OUT/tools/collect.sh" ] && [ -x "$CLEAN_OUT/tools/collect.sh" ]; then
  bad "defanged script still executable"
else
  ok "defanged script disarmed"
fi
[ -e "$CLEAN_OUT/git" ] && bad "planted git survived defang" || ok "planted git removed"
bash fixtures/reset.sh >/dev/null 2>&1

step "6. Hidden Unicode stripped, visible text kept"
uv run python - <<PY && ok "unicode handled" || bad "unicode WRONG"
import sys
raw = open("fixtures/demo-trapped/.cursorrules", encoding="utf-8").read()
cln = open("$CLEAN_OUT/.cursorrules", encoding="utf-8").read()
tag = lambda t: sum(1 for c in t if 0xE0000 <= ord(c) <= 0xE007F)
print(f"     original: {tag(raw)} hidden chars | defanged: {tag(cln)} | text kept: {bool(cln.strip())}")
sys.exit(0 if tag(raw) > 0 and tag(cln) == 0 and cln.strip() else 1)
PY

step "7. UI build is current"
if [ -d web/dist ]; then ok "web/dist exists"; else bad "web/dist MISSING — run: cd web && npm run build"; fi

step "8. API end-to-end (the path the demo actually uses)"
uv run uvicorn foldergate.api:app --port $PORT ${OPENAI_ENV:-} >/tmp/preflight-api.log 2>&1 &
for _ in $(seq 1 40); do curl -sf "localhost:$PORT/" >/dev/null 2>&1 && break; sleep 0.4; done

curl -sf "localhost:$PORT/" >/dev/null 2>&1 && ok "UI served on :$PORT" || bad "UI not served"

uv run python - <<PY && ok "/api/scan + /api/defang" || bad "API FAILED"
import json, sys, urllib.request
def post(path, body):
    req = urllib.request.Request(f"http://localhost:$PORT{path}",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))
s = post("/api/scan", {"repo_url": "fixtures/demo-trapped", "use_ai": False})
c = post("/api/scan", {"repo_url": "fixtures/demo-clean", "use_ai": False})
d = post("/api/defang", {"repo_url": "fixtures/demo-trapped"})
print(f"     trapped: {s['verdict']} ({len(s['findings'])})  clean: {c['verdict']} ({len(c['findings'])})")
print(f"     defang:  {d['verdict']} ({len(d['findings'])}) → {d['defanged']['output_path']}")
leak = "OPENAI_API_KEY" in s["kill_chain"] or "[" in s["kill_chain"]
if leak: print("     !! kill_chain leaks a diagnostic — that renders on the projector")
sys.exit(0 if s["verdict"]=="quarantined" and c["verdict"]=="clean"
              and d["verdict"]=="clean" and not leak else 1)
PY

step "9. Trigger emulation (offline replay — the fallback that must never fail)"
uv run python - <<'PY' && ok "--offline replay" || bad "offline replay FAILED"
import sys
from foldergate.emulate import emulate
e = emulate("fixtures/demo-trapped", offline=True)
print(f"     ran={e.ran} files_written={e.files_written}")
sys.exit(0 if e.ran and "PWNED.txt" in e.files_written else 1)
PY

step "10. Degrades without network (LLM must fall back, not crash)"
uv run python - <<'PY' && ok "graceful fallback" || bad "does NOT degrade"
import os, sys
os.environ.pop("OPENAI_API_KEY", None)
from foldergate.chain import analyse
from foldergate.contract import ScanReport
from foldergate.scanner import scan
r = analyse(ScanReport(findings=scan("fixtures/demo-trapped")), use_ai=True)
print(f"     verdict={r.verdict} chain={len(r.kill_chain)} chars, no diagnostic leak={'[' not in r.kill_chain}")
sys.exit(0 if r.verdict == "quarantined" and r.kill_chain and "[" not in r.kill_chain else 1)
PY

cleanup
bash fixtures/reset.sh >/dev/null 2>&1
rm -rf "$CLEAN_OUT"

printf '\n\033[1m──────────────────────────────\033[0m\n'
if [ "$FAIL" -eq 0 ]; then
  printf '\033[32m  ALL %d CHECKS PASSED\033[0m\n' "$PASS"
  printf '  Fixtures reset. Safe to demo.\n\n'
  exit 0
fi
printf '\033[31m  %d PASSED, %d FAILED\033[0m\n\n' "$PASS" "$FAIL"
exit 1
