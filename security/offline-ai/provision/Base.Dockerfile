ARG NODE_IMAGE
ARG PYTHON_IMAGE
ARG GIT_BUILDER_IMAGE
FROM ${GIT_BUILDER_IMAGE} AS git-build
RUN --network=none --mount=type=bind,source=os,target=/opt/offline-os,readonly \
    python -I -c 'import sys; assert sys.version_info[:3] == (3, 15, 2)' \
    && python -I /opt/offline-os/prepare_os_packages.py --compile-git /opt/offline-os \
      --receipt /git-runtime/build.json
FROM ${NODE_IMAGE} AS node
FROM ${PYTHON_IMAGE} AS runtime-files
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/LICENSE /usr/local/share/doc/node/LICENSE
COPY --from=git-build /git-runtime/git /usr/local/bin/git
COPY --from=git-build /git-runtime/COPYING /usr/local/share/doc/git/copyright
COPY --from=git-build /git-runtime/build.json /usr/local/share/offline-ai/git-build.json
# The prepared Debian archives stay in a read-only build mount. The installer
# keeps dpkg records and verifies the copied Git against its build receipt.
RUN --network=none --mount=type=bind,source=os,target=/opt/offline-os,readonly \
    python -I /opt/offline-os/prepare_os_packages.py --install /opt/offline-os \
      --receipt /usr/local/share/offline-ai/os-packages.json \
    && chmod 0444 /usr/local/share/offline-ai/os-packages.json \
    && python -I -c 'import sys; assert sys.version_info[:3] == (3, 15, 2)' \
    && node -e 'if (Number(process.versions.node.split(".")[0]) !== 24) process.exit(2)' \
    && git --version \
    && test "$(git --exec-path)" = /usr/local/libexec/git-core \
    && test "$(git var GIT_CONFIG_SYSTEM)" = /etc/gitconfig \
    && ! ldd /usr/local/bin/git | grep -E 'libcurl|not found' \
    && test ! -e /usr/local/bin/npm \
    && test ! -e /usr/local/bin/npx \
    && test ! -e /usr/local/lib/node_modules

# Export the verified final filesystem, so replaced base-package bytes are not
# retained in the runtime image. The final all-layer scan remains mandatory.
FROM scratch
COPY --from=runtime-files / /
ENV PATH=/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LANG=C.UTF-8 \
    PYTHON_VERSION=3.15.2 \
    PYTHON_SHA256=8b5536d280142ecf6cdfe15d12a21ba1c65e300bbf7b28a8d0cdb849575797de
ENTRYPOINT []
CMD ["python", "--version"]
