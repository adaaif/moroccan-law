#!/usr/bin/env bash
# The day's job, twice (law-fetch.timer): the Arabic Bulletin's new issues fetched from the SGG and read
# (manage.py fetch_new_issues), with an API key of their own: the site itself runs without one. At most $1 a run;
# OCR_BUDGET_USD in ROOT/fetch.env caps the total. Both files are written on the server; without the key the run says
# so and fetches nothing. Then, whatever the fetch did, the watch on the law each installed part stands on.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"          # this script is ROOT/app/deploy/fetch.sh
cd "$ROOT/app/back"
set -a; . "$ROOT/.env"; [ -f "$ROOT/fetch.env" ] && . "$ROOT/fetch.env"; set +a
# The watch (manage.py watch_parts: web/src/parts/README.md, «law.json») when the script ends, after an issue read,
# nothing new, no key or a failure half way: a letter to the people who run the site when the Bulletin changed a
# part's law, never twice. It reads the database only. The run fails when the fetch did, or else when the watch did.
watch() {
  local status=$?
  "$ROOT/venv/bin/python" manage.py watch_parts \
    || { echo "watch_parts did not finish: the next run tries again" >&2; [ "$status" -ne 0 ] || status=1; }
  exit "$status"
}
trap watch EXIT
[ -s "$ROOT/fetch.key" ] || { echo "no $ROOT/fetch.key: nothing fetched"; exit 0; }
ANTHROPIC_API_KEY="$(cat "$ROOT/fetch.key")" "$ROOT/venv/bin/python" manage.py fetch_new_issues --fetch --write --per-run 1
# The search's index merged after the fetch too: the night's merge runs before this fetch, and an issue loaded here
# would leave its replaced entries in the index for the whole day. Searches go on and kept answers stay while it runs
# (merge_search_index leaves the answers' generation alone).
"$ROOT/venv/bin/python" manage.py merge_search_index
