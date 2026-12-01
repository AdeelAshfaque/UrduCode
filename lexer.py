
import re

KEYWORDS = {
    "SHURU": "START",
    "KHATAM": "END",
    "agar": "IF",
    "warna": "ELSE",
    "jabtak": "WHILE",
    "likho": "PRINT",
    "sach": "BOOL_LITERAL",
    "jhoot": "BOOL_LITERAL",
    "int": "TYPE_INT",
    "float": "TYPE_FLOAT",
    "string": "TYPE_STRING",
    "bool": "TYPE_BOOL"
}

TOKEN_PATTERNS = [
    ("FLOAT_LITERAL", r"\d+\.\d+"),
    ("INT_LITERAL", r"\d+"),
    ("STRING_LITERAL", r'"[^"\n]*"'),
    ("LE", r"<="),
    ("GE", r">="),
    ("EQ", r"=="),
    ("NE", r"!="),
    ("AND", r"&&"),
    ("OR", r"\|\|"),
    ("ASSIGN", r"="),
    ("LT", r"<"),
    ("GT", r">"),
    ("PLUS", r"\+"),
    ("MINUS", r"-"),
    ("STAR", r"\*"),
    ("SLASH", r"/"),
    ("MOD", r"%"),
    ("NOT", r"!"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("LBRACE", r"\{"),
    ("RBRACE", r"\}"),
    ("SEMICOLON", r";"),
    ("COMMA", r","),
    ("IDENTIFIER", r"[A-Za-z_][A-Za-z0-9_]*")
]

def tokenize(source):
    tokens = []
    errors = []
    line = 1
    position = 0

    while position < len(source):
        if source[position].isspace():
            if source[position] == "\n":
                line += 1
            position += 1
            continue

        matched = False

        # Reject a whole numeric/alphanumeric run as one malformed number.
        # Otherwise `12abc` would misleadingly become INT_LITERAL + IDENTIFIER.
        if source[position].isdigit():
            malformed_number = re.match(r"\d+[A-Za-z_][A-Za-z0-9_]*", source[position:])
            if malformed_number:
                lexeme = malformed_number.group(0)
                errors.append({"message": f"Invalid numeric literal: {lexeme}", "line": line})
                tokens.append({"type": "INVALID", "value": lexeme, "line": line})
                position += len(lexeme)
                continue

        for token_type, pattern in TOKEN_PATTERNS:
            match = re.match(pattern, source[position:])

            if match:
                lexeme = match.group(0)

                if token_type in {"INT_LITERAL", "FLOAT_LITERAL"}:
                    end = position + len(lexeme)
                    if end < len(source) and (source[end].isalpha() or source[end] == "_"):
                        malformed_end = end + 1
                        while malformed_end < len(source) and (
                            source[malformed_end].isalnum() or source[malformed_end] == "_"
                        ):
                            malformed_end += 1
                        malformed = source[position:malformed_end]
                        errors.append({
                            "message": f"Invalid numeric literal: {malformed}",
                            "line": line
                        })
                        tokens.append({"type": "INVALID", "value": malformed, "line": line})
                        position = malformed_end
                        matched = True
                        break

                if token_type == "IDENTIFIER" and lexeme in KEYWORDS:
                    token_type = KEYWORDS[lexeme]

                tokens.append({
                    "type": token_type,
                    "value": lexeme,
                    "line": line
                })

                line += lexeme.count("\n")
                position += len(lexeme)
                matched = True
                break

        if not matched:
            if source[position] == '"':
                errors.append({
                    "message": "Unterminated string literal",
                    "line": line
                })

                newline = source.find("\n", position)
                end = len(source) if newline == -1 else newline
                tokens.append({
                    "type": "INVALID",
                    "value": source[position:end],
                    "line": line
                })

                if newline == -1:
                    break

                line += 1
                position = newline + 1
            else:
                errors.append({
                    "message": f"Invalid character: {source[position]}",
                    "line": line
                })
                position += 1
                tokens.append({"type": "INVALID", "value": source[position - 1], "line": line})

    tokens.append({
        "type": "EOF",
        "value": "",
        "line": line
    })

    return tokens, errors
