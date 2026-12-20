from pathlib import Path

from errorjournal.parsers import ParsedError, parse_errors, parse_java, parse_python

SAMPLES = Path(__file__).parent / "samples"

def sample(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


def test_indexerror():
    [err] = parse_python(sample("python_indexerror.txt"))
    assert err.language == "python"
    assert err.error_type == "IndexError"
    assert err.message == "list index out of range"
    assert err.line == 1


def test_keyerror():
    [err] = parse_python(sample("python_keyerror.txt"))
    assert err.error_type == "KeyError"
    assert err.message == "'x'"


def test_typeerror():
    [err] = parse_python(sample("python_typeerror.txt"))
    assert err.error_type == "TypeError"


def test_nameerror():
    [err] = parse_python(sample("python_nameerror.txt"))
    assert err.error_type == "NameError"
    assert "undefined_name" in err.message


def test_valueerror():
    [err] = parse_python(sample("python_valueerror.txt"))
    assert err.error_type == "ValueError"


def test_syntaxerror_has_no_traceback_header():
    [err] = parse_python(sample("python_syntaxerror.txt"))
    assert err.error_type == "SyntaxError"
    assert err.line == 1


def test_multiframe_points_at_innermost_frame():
    [err] = parse_python(sample("python_multiframe.txt"))
    assert err.error_type == "IndexError"
    assert err.file.endswith("multi.py")
    assert err.line == 2  # the line inside f(), not the g() call


def test_chained_exception_reports_the_last_one():
    [err] = parse_python(sample("python_chained.txt"))
    assert err.error_type == "ValueError"
    assert err.message == "bad"
    assert err.line == 4


def test_bare_exception_name_without_message():
    text = 'Traceback (most recent call last):\n  File "x.py", line 1, in <module>\nKeyboardInterrupt\n'
    [err] = parse_python(text)
    assert err.error_type == "KeyboardInterrupt"
    assert err.message == ""


def test_qualified_exception_name_is_shortened():
    text = (
        'Traceback (most recent call last):\n'
        '  File "x.py", line 2, in <module>\n'
        'json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)\n'
    )
    [err] = parse_python(text)
    assert err.error_type == "JSONDecodeError"


def test_prefers_your_code_over_library_frames():
    text = (
        'Traceback (most recent call last):\n'
        '  File "C:\\proj\\hw.py", line 4, in <module>\n'
        '    data = json.loads(s)\n'
        '  File "C:\\Python\\pythoncore-3.14-64\\Lib\\json\\__init__.py", line 346, in loads\n'
        '    return _default_decoder.decode(s)\n'
        'json.decoder.JSONDecodeError: Expecting value\n'
    )
    [err] = parse_python(text)
    assert err.file == "C:\\proj\\hw.py"
    assert err.line == 4


def test_python_parser_ignores_non_errors():
    assert parse_python("") == []
    assert parse_python("hello world\n") == []
    assert parse_python(sample("java_missing_semicolon.txt")) == []


# ------------------------------------------------------------------ Java

def test_missing_semicolon():
    [err] = parse_java(sample("java_missing_semicolon.txt"))
    assert err.language == "java"
    assert err.error_type == "MissingSemicolon"
    assert err.file.endswith("Semi.java")
    assert err.line == 3


def test_cannot_find_symbol_includes_the_symbol():
    [err] = parse_java(sample("java_cannot_find_symbol.txt"))
    assert err.error_type == "CannotFindSymbol"
    assert "variable y" in err.message
    assert err.line == 3


def test_incompatible_types():
    [err] = parse_java(sample("java_incompatible_types.txt"))
    assert err.error_type == "IncompatibleTypes"
    assert "String cannot be converted to int" in err.message


def test_javac_reports_every_error_in_one_run():
    text = (
        "Main.java:3: error: ';' expected\n"
        "        int x = 5\n"
        "                 ^\n"
        "Main.java:7: error: missing return statement\n"
        "    }\n"
        "    ^\n"
        "2 errors\n"
    )
    errs = parse_java(text)
    assert [e.error_type for e in errs] == ["MissingSemicolon", "MissingReturn"]
    assert [e.line for e in errs] == [3, 7]


def test_unknown_javac_error_is_still_recorded():
    errs = parse_java("Main.java:2: error: something brand new\n")
    assert errs[0].error_type == "OtherCompileError"


def test_java_runtime_exception_uses_first_non_jdk_frame():
    text = (
        'Exception in thread "main" java.lang.ArrayIndexOutOfBoundsException: Index 5 out of bounds for length 3\n'
        '\tat java.base/java.util.ArrayList.get(ArrayList.java:427)\n'
        '\tat Main.main(Main.java:9)\n'
    )
    [err] = parse_java(text)
    assert err.error_type == "ArrayIndexOutOfBoundsException"
    assert err.file == "Main.java"
    assert err.line == 9


def test_java_nullpointer_without_message():
    text = 'Exception in thread "main" java.lang.NullPointerException\n\tat Main.main(Main.java:4)\n'
    [err] = parse_java(text)
    assert err.error_type == "NullPointerException"
    assert err.message == ""


def test_java_parser_ignores_non_errors():
    assert parse_java("") == []
    assert parse_java(sample("python_indexerror.txt")) == []


def test_parse_errors_finds_either_language():
    assert parse_errors(sample("python_keyerror.txt"))[0].language == "python"
    assert parse_errors(sample("java_missing_semicolon.txt"))[0].language == "java"
    assert parse_errors("all good\n") == []


def test_parsed_error_is_immutable():
    err = ParsedError("python", "IndexError")
    try:
        err.line = 3
    except Exception:
        return
    raise AssertionError("ParsedError should be frozen")