# Candidate observed in arc53/DocsGPT; the hosted build must verify the pull.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:21f6fab17ace4dc76e1c56de91ee95d3d03da021df94b41056ba036f6c6f55e9

COPY tooling/estate-evidence-requirements.txt /tmp/fuzz-requirements.txt
RUN python3 -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/fuzz-requirements.txt

COPY . $SRC/repository-standards
WORKDIR $SRC/repository-standards
COPY .clusterfuzzlite/build.sh $SRC/
