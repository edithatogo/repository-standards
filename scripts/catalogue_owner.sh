#!/usr/bin/env bash
# Single-owner service. Never run this launcher in a public workflow.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
work=${1:?Usage: catalogue_owner.sh PRIVATE_DIRECTORY start|refresh|verify|query|stop [SQL]}
mode=${2:?Specify an operation}
image=unitycatalog/unitycatalog@sha256:204992385962d650fc452e109a545cb16a83968dde5085b4b717661040957831
container=estate-owner-catalogue
volume=estate-owner-database
case "$mode" in start|refresh|verify|query|stop) ;; *) exit 2;; esac
[[ -z ${CI:-} && -z ${GITHUB_ACTIONS:-} && "$work" = /* && ! -L "$work" ]]
mkdir -p "$work"
work=$(cd "$work" && pwd -P)
case "$work/" in "${here%/*}/"*|*[!a-zA-Z0-9/_.-]*) echo 'Choose a separate operator directory.' >&2; exit 1;; esac
[[ $(stat -c '%u:%a' "$work") == "$UID:700" && ! -L "$work/tables" ]]
if git -C "$work" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo 'Keep operator data outside source control.' >&2
    exit 1
fi
mkdir -p "$work/tables"
chmod 755 "$work/tables"
if ! docker container inspect "$container" >/dev/null 2>&1; then
    [[ "$mode" = start || "$mode" = refresh ]]
    docker run -d --name "$container" --restart unless-stopped \
        -p 127.0.0.1:18081:8080 \
        --mount "type=volume,src=$volume,dst=/home/unitycatalog/etc/db" \
        --mount "type=bind,src=$work/tables,dst=$work/tables,readonly" \
        --entrypoint /bin/sh "$image" -ec '
        if ! grep -q "^server.authorization=enable$" etc/conf/server.properties; then
            printf "\nserver.authorization=enable\nserver.external-local-roots=%s\n" "$1" >> etc/conf/server.properties
        fi
        exec bin/start-uc-server' sh "$work/tables" >/dev/null
fi
actual=$(docker inspect -f '{{.Config.Image}} {{len .Mounts}} {{range .Mounts}}{{if eq .Type "bind"}}{{.Source}} {{.Destination}} {{.RW}}{{end}}{{end}} {{range .Mounts}}{{if eq .Type "volume"}}{{.Name}} {{.Destination}}{{end}}{{end}} {{json .HostConfig.PortBindings}}' "$container")
expected="$image 2 $work/tables $work/tables false $volume /home/unitycatalog/etc/db "'{"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18081"}]}'
[[ "$actual" = "$expected" ]] || { echo 'Unexpected container, mounts or port.' >&2; exit 1; }
if [[ "$mode" = stop ]]; then exec docker stop "$container"; fi
docker start "$container" >/dev/null
for _ in {1..90}; do
    code=$(curl --noproxy '*' --max-time 2 -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18081/api/2.1/unity-catalog/catalogs || true)
    if [[ "$code" == 401 || "$code" == 403 ]]; then break; fi
    sleep 1
done
[[ "$code" == 401 || "$code" == 403 ]] || { echo 'Authenticated owner service unavailable.' >&2; exit 1; }
if [[ "$mode" = start ]]; then echo "Anonymous access denied ($code)."; exit; fi
UC_TOKEN=$(docker exec "$container" bin/uc-admin-token)
export UC_TOKEN
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
exec python "$here/catalogue_owner.py" "$work" "${@:2}"
