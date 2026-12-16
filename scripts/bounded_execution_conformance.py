"""Read-only AST conformance checks for B01 PGID-scoped process-group bounded runners.

Separates B01 estate conformance validation from the blob-pinned ``scripts/bounded_process.py``
CLI capture helper so exact source pins remain intact while reusing ``ProcessError``.
Structural conformance only; never executes untrusted source code or certifies runtime behavior.
"""

import ast
import posixpath
import re
import shlex

from bounded_process import ProcessError


MAX_SOURCE_BYTES = 256 * 1024

DEFAULT_WORKSTATION_RSS_LIMIT_GIB = 4
DEFAULT_WORKSTATION_RSS_LIMIT_BYTES = DEFAULT_WORKSTATION_RSS_LIMIT_GIB * 1024 * 1024 * 1024
DEFAULT_WORKSTATION_TIMEOUT_MINUTES = 40
DEFAULT_WORKSTATION_TIMEOUT_SECONDS = DEFAULT_WORKSTATION_TIMEOUT_MINUTES * 60
CANONICAL_PGID_PS_ARGS = ('ps', '-o', 'pid=,rss=', '-g')

_SUBPROCESS_ATTRS = frozenset({
    'Popen',
    'run',
    'check_output',
    'call',
    'check_call',
    'getoutput',
    'getstatusoutput',
})
_OS_CMD_ATTRS = frozenset({'popen', 'system'})
_ASYNCIO_CMD_ATTRS = frozenset({'create_subprocess_exec', 'create_subprocess_shell'})
_FILE_OPEN_CALLEES = frozenset({
    'open',
    'io.open',
    'os.open',
    'codecs.open',
    'Path',
    'pathlib.Path',
    'PosixPath',
    'pathlib.PosixPath',
})
_SHELL_NAMES = frozenset({'sh', 'bash', 'zsh', 'dash', 'ksh'})
_PROC_SINGLE_PID_RE = re.compile(r'/proc/[^/\s]+/(?:status|statm|smaps_rollup)\b')
_MAX_RESOLVE_DEPTH = 8


def _dotted_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted_name(node.value)
        return f'{base}.{node.attr}' if base else node.attr
    return ''


def _collect_imports(tree):
    """Map imported aliases back to canonical module or qualified symbol names."""
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                if alias.name == '*':
                    continue
                aliases[alias.asname or alias.name] = f'{node.module}.{alias.name}'
    return aliases


def _canonical_callee(node, aliases):
    raw = _dotted_name(node)
    if not raw:
        return ''
    parts = raw.split('.')
    head = aliases.get(parts[0], parts[0])
    return '.'.join([head, *parts[1:]])


def _tokenize_shell_string(text):
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def _resolve_string_candidates(expr, env, depth=0, seen=frozenset()):
    if expr is None or depth > _MAX_RESOLVE_DEPTH:
        return []
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return [expr.value]
    if isinstance(expr, ast.JoinedStr):
        parts = []
        for item in expr.values:
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                parts.append(item.value)
            else:
                parts.append('<expr>')
        return [''.join(parts)]
    if isinstance(expr, ast.Name):
        if expr.id in seen:
            return []
        results = []
        for bound in env.get(expr.id, ()):
            results.extend(_resolve_string_candidates(bound, env, depth + 1, seen | {expr.id}))
        return results
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        lefts = _resolve_string_candidates(expr.left, env, depth + 1, seen)
        rights = _resolve_string_candidates(expr.right, env, depth + 1, seen)
        if lefts and rights:
            return [a + b for a in lefts[:4] for b in rights[:4]]
        if lefts:
            return [a + '<expr>' for a in lefts[:4]]
        if rights:
            return ['<expr>' + b for b in rights[:4]]
        return []
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod):
        lefts = _resolve_string_candidates(expr.left, env, depth + 1, seen)
        return [re.sub(r'%(?:\([^)]+\))?[#0\- +]?(?:\d+|\*)?(?:\.(?:\d+|\*))?[a-zA-Z]', '<expr>', s)
                for s in lefts]
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == 'format':
        bases = _resolve_string_candidates(expr.func.value, env, depth + 1, seen)
        return [re.sub(r'\{[^{}]*\}', '<expr>', s) for s in bases]
    if isinstance(expr, ast.IfExp):
        return (
            _resolve_string_candidates(expr.body, env, depth + 1, seen)
            + _resolve_string_candidates(expr.orelse, env, depth + 1, seen)
        )
    return []


def _resolve_command_candidates(expr, env, aliases, depth=0, seen=frozenset()):
    """Resolve an AST expression passed to a subprocess call into candidate token lists."""
    if expr is None or depth > _MAX_RESOLVE_DEPTH:
        return []
    if isinstance(expr, (ast.List, ast.Tuple)):
        token_lists = [[]]
        for item in expr.elts:
            if isinstance(item, ast.Starred):
                sub_lists = _resolve_command_candidates(item.value, env, aliases, depth + 1, seen)
                if not sub_lists:
                    sub_lists = [['<expr>']]
                token_lists = [base + extra for base in token_lists[:4] for extra in sub_lists[:4]]
            else:
                strings = _resolve_string_candidates(item, env, depth + 1, seen)
                choices = strings[:4] if strings else ['<expr>']
                token_lists = [base + [tok] for base in token_lists[:4] for tok in choices]
        return token_lists
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        left_cmds = _resolve_command_candidates(expr.left, env, aliases, depth + 1, seen)
        right_cmds = _resolve_command_candidates(expr.right, env, aliases, depth + 1, seen)
        if left_cmds and right_cmds:
            # Handle both list + list and string + string
            if isinstance(expr.left, (ast.Constant, ast.JoinedStr)) or isinstance(expr.right, (ast.Constant, ast.JoinedStr)):
                str_cands = _resolve_string_candidates(expr, env, depth + 1, seen)
                if str_cands:
                    return [_tokenize_shell_string(s) for s in str_cands]
            return [a + b for a in left_cmds[:4] for b in right_cmds[:4]]
        str_cands = _resolve_string_candidates(expr, env, depth + 1, seen)
        if str_cands:
            return [_tokenize_shell_string(s) for s in str_cands]
        return []
    if isinstance(expr, ast.Call):
        callee = _canonical_callee(expr.func, aliases)
        if callee == 'shlex.split' and expr.args:
            str_cands = _resolve_string_candidates(expr.args[0], env, depth + 1, seen)
            return [_tokenize_shell_string(s) for s in str_cands]
    if isinstance(expr, ast.Name):
        if expr.id in seen:
            return []
        results = []
        for bound in env.get(expr.id, ()):
            results.extend(_resolve_command_candidates(bound, env, aliases, depth + 1, seen | {expr.id}))
        return results
    if isinstance(expr, ast.IfExp):
        return (
            _resolve_command_candidates(expr.body, env, aliases, depth + 1, seen)
            + _resolve_command_candidates(expr.orelse, env, aliases, depth + 1, seen)
        )
    str_cands = _resolve_string_candidates(expr, env, depth + 1, seen)
    if str_cands:
        return [_tokenize_shell_string(s) for s in str_cands]
    return []


def _classify_ps_command(tokens, depth=0):
    """Classify a resolved subprocess command token list as PGID-group, single-PID, or None."""
    if not tokens or depth > 3:
        return None
    idx = 0
    # Unwrap leading env VAR=VAL prefixes
    if posixpath.basename(tokens[0]) == 'env':
        idx = 1
        while idx < len(tokens) and ('=' in tokens[idx] or tokens[idx].startswith('-')):
            idx += 1
        if idx >= len(tokens):
            return None
    head = posixpath.basename(tokens[idx])
    rest = tokens[idx + 1:]
    # Unwrap shell -c "<cmd>" invocations
    if head in _SHELL_NAMES:
        for i, tok in enumerate(rest):
            if tok == '-c' and i + 1 < len(rest):
                return _classify_ps_command(_tokenize_shell_string(rest[i + 1]), depth + 1)
        return None
    if head != 'ps':
        return None
    has_rss = any('rss' in tok for tok in rest)
    if not has_rss:
        return None
    has_g = any(tok == '-g' or (tok.startswith('-g') and tok != '--') for tok in rest)
    has_p = any(
        tok == '-p' or tok == '--pid' or tok.startswith('--pid=')
        or (tok.startswith('-p') and tok != '--')
        for tok in rest
    )
    if has_p:
        return 'single_pid'
    if has_g:
        return 'pgid_group'
    return None


def _subprocess_command_exprs(call, aliases, wrappers):
    """Return command argument AST expressions if ``call`` invokes a subprocess, else ()."""
    callee = _canonical_callee(call.func, aliases)
    short = callee.rsplit('.', 1)[-1] if callee else ''

    # Direct subprocess.* or imported subprocess helper calls
    if (callee.startswith('subprocess.') and short in _SUBPROCESS_ATTRS) or callee in _SUBPROCESS_ATTRS:
        if call.args:
            return (call.args[0],)
        for kw in call.keywords:
            if kw.arg in ('args', 'cmd'):
                return (kw.value,)
        return ()

    # os.popen / os.system
    if callee in {'os.popen', 'os.system'}:
        if call.args:
            return (call.args[0],)
        for kw in call.keywords:
            if kw.arg in ('cmd', 'command'):
                return (kw.value,)
        return ()

    # asyncio.create_subprocess_exec / create_subprocess_shell
    if callee in {'asyncio.create_subprocess_exec', 'asyncio.subprocess.create_subprocess_exec'}:
        if call.args:
            return (ast.List(elts=list(call.args), ctx=ast.Load()),)
        return ()
    if callee in {'asyncio.create_subprocess_shell', 'asyncio.subprocess.create_subprocess_shell'}:
        if call.args:
            return (call.args[0],)
        for kw in call.keywords:
            if kw.arg == 'cmd':
                return (kw.value,)
        return ()

    # Same-module helper wrapper functions whose parameter flows into a subprocess command
    wrapper_name = _dotted_name(call.func)
    if wrapper_name in wrappers:
        exprs = []
        for param_idx, param_name in wrappers[wrapper_name]:
            if param_idx < len(call.args):
                exprs.append(call.args[param_idx])
            else:
                for kw in call.keywords:
                    if kw.arg == param_name:
                        exprs.append(kw.value)
        return tuple(exprs)
    return ()


def _find_subprocess_wrappers(tree, aliases):
    """Identify local helper functions that forward a parameter directly into a subprocess call."""
    wrappers = {}
    func_defs = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    for _ in range(2):
        changed = False
        for fn in func_defs:
            params = [arg.arg for arg in fn.args.posonlyargs + fn.args.args]
            if not params:
                continue
            start_idx = 1 if params[0] in ('self', 'cls') else 0
            param_map = {name: idx - start_idx for idx, name in enumerate(params) if idx >= start_idx}
            forwarded = set()
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    for expr in _subprocess_command_exprs(node, aliases, wrappers):
                        if isinstance(expr, ast.Name) and expr.id in param_map:
                            forwarded.add((param_map[expr.id], expr.id))
            if forwarded:
                key_names = [fn.name]
                if start_idx == 1:
                    key_names.append(f'self.{fn.name}')
                    key_names.append(f'cls.{fn.name}')
                for key in key_names:
                    prev = wrappers.get(key, set())
                    if forwarded - prev:
                        wrappers[key] = prev | forwarded
                        changed = True
        if not changed:
            break
    return wrappers


def _bind_target(env, target, value):
    if isinstance(target, ast.Name):
        env[target.id] = [value]


def _append_binding(env, name, value):
    existing = env.get(name)
    if not existing:
        env[name] = [value]
    else:
        env[name] = [ast.BinOp(left=item, op=ast.Add(), right=value) for item in existing[:4]]


def _merge_envs(base, branch_envs):
    merged = {k: list(v) for k, v in base.items()}
    for branch in branch_envs:
        for k, vals in branch.items():
            cur = merged.setdefault(k, [])
            for val in vals:
                if val not in cur and len(cur) < 6:
                    cur.append(val)
    return merged


def assess_pgid_runner_conformance(source):
    """Assess B01 PGID-scoped runner source structurally without executing it.

    Inspects command arguments actually passed to subprocess calls (resolving
    local/module variable bindings and local wrapper helpers) rather than
    scanning arbitrary diagnostic or log string literals. Distinguishes
    PGID-scoped whole-group RSS sampling (``ps -o pid=,rss= -g <pgid>``) with
    ``start_new_session=True`` and process-group cleanup (``os.killpg`` or
    negative-PID ``os.kill``) from single-PID RSS polling. Structural
    conformance only; never establishes runtime execution proof.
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

    aliases = _collect_imports(tree)
    wrappers = _find_subprocess_wrappers(tree, aliases)

    state = {
        'isolated_session': False,
        'pgid_sampling': False,
        'single_pid_polling': False,
        'pgid_termination': False,
        'psutil_children_called': False,
        'psutil_memory_called': False,
    }

    def inspect_expr(expr, env):
        if expr is None:
            return
        for node in ast.walk(expr):
            if not isinstance(node, ast.Call):
                continue
            callee = _canonical_callee(node.func, aliases)
            short = callee.rsplit('.', 1)[-1] if callee else ''

            if callee in {'subprocess.Popen', 'Popen'} or short == 'Popen':
                for kw in node.keywords:
                    if (kw.arg == 'start_new_session'
                            and isinstance(kw.value, ast.Constant)
                            and kw.value.value is True):
                        state['isolated_session'] = True

            if callee in {'os.killpg', 'killpg'} or short == 'killpg':
                state['pgid_termination'] = True
            elif (callee in {'os.kill', 'kill'} or short == 'kill') and node.args:
                first = node.args[0]
                if isinstance(first, ast.UnaryOp) and isinstance(first.op, ast.USub):
                    state['pgid_termination'] = True

            if callee in {'resource.getrusage', 'getrusage'} or short == 'getrusage':
                state['single_pid_polling'] = True

            if isinstance(node.func, ast.Attribute):
                if node.func.attr in ('memory_info', 'memory_full_info'):
                    state['psutil_memory_called'] = True
                elif node.func.attr == 'children':
                    state['psutil_children_called'] = True

            # Subprocess command argument inspection (never arbitrary log/print strings)
            for cmd_expr in _subprocess_command_exprs(node, aliases, wrappers):
                for tokens in _resolve_command_candidates(cmd_expr, env, aliases):
                    verdict = _classify_ps_command(tokens)
                    if verdict == 'pgid_group':
                        state['pgid_sampling'] = True
                    elif verdict == 'single_pid':
                        state['single_pid_polling'] = True

            # Single-PID /proc/<pid>/status|statm|smaps_rollup inspection only on file/path calls
            if callee in _FILE_OPEN_CALLEES or short in {'open', 'Path', 'PosixPath'}:
                path_exprs = list(node.args[:1])
                for kw in node.keywords:
                    if kw.arg in ('file', 'path'):
                        path_exprs.append(kw.value)
                for p_expr in path_exprs:
                    for path_str in _resolve_string_candidates(p_expr, env):
                        if _PROC_SINGLE_PID_RE.search(path_str):
                            state['single_pid_polling'] = True

    def walk_block(stmts, env):
        cur = {k: list(v) for k, v in env.items()}
        for stmt in stmts:
            if isinstance(stmt, ast.Assign):
                inspect_expr(stmt.value, cur)
                for target in stmt.targets:
                    _bind_target(cur, target, stmt.value)
            elif isinstance(stmt, ast.AnnAssign):
                inspect_expr(stmt.value, cur)
                if stmt.value is not None:
                    _bind_target(cur, stmt.target, stmt.value)
            elif isinstance(stmt, ast.AugAssign):
                inspect_expr(stmt.value, cur)
                if isinstance(stmt.target, ast.Name) and isinstance(stmt.op, ast.Add):
                    _append_binding(cur, stmt.target.id, stmt.value)
            elif isinstance(stmt, ast.Expr):
                inspect_expr(stmt.value, cur)
                # Track list.extend(...) / list.append(...) mutations on local command lists
                if (isinstance(stmt.value, ast.Call)
                        and isinstance(stmt.value.func, ast.Attribute)
                        and isinstance(stmt.value.func.value, ast.Name)
                        and stmt.value.args):
                    var_name = stmt.value.func.value.id
                    if stmt.value.func.attr == 'extend':
                        _append_binding(cur, var_name, stmt.value.args[0])
                    elif stmt.value.func.attr == 'append':
                        _append_binding(cur, var_name, ast.List(elts=[stmt.value.args[0]], ctx=ast.Load()))
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in stmt.decorator_list:
                    inspect_expr(dec, cur)
                fn_env = {k: list(v) for k, v in cur.items()}
                # Parameters shadow outer variables of the same name
                for arg in stmt.args.posonlyargs + stmt.args.args + stmt.args.kwonlyargs:
                    fn_env.pop(arg.arg, None)
                walk_block(stmt.body, fn_env)
            elif isinstance(stmt, ast.ClassDef):
                for dec in stmt.decorator_list:
                    inspect_expr(dec, cur)
                walk_block(stmt.body, cur)
            elif isinstance(stmt, ast.If):
                inspect_expr(stmt.test, cur)
                then_env = walk_block(stmt.body, cur)
                else_env = walk_block(stmt.orelse, cur)
                cur = _merge_envs(cur, (then_env, else_env))
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                inspect_expr(stmt.iter, cur)
                body_env = walk_block(stmt.body, cur)
                else_env = walk_block(stmt.orelse, cur)
                cur = _merge_envs(cur, (body_env, else_env))
            elif isinstance(stmt, ast.While):
                inspect_expr(stmt.test, cur)
                body_env = walk_block(stmt.body, cur)
                else_env = walk_block(stmt.orelse, cur)
                cur = _merge_envs(cur, (body_env, else_env))
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    inspect_expr(item.context_expr, cur)
                cur = walk_block(stmt.body, cur)
            elif isinstance(stmt, ast.Try):
                body_env = walk_block(stmt.body, cur)
                handler_envs = [walk_block(h.body, body_env) for h in stmt.handlers]
                else_env = walk_block(stmt.orelse, body_env)
                merged = _merge_envs(body_env, [*handler_envs, else_env])
                cur = walk_block(stmt.finalbody, merged)
            elif isinstance(stmt, (ast.Return, ast.Raise, ast.Assert, ast.Delete)):
                for child in ast.iter_child_nodes(stmt):
                    if isinstance(child, ast.expr):
                        inspect_expr(child, cur)
        return cur

    walk_block(tree.body, {})

    if state['psutil_memory_called'] and not state['psutil_children_called']:
        state['single_pid_polling'] = True

    violations = []
    if not state['isolated_session']:
        violations.append('missing_isolated_session')
    if state['single_pid_polling']:
        violations.append('single_pid_rss_polling')
    if not state['pgid_sampling']:
        violations.append('missing_pgid_rss_sampling')
    if not state['pgid_termination']:
        violations.append('missing_pgid_termination')

    if state['single_pid_polling']:
        sampling_scope = 'single_pid'
    elif state['pgid_sampling']:
        sampling_scope = 'pgid_group'
    else:
        sampling_scope = 'unknown'

    return {
        'conformant': not violations,
        'sampling_scope': sampling_scope,
        'checks': {
            'isolated_session': state['isolated_session'],
            'pgid_group_rss_sampling': state['pgid_sampling'],
            'pgid_group_termination': state['pgid_termination'],
            'single_pid_polling_absent': not state['single_pid_polling'],
        },
        'violations': violations,
        'runtime_verified': False,
    }
