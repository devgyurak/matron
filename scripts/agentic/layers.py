"""The layers of src/: every reference goes to the same layer or to a lower one (docs/architecture.md)."""
import re
from pathlib import Path

# From the bottom up: folder, the namespaces its files may have, and the rank of each.
LAYERS = [
    ("base", "matron.internal.base", 0),
    ("official", "matron.internal.db", 1),
    ("official", "matron.internal.web", 1),
    ("api", "matron", 2),
    ("api", "matron.internal.model", 2),
    ("access", "matron.internal.access", 3),
    ("official", "matron.internal.rows", 4),  # Calls `sql`, so it lives in official/; needs an `Access`, so it is above access.
    ("session", "matron.internal.session", 5),
    ("relations", "matron.internal.relations", 6),
    ("records", "matron.internal.records", 7),
    ("screens", "matron.internal.screens", 8),
    ("app", "matron", 9),
]
RANK = {(folder, namespace): rank for folder, namespace, rank in LAYERS}
INTERNAL = {namespace: rank for _, namespace, rank in LAYERS if namespace != "matron"}
DEFINITION = re.compile(r"^(?:pub |priv )?(?:linear |extern )?(?:fn|struct|enum|service|layer|trait|const|bundle|type)\s+([\w.]+)", re.M)
STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')
# Only screens write HTML. api/ holds the defaults of what an app may write itself: cells, widgets, pages and `Views`.
HTML_LITERAL = re.compile(r'(?<!\w)html"')
POLICY_CALL = re.compile(r"(?<!\w)Policy\.(?:allows|allows_action|scope|scope_for)\s*\(")  # `allows_page` names no table.
HTML_FOLDERS = ("src/api/", "src/screens/")


def strip_comments(line):
    return re.sub(r'("(?:[^"\\]|\\.)*")|//.*', lambda m: m.group(1) or "", line)


def code_only(text):
    """The text without comments and strings, on the same lines. Interpolations are code."""
    code = "\n".join(map(strip_comments, text.splitlines()))
    return STRING.sub(lambda m: " " + " ".join(a or b for a, b in re.findall(r"\$\{([^}]*)\}|\$([A-Za-z_]\w*)", m.group(0))), code)


def uses(code, name):
    """Where code names a definition. A function counts only when it is called: a local variable may share its name."""
    call = r"\s*(?:<[^;(){}]*>)?\s*\(" if name.rsplit(".", 1)[-1][0].islower() else r"(?!\w)"
    return re.finditer(rf"(?:(?<![\w.])|(?<=\.\.)){re.escape(name)}{call}", code)


def check(root, names):
    problems, sources, app_names = [], [], set()
    for name in sorted(n for n in names if n.startswith("src/") and n.endswith(".blood") and not n.endswith("_tests.blood")):
        text = Path(root, name).read_text(encoding="utf-8")
        namespace = re.search(r"^namespace ([\w.]+)", text, re.M)
        rank = RANK.get((name.split("/")[1] if name.count("/") == 2 else "", namespace.group(1) if namespace else ""))
        if rank is None:
            problems.append(f"{name}: no layer has this folder and namespace (docs/architecture.md)")
            continue
        if not name.startswith(HTML_FOLDERS):
            problems += [f"{name}:{n}: only src/screens/ writes HTML (docs/architecture.md)"
                         for n, line in enumerate(text.splitlines(), 1) if HTML_LITERAL.search(strip_comments(line))]
        sources.append((name, namespace.group(1), rank, code_only(text)))
        if name.startswith("src/app/"):
            app_names |= set(DEFINITION.findall(text))
    for name, namespace, rank, code in sources:
        def report(at, target):
            problems.append(f"{name}:{code.count(chr(10), 0, at) + 1}: {target} is in a higher layer (docs/architecture.md)")
        for m in re.finditer(r"(?<![\w.])(matron\.internal\.\w+)\.(\w+)", code):
            if INTERNAL.get(m.group(1), rank + 1) > rank:
                report(m.start(), m.group(0))
        if not name.startswith("src/access/"):
            problems += [f"{name}:{code.count(chr(10), 0, m.start()) + 1}: ask Policy about tables in src/access/ only (docs/architecture.md)"
                         for m in POLICY_CALL.finditer(code)]
        if not name.startswith("src/app/"):
            for target in sorted(app_names):
                for m in uses(code, target if namespace == "matron" else f"matron.{target}"):
                    report(m.start(), target)
    return problems
