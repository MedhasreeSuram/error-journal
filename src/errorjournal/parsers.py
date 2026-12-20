"""Turns raw stderr into structured errors.
 
parse_python / parse_java each return a list of ParsedError:
  - [] when the text isn't an error in that language
  - one item for a Python traceback or a Java runtime exception
  - one item per error for javac (a single compile can report several)
"""

import re
from dataclasses import dataclass

_TRACEBACK_HEADER = "Traceback (most recent call last):"
_FRAME_RE = re.compile(r'^\s*File "(?P<file>[^"]+)", line (?P<line>\d+)')
_EXC_RE = re.compile(r"^(?P<type>[A-Za-z_][\w.]*)(?:: ?(?P<msg>.*))?$")
_LIB_MARKERS = ("site-packages", "/lib/python", "pythoncore", "<frozen")

_JAVAC_RE = re.compile(r"^(?P<file>.+?\.java):(?P<line>\d+): error: (?P<msg>.*)$")
_SYMBOL_RE = re.compile(r"^\s+symbol:\s+(?P<sym>.+)$")
_JAVA_EXC_RE = re.compile(r'^Exception in thread "[^"]*" (?P<type>[\w.$]+)(?::\s*(?P<msg>.*))?$')
_JAVA_FRAME_RE = re.compile(r"^\s+at (?P<where>[^(]+)\((?P<file>[^:()]+\.java):(?P<line>\d+)\)")
_JDK_PREFIXES = ("java.", "jdk.", "javax.", "sun.")
_JAVAC_RULES = [
    (r"^';' expected", "MissingSemicolon"),
    (r"^'[()]' expected", "MissingParenthesis"),
    (r"^reached end of file while parsing", "MissingBrace"),
    (r"^<identifier> expected", "IdentifierExpected"),
    (r"^cannot find symbol", "CannotFindSymbol"),
    (r"^incompatible types", "IncompatibleTypes"),
    (r"^missing return statement", "MissingReturn"),
    (r"^variable .* might not have been initialized", "UninitializedVariable"),
    (r"^variable .* is already defined", "DuplicateVariable"),
    (r"^unreported exception", "UnreportedException"),
    (r"^class .* is public, should be declared in a file named", "ClassFileNameMismatch"),
    (r"^non-static .* cannot be referenced from a static context", "StaticContext"),
    (r"^(method|constructor) .* cannot be applied to given types", "WrongArguments"),
    (r"^no suitable (method|constructor) found", "WrongArguments"),
    (r"^package .* does not exist", "PackageNotFound"),
    (r"^unclosed string literal", "UnclosedString"),
    (r"^illegal start of (expression|type)", "IllegalStart"),
    (r"^not a statement", "NotAStatement"),
    (r"^class, interface, enum, or record expected", "StructureError"),
    (r"^bad operand types", "BadOperandTypes"),
]
_JAVAC_RULES = [(re.compile(p), name) for p, name in _JAVAC_RULES]

@dataclass(frozen=True)
class ParsedError:
    """Represents a parsed error from the error journal."""
    language: str
    error_type: str
    message: str = ""
    file: str | None = None
    line: int | None = None

def _short(name: str) -> str:
    """json.decoder.JSONDecodeError -> JSONDecodeError"""
    return name.rsplit(".", 1)[-1]


def _is_library(path: str) -> bool:
    p = path.replace("\\", "/").lower()
    return any(marker in p for marker in _LIB_MARKERS)


def parse_python(stderr: str) -> list[ParsedError]:
    """Parse a Python traceback (or SyntaxError) into one ParsedError."""
    lines = stderr.splitlines()

    has_header = any(l.startswith(_TRACEBACK_HEADER) for l in lines)
    has_frame = any(_FRAME_RE.match(l) for l in lines)
    if not (has_header or has_frame):
        return []

    exc_idx = None
    for i in range(len(lines) - 1, -1, -1):
        line = lines[i]
        if not line or line[0].isspace():
            continue
        m = _EXC_RE.match(line)
        if m and _short(m["type"])[0].isupper():
            exc_idx = i
            break
    if exc_idx is None:
        return []
    exc = _EXC_RE.match(lines[exc_idx])

    start = 0
    for i in range(exc_idx, -1, -1):
        if lines[i].startswith(_TRACEBACK_HEADER):
            start = i
            break
    frames = [m for l in lines[start:exc_idx] if (m := _FRAME_RE.match(l))]

    file = line_no = None
    if frames:
        mine = [f for f in frames if not _is_library(f["file"])]
        chosen = (mine or frames)[-1]
        file, line_no = chosen["file"], int(chosen["line"])

    return [ParsedError("python", _short(exc["type"]), (exc["msg"] or "").strip(), file, line_no)]

def _classify_javac(msg: str) -> str:
    for pattern, name in _JAVAC_RULES:
        if pattern.search(msg):
            return name
    return "OtherCompileError"


def parse_java(stderr: str) -> list[ParsedError]:
    """Parse javac errors (many per run) or a Java runtime exception (one)."""
    lines = stderr.splitlines()
    results: list[ParsedError] = []

    for i, text in enumerate(lines):
        m = _JAVAC_RE.match(text)
        if not m:
            continue
        msg = m["msg"].strip()
        for follow in lines[i + 1 : i + 6]:
            if _JAVAC_RE.match(follow):
                break
            s = _SYMBOL_RE.match(follow)
            if s:
                msg = f"{msg} ({s['sym'].strip()})"
                break
        results.append(ParsedError("java", _classify_javac(m["msg"]), msg, m["file"], int(m["line"])))

    if not results:
        for i, text in enumerate(lines):
            m = _JAVA_EXC_RE.match(text)
            if not m:
                continue
            file = line_no = None
            for follow in lines[i + 1 :]:
                f = _JAVA_FRAME_RE.match(follow)
                if f and not f["where"].strip().startswith(_JDK_PREFIXES):
                    file, line_no = f["file"], int(f["line"])
                    break
            results.append(
                ParsedError("java", _short(m["type"]), (m["msg"] or "").strip(), file, line_no)
            )
            break

    return results


def parse_errors(stderr: str) -> list[ParsedError]:
    """Try every parser; return whatever it finds."""
    return parse_python(stderr) + parse_java(stderr)
