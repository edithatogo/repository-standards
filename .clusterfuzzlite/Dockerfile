# Candidate observed in arc53/DocsGPT; the hosted build must verify the pull.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:1947f3209728b76f2fdc47c51ced3a7655ad4f8fe084130693de7b18548d1a13

COPY tooling/estate-evidence-requirements.txt /tmp/fuzz-requirements.txt
RUN python3 -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/fuzz-requirements.txt

COPY . $SRC/repository-standards
WORKDIR $SRC/repository-standards
COPY .clusterfuzzlite/build.sh $SRC/
