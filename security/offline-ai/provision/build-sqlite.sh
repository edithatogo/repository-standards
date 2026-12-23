#!/bin/sh
# Rebuild libsqlite3.so.3.55.0 offline with upstream commit 3504ed01978e059f6cdc1610d91e6ce77b59cd2b (CVE-2026-152923).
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
python3.15 -I -B - <<'PY'
import pathlib

path = pathlib.Path("source/sqlite3.c")
data = path.read_bytes()
old = b"if( pCsr==0 || (pCsr->ePlan==0 || pCsr->ePlan==FTS5_PLAN_SPECIAL) ){"
new = b"if( pCsr==0 || pCsr->ePlan==0 || pCsr->ePlan==FTS5_PLAN_SPECIAL || CsrFlagTest(pCsr, FTS5CSR_EOF) ){"
if data.count(old) != 1:
    raise SystemExit("Unexpected fts5ApiCallback match count")
path.write_bytes(data.replace(old, new, 1))
PY
printf '%s  %s\n' \
  8432b3a710ea905ca3093e3482e94709f246cd53ed461802b50c8b5eecc46c87 source/sqlite3.c \
  | sha256sum -c -
gcc -O2 -g0 -march=x86-64 -mtune=generic \
  -frandom-seed=sqlite3-3.55.0-cve-2026-152923 \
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
assert con.execute("SELECT t1 FROM t1('alpha')").fetchall() == [(1,)]
try:
    con.execute(
        "SELECT (SELECT sum(rowid) FROM (SELECT rowid FROM t1('alpha OR beta') ORDER BY rank)), "
        "(SELECT length(highlight(y, 0, '[', ']')) FROM t2)"
    ).fetchall()
except sqlite3.OperationalError as exc:
    assert str(exc) == "no such cursor: 2", repr(str(exc))
else:
    raise SystemExit("CVE-2026-152923 probe did not reject exhausted FTS5 cursor")
PY
sha256sum /in/sqlite-autoconf-3550000.tar.gz /in/sqlite-build-packages.sha256 \
  source/sqlite3.c /work/fixed/libsqlite3.so.3.55.0 > /work/sqlite-local.sha256
cat /work/sqlite-local.sha256
