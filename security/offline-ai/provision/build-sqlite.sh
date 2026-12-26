#!/bin/sh
# Rebuild SQLite 3.55.0 offline with the four upstream updates in sqlite-backports.json.
set -eu
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1797552000
umask 022
set --
while IFS= read -r entry; do
  package="${entry%-[0-9]*}"
  version="${entry#"$package"-}"
  test "$package" != "$entry" && test -n "$version" || exit 2
  set -- "$@" "$package=$version"
done < /in/sqlite-build-inventory.txt
apk --no-network --no-cache --repositories-file /dev/null --repository /in add "$@"
mkdir /work
cd /work
apk --repositories-file /dev/null info -v | sort > actual
cat /in/inventory.txt /in/sqlite-build-inventory.txt | sort > expected
cmp actual expected
mkdir source fixed
printf '%s  %s\n' \
  1d9c4569215c99f8e8e1c4a8aa405a89105de45bb1ce010a6bfba9dfa74049e8 /in/sqlite-autoconf-3550000.tar.gz \
  | sha256sum -c -
tar -xzf /in/sqlite-autoconf-3550000.tar.gz -C source --strip-components=1
printf '%s  %s\n' \
  d16663a4682aed21b2e595c68d94758b94c1efba655636093cf18f12b4c1df5a source/sqlite3.c \
  | sha256sum -c -
printf '%s  %s\n' \
  02dea08cf00dce715dcfaa8fcc3b862e31a65e99fb7a98b13bc9c0f877273b5b /in/sqlite-vendor.patch \
  | sha256sum -c -
patch --batch --fuzz=0 source/sqlite3.c /in/sqlite-vendor.patch
printf '%s  %s\n' \
  b08cbef3592b5421e7feefbadb634afd2dd013b491d7f07ded2fc4130c2edf6f source/sqlite3.c \
  | sha256sum -c -
gcc -O2 -g0 -march=x86-64 -mtune=generic \
  -frandom-seed=sqlite3-3.55.0-vendor-20261216 \
  -fPIC -shared -Wl,-soname,libsqlite3.so.0 -Wl,--build-id=none \
  -fstack-protector-strong -D_FORTIFY_SOURCE=3 -Wl,-z,relro,-z,now \
  -DSQLITE_THREADSAFE=1 -DSQLITE_ENABLE_FTS4 -DSQLITE_ENABLE_FTS3_PARENTHESIS \
  -DSQLITE_ENABLE_FTS3 -DSQLITE_ENABLE_FTS5 -DSQLITE_ENABLE_COLUMN_METADATA \
  -DSQLITE_SECURE_DELETE -DSQLITE_ENABLE_UNLOCK_NOTIFY -DSQLITE_ENABLE_RTREE \
  -DSQLITE_ENABLE_GEOPOLY -DSQLITE_USE_URI -DSQLITE_ENABLE_DBSTAT_VTAB \
  -DSQLITE_MAX_VARIABLE_NUMBER=250000 -DSQLITE_ENABLE_SESSION \
  -DSQLITE_ENABLE_PREUPDATE_HOOK \
  source/sqlite3.c -lm -lpthread -ldl -o /work/fixed/libsqlite3.so.3.55.0
strip --strip-unneeded /work/fixed/libsqlite3.so.3.55.0
chmod 0755 /work/fixed/libsqlite3.so.3.55.0
# Verify upstream fts5aux.test 18.2 rejects exhausted ORDER BY rank cursor (CVE-2026-152923).
LD_PRELOAD=/work/fixed/libsqlite3.so.3.55.0 python3.15 -I -B - <<'PY'
import sqlite3

con = sqlite3.connect(":memory:")
con.execute("CREATE VIRTUAL TABLE t1 USING fts5(x)")
con.execute("CREATE VIRTUAL TABLE t2 USING fts5(y)")
con.execute("INSERT INTO t1 VALUES(replace(hex(zeroblob(1024)), '00', 'alpha beta '))")
con.execute("INSERT INTO t2 VALUES(2)")
assert con.execute("SELECT rowid, typeof(t1), substr(highlight(t1,0,'[',']'),1,7) FROM t1('alpha')").fetchall() == [(1, 'null', '[alpha]')]
try:
    con.execute(
        "SELECT (SELECT sum(rowid) FROM (SELECT rowid FROM t1('alpha OR beta') ORDER BY rank)), "
        "(SELECT length(highlight(y, 0, '[', ']')) FROM t2)"
    ).fetchall()
except sqlite3.OperationalError as exc:
    assert str(exc) == "no such cursor", repr(str(exc))
else:
    raise SystemExit("CVE-2026-152923 probe did not reject exhausted FTS5 cursor")
PY
sha256sum /in/sqlite-autoconf-3550000.tar.gz /in/sqlite-build-packages.sha256 /in/sqlite-vendor.patch \
  source/sqlite3.c /work/fixed/libsqlite3.so.3.55.0 > /work/sqlite-local.sha256
cat /work/sqlite-local.sha256
