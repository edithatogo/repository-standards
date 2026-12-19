"""Private hosted Conductor adapter. Only trusted, prequalified images may run.

No Docker bind mounts, source-controlled executable, Docker socket, token, Git
metadata or coordinator state crosses the sandbox boundary. The images expose
a fixed stdin protocol; each call starts in a fresh disposable container.
"""
from copy import deepcopy
import os
import secrets
import signal
import stat
import subprocess
import tempfile
import time

import conductor_cycle as cycle
import conductor_cycle_runtime as runtime
from issue_lifecycle import allowed_path, hexadecimal, require, text
import maintenance_capabilities as mc
import model_runtime_contract as contract
import runtime_isolation_canary as canary


DOCKER = "/usr/bin/docker"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent"}
IMAGE = r"[a-z0-9][a-z0-9./_-]*@sha256:[0-9a-f]{64}"
GATES = {"github_hosted_linux", "zero_cost", "containment_tested", "no_volumes",
         "image_integrity", "cpu_budget", "coding_admitted", "independent_review_admitted"}


def sandbox(image, name):
    require(contract.matches(image, IMAGE) and contract.matches(name, "f03-[0-9a-f]{32}"), "invalid_container")
    return [DOCKER, "create", "--name", name, "--label=f03.owner=" + name, "--no-healthcheck",
            "--pull=never", "--platform=linux/amd64",
            "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--user=65534:65534", "--pids-limit=64", "--memory=4g", "--memory-swap=4g",
            "--cpus=2", "--ipc=none", "--log-driver=none",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=256m", "--workdir=/tmp",
            "--entrypoint=/opt/f03/worker", "-i", image]


def stage(image):
    """Stage only separately reviewed, digest-pinned, public GitHub images."""
    require(contract.matches(image, IMAGE) and image.startswith("ghcr.io/edithatogo/") and ".." not in image,
            "unapproved_image")
    subprocess.run([DOCKER, "pull", "--platform=linux/amd64", image], timeout=90, env=ENV,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    data = subprocess.check_output([DOCKER, "image", "inspect", "--format", "{{json .Config}}", image],
                                   env=ENV, timeout=10, stderr=subprocess.DEVNULL)
    require(not mc.strict_json_loads(data).get("Volumes"), "unapproved_image_volume")


def qualified(session, root, config, proof):
    from maintenance_benchmark import demonstrated

    def attest(binding):
        session.verify()
        require(binding == proof["runtime_sha256"] and demonstrated(
            proof["benchmark"], proof["images"]["coding"], session.config.get("benchmark_sha256")),
            "missing_coding_evidence")
        return proof["qualification"], set(proof["gates"])

    adapter = HostedAdapter(config, proof["images"], attest=attest)
    adapter.bind_runtime(root)
    for image in adapter.images.values():
        stage(image)
    return adapter


def _control(args, *, timeout=10):
    # Group cancellation of the runner must not also kill the Docker CLI
    # while we are collecting its create response or verifying removal.
    try:
        result = subprocess.run([DOCKER, *args], env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, start_new_session=True, timeout=timeout)
    except OSError:
        raise ValueError("container_control_failed") from None
    require(not result.returncode and len(result.stdout) <= 65536, "container_control_failed")
    return result.stdout


def _create(image, seconds):
    name = "f03-" + secrets.token_hex(16)
    create = sandbox(image, name)
    try:
        # Creation cannot execute the entrypoint. Never start by name or
        # retry an ambiguous create; reconcile only our random owner label.
        raw = _control(create[1:], timeout=min(10, seconds))
        identifier = raw.strip().decode("ascii")
        require(hexadecimal(identifier), "invalid_container_identity")
        return identifier
    except (ValueError, subprocess.TimeoutExpired):
        owned = _control(["ps", "-aq", "--no-trunc", "--filter", "label=f03.owner=" + name])
        if owned.strip():
            canary.cleanup(owned.strip().decode("ascii"), command=_control)
        raise ValueError("container_creation_unverified") from None


def isolated(image, payload, output, seconds):
    """Only start an owned container. Never return a result on ambiguous cleanup."""
    runtime._budget(seconds)
    require(seconds <= 300 and type(payload) is bytes and 0 < len(payload) <= runtime.MAX_PROMPT_BYTES,
            "invalid_worker_budget")
    deadline = time.monotonic() + seconds
    cancelled = False

    def defer(signum, frame):
        # Do not lose a create reply or interrupt removal. During execution
        # _process installs its own interrupt-and-stop handlers temporarily.
        nonlocal cancelled
        cancelled = True

    handlers = {}
    with tempfile.TemporaryFile() as stream:
        stream.write(payload)
        stream.seek(0)
        try:
            for sig in (signal.SIGINT, signal.SIGTERM):
                handlers[sig] = signal.signal(sig, defer)
            identifier = _create(image, seconds)
            try:
                argv = [DOCKER, "start", "--attach", "--interactive", identifier]
                remaining = deadline - time.monotonic()
                require(remaining > 0, "worker_budget_exhausted")
                require(not cancelled, "worker_interrupted")
                result = runtime._process(argv, output, output, remaining, stream, environment=ENV)
            finally:
                # Killing the CLI alone leaves the daemon's worker running.
                canary.cleanup(identifier, command=_control)
        except subprocess.TimeoutExpired:
            raise ValueError("container_control_timeout") from None
        finally:
            for sig, handler in handlers.items():
                signal.signal(sig, handler)
    require(not cancelled, "worker_interrupted")
    require(result["status"] != "passed" or time.monotonic() <= deadline, "worker_budget_exhausted")
    return result


def sources(root):
    """First cohort: bounded regular UTF-8 source only. Include working-tree edits."""
    files, used = {}, 0
    listing = cycle._git(root, "ls-files", "-z", raw=True).decode().split("\0")
    require(1 < len(listing) <= 2001 and not listing.pop(), "source_inventory")
    for path in listing:
        target = cycle._path(root, path)
        info = target.lstat()
        used += info.st_size
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and used <= 2**20, "source_limit")
        content = cycle._read(root, path).decode()
        require("\0" not in content and path not in files, "source_format")
        files[path] = {"mode": "100755" if info.st_mode & 0o111 else "100644", "text": content}
    return files


def replacements(root, files, owned, edits):
    require(type(edits) is dict and len(edits) <= 20, "bad_replacement")
    for path, value in edits.items():
        require(path in files and path in owned and allowed_path(path) and files[path]["mode"] == "100644"
                and text(value, 65536, empty=False) and "\0" not in value
                and cycle._read(root, path) == files[path]["text"].encode(), "outside_repair_scope")
    for path, value in edits.items():
        target = cycle._path(root, path)
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_NOFOLLOW), "wb") as stream:
            stream.truncate(0)
            stream.write(value.encode())


class HostedAdapter:
    def __init__(self, config, images, *, attest):
        require(config["runtime"] == cycle.HOSTED_RUNTIME and config["limits"]["max_seconds"] <= 3000
                and config["limits"]["max_repair_rounds"] <= 1 and set(images) == {"coding", "review", "check"}
                and all(contract.matches(v, IMAGE) for v in images.values())
                and len({v.split("@")[-1] for v in images.values()}) == 3, "unqualified_hosted_runtime")
        self.config, self.images, self.attest = deepcopy(config), dict(images), attest
        self.protocol = runtime.CodexAdapter(config["runtime"], config["skills"])
        self.binding = None

    def bind_runtime(self, root, expected=None):
        spec = {"schema_version": 1, "images": self.images, "config": mc.digest(self.config),
                "sandbox": mc.digest(sandbox(self.images["coding"], "f03-" + "0"*32))}
        receipt, gates = self.attest(mc.digest(spec))
        require(hexadecimal(receipt) and gates == GATES, "hosted_attestation_missing")
        binding = {**spec, "qualification": receipt}
        require(all(row is None or binding == row for row in (expected, self.binding)), "runtime_identity_changed")
        self.binding = deepcopy(binding)
        return deepcopy(binding)

    def _invoke(self, kind, root, output, seconds, request):
        self.bind_runtime(root)
        raw = mc.canonical(request)
        require(len(raw) <= runtime.MAX_PROMPT_BYTES, "hosted_input_limit")
        proc = isolated(self.images[kind], raw, output, min(300, seconds))
        self.bind_runtime(root)
        return proc

    def check(self, argv, cwd, output_dir, timeout_seconds):
        require(any(argv == check["argv"] for check in self.config["checks"]), "unreviewed_check")
        root, output = runtime._output_directory(cwd, output_dir)
        result = self._invoke("check", root, output, timeout_seconds,
                              {"role": "check", "argv": argv, "files": sources(root)})
        runtime._write(output / "check.json", runtime._json_bytes(result))
        return result

    def run(self, role, root, packet, output_dir, timeout_seconds):
        require(role in runtime.ROLES and packet["plan_write_policy"] == "controller_only", "invalid_role")
        root, output = runtime._output_directory(root, output_dir)
        protocol, identity = self.protocol._protocol(root, role)
        invocation = {"role": role, "packet": packet, "protocol": identity, "runtime": self.bind_runtime(root)}
        files = sources(root)
        safe = {k: v for k, v in packet.items() if k != "checks"}
        safe["checks"] = [{k: row[k] for k in ("id", "status", "head_sha")} for row in packet["checks"]]
        request = {"role": role, "packet": safe, "protocol": protocol, "files": files,
                   "result_schema": runtime.RESULT_SCHEMA}
        if role == "review":
            request["changes"] = cycle._git(root, "diff", "--no-ext-diff", "--no-textconv",
                                            packet["base_sha"], "HEAD", raw=True).decode()
        process = self._invoke("review" if role == "review" else "coding", root, output, timeout_seconds, request)
        require(process["status"] == "passed", "worker_failed")
        response = mc.strict_json_loads((output / "process.log").read_bytes(), max_bytes=runtime.MAX_RESULT_BYTES)
        require(type(response) is dict and set(response) == {"result", "replacements"}
                and (role != "review" or response["replacements"] == {}), "invalid_worker_response")
        result = runtime.validate_result(response["result"], role=role, base_sha=packet["base_sha"],
                                         head_sha=packet["head_sha"])
        cycle._validate_result(result, role, packet)
        require(result["status"] != "blocked" or not response["replacements"], "blocked_with_edits")
        replacements(root, files, packet["owned_paths"], response["replacements"])
        runtime._write(output / "prompt.txt", mc.canonical(request))
        for name, data in (("process", process), ("result", result), ("invocation", invocation),
                           ("schema", runtime.RESULT_SCHEMA)):
            runtime._write(output / (name + ".json"), runtime._json_bytes(data))
        return result
