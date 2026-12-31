#!/usr/bin/env bash
# Use with separate, owner-only state directories. No network listener on the owner host beyond loopback.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
owner_dir=${1:?Usage: catalogue_with_portal.sh OWNER_ROOT CKAN_ROOT start|refresh|verify|status|query|suspend|stop}
portal_dir=${2:?Missing CKAN state directory}
mode=${3:-verify}
owner() {
    "${OWNER_RUNTIME:-${here%/*}}/scripts/catalogue_owner.sh" "$owner_dir" "$@"
}
portal() {
    python -B "$here/catalogue_ckan.py" "$owner_dir" "$portal_dir" "$@"
}
case "$mode" in
    start)
        owner start
        portal start
        ;;
    refresh)
        portal suspend
        owner refresh
        owner verify
        portal sync
        ;;
    verify)
        if ! owner verify; then
            portal suspend
            exit 1
        fi
        portal verify
        ;;
    status) portal status --since "${4:?Supply the earliest acceptable feed timestamp}" ;;
    query) owner query "${@:4}" ;;
    suspend) portal suspend ;;
    stop)
        portal stop
        owner stop
        ;;
    *) exit 2 ;;
esac
