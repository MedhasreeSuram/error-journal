"""Rule-based hints and practice snippets for the errors you hit most. No AI, no network."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Tip:
    meaning: str
    causes: tuple[str, ...]
    fixes: tuple[str, ...]
    exercise: str
    hint: str


def _t(meaning, causes, fixes, exercise, hint) -> Tip:
    return Tip(meaning, tuple(causes), tuple(fixes), exercise.strip("\n"), hint)


_TIPS = {
    "IndexError": _t(
        "You asked for a list position that doesn't exist.",
        ["Off-by-one: a list of n items has indexes 0 to n-1", "A loop that runs one step too far", "Reading from an empty list"],
        ["Print len(xs) next to the index you use", "Loop with `for x in xs:` instead of indexes", "Check `if xs:` before reading xs[0]"],
        "scores = [90, 85, 77]\nfor i in range(len(scores) + 1):\n    print(scores[i])",
        "How many items does scores have, and what is the last valid index?"),
    "KeyError": _t(
        "You looked up a dictionary key that isn't there.",
        ["A typo or different capitalization in the key", "The key was never added", "Assuming data always has the same shape"],
        ["Print d.keys() to see what's really in it", "Use d.get(key, default) when a key may be missing", "Check `if key in d:` first"],
        "ages = {'ana': 19, 'bo': 21}\nprint(ages['Ana'])",
        "Compare the key you asked for with the keys that exist, letter by letter."),
    "TypeError": _t(
        "An operation got a value of the wrong type.",
        ["Mixing str and int, like 'a' + 1", "Calling something that isn't a function", "Passing the wrong number of arguments"],
        ["Print type(x) for each value involved", "Convert explicitly: int('5'), str(5)", "Re-read the function's signature"],
        "age = 19\nprint('I am ' + age + ' years old')",
        "What type is age, and what type does + need next to a string?"),
    "NameError": _t(
        "You used a name Python hasn't seen.",
        ["A typo in a variable or function name", "Using a variable before assigning it", "Forgetting an import"],
        ["Check spelling and capitalization", "Make sure the assignment runs before the use", "Add the missing import"],
        "total = 0\nfor n in [1, 2, 3]:\n    totl = total + n\nprint(total)\nprint(count)",
        "Which name is used but never defined?"),
    "ValueError": _t(
        "The type is right but the value isn't acceptable.",
        ["int('abc') on text that isn't a number", "Unpacking the wrong number of items", "A value outside the allowed range"],
        ["Print the exact value before converting it", "Validate input, or wrap the conversion in try/except ValueError"],
        "n = int('3.5')\nprint(n)",
        "Can int() read a string with a decimal point? What could you convert first?"),
    "AttributeError": _t(
        "That object doesn't have the attribute or method you used.",
        ["A typo in a method name", "A value is None when you expected an object", "Using a list method on a string, or the reverse"],
        ["Run dir(obj) or print(type(obj))", "Trace back to where the value was set", "Check for a function that returns None"],
        "nums = [3, 1, 2]\nsorted_nums = nums.sort()\nprint(sorted_nums.append(4))",
        "What does list.sort() return?"),
    "ZeroDivisionError": _t(
        "You divided by zero.",
        ["An empty list used to compute an average", "A counter that was never incremented"],
        ["Check the divisor before dividing", "Handle the empty case separately"],
        "nums = []\nprint(sum(nums) / len(nums))",
        "What is len(nums) when the list is empty?"),
    "SyntaxError": _t(
        "Python couldn't understand the code's structure.",
        ["A missing closing bracket, quote, or colon", "A stray character", "Mismatched quotes"],
        ["Look at the line above the one reported", "Check every ( [ { has its partner", "Check that if/for/def lines end in a colon"],
        "def greet(name)\n    print('hi', name\ngreet('ana')",
        "There are two problems: one punctuation mark is missing, and one bracket is unclosed."),
    "IndentationError": _t(
        "The spacing at the start of a line doesn't match the block structure.",
        ["Mixing tabs and spaces", "A block with nothing inside it", "Inconsistent indentation levels"],
        ["Use 4 spaces everywhere", "Turn on 'show whitespace' in your editor", "Use `pass` for an intentionally empty block"],
        "def f():\nprint('hi')\n\nif True:\n    x = 1\n      y = 2",
        "Which lines should be inside the function or block, and are they indented by the same amount?"),
    "ModuleNotFoundError": _t(
        "Python can't find a module you tried to import.",
        ["The package isn't installed in this environment", "A typo in the module name", "Running a different Python than the one you installed into"],
        ["Run `python -m pip install <package>` with the Python you run your code with", "Check the spelling", "Make sure the right virtual environment is active"],
        "import numpyy\nprint(numpyy.array([1, 2]))",
        "Is the name spelled the way the package's own docs spell it?"),
    "FileNotFoundError": _t(
        "Python can't find the file you asked to open.",
        ["A wrong path or filename", "Running the script from a different folder than you expected"],
        ["Print os.getcwd() to see where Python is looking", "Use a full path, or run from the right folder"],
        "with open('data.txt') as f:\n    print(f.read())",
        "Where is your terminal's current folder, and is data.txt in it?"),
    "MissingSemicolon": _t(
        "Java statements must end with a semicolon.",
        ["Forgetting ; at the end of a statement", "The error often points at the line after the real problem"],
        ["Check the end of the reported line and the one above it", "Read each line as a complete statement"],
        "int x = 5\nint y = 6;\nSystem.out.println(x + y)",
        "Two statements are missing their endings."),
    "CannotFindSymbol": _t(
        "Java doesn't recognize a name you used.",
        ["A typo or the wrong capitalization (Java is case-sensitive)", "A variable used outside the scope where it was declared", "A missing import"],
        ["Read the 'symbol:' line under the error", "Check spelling and capitalization", "Check where the variable was declared"],
        "public class A {\n    public static void main(String[] args) {\n        int count = 3;\n        System.out.println(Count);\n    }\n}",
        "Compare the name in println to the name that was declared, including capitals."),
    "IncompatibleTypes": _t(
        "You assigned or passed a value of the wrong type.",
        ["Putting a String into an int variable", "Assigning a double to an int without a cast", "Returning the wrong type from a method"],
        ["Read both types in the message", "Convert on purpose: Integer.parseInt(s), (int) value", "Change the variable's declared type if it should hold the value"],
        'int total = "10";\ndouble price = 4.5;\nint rounded = price;',
        "What type is on each side of the = sign?"),
    "MissingReturn": _t(
        "A method promises a result but some path doesn't return one.",
        ["An if without an else that also returns", "A return inside a loop that might not run"],
        ["Trace every path through the method", "Add a final return after the if or loop"],
        "static int sign(int n) {\n    if (n > 0) {\n        return 1;\n    } else if (n < 0) {\n        return -1;\n    }\n}",
        "What should the method return when n is 0?"),
    "UninitializedVariable": _t(
        "A local variable is read before it gets a value on every path.",
        ["Assigning only inside an if or loop", "Declaring without initializing"],
        ["Give the variable a starting value when you declare it", "Make sure every branch assigns it"],
        "int result;\nif (args.length > 0) {\n    result = 1;\n}\nSystem.out.println(result);",
        "What is result if args is empty?"),
    "NullPointerException": _t(
        "You used a reference that points to nothing.",
        ["An object that was never created", "A method that returned null", "A field never assigned"],
        ["Find the line in the stack trace and see what could be null there", "Initialize before use", "Check `if (x != null)` where null is legitimate"],
        "String name = null;\nSystem.out.println(name.length());",
        "What does name refer to when .length() is called?"),
    "ArrayIndexOutOfBoundsException": _t(
        "You used an array index that doesn't exist.",
        ["Off-by-one: valid indexes are 0 to length-1", "A loop condition using <= length"],
        ["Print the index and the array length", "Loop with i < arr.length"],
        "int[] a = {1, 2, 3};\nfor (int i = 0; i <= a.length; i++) {\n    System.out.println(a[i]);\n}",
        "Which comparison operator in the loop lets i reach 3?"),
    "ClassFileNameMismatch": _t(
        "A public class must live in a file with the same name.",
        ["Renaming the file or class but not both"],
        ["Rename the file to match the public class (or the class to match the file)"],
        "// saved as Main.java\npublic class Program {\n    public static void main(String[] args) { }\n}",
        "What must the file be called for a public class named Program?"),
    "MissingBrace": _t(
        "Java hit the end of the file while a block was still open.",
        ["A missing closing }", "Braces that don't pair up after copy-paste"],
        ["Let your editor auto-indent: the wrong level shows where it broke", "Count { and } in the method that failed"],
        "public class A {\n    public static void main(String[] args) {\n        System.out.println(1);\n}",
        "Match each { with a }. Which one has no partner?"),
    "UnreportedException": _t(
        "A checked exception must be caught or declared.",
        ["Calling a method that throws (file I/O, sleep) without handling it"],
        ["Wrap the call in try/catch", "Or add `throws ExceptionName` to your method"],
        "public static void main(String[] args) {\n    Thread.sleep(100);\n}",
        "The message names the exception. Which two ways does Java offer to deal with it?"),
    "StaticContext": _t(
        "Static code can't use instance members directly.",
        ["Calling an instance method from main without an object"],
        ["Create an object and call the method on it", "Or make the method static if it needs no instance data"],
        "public class A {\n    int count = 0;\n    void bump() { count++; }\n    public static void main(String[] args) {\n        bump();\n    }\n}",
        "Does main belong to an object? What does bump() belong to?"),
}

GENERIC = (
    "No hint has been written for this one yet. A reliable routine for any error:\n"
    "  1. Read the last line of the message first; it names the problem.\n"
    "  2. Go to the file and line it points at.\n"
    "  3. Shrink the code until the error is the only thing left, then fix that."
)


def get_tip(error_type: str) -> Tip | None:
    lookup = {name.lower(): tip for name, tip in _TIPS.items()}
    return lookup.get(error_type.strip().lower())


def known_types() -> list[str]:
    return sorted(_TIPS)


def render(error_type: str, tip: Tip | None, count: int | None = None) -> str:
    header = error_type if count is None else f"{error_type}  (your most frequent error, {count} time{'s' if count != 1 else ''})"
    if tip is None:
        return f"{header}\n\n{GENERIC}"
    lines = [header, "", f"What it means: {tip.meaning}", "", "Common causes:"]
    lines += [f"  - {c}" for c in tip.causes]
    lines += ["", "How to fix it:"]
    lines += [f"  - {f}" for f in tip.fixes]
    lines += ["", "Practice: fix this snippet, then run it with ej.", ""]
    lines += [f"    {row}" for row in tip.exercise.splitlines()]
    lines += ["", f"Hint: {tip.hint}"]
    return "\n".join(lines)
