#!/usr/bin/env bash
# One authenticated local instance. Keep its database in the named container.
set -euo pipefail
umask 022
work=${1:?Usage: catalogue_pilot.sh WORKDIR [refresh|query|stop] [SQL]}
mode=${2:-refresh}
image=unitycatalog/unitycatalog@sha256:204992385962d650fc452e109a545cb16a83968dde5085b4b717661040957831
container=estate-catalogue
here=$(cd "$(dirname "$0")" && pwd -P)
mkdir -p "$work/tables"
work=$(cd "$work" && pwd -P)
case "$work" in *[!a-zA-Z0-9/_.-]*) echo 'Choose a simple local directory without spaces.' >&2; exit 1;; esac
if docker container inspect "$container" >/dev/null 2>&1; then
    actual=$(docker inspect --format '{{.Config.Image}}:{{range .Mounts}}{{.Source}}:{{.Destination}}:{{.RW}}{{end}}' "$container")
    if [[ "$actual" != "$image:$work/tables:$work/tables:false" ]]; then
        echo 'The named container has a different image or data mount.' >&2
        exit 1
    fi
    if [[ "$mode" == stop ]]; then
        docker stop "$container"
        exit 0
    fi
    docker start "$container" >/dev/null
elif [[ "$mode" == refresh ]]; then
    docker run -d --name "$container" -p 127.0.0.1:18080:8080 \
        --mount "type=bind,src=$work/tables,dst=$work/tables,readonly" \
        --entrypoint /bin/sh "$image" -ec '
        printf "\nserver.authorization=enable\nserver.external-local-roots=%s\n" "$1" >> etc/conf/server.properties
        exec bin/start-uc-server' sh "$work/tables" >/dev/null
else
    echo 'Refresh the pilot first.' >&2
    exit 1
fi
for _ in {1..60}; do
    code=$(curl --max-time 2 -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18080/api/2.1/unity-catalog/catalogs || true)
    if [[ "$code" == 401 || "$code" == 403 ]]; then break; fi
    sleep 1
done
[[ "$code" == 401 || "$code" == 403 ]] || { echo 'Authenticated server unavailable.' >&2; exit 1; }
UC_TOKEN=$(docker exec "$container" bin/uc-admin-token)
export UC_TOKEN
case "$mode" in
    refresh) exec python "$here/catalogue_unity.py" "$work" --register ;;
    query) exec python "$here/catalogue_query.py" "$work" "${3:?Supply local SQL as one argument}" ;;
    *) echo 'Expected refresh, query or stop.' >&2; exit 1 ;;
esac
