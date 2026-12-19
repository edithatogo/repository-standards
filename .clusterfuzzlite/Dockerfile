# Candidate observed in arc53/DocsGPT; the hosted build must verify the pull.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:082662bb4b0e1e1335bf1856ee2cfeee2198b1bf6f9314b534495f535f354726

COPY tooling/estate-evidence-requirements.txt /tmp/fuzz-requirements.txt
RUN python3 -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/fuzz-requirements.txt

COPY . $SRC/repository-standards
WORKDIR $SRC/repository-standards
COPY .clusterfuzzlite/build.sh $SRC/
