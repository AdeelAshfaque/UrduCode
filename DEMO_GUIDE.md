# UrduCode Lab Demonstration Guide

## Before the demonstration

From this folder, start the application with:

```bash
./venv/bin/streamlit run app.py
```

Keep the **Test programs** sidebar visible. The default **Valid - case study** is the main demonstration. The app shows the lexer, parser, semantic analyzer, and TAC status, with separate tabs for errors, tokens, AST, symbol table, and generated code.

## Suggested 6-minute demonstration

1. **Introduce the language (30 seconds).** UrduCode uses `SHURU` and `KHATAM` for program boundaries, Roman Urdu control/output keywords, typed variables, and C-like expressions.
2. **Run the integrated case study (2 minutes).** Compile the default sample. Point out `bonus * 2` being emitted before the addition, then the loop labels, nested `agar`/`warna`, and symbol table. Explain that `int count;` has no initializer and emits no TAC instruction.
3. **Show a boundary case (45 seconds).** Load **Valid - empty program** or **Valid - left associativity**. Explain how an empty statement list is accepted or how `a - b - c` is grouped left to right.
4. **Show one error from each phase (2 minutes).** Load **Lexical - 12abc**, **Syntax - missing ; before next decl**, and **Semantic - type mismatch**. Point to the phase status and source-line diagnostic; show that TAC is skipped after an error.
5. **Close with a limitation (45 seconds).** Explain that variables share one global scope and `&&`/`||` are eager in TAC, then state one improvement for each.

Other ready examples in the sidebar cover an unterminated string, a lone `&`, missing `KHATAM`, missing `}`, a chained comparison, an undeclared variable, duplicate declarations, invalid condition types, implicit `int` to `float`, and arithmetic associativity.

## Phase explanation notes

- **Lexer (`lexer.py`):** recognizes longest operators first (`>=` before `>`), maps complete identifier lexemes through a case-sensitive keyword table, tracks lines, and reports invalid characters, malformed numeric names such as `12abc`, and unterminated strings.
- **Parser (`parser.py`):** recursive descent uses one lookahead token and consults the generated LL(1) table at grammar choices. Separate methods encode precedence from `||` through unary operators; the AST retains line metadata. Recovery inserts selected missing `;`, `)`, and `}` delimiters, or synchronizes at statement boundaries.
- **Semantic analyzer (`semantic.py`):** walks statements in source order with a global name-to-type table. It checks declaration/use order, duplicate names, assignment compatibility, operator operands, and boolean conditions. Poisoned identifiers and an error type suppress diagnostics that would only cascade from malformed source.
- **TAC generator (`tac.py`):** recursively emits expression temporaries, explicit `(float)` conversions for widening, and labels plus conditional/unconditional jumps for `agar` and `jabtak`. `$t` and `$L` names cannot collide with source identifiers.
- **Interface (`app.py`):** the parser receives `INVALID` tokens and recovers past damaged statements without repeating lexical diagnostics. Semantic analysis sees the recovered AST; TAC is skipped after any compilation error. The app provides sample programs and a downloadable TAC file.

## Team contribution plan

Use this split only if it reflects what each person actually implemented; each member should be able to explain the complete pipeline.

- **Adeel Ashfaque:** lexer and parser design, token/grammar choices, precedence, and syntax-error example.
- **Dua Abbasi:** semantic rules, symbol table, TAC/control-flow example, and interface demonstration.

Both members should be ready to explain the integrated sample and why a failed phase prevents TAC generation. Replace this suggested split if the actual work division differed.

## Questions to ask other groups

- Which grammar rule creates the hardest parsing decision, and how did you establish that the parsing table has no conflict?
- What does the parser do after a missing delimiter, and can that recovery discard a later valid statement?
- How do you distinguish a reserved word from a longer identifier that begins with the same letters?
- Does your intermediate code preserve short-circuit behavior for logical operators? What changes if it does not?
- Which language rule would be most expensive to change because it affects several compiler phases?

## Keep the report and implementation claims precise

The lab code now implements the report's main parsing-table, delimiter-insertion, poisoned-identifier, error-type, and TAC naming/conversion ideas. Recovery remains deliberately bounded to the implemented insertion points and synchronization tokens, and boolean TAC remains eager rather than short-circuiting. Explain those limits if asked; do not claim behavior beyond them.
