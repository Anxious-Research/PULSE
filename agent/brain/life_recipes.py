"""Bounded transformations. A file or a model never supplies executable instructions."""
from __future__ import annotations

import csv
import io
import itertools
import json
import keyword
import re
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    data: bytes
    method: str
    evidence: str
    attempts: int = 1
    lesson: str = ""
    changed: bool = True


# Descriptions are the approval contract. Do not silently generalize a grant.
RECIPES = {
    "examples": ("py", "py", "Infer a Python text helper from literal assertions and retest every example"),
    "notes": ("md", "txt", "Extract open Markdown tasks and verify their source lines"),
    "csv": ("csv", "csv", "Remove exact duplicate rows, preserve first occurrence and verify all fields"),
    "json": ("json", "json", "Remove trailing commas outside strings and verify strict JSON with unique keys"),
    "python": ("py", "py", "Repair missing block colons and check compilation only"),
    "function": ("json", "py", "Build a Python function from examples and run all supplied cases in isolation"),
}


def plan(goal, source):
    if not 1 <= len(goal.strip()) <= 500 or not re.fullmatch(
            r"[a-zA-Z0-9_-][a-zA-Z0-9_. -]{0,95}(?:/[a-zA-Z0-9_-][a-zA-Z0-9_. -]{0,95}){0,5}", source):
        raise ValueError("Name one relative input file and give a short objective")
    if re.search(r"\b(not|don't|never|unless|maybe|delete|upload|push|send|deploy|overwrite|nahi|mat)\b", goal, re.I):
        raise ValueError("Ambiguous or external action. Choose one local result")
    patterns = {
        "examples": r"\btest examples?\b",
        "notes": r"\b(tasks?|checklist|todos?)\b",
        "csv": r"\b(dedupe|deduplicate|duplicates?|dupes?)\b",
        "function": r"\b(function|helper|transformer)\b",
        "json": r"\b(repair|fix|clean|sahi|theek|trailing)\b",
        "python": r"\b(repair|fix|syntax|colons?|sahi|theek)\b",
    }
    matches = [key for key, pattern in patterns.items()
               if source.lower().endswith("." + RECIPES[key][0]) and re.search(pattern, goal, re.I)]
    if len(matches) != 1:
        raise ValueError("No single supported result. Clarify the objective and file type")
    return matches[0]


def _rows(text, separator):
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True))
    if not rows or not 2 <= len(rows[0]) <= 128 or len(rows) > 10000:
        raise ValueError("Expected a header and 2–128 columns")
    if any(len(row) != len(rows[0]) for row in rows) or len(set(rows[0])) != len(rows[0]):
        raise ValueError("Inconsistent row widths or duplicate headers")
    return rows


def _dialect(text):
    valid = []
    for separator in (",", ";", "\t", "|"):
        try:
            valid.append(_rows(text, separator))
        except (ValueError, csv.Error):
            continue
    if len(valid) != 1:
        raise ValueError("CSV dialect ambiguous or inconsistent. Check quoting and header")
    return valid[0]


def _evaluate_dialect():
    # Independently construct expected rows with unseen quoted fields. An
    # alternative must preserve comma inputs as well as resolve failed cases.
    scores = [0, 0]
    for sep, size in itertools.product((",", ";", "\t", "|"), (2, 4, 7)):
        expected = [[f"field{i}" for i in range(size)], [f'a"{sep}{i}' for i in range(size)]]
        buf = io.StringIO(newline="")
        csv.writer(buf, delimiter=sep).writerows(expected)
        for n, parse in enumerate((lambda t: _rows(t, ","), _dialect)):
            try:
                scores[n] += parse(buf.getvalue()) == expected
            except (ValueError, csv.Error):
                continue
    return scores


def _csv(text, learned):
    fallback = False
    if learned:
        rows = _dialect(text)
    else:
        try:
            rows = _rows(text, ",")
            if any(mark in text for mark in (";", "\t", "|")):
                _dialect(text)
        except (ValueError, csv.Error):
            fallback = True
            rows = _dialect(text)
    unique = list(dict.fromkeys(tuple(r) for r in rows[1:]))
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(rows[0])
    writer.writerows(unique)
    output = buf.getvalue()
    check = _rows(output, ",")
    if check[0] != rows[0] or [tuple(r) for r in check[1:]] != unique:
        raise ValueError("Field verification failed")
    lesson = ""
    if fallback:
        old, candidate = _evaluate_dialect()
        if candidate == 12 and candidate > old:
            lesson = f"Comma failed. Strict dialect v2 passed {candidate}/12 vs {old}/12 on control tables"
    return Result(output.encode(), "strict dialect v2" if fallback or learned else "comma v1",
                  f"{len(unique)} unique rows · {len(rows)-1-len(unique)} duplicates removed · fields verified",
                  1 + int(fallback), lesson, changed=len(unique) != len(rows) - 1)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON keys require a decision")
    return result


def _invalid(_):
    raise ValueError("Non-finite JSON value")


def _json(text):
    # Match strings in their entirety so a literal ',]' stays intact.
    output = re.sub(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])',
                            lambda m: "" if m[0] == "," else m[0], text)
    if re.search(r'[\[{]\s*,\s*[}\]]', text) and len(output) != len(text):
        raise ValueError("Empty element cannot be repaired safely")
    json.loads(output, object_pairs_hook=_unique, parse_constant=_invalid)
    removed = len(text) - len(output)
    return Result(output.encode(), "JSON token repair v1", f"{removed} trailing commas removed · strict parse passed", changed=bool(removed))


def _python(text):
    # Compile in an isolated child. A pathological syntax tree must not
    # overflow the long-lived gateway interpreter's stack.
    checker = """import json,sys
try:
    compile(sys.stdin.buffer.read().decode('utf-8'), '<project>', 'exec', dont_inherit=True)
except SyntaxError as exc:
    print(json.dumps([exc.msg, exc.lineno, exc.offset]))
else:
    print('null')
"""
    lines = text.splitlines(keepends=True)
    for n in range(13):
        candidate = "".join(lines).encode()
        check = subprocess.run([sys.executable, "-I", "-S", "-c", checker], input=candidate,
                               cwd="/", env={}, timeout=2, capture_output=True)
        if check.returncode:
            raise ValueError("Isolated Python compiler rejected this input")
        problem = json.loads(check.stdout)
        if problem is None:
            return Result(candidate, "Python block repair v1",
                          f"{n} colons added · compilation passed · behavior untested", n + 1, changed=bool(n))
        msg, lineno, position = problem
        if "expected ':'" not in msg or not position or not lineno or lineno > len(lines) or n == 12:
            raise ValueError(f"Unsupported syntax error on line {lineno}")
        line = lines[lineno - 1]
        if not re.match(r"\s*(?:async\s+)?(?:class|def|if|elif|else|for|while|try|except|finally|with)\b", line):
            raise ValueError("Unsupported block")
        offset = position - 1
        if offset <= 0 or offset > len(line):
            raise ValueError("Uncertain repair location")
        lines[lineno - 1] = line[:offset] + ":" + line[offset:]
    raise ValueError("Repair budget exhausted")


# Closed grammar. Only fixed expressions can enter the generated source.
_OPS = {
    "strip": ("({}).strip()", str.strip),
    "lower": ("({}).lower()", str.lower),
    "upper": ("({}).upper()", str.upper),
    "title": ("({}).title()", str.title),
    "collapse": ("' '.join(({}).split())", lambda x: " ".join(x.split())),
    "slug": ("'-'.join(({}).split())", lambda x: "-".join(x.split())),
    "casefold": ("({}).casefold()", str.casefold),
    "reverse": ("({})[::-1]", lambda x: x[::-1]),
    "underscore": ("'_'.join(({}).split())", lambda x: "_".join(x.split())),
}


def _function(text, previous=()):
    spec = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(spec, dict) or not isinstance(spec.get("name"), str) or not re.fullmatch(
            r"[a-z][a-z0-9_]{0,47}", spec["name"]) or keyword.iskeyword(spec["name"]):
        raise ValueError("Supply a lowercase Python function name")
    cases = spec.get("examples")
    if not isinstance(cases, list) or not 3 <= len(cases) <= 64 or not all(
            isinstance(p, list) and len(p) == 2 and all(isinstance(s, str) and len(s) <= 500 for s in p)
            for p in cases) or len({p[0] for p in cases}) != len(cases) or len({p[1] for p in cases}) < 2:
        raise ValueError("Provide 3–64 distinct [input, output] string examples with varied outputs")
    attempts = 0
    # Reuse only known operation names. Evidence can change the order
    # of search, never the executable grammar or the acceptance tests.
    prior = [tuple(method.split(" → ")) for method in previous]
    prior = [seq for seq in prior if 1 <= len(seq) <= 3 and len(set(seq)) == len(seq)
             and all(op in _OPS for op in seq)]
    candidates = itertools.chain.from_iterable(itertools.permutations(_OPS, n) for n in (1, 2, 3))
    for sequence in itertools.chain(prior, (seq for seq in candidates if seq not in prior)):
        attempts += 1
        for original, expected in cases:
            actual = original
            for op in sequence:
                actual = _OPS[op][1](actual)
            if actual != expected:
                break
        else:
            expression = "value"
            for op in sequence:
                expression = _OPS[op][0].format(expression)
            code = f"def {spec['name']}(value):\n    return {expression}\n"
            # Run the generated function against owner examples in a fresh
            # interpreter. Examples travel only as JSON data over stdin.
            runner = (code + f"fn = {spec['name']}\n"
                      "import sys, json, builtins\nbuiltins.print(json.dumps([fn(x) for x in json.load(sys.stdin)]))")
            run = subprocess.run([sys.executable, "-I", "-S", "-c", runner],
                                 input=json.dumps([x for x, _ in cases]), cwd="/", env={},
                                 text=True, capture_output=True, timeout=4)
            if run.returncode or json.loads(run.stdout) != [y for _, y in cases]:
                raise ValueError("Independent function test failed")
            return Result(code.encode(), " → ".join(sequence),
                          f"{len(cases)}/{len(cases)} examples passed · unseen behavior unproven", attempts)
    raise ValueError("No supported text transformation fits all examples")


def _examples(text, previous):
    """Read literal unit-test contracts without executing any supplied code."""
    import ast
    if len(text) > 64000:
        raise ValueError("Large test module. Review manually")
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise ValueError("Cannot read Python examples") from exc
    groups = {}
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef) or not fn.name.startswith("test_"):
            continue
        for statement in fn.body:
            if not isinstance(statement, ast.Assert):
                continue
            test = statement.test
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)
                    and isinstance(test.left, ast.Call) and isinstance(test.left.func, ast.Name)
                    and len(test.left.args) == 1 and not test.left.keywords):
                continue
            arg, expected = test.left.args[0], test.comparators[0]
            if all(isinstance(x, ast.Constant) and type(x.value) is str for x in (arg, expected)):
                groups.setdefault(test.left.func.id, []).append([arg.value, expected.value])
    choices = [(name, examples) for name, examples in groups.items() if len(examples) >= 3]
    if not choices:
        return Result(b"", "Literal assertions", "No matching examples", changed=False)
    if len(choices) != 1:
        raise ValueError("Several example contracts need separate files")
    name, examples = choices[0]
    result = _function(json.dumps(dict(name=name, examples=examples)), previous)
    return Result(result.data, result.method, name + " · " + result.evidence, result.attempts)


def _notes(text):
    lines = text.splitlines()
    tasks = []
    fence = ""
    for number, line in enumerate(lines, 1):
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + ",}", line.strip()):
                fence = ""
            continue
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            fence = marker[1]
            continue
        match = re.match(r"^\s*[-+*]\s+\[ \]\s+(.+?)\s*$", line)
        if match and match[1].strip():
            tasks.append((number, match[1].strip()))
    data = "".join(f"{n}\t{task}\n" for n, task in tasks).encode()
    recovered = [line.split("\t", 1) for line in data.decode().splitlines()]
    if len(recovered) != len(tasks) or any(not lines[int(n)-1].rstrip().endswith(task) for n, task in recovered):
        raise ValueError("Task line verification failed")
    return Result(data, "Markdown checklist v1", f"{len(tasks)} open task{'s' if len(tasks) != 1 else ''} · source lines verified",
                  changed=bool(tasks))


def transform(recipe, raw, learned=False, previous=()):
    text = raw.decode("utf-8-sig")
    if len(text) > 64000 and recipe in ("json", "python", "function"):
        raise ValueError("Code and JSON are limited to 64000 characters")
    if recipe == "examples":
        return _examples(text, previous)
    if recipe == "notes":
        return _notes(text)
    if recipe == "csv":
        return _csv(text, learned)
    if recipe == "json":
        return _json(text)
    if recipe == "function":
        return _function(text, previous)
    if recipe == "python":
        return _python(text)
    raise ValueError("Unknown recipe")
