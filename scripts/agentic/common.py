"""What the hook, the checks and the review script share. Standard library only, Python 3.11 or later."""

import hashlib
import json
import os
import re
import subprocess
import tomllib
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(
    r"(?:^|/)(?:\.env(?:\.(?!example$|sample$|template$)[\w.-]+)?|\.netrc|\.pgpass|id_(?:rsa|ed25519|ecdsa)|[^/]+\.(?:pem|p12|key))$"
    r"|(?:^|/)\.ssh/|(?:^|/)\.aws/credentials")
# Set for reviewer processes: they report, so the Stop gate must not send them back to work.
REVIEW = "MATRON_REVIEW"


def clean_env(**extra):
    """The environment without GIT_DIR and the like, which git sets for its own hooks and which would redirect us."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | extra


def run(args, cwd=ROOT, timeout=600, stdin="", env=None):
    """Exit code and combined output. A missing program or a timeout is a failure, never an exception."""
    try:
        p = subprocess.run([str(a) for a in args], cwd=cwd, input=stdin, text=True, errors="replace",
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, env=env or clean_env())
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return 124, f"{args[0]} did not finish in {timeout} s"
    except OSError as e:
        return 127, str(e)


def git(*args, cwd=ROOT, **kw):
    code, out = run(["git", *args], cwd=cwd, **kw)
    if code:
        raise RuntimeError(f"git {' '.join(map(str, args))}: {out.strip()}")
    return out.strip()


def state_dir(root=ROOT):
    path = Path(root, git("rev-parse", "--git-path", "agentic", cwd=root))
    path.mkdir(parents=True, exist_ok=True)
    return path


def files(root=ROOT):
    """Tracked and new files that git does not ignore, relative to root."""
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=root)
    return sorted({f for f in out.split("\0") if f and (Path(root, f).is_file() or Path(root, f).is_symlink())})


def hashes(root=ROOT):
    result = {}
    for name in files(root):
        path = Path(root, name)
        data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
        result[name] = hashlib.sha256(data).hexdigest()[:16]
    return result


def glob_match(pattern, name):
    """`**/` spans folders, `*` stays inside one."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            out, i = out + ("[^/]*" if pattern[i] == "*" else re.escape(pattern[i])), i + 1
    return re.fullmatch(out, name) is not None


def frontmatter(path):
    """The `key: value` and `key:` + `  - item` subset of YAML that our own files use, and the body."""
    text = Path(path).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n+", text, re.S)
    if not m:
        raise ValueError(f"{path}: no frontmatter")
    meta, key = {}, None
    for line in m.group(1).splitlines():
        if item := re.match(r"\s+- (.*)", line):
            meta[key].append(item.group(1).strip().strip('"'))
        elif pair := re.match(r"([\w-]+):\s*(.*)", line):
            key, value = pair.groups()
            meta[key] = value.strip().strip('"') if value.strip() else []
        else:
            raise ValueError(f"{path}: cannot read frontmatter line {line!r}")
    return meta, text[m.end():]


def doc_map(root=ROOT):
    return tomllib.loads(Path(root, "docs/doc-map.toml").read_text(encoding="utf-8")).get("map", [])


@contextmanager
def json_state(path):
    """A JSON object that parallel hook processes can update without losing each other's writes."""
    import fcntl
    with open(path, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            data = json.loads(f.read() or "{}")
        except ValueError:
            data = {}
        yield data
        f.seek(0)
        f.truncate()
        json.dump(data, f)
