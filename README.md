# UrduCode Mini Compiler

A small compiler for **UrduCode**, a simple Urdu-inspired programming language. It performs lexical analysis, recursive-descent parsing, semantic analysis, and three-address code (TAC) generation, and presents every stage in a Streamlit interface.

## Features

- Tokenizes UrduCode source with line numbers.
- Parses programs with a hand-written recursive-descent parser driven by a generated LL(1) predictive table and precedence levels.
- Recovers from syntax errors by inserting selected missing delimiters or synchronizing at statement boundaries.
- Builds an AST with source-line metadata.
- Checks declarations, assignments, operators, and conditions in a global symbol table.
- Reports semantic errors with line numbers.
- Generates three-address code with reserved-name temporaries (`$t1`, `$t2`, ...) and labels (`$L1`, `$L2`, ...).
- Shows tokens, the syntax tree, the symbol table, and TAC in the web interface.
- Includes automated unit tests and Streamlit `AppTest` interface tests.

## Language

### Program structure

Every program starts with `SHURU` and ends with `KHATAM`.

```text
SHURU
int marks = 85;
int bonus = 5;
int total = marks + bonus;

agar (total >= 50) {
    likho("Pass");
} warna {
    likho("Fail");
}
KHATAM
```

### Keywords

| UrduCode | Meaning |
| --- | --- |
| `SHURU` | Start of program |
| `KHATAM` | End of program |
| `agar` | `if` |
| `warna` | `else` |
| `jabtak` | `while` |
| `likho` | `print` |
| `sach` | `true` |
| `jhoot` | `false` |

### Types

`int`, `float`, `string`, and `bool`.

```text
int count = 10;
float ratio = 2.5;
string name = "Adeel";
bool ready = sach;
```

A declaration may omit the initializer:

```text
int pending;
```

### Statements

```text
int total = 10 + 5;
total = total * 2;
likho(total);

agar (total > 20) {
    likho("Large");
} warna {
    likho("Small");
}

jabtak (total > 0) {
    total = total - 1;
    likho(total);
}
```

### Expressions and operators

From lowest to highest precedence:

1. `||`
2. `&&`
3. `==`, `!=`
4. `<`, `>`, `<=`, `>=`
5. `+`, `-`
6. `*`, `/`, `%`
7. Unary `!`, unary `-`
8. Parentheses

### Type rules

- `int` values can be assigned to `float` variables.
- `float` values cannot be assigned to `int` variables.
- Arithmetic (`+`, `-`, `*`, `/`) requires numeric operands.
- `int / int` produces `int`; if either operand is `float`, the result is `float`.
- `%` requires two `int` operands and produces `int`.
- Relational operators require numeric operands and produce `bool`.
- `==` and `!=` compare matching types; `int` and `float` may be compared.
- `&&` and `||` require `bool` operands and produce `bool`.
- `!` requires a `bool` operand.
- Unary `-` requires a numeric operand.
- `if` and `while` conditions must be `bool`.
- Variables must be declared before they are used.

### Identifiers

Identifiers start with a letter or underscore and continue with letters, digits, or underscores:

```text
[A-Za-z_][A-Za-z0-9_]*
```

Keywords are reserved and are matched case-sensitively.

## Project structure

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit interface and compilation pipeline |
| `lexer.py` | Token definitions and tokenizer |
| `parser.py` | Recursive-descent parser, AST construction, error recovery |
| `semantic.py` | Symbol table and semantic/type checks |
| `tac.py` | Three-address code generation |
| `tests/test_compiler.py` | Lexer, parser, semantic, and TAC tests |
| `tests/test_app.py` | Streamlit `AppTest` interface tests |

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run the app

```bash
streamlit run app.py
```

The app opens with the integrated case study. Use the **Test programs** sidebar to load valid, boundary, lexical-error, syntax-error, and semantic-error examples, or enter your own source and select **Compile**.

The interface reports each stage:

- The status chips show which phases passed, failed, or were skipped.
- Errors include the phase and source line when available.
- Tabs show errors, tokens, the AST, the symbol table, and TAC. TAC is generated only when earlier phases succeed.
- The TAC tab can download the generated instructions.

## Run the tests

```bash
./venv/bin/python -m unittest discover -s tests -v
```

The compiler suite covers:

- valid programs and each compiler stage
- lexer errors, including unterminated strings
- parser error aggregation and recovery
- AST line metadata
- type checking and C-like division/modulo rules
- semantic error line numbers and duplicate declarations
- TAC temporaries, labels, name collisions, and reset behavior
- Streamlit interface interaction through `AppTest`

## Generated code

TAC uses named variables, compiler temporaries, and labels:

```text
marks = 85
bonus = 5
$t1 = marks + bonus
total = $t1
$t2 = total >= 50
ifFalse $t2 goto $L1
print "Pass"
goto $L2
$L1:
print "Fail"
$L2:
```

Compiler temporaries and labels begin with `$`, which is not allowed in UrduCode identifiers, so they cannot collide with user names. Mixed numeric expressions and assignments emit explicit `(float)` conversions for `int` operands widened to `float`.

## Known limitations

- Comments are not supported.
- There are no functions, arrays, pointers, or user input.
- The symbol table is global; blocks do not introduce new scopes.
- String concatenation and string operations are not supported.
- Escape sequences in string literals are preserved but not interpreted.
- There is no optimization pass, constant folding, or dead-code elimination.
- Error recovery is bounded to selected delimiter insertions and statement-level synchronization; it does not attempt every possible repair.
