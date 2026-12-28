#!/usr/bin/env bash
# Applies the migration to a throwaway PostgreSQL cluster and runs the access/integrity tests.
# Usage: bash tests/db/run.sh   (needs PostgreSQL server binaries; run as a non-root user or as root with the "postgres" user)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bin=${PGBIN:-/usr/lib/postgresql/16/bin}
dir=$(mktemp -d)
as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$1"; else bash -c "$1"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$dir"
trap 'as_pg "$bin/pg_ctl -D $dir/data stop -m immediate" >/dev/null 2>&1; rm -rf "$dir"' EXIT
as_pg "$bin/initdb -D $dir/data -A trust" >/dev/null
as_pg "$bin/pg_ctl -D $dir/data -o '-p 55432 -k $dir -c listen_addresses=' -l $dir/log start" >/dev/null
for f in "$here/stubs.sql" "$here/../../supabase/migrations/001_initial_schema.sql" "$here/../../supabase/migrations/002_magicbook_2.sql" "$here/../../supabase/migrations/003_training_and_special_cards.sql" "$here/../../supabase/migrations/004_deck_gimmicks.sql" "$here/rls_test.sql" "$here/mb2_test.sql" "$here/training_test.sql"; do
  psql -q -h "$dir" -p 55432 -U "$([ "$(id -u)" = 0 ] && echo postgres || id -un)" -d postgres -v ON_ERROR_STOP=1 < "$f"
done
