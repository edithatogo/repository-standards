ARG NODE_IMAGE
ARG WOLFI_IMAGE
ARG GIT_BUILD_IMAGE
FROM ${NODE_IMAGE} AS node
FROM ${GIT_BUILD_IMAGE} AS git-build
ARG GIT_VERSION
ARG GIT_ARCHIVE_SHA256
ARG GIT_CARGO_LOCK_SHA256
RUN --network=none --mount=type=bind,source=git,target=/opt/git-source,readonly \
    printf '%s  /opt/git-source/git.tar.xz\n' "$GIT_ARCHIVE_SHA256" | sha256sum --check \
    && mkdir /tmp/git-source \
    && tar --extract --xz --file=/opt/git-source/git.tar.xz \
      --directory=/tmp/git-source --strip-components=1 --no-same-owner \
    && rustc --version | grep -E '^rustc 1\.100\.0 ' \
    && cargo --version | grep -E '^cargo 1\.100\.0 ' \
    && (cd /tmp/git-source && cargo generate-lockfile --offline) \
    && printf '%s  /tmp/git-source/Cargo.lock\n' "$GIT_CARGO_LOCK_SHA256" | sha256sum --check \
    && make -C /tmp/git-source -j2 prefix=/usr/local DESTDIR=/git-runtime \
      NO_CURL=YesPlease NO_OPENSSL=YesPlease NO_EXPAT=YesPlease \
      NO_GETTEXT=YesPlease NO_PERL=YesPlease NO_TCLTK=YesPlease \
      CARGO_ARGS='--release --locked --offline' \
      CFLAGS='-O2 -fstack-protector-strong -D_FORTIFY_SOURCE=3 -fPIE -Wformat -Werror=format-security' \
      LDFLAGS='-Wl,-z,relro,-z,now -pie' INSTALL_STRIP=-s install \
    && test "$(/git-runtime/usr/local/bin/git --version)" = "git version $GIT_VERSION" \
    && install -D -m 0644 /tmp/git-source/COPYING /git-runtime/usr/local/share/doc/git/COPYING

FROM ${WOLFI_IMAGE} AS wolfi-os
# apk authenticates the original vendor index and validates each package
# against it. Pin the complete expected inventory so a newer index cannot
# silently select an unavailable or unreviewed transitive package.
RUN --network=none --mount=type=bind,source=os,target=/opt/offline-os,readonly \
    set -eu; set --; \
    while IFS= read -r entry; do \
      package="${entry%-[0-9]*}"; version="${entry#"$package"-}"; \
      test "$package" != "$entry"; test -n "$version"; \
      set -- "$@" "$package=$version"; \
    done < /opt/offline-os/inventory.txt; \
    test "$#" -gt 0; \
    apk --no-network --no-cache --repositories-file /dev/null --repository /opt/offline-os add "$@" \
    && apk --repositories-file /dev/null info -v | LC_ALL=C sort > /tmp/wolfi-inventory \
    && cmp /tmp/wolfi-inventory /opt/offline-os/inventory.txt \
    && rm /tmp/wolfi-inventory \
    && printf '%s  %s\n' \
      b94b80eafe6d38098858611821d2a52b839b0efbf94f41211feafd781339d6ef /usr/lib/libsqlite3.so.3.55.0 | sha256sum -c -

FROM wolfi-os AS sqlite-build
RUN --network=none --mount=type=bind,source=os,target=/in,readonly \
    /bin/sh /in/build-sqlite.sh

FROM wolfi-os AS runtime-files
COPY --from=sqlite-build /work/fixed/libsqlite3.so.3.55.0 /usr/lib/libsqlite3.so.3.55.0
COPY --from=sqlite-build /work/sqlite-local.sha256 /usr/share/doc/sqlite-local.sha256
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/LICENSE /usr/local/share/doc/node/LICENSE
COPY --from=git-build /git-runtime/usr/local/ /usr/local/
RUN --network=none --mount=type=bind,source=os,target=/opt/offline-os,readonly \
    test ! -e /usr/bin/gcc && test ! -e /usr/bin/make && test ! -e /work \
    && python3.15 -I -B -c "import sqlite3, sys; con = sqlite3.connect(':memory:'); con.execute('CREATE VIRTUAL TABLE t1 USING fts5(x)'); con.execute('CREATE VIRTUAL TABLE t2 USING fts5(y)'); con.execute(\"INSERT INTO t1 VALUES(replace(hex(zeroblob(1024)), '00', 'alpha beta '))\"); con.execute('INSERT INTO t2 VALUES(2)'); assert con.execute(\"SELECT rowid, typeof(t1), substr(highlight(t1,0,'[',']'),1,7) FROM t1('alpha')\").fetchall() == [(1, 'null', '[alpha]')]; ok = False; exec(\"try:\n con.execute(\\\"SELECT (SELECT sum(rowid) FROM (SELECT rowid FROM t1('alpha OR beta') ORDER BY rank)), (SELECT length(highlight(y, 0, '[', ']')) FROM t2)\\\").fetchall()\nexcept sqlite3.OperationalError as e:\n assert str(e) == 'no such cursor'\n ok = True\"); assert ok" \
    && python3.15 -I -m venv /opt/offline-venv \
    && /opt/offline-venv/bin/python -I -c 'import sqlite3, ssl, sys, zlib; assert sys.version_info[:3] == (3, 15, 3)' \
    && /opt/offline-venv/bin/python -I -m pip --version \
    && node -e 'if (process.versions.node !== "24.24.0") process.exit(2)' \
    && git --version \
    && test ! -e "$(git --exec-path)/git-remote-http" \
    && test ! -e "$(git --exec-path)/git-remote-https" \
    && linked="$(/lib64/ld-linux-x86-64.so.2 --list /usr/local/bin/git)" \
    && ! printf '%s\n' "$linked" | grep -Ei 'libcurl|not found' \
    && packages="$(apk --repositories-file /dev/null info)" \
    && ! printf '%s\n' "$packages" | grep -E '^(git|libcurl[^[:space:]]*)$' \
    && test ! -e /usr/local/bin/npm \
    && test ! -e /usr/local/bin/npx \
    && test ! -e /usr/local/lib/node_modules

RUN --network=none set -eu; \
    for tool in mount umount; do \
      path="$(command -v "$tool" || true)"; \
      if [ -n "$path" ]; then test -L "$path" && rm -- "$path" || exit 2; fi; \
    done; \
    ! command -v mount && ! command -v umount

# Preserve the installed apk package inventory and all package notices.
FROM scratch
COPY --from=runtime-files / /
ENV LANG=C.UTF-8 \
    PATH=/opt/offline-venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ENTRYPOINT []
CMD ["python", "--version"]
