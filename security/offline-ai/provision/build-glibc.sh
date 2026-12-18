#!/bin/sh
# Rebuild just the loader and libc from Wolfi's source with upstream BZ 35137.
set -eu
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1797456000
umask 022
set --
while IFS= read -r entry; do
  package="${entry%-[0-9]*}"
  version="${entry#"$package"-}"
  test "$package" != "$entry" && test -n "$version" || exit 2
  set -- "$@" "$package=$version"
done < /in/glibc-build-inventory.txt
apk --no-network --no-cache --repositories-file /dev/null --repository /in add "$@"
mkdir /work
cd /work
apk --repositories-file /dev/null info -v | sort > actual
cat /in/inventory.txt /in/glibc-build-inventory.txt | sort > expected
cmp actual expected
mkdir source build fixed
printf '%s  %s\n' \
  2fa8d90d1faf9b9f27907a076e4fc60190b93a9e001a59be520b131fc16010f7 /in/glibc.tar.gz \
  946b09175d6ac18a063494cde8a63823035706b6394bfb8ee26490709db67667 /in/catgets.c | sha256sum -c -
tar -xzf /in/glibc.tar.gz -C source --strip-components=1
printf '%s  %s\n' cb3a4f519c3da82904affd6b8946187b59c5a69bae3b27d5effb7544df52e135 source/catgets/catgets.c | sha256sum -c -
cp /in/catgets.c source/catgets/catgets.c
cmp /in/catgets.c source/catgets/catgets.c
cd build
python3.15 -I -B -c 'import sys; assert sys.version_info[:3] == (3, 15, 3)'
cat >configparms <<'EOF'
build-programs=no
user-defined-trusted-dirs=/usr/local/lib:/usr/local/lib64:/usr/lib:/usr/lib64:/lib:/lib64
slibdir=/usr/lib
libdir=/usr/lib
rootsbindir=/usr/bin
rtlddir=/lib64
EOF
export CFLAGS='-O2 -g0 -march=x86-64 -mtune=generic'
../source/configure --prefix=/usr --libdir=/usr/lib --datadir=/usr/share \
  --includedir=/usr/include --sbindir=/usr/bin --host=x86_64-pc-linux-gnu \
  --build=x86_64-pc-linux-gnu --enable-bind-now --enable-fortify-source \
  --enable-stackguard-randomization --enable-stack-protector=strong --enable-cet \
  --with-pkgversion=2.44-r37+35137 --disable-werror --disable-crypt --enable-kernel=4.9
make -j4 lib > /work/build.log 2>&1 || { tail -35 /work/build.log >&2; exit 1; }
install -m755 libc.so ../fixed/libc.so.6
install -m755 elf/ld.so ../fixed/ld-linux-x86-64.so.2
cd ../fixed
strip --strip-unneeded libc.so.6 ld-linux-x86-64.so.2
./ld-linux-x86-64.so.2 --library-path . /usr/bin/python3.15 -I -B -c 'import sys; assert sys.version_info[:3] == (3, 15, 3)'
sha256sum libc.so.6 ld-linux-x86-64.so.2
# The original package SBOM describes the input APK. Identify both replacements.
sha256sum /in/glibc.tar.gz /in/catgets.c /in/glibc-build-packages.sha256 \
  libc.so.6 ld-linux-x86-64.so.2 > ../glibc-local.sha256
