#!/bin/bash
# Runs new SQL migrations from misc/sql on the database, each exactly once. See misc/sql/README.md.
# build.sh calls this on production. Reads the files from the current commit, so uncommitted files are ignored.
set -uo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.." || exit 1
export SOPS_AGE_KEY_FILE="${SOPS_AGE_KEY_FILE:-$HOME/.config/sops/age/keys.txt}"

DB_CONTAINER=hestia-database
NOTIFY_CONTAINER=hestia-scraper-maintenance
if [[ -f .devenv ]]; then
    DB_CONTAINER+=-dev
    NOTIFY_CONTAINER+=-dev
fi
BACKUP_DIR="${MIGRATE_BACKUP_DIR:-$HOME/.hestia-migrate}"
KEEP_BACKUPS=5

notify() {
    echo "$1"
    docker exec -i -w /scraper/hestia "$NOTIFY_CONTAINER" python3 -c '
import asyncio, sys
from hestia_utils import meta, secrets
asyncio.run(meta.BOT.send_message(text=sys.stdin.read()[:4000], chat_id=secrets.OWN_CHAT_ID))
' <<<"$1" >/dev/null || echo "Could not send Telegram message" >&2
}

query() {
    docker exec -e PGOPTIONS="-c lock_timeout=15s -c client_min_messages=warning" "$DB_CONTAINER" \
        psql -X -q -At -v ON_ERROR_STOP=1 -U postgres -d hestia -c "$1" 2>&1
}

fail() {
    notify "SQL migration $1 failed and was rolled back. The deploy was stopped."$'\n\n'"$2"
    exit 1
}

files=$(git ls-tree --name-only HEAD misc/sql/ | grep -E '\.sql(\.enc)?$' | LC_ALL=C sort)
[[ -n "$files" ]] || exit 0

# A second deploy waits here until the first one has finished its migrations
mkdir -p -m 700 "$BACKUP_DIR"
exec 9>"$BACKUP_DIR/lock"
flock 9

output=$(query "CREATE TABLE IF NOT EXISTS hestia.migrations (
    name varchar PRIMARY KEY,
    applied_at timestamptz DEFAULT CURRENT_TIMESTAMP NOT NULL
)") || fail setup "$output"
applied=$(query "SELECT name FROM hestia.migrations") || fail setup "$applied"

backup=""
while IFS= read -r path; do
    file=$(basename "$path")
    name=${file%.enc}
    grep -qxF -- "$name" <<<"$applied" && continue

    [[ "$name" =~ ^[0-9]{8}_[0-9]{4}_[a-z0-9_]+\.sql$ ]] || fail "$file" "Invalid file name"
    if [[ "$file" == *.enc ]]; then
        sql=$(git show "HEAD:$path" | sops --decrypt --input-type binary --output-type binary /dev/stdin 2>&1) \
            || fail "$file" "Could not decrypt: $sql"
    else
        sql=$(git show "HEAD:$path") || fail "$file" "Could not read the file"
    fi
    if grep -qiE '^\s*(BEGIN|START|COMMIT|ROLLBACK)(\s+(TRANSACTION|WORK))?\s*;' <<<"$sql"; then
        fail "$file" "Remove BEGIN/COMMIT/ROLLBACK: every file already runs in its own transaction"
    fi

    # One backup per deploy. The preview cache is by far the largest table and fills itself again.
    if [[ -z "$backup" ]]; then
        backup="$BACKUP_DIR/$(date -u +%Y%m%d_%H%M%S)_before_$name.dump"
        (umask 077; docker exec "$DB_CONTAINER" pg_dump -U postgres -Fc \
            --exclude-table-data=hestia.preview_cache hestia >"$backup") \
            || { rm -f "$backup"; fail "$file" "Could not back up the database first"; }
        ls -1t "$BACKUP_DIR"/*.dump | tail -n +$((KEEP_BACKUPS + 1)) | xargs -r rm -f --
    fi

    # psql -c runs everything in one transaction and does not interpret backslash commands.
    # Recording the name first makes a second run of the same file fail before it does anything.
    output=$(query "INSERT INTO hestia.migrations (name) VALUES ('$name');
$sql") || fail "$file" "$output"
    notify "SQL migration $name applied."${output:+$'\n\n'"$output"}
done <<<"$files"
