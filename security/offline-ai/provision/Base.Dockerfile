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
      74bc3e664abbdddea62be0fa64c28ec86c06301336e80622cb729b28da11e87f /usr/lib/libc.so.6 \
      a71d7f690d14f4e09c246f834b9806e32b8f18b45b1f439135dee7abf7362a2c /usr/lib/ld-linux-x86-64.so.2 | sha256sum -c -

FROM wolfi-os AS glibc-build
RUN --network=none --mount=type=bind,source=os,target=/in,readonly \
    /bin/sh /in/build-glibc.sh

FROM wolfi-os AS runtime-files
COPY --from=glibc-build /work/fixed/libc.so.6 /usr/lib/libc.so.6
COPY --from=glibc-build /work/fixed/ld-linux-x86-64.so.2 /usr/lib/ld-linux-x86-64.so.2
COPY --from=glibc-build /work/glibc-local.sha256 /usr/share/doc/glibc-local.sha256
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/LICENSE /usr/local/share/doc/node/LICENSE
COPY --from=git-build /git-runtime/usr/local/ /usr/local/
RUN --network=none --mount=type=bind,source=os,target=/opt/offline-os,readonly \
    test ! -e /usr/bin/gcc && test ! -e /usr/bin/make && test ! -e /work \
    && /usr/lib/libc.so.6 | grep -F '2.44-r37+35137' \
    && python3.15 -I -B /opt/offline-os/cpython/cpython_backports.py \
      /opt/offline-os/cpython/cpython-backports.json --patches /opt/offline-os/cpython \
    && python3.15 -I -m venv /opt/offline-venv \
    && /opt/offline-venv/bin/python -I -c 'import ssl, sys, zlib; assert sys.version_info[:3] == (3, 15, 3)' \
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
