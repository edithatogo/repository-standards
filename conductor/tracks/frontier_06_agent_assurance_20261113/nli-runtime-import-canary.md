# F06 locked NLI installation and native import canary

Refs #192, #196, #202, #215, #217 and #218. Extend the existing
candidate wheel-lock canary; do not create a competing acquisition
workflow. Preserve the exact 24-package historical lock and its
verified acquisition/resolution path. No edits to held branches.

Install the frozen wheel closure with the selected Python 3.12.16
Linux/amd64 image, network disabled, read-only root, no privilege or
credentials, binary/hash-only pip options and a dedicated temporary
installation directory. No model weights or model inference. After
the installation container exits, inspect only the stopped
installation tree on the host without importing any package there;
reject links, nonregular files, empty or over-budget trees. Record
a path/content-bound inventory, then make the tree available read-only
to a second isolated container running as UID/GID 65534. Its Python
invocation uses -I -S -B (no site or .pth execution) and explicitly
adds the installed tree after the standard-library search path.
Check all 24 distribution identities/versions, the three core
native imports (NumPy, ONNX Runtime, tokenizers), origins, a small
NumPy ABI probe and CPUExecutionProvider availability. No ONNX
session or tokenizer model is loaded. Check root/install read-only,
loopback-only interface, isolated interpreter, non-root identity
and credential-like environment names. The host independently
checks the bounded structured result against the lock and verifies
the installation tree is unchanged. Raw package import logs are
not uploaded. The temporary writable install mount is not an
arbitrary-code production sandbox; disk usage is checked after
install on a disposable runner, not an in-flight disk quota.
No licence/security/admission or inference approval is asserted.

Local missing-module RED, six focused tests GREEN on Python 3.13.5,
compileall passed. Exact source/test blobs
4e4985b3740364a444a4d595f47ea98e71161da5 and
fecfd43f6b6884c00053b0333b01c0f8ccab37bb. Local Docker unavailable.
Require actual hosted install/import receipt, full policy checks,
exact-head independent automated review and receiving-main checks.
The model review and estate/production persistence gates remain
separate; no execution of a new model experiment in this increment.
