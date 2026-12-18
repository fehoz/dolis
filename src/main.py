"""dolis: json sort.

Checks that every line of a log file is a JSON object whose keys are sorted.

>>> check_line('{"a": 1, "b": 2}')
'ok'
>>> check_line('{"b": 1, "a": 2}')
'warn'
>>> check_line('not json')
'warn'
>>> fix_line('{"b": 1, "a": 2}')
'{"a": 2, "b": 1}'
>>> import tempfile, os
>>> d = tempfile.mkdtemp(); p = os.path.join(d, "x.log")
>>> open(p, "w").write('{"a": 1}\\n{"z": 1, "b": 2}\\n') and None
>>> run([p])
dolis: line 1: ok - {"a": 1}
dolis: line 2: warn - {"z": 1, "b": 2}
1
>>> run(["--strict", p])
dolis: line 2: warn - {"z": 1, "b": 2}
1
>>> run(["--fix", p])
dolis: line 1: ok - {"a": 1}
dolis: line 2: warn - {"z": 1, "b": 2}
1
>>> open(p + ".fixed").read()
'{"a": 1}\\n{"b": 2, "z": 1}\\n'
>>> run([])
2
"""
import json
import sys

VERSION = "0.3.6"
USAGE = "usage: dolis [--fix] [--strict] [--stdin] [--report json] FILE"


def _sorted(obj):
    if isinstance(obj, dict):
        return {k: _sorted(obj[k]) for k in sorted(obj)}
    if isinstance(obj, list):
        return [_sorted(v) for v in obj]
    return obj


def fix_line(line):
    """Return the line re-serialised with sorted keys, or unchanged if not JSON."""
    try:
        return json.dumps(_sorted(json.loads(line)))
    except ValueError:
        return line


def check_line(line):
    """Return 'ok' for a JSON object with sorted keys, otherwise 'warn'."""
    try:
        obj = json.loads(line)
    except ValueError:
        return "warn"
    if not isinstance(obj, dict):
        return "warn"
    return "ok" if json.dumps(obj) == json.dumps(_sorted(obj)) else "warn"


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    fix = strict = use_stdin = False
    as_json = False
    paths = []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--fix":
            fix = True
        elif a == "--strict":
            strict = True
        elif a == "--stdin":
            use_stdin = True
        elif a == "--report":
            if args and args[0] in ("json", "text"):
                as_json = args.pop(0) == "json"
        elif a.startswith("-") and a != "-":
            print("dolis: unknown flag " + a, file=sys.stderr)
            return 2
        else:
            paths.append(a)
    if a_stdin(use_stdin, paths):
        use_stdin = True
    if not use_stdin and len(paths) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if use_stdin else open(paths[0], encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as exc:
        print("dolis: cannot read input: %s" % exc, file=sys.stderr)
        return 2
    results = []
    fixed = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        status = check_line(line)
        fixed.append(fix_line(line))
        if strict and status == "ok":
            continue
        results.append({"line": n, "status": status, "text": line[:70]})
        if strict:
            break
    if as_json:
        print(json.dumps(results))
    else:
        for r in results:
            print("dolis: line %d: %s - %s" % (r["line"], r["status"], r["text"]))
    if fix and not use_stdin:
        with open(paths[0] + ".fixed", "w", encoding="utf-8") as out:
            out.write("".join(f + "\n" for f in fixed))
    return 1 if any(r["status"] == "warn" for r in results) else 0


def a_stdin(use_stdin, paths):
    """True when a lone '-' path asks for standard input."""
    return use_stdin or paths == ["-"]


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
