"""Capture trusted CLI output with an in-flight byte bound and a monotonic deadline.

Also provides a read-only AST conformance check for B01 PGID-scoped process-group
bounded runners (distinguishing whole-group ``ps -o pid=,rss= -g <pgid>`` sampling
from single-PID RSS polling without executing untrusted source code).
"""

import ast
import os
import re
import selectors
import subprocess
import time


MAX_OUTPUT = 16 * 1024 * 1024
MAX_SOURCE_BYTES = 256 * 1024

DEFAULT_WORKSTATION_RSS_LIMIT_GIB = 4
DEFAULT_WORKSTATION_RSS_LIMIT_BYTES = DEFAULT_WORKSTATION_RSS_LIMIT_GIB * 1024 * 1024 * 1024
DEFAULT_WORKSTATION_TIMEOUT_MINUTES = 40
DEFAULT_WORKSTATION_TIMEOUT_SECONDS = DEFAULT_WORKSTATION_TIMEOUT_MINUTES * 60
CANONICAL_PGID_PS_ARGS = ('ps', '-o', 'pid=,rss=', '-g')

_PS_PGID_RE = re.compile(r'\bps\b(?=[^\n]*\brss\b)(?=[^\n]*(?:^|\s)-g(?:\s|\S|$))')
_PS_SINGLE_PID_RE = re.compile(r'\bps\b(?=[^\n]*\brss\b)(?=[^\n]*(?:^|\s)-p(?:\s|\S|$))')
_PROC_SINGLE_PID_RE = re.compile(r'/proc/[^/\s]+/(?:status|statm|smaps_rollup)\b')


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


def _docstring_node_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                ids.add(id(node.body[0].value))
    return ids


def _string_parts(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        parts = []
        for item in node.values:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                parts.append(item.value)
            else:
                parts.append('<expr>')
        return [''.join(parts)]
    return []


def _dotted_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted_name(node.value)
        return f'{base}.{node.attr}' if base else node.attr
    return ''


def _inspect_ps_sequence(elements):
    tokens = []
    for item in elements:
        parts = _string_parts(item)
        tokens.extend(parts if parts else ['<expr>'])
    if not tokens or tokens[0] != 'ps':
        return None
    has_rss = any('rss' in token for token in tokens[1:])
    if not has_rss:
        return None
    has_g = any(token == '-g' or token.startswith('-g') for token in tokens[1:])
    has_p = any(token == '-p' or token.startswith('-p') for token in tokens[1:])
    if has_p and not has_g:
        return 'single_pid'
    if has_g and not has_p:
        return 'pgid_group'
    if has_p and has_g:
        return 'single_pid'
    return None


def assess_pgid_runner_conformance(source):
    """Assess B01 PGID-scoped runner source structurally without executing it.

    Distinguishes PGID-scoped whole-group RSS sampling (``ps -o pid=,rss= -g <pgid>``)
    with ``start_new_session=True`` and process-group cleanup (``os.killpg`` or
    negative-PID ``os.kill``) from single-PID RSS polling. Structural conformance
    only; never establishes runtime execution proof.
    """
    if not isinstance(source, str) or not source.strip() or len(source.encode('utf-8')) > MAX_SOURCE_BYTES:
        raise ProcessError('invalid_runner_source')
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {
            'conformant': False,
            'sampling_scope': 'unknown',
            'checks': {
                'isolated_session': False,
                'pgid_group_rss_sampling': False,
                'pgid_group_termination': False,
                'single_pid_polling_absent': False,
            },
            'violations': ['invalid_syntax'],
            'runtime_verified': False,
        }

    docstrings = _docstring_node_ids(tree)
    isolated_session = False
    pgid_sampling = False
    single_pid_polling = False
    pgid_termination = False
    psutil_children_called = False
    psutil_memory_called = False

    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple)):
            verdict = _inspect_ps_sequence(node.elts)
            if verdict == 'pgid_group':
                pgid_sampling = True
            elif verdict == 'single_pid':
                single_pid_polling = True

        elif isinstance(node, (ast.Constant, ast.JoinedStr)):
            if id(node) in docstrings:
                continue
            for text in _string_parts(node):
                if _PS_PGID_RE.search(text):
                    pgid_sampling = True
                if _PS_SINGLE_PID_RE.search(text):
                    single_pid_polling = True
                if _PROC_SINGLE_PID_RE.search(text):
                    single_pid_polling = True

        elif isinstance(node, ast.Call):
            callee = _dotted_name(node.func)
            if callee == 'Popen' or callee.endswith('.Popen'):
                for kw in node.keywords:
                    if (kw.arg == 'start_new_session'
                            and isinstance(kw.value, ast.Constant)
                            and kw.value.value is True):
                        isolated_session = True
            if callee == 'killpg' or callee.endswith('.killpg'):
                pgid_termination = True
            elif (callee == 'kill' or callee.endswith('.kill')) and node.args:
                first = node.args[0]
                if isinstance(first, ast.UnaryOp) and isinstance(first.op, ast.USub):
                    pgid_termination = True
            if callee == 'getrusage' or callee.endswith('.getrusage'):
                single_pid_polling = True
            if isinstance(node.func, ast.Attribute):
                if node.func.attr in ('memory_info', 'memory_full_info'):
                    psutil_memory_called = True
                elif node.func.attr == 'children':
                    psutil_children_called = True

    if psutil_memory_called and not psutil_children_called:
        single_pid_polling = True

    violations = []
    if not isolated_session:
        violations.append('missing_isolated_session')
    if single_pid_polling:
        violations.append('single_pid_rss_polling')
    if not pgid_sampling:
        violations.append('missing_pgid_rss_sampling')
    if not pgid_termination:
        violations.append('missing_pgid_termination')

    if single_pid_polling:
        sampling_scope = 'single_pid'
    elif pgid_sampling:
        sampling_scope = 'pgid_group'
    else:
        sampling_scope = 'unknown'

    return {
        'conformant': not violations,
        'sampling_scope': sampling_scope,
        'checks': {
            'isolated_session': isolated_session,
            'pgid_group_rss_sampling': pgid_sampling,
            'pgid_group_termination': pgid_termination,
            'single_pid_polling_absent': not single_pid_polling,
        },
        'violations': violations,
        'runtime_verified': False,
    }
