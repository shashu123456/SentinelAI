"""Intraprocedural AST taint-lite analysis for Python source files.

Tracks data from common request/input *sources* to dangerous *sinks* inside one
function body. Simple assignments, f-strings, ``%`` and ``.format()`` and string
concatenation are followed. Values passed through a known sanitizer (``int``,
``float``, ``shlex.quote``, ``html.escape``, allow-list dict lookup, ...) are
treated as clean. Scope is deliberately small and documented in LIMITATIONS:
Python only, no interprocedural analysis, no branch-sensitive path reasoning.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from .scanner import SASTFinding

TAINT_CONFIDENCE = 0.9

_SOURCE_ATTRIBUTE_PREFIXES = (
    "request.args",
    "request.form",
    "request.json",
    "request.body",
    "request.query_params",
    "request.headers",
    "request.cookies",
    "request.path_params",
    "request.values",
    "request.data",
    "request.files",
    "request.GET",
    "request.POST",
    "request.get_json",
    "req.args",
    "req.form",
    "req.json",
    "req.body",
    "req.query_params",
    "req.headers",
    "req.cookies",
    "req.path_params",
    "req.values",
    "req.data",
    "req.files",
    "req.get_json",
    "flask.request.args",
    "flask.request.form",
    "flask.request.values",
    "flask.request.json",
    "flask.request.get_json",
)

_SOURCE_CHAINS = {"sys.argv", "os.environ", "sys.stdin", "sys.stdin.read"}

_SANITIZERS = {
    "int",
    "float",
    "bool",
    "len",
    "shlex.quote",
    "html.escape",
    "markupsafe.escape",
    "secure_filename",
    "uuid.UUID",
    "UUID",
}

_SUBPROCESS_FUNCS = {
    "subprocess.run",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "subprocess.Popen",
}

_HTTP_FUNCS = {
    "requests.get",
    "requests.post",
    "requests.put",
    "requests.patch",
    "requests.delete",
    "requests.head",
    "requests.options",
    "requests.request",
    "httpx.get",
    "httpx.post",
    "httpx.put",
    "httpx.patch",
    "httpx.delete",
    "httpx.head",
    "httpx.options",
    "httpx.request",
    "httpx.stream",
}


@dataclass(frozen=True)
class TaintRule:
    rule_id: str
    rule_name: str
    severity: str
    cwe_id: str
    owasp_category: str
    description: str
    remediation: str
    confidence: float = TAINT_CONFIDENCE


TAINT_RULES: tuple[TaintRule, ...] = (
    TaintRule(
        rule_id="TAINT-PY-001",
        rule_name="Tainted command injection",
        severity="Critical",
        cwe_id="CWE-78",
        owasp_category="API8",
        description="User-controlled data reaches a shell command without sanitization.",
        remediation="Use an argument list with shell=False, or validate with an allow-list / shlex.quote.",
    ),
    TaintRule(
        rule_id="TAINT-PY-002",
        rule_name="Tainted SQL injection",
        severity="Critical",
        cwe_id="CWE-89",
        owasp_category="API8",
        description="User-controlled data is built into a SQL query without parameter binding.",
        remediation="Pass values as bound parameters, for example execute('... WHERE id = ?', (value,)).",
    ),
    TaintRule(
        rule_id="TAINT-PY-003",
        rule_name="Tainted server-side request (SSRF)",
        severity="High",
        cwe_id="CWE-918",
        owasp_category="API7",
        description="User-controlled data reaches an outbound HTTP request URL.",
        remediation="Resolve the URL against an allow-list of hosts and block private address ranges.",
    ),
    TaintRule(
        rule_id="TAINT-PY-004",
        rule_name="Tainted path traversal",
        severity="High",
        cwe_id="CWE-22",
        owasp_category="API8",
        description="User-controlled data reaches a file path without validation.",
        remediation="Use an allow-list, os.path.basename, or resolve under a fixed base directory.",
    ),
    TaintRule(
        rule_id="TAINT-PY-005",
        rule_name="Tainted code execution",
        severity="Critical",
        cwe_id="CWE-95",
        owasp_category="API8",
        description="User-controlled data reaches eval() or exec().",
        remediation="Remove dynamic code execution; parse data with a safe format instead.",
    ),
    TaintRule(
        rule_id="TAINT-PY-006",
        rule_name="Tainted template injection",
        severity="High",
        cwe_id="CWE-1336",
        owasp_category="API8",
        description="User-controlled data is rendered as a template string.",
        remediation="Render a fixed template and pass user data only as context variables.",
    ),
)

TAINT_RULES_BY_ID: dict[str, TaintRule] = {rule.rule_id: rule for rule in TAINT_RULES}


@dataclass(frozen=True)
class _Taint:
    source: str
    line: int


def _chain(node: ast.AST) -> str | None:
    """Return a dotted name for a Name/Attribute chain, else None."""
    parts: list[str] = []
    current: ast.AST = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        parts.append(current.id)
        return ".".join(reversed(parts))
    return None


def _is_source_chain(chain: str) -> bool:
    if chain in _SOURCE_CHAINS:
        return True
    return any(
        chain == prefix or chain.startswith(prefix + ".") for prefix in _SOURCE_ATTRIBUTE_PREFIXES
    )


def _is_sanitizer(node: ast.Call, chain: str | None) -> bool:
    if chain and chain in _SANITIZERS:
        return True
    return isinstance(node.func, ast.Name) and node.func.id in _SANITIZERS


def _literal_container(node: ast.AST) -> bool:
    return isinstance(node, ast.List | ast.Tuple | ast.Set | ast.Dict | ast.Constant)


class _TaintAnalyzer:
    def __init__(self, file_path: str, lines: list[str]) -> None:
        self.file_path = file_path
        self.lines = lines
        self.constants: set[str] = set()
        self.findings: list[SASTFinding] = []
        self._seen: set[tuple[int, str]] = set()

    # ---- entry ---------------------------------------------------------

    def analyze(self, tree: ast.Module) -> list[SASTFinding]:
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign) and _literal_container(stmt.value):
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        self.constants.add(target.id)
            elif (
                isinstance(stmt, ast.AnnAssign)
                and stmt.value is not None
                and _literal_container(stmt.value)
                and isinstance(stmt.target, ast.Name)
            ):
                self.constants.add(stmt.target.id)
        self._analyze_scope(tree.body)
        return self.findings

    def _analyze_scope(self, body: list[ast.stmt]) -> None:
        env: dict[str, _Taint | None] = {}
        for stmt in body:
            self._visit(stmt, env)

    # ---- expressions ---------------------------------------------------

    def _source_of(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Call):
            chain = _chain(node.func)
            if chain is None:
                return None
            if chain == "input" or chain in {"os.getenv", "os.environ.get"}:
                return chain
            if _is_source_chain(chain):
                return chain
            # request.args.get(...) etc.
            if isinstance(node.func, ast.Attribute):
                receiver = _chain(node.func.value)
                if receiver and _is_source_chain(receiver):
                    return receiver
            return None
        if isinstance(node, ast.Attribute | ast.Name):
            chain = _chain(node)
            if chain and _is_source_chain(chain):
                return chain
        return None

    def _eval(self, node: ast.AST | None, env: dict[str, _Taint | None]) -> _Taint | None:
        if node is None:
            return None
        source = self._source_of(node)
        if source:
            return _Taint(source=source, line=getattr(node, "lineno", 0))

        if isinstance(node, ast.Constant):
            return None
        if isinstance(node, ast.Name):
            return env.get(node.id)
        if isinstance(node, ast.Attribute):
            # Attribute on a tainted value keeps the taint.
            return self._eval(node.value, env)
        if isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name) and node.value.id in self.constants:
                return None
            base = self._eval(node.value, env)
            return base or self._eval(node.slice, env)
        if isinstance(node, ast.Call):
            chain = _chain(node.func)
            if _is_sanitizer(node, chain):
                return None
            for arg in node.args:
                taint = self._eval(arg, env)
                if taint:
                    return taint
            for keyword in node.keywords:
                taint = self._eval(keyword.value, env)
                if taint:
                    return taint
            if isinstance(node.func, ast.Attribute):
                return self._eval(node.func.value, env)
            return None
        if isinstance(node, ast.JoinedStr):
            for value in node.values:
                taint = self._eval(value, env)
                if taint:
                    return taint
            return None
        if isinstance(node, ast.FormattedValue):
            return self._eval(node.value, env)
        if isinstance(node, ast.BinOp):
            return self._eval(node.left, env) or self._eval(node.right, env)
        if isinstance(node, ast.BoolOp):
            for value in node.values:
                taint = self._eval(value, env)
                if taint:
                    return taint
            return None
        if isinstance(node, ast.IfExp):
            return self._eval(node.body, env) or self._eval(node.orelse, env)
        if isinstance(node, ast.List | ast.Tuple | ast.Set):
            for element in node.elts:
                taint = self._eval(element, env)
                if taint:
                    return taint
            return None
        if isinstance(node, ast.Dict):
            for value in node.values:
                taint = self._eval(value, env)
                if taint:
                    return taint
            return None
        return None

    # ---- statements ----------------------------------------------------

    def _assign(self, target: ast.AST, taint: _Taint | None, env: dict[str, _Taint | None]) -> None:
        if isinstance(target, ast.Name):
            if taint is None:
                env.pop(target.id, None)
            else:
                env[target.id] = taint
        elif isinstance(target, ast.Tuple | ast.List):
            for element in target.elts:
                self._assign(element, taint, env)

    def _visit(self, stmt: ast.stmt, env: dict[str, _Taint | None]) -> None:
        if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef):
            self._analyze_scope(stmt.body)
            return
        if isinstance(stmt, ast.Assign):
            self._check_sinks(stmt.value, env)
            taint = self._eval(stmt.value, env)
            for target in stmt.targets:
                self._assign(target, taint, env)
            return
        if isinstance(stmt, ast.AnnAssign):
            if stmt.value is not None:
                self._check_sinks(stmt.value, env)
                self._assign(stmt.target, self._eval(stmt.value, env), env)
            return
        if isinstance(stmt, ast.AugAssign):
            self._check_sinks(stmt.value, env)
            current = self._eval(stmt.target, env)
            value = self._eval(stmt.value, env)
            self._assign(stmt.target, current or value, env)
            return
        if isinstance(stmt, ast.Expr):
            self._check_sinks(stmt.value, env)
            return
        if isinstance(stmt, ast.Return):
            if stmt.value is not None:
                self._check_sinks(stmt.value, env)
            return
        if isinstance(stmt, ast.If):
            self._check_sinks(stmt.test, env)
            self._visit_branches(stmt.body, stmt.orelse, env)
            return
        if isinstance(stmt, ast.For | ast.AsyncFor):
            self._check_sinks(stmt.iter, env)
            body_env = dict(env)
            self._assign(stmt.target, self._eval(stmt.iter, env), body_env)
            for child in stmt.body:
                self._visit(child, body_env)
            for child in stmt.orelse:
                self._visit(child, env)
            return
        if isinstance(stmt, ast.While):
            self._check_sinks(stmt.test, env)
            body_env = dict(env)
            for child in stmt.body:
                self._visit(child, body_env)
            for child in stmt.orelse:
                self._visit(child, env)
            return
        if isinstance(stmt, ast.With | ast.AsyncWith):
            for item in stmt.items:
                self._check_sinks(item.context_expr, env)
            for child in stmt.body:
                self._visit(child, env)
            return
        if isinstance(stmt, ast.Try):
            try_env = dict(env)
            for child in stmt.body:
                self._visit(child, try_env)
            for handler in stmt.handlers:
                handler_env = dict(try_env)
                for child in handler.body:
                    self._visit(child, handler_env)
            for child in stmt.orelse:
                self._visit(child, try_env)
            for child in stmt.finalbody:
                self._visit(child, env)
            return
        # Any other statement: still scan its expressions for sinks.
        for subnode in ast.iter_child_nodes(stmt):
            if isinstance(subnode, ast.expr):
                self._check_sinks(subnode, env)

    def _visit_branches(
        self,
        body: list[ast.stmt],
        orelse: list[ast.stmt],
        env: dict[str, _Taint | None],
    ) -> None:
        body_env = dict(env)
        else_env = dict(env)
        for child in body:
            self._visit(child, body_env)
        for child in orelse:
            self._visit(child, else_env)
        for name in set(body_env) | set(else_env):
            left = body_env.get(name)
            right = else_env.get(name)
            if left is not None or right is not None:
                env[name] = left or right
            else:
                env.pop(name, None)

    # ---- sinks ---------------------------------------------------------

    def _check_sinks(self, node: ast.AST, env: dict[str, _Taint | None]) -> None:
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                self._check_call(child, env)

    def _check_call(self, call: ast.Call, env: dict[str, _Taint | None]) -> None:
        chain = _chain(call.func)
        if chain is None:
            return

        rule_id: str | None = None
        taint: _Taint | None = None
        sink_label = chain

        if chain in {"os.system", "os.popen"}:
            rule_id = "TAINT-PY-001"
            taint = self._arg_taint(call, 0, env)
        elif chain in _SUBPROCESS_FUNCS:
            shell_true = any(
                keyword.arg == "shell"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
                for keyword in call.keywords
            )
            if shell_true:
                rule_id = "TAINT-PY-001"
                taint = self._arg_taint(call, 0, env)
        elif chain in {"eval", "exec"}:
            rule_id = "TAINT-PY-005"
            taint = self._arg_taint(call, 0, env)
        elif chain in _HTTP_FUNCS:
            rule_id = "TAINT-PY-003"
            index = 1 if chain.endswith(".request") or chain.endswith(".stream") else 0
            taint = self._arg_taint(call, index, env) or self._keyword_taint(call, "url", env)
        elif chain in {"open"} or chain.endswith(".open"):
            rule_id = "TAINT-PY-004"
            taint = self._arg_taint(call, 0, env)
        elif chain in {"render_template_string", "Markup"} or chain.endswith(".from_string"):
            rule_id = "TAINT-PY-006"
            taint = self._arg_taint(call, 0, env)
        elif (
            chain == "text"
            or chain.endswith(".execute")
            or chain.endswith(".executemany")
            or chain.endswith(".raw")
            or chain.endswith(".rawquery")
        ):
            rule_id = "TAINT-PY-002"
            taint = self._arg_taint(call, 0, env)

        if rule_id is None or taint is None:
            return
        self._emit(rule_id, taint, call, sink_label)

    def _arg_taint(
        self, call: ast.Call, index: int, env: dict[str, _Taint | None]
    ) -> _Taint | None:
        if len(call.args) <= index:
            return None
        return self._eval(call.args[index], env)

    def _keyword_taint(
        self, call: ast.Call, name: str, env: dict[str, _Taint | None]
    ) -> _Taint | None:
        for keyword in call.keywords:
            if keyword.arg == name:
                return self._eval(keyword.value, env)
        return None

    def _emit(self, rule_id: str, taint: _Taint, call: ast.Call, sink_label: str) -> None:
        line = getattr(call, "lineno", taint.line)
        key = (line, rule_id)
        if key in self._seen:
            return
        self._seen.add(key)
        rule = TAINT_RULES_BY_ID[rule_id]
        line_content = self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""
        self.findings.append(
            SASTFinding(
                rule_id=rule.rule_id,
                rule_name=rule.rule_name,
                severity=rule.severity,
                cwe_id=rule.cwe_id,
                owasp_category=rule.owasp_category,
                language="python",
                file_path=self.file_path,
                line_number=line,
                line_content=line_content,
                description=(
                    f"{rule.description} Source: {taint.source} "
                    f"(line {taint.line}) reaches {sink_label}()."
                ),
                remediation=rule.remediation,
                confidence=rule.confidence,
                tags=["ast", "taint", taint.source],
            )
        )


def scan_python_taint(file_path: str) -> list[SASTFinding]:
    """Run the AST taint-lite analysis over one Python file."""
    if not file_path.lower().endswith(".py"):
        return []
    try:
        with open(file_path, encoding="utf-8", errors="ignore") as handle:
            text = handle.read()
    except OSError:
        return []
    try:
        tree = ast.parse(text, filename=file_path)
    except SyntaxError:
        return []
    analyzer = _TaintAnalyzer(file_path, text.splitlines())
    return analyzer.analyze(tree)


def dedupe_taint_findings(
    regex_findings: list[SASTFinding], taint_findings: list[SASTFinding]
) -> list[SASTFinding]:
    """Drop regex findings that duplicate an AST taint finding on the same line and CWE."""
    covered = {(f.file_path, f.line_number, f.cwe_id) for f in taint_findings}
    kept = [f for f in regex_findings if (f.file_path, f.line_number, f.cwe_id) not in covered]
    return kept + taint_findings
