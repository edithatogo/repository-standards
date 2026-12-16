"""Capture trusted CLI output with an in-flight byte bound and a monotonic deadline."""

import os
import selectors
import subprocess
import time


MAX_OUTPUT = 16 * 1024 * 1024


class ProcessError(ValueError):
    """Fixed transport failure without command, output or credential contents."""


class ProcessTimeout(ProcessError):
    """The monotonic deadline expired; other transport failures are distinct."""


def run_bounded(args, *, env, limit, timeout, cwd=None):
    if (type(limit) is not int or not 0 < limit <= MAX_OUTPUT
            or type(timeout) not in (int, float) or not 0 < timeout <= 120):
        raise ProcessError('invalid_process_budget')
    deadline = time.monotonic() + timeout
    process = None
    try:
        process = subprocess.Popen(args, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        content = bytearray()
        with selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ProcessTimeout('process_timeout')
                if not ready.select(remaining):
                    continue
                chunk = os.read(process.stdout.fileno(), min(65536, limit + 1 - len(content)))
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > limit:
                    raise ProcessError('process_unavailable')
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProcessTimeout('process_timeout')
        if process.wait(timeout=remaining) != 0:
            raise ProcessError('process_unavailable')
        return bytes(content)
    except ProcessTimeout:
        raise
    except subprocess.TimeoutExpired:
        raise ProcessTimeout('process_timeout') from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ProcessError('process_unavailable') from None
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
