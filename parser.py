
class ParserError(Exception):
    pass


STATEMENT_STARTERS = {
    "TYPE_INT", "TYPE_FLOAT", "TYPE_STRING", "TYPE_BOOL", "IDENTIFIER", "IF",
    "WHILE", "PRINT", "LBRACE"
}

# An identifier can appear halfway through a malformed declaration or
# expression, so it is intentionally not a panic-mode synchronization point.
SYNCHRONIZATION_STARTERS = STATEMENT_STARTERS - {"IDENTIFIER"}

# LL(1) grammar used by the recursive-descent parser. Each decision routine
# consults the generated table for its non-terminal and current lookahead.
GRAMMAR = {
    "Program": [("START", "StmtList", "END", "EOF")],
    "StmtList": [("Stmt", "StmtList"), ()],
    "Stmt": [("Decl",), ("Assign",), ("Print",), ("IfStmt",), ("WhileStmt",), ("Block",)],
    "Decl": [("Type", "IDENTIFIER", "InitOpt", "SEMICOLON")],
    "Type": [("TYPE_INT",), ("TYPE_FLOAT",), ("TYPE_STRING",), ("TYPE_BOOL",)],
    "InitOpt": [("ASSIGN", "Expr"), ()],
    "Assign": [("IDENTIFIER", "ASSIGN", "Expr", "SEMICOLON")],
    "Print": [("PRINT", "LPAREN", "Expr", "RPAREN", "SEMICOLON")],
    "IfStmt": [("IF", "LPAREN", "Expr", "RPAREN", "Block", "ElseOpt")],
    "ElseOpt": [("ELSE", "Block"), ()],
    "WhileStmt": [("WHILE", "LPAREN", "Expr", "RPAREN", "Block")],
    "Block": [("LBRACE", "StmtList", "RBRACE")],
    "Expr": [("OrExpr",)],
    "OrExpr": [("AndExpr", "OrTail")],
    "OrTail": [("OR", "AndExpr", "OrTail"), ()],
    "AndExpr": [("EqExpr", "AndTail")],
    "AndTail": [("AND", "EqExpr", "AndTail"), ()],
    "EqExpr": [("RelExpr", "EqTail")],
    "EqTail": [("EQ", "RelExpr"), ("NE", "RelExpr"), ()],
    "RelExpr": [("AddExpr", "RelTail")],
    "RelTail": [("LT", "AddExpr"), ("GT", "AddExpr"), ("LE", "AddExpr"), ("GE", "AddExpr"), ()],
    "AddExpr": [("MulExpr", "AddTail")],
    "AddTail": [("PLUS", "MulExpr", "AddTail"), ("MINUS", "MulExpr", "AddTail"), ()],
    "MulExpr": [("UnaryExpr", "MulTail")],
    "MulTail": [("STAR", "UnaryExpr", "MulTail"), ("SLASH", "UnaryExpr", "MulTail"), ("MOD", "UnaryExpr", "MulTail"), ()],
    "UnaryExpr": [("NOT", "UnaryExpr"), ("MINUS", "UnaryExpr"), ("Primary",)],
    "Primary": [("IDENTIFIER",), ("INT_LITERAL",), ("FLOAT_LITERAL",), ("STRING_LITERAL",), ("BOOL_LITERAL",), ("LPAREN", "Expr", "RPAREN")],
}

NONTERMINALS = set(GRAMMAR)
FIRST = {name: set() for name in NONTERMINALS}
FOLLOW = {name: set() for name in NONTERMINALS}
FOLLOW["Program"].add("$")


def _first_of_sequence(sequence):
    result = set()
    nullable = True
    for symbol in sequence:
        if symbol in NONTERMINALS:
            result |= FIRST[symbol] - {"ε"}
            if "ε" not in FIRST[symbol]:
                nullable = False
                break
        else:
            result.add(symbol)
            nullable = False
            break
    if nullable:
        result.add("ε")
    return result


changed = True
while changed:
    changed = False
    for name, productions in GRAMMAR.items():
        before = len(FIRST[name])
        for production in productions:
            FIRST[name] |= _first_of_sequence(production)
        changed |= len(FIRST[name]) != before

changed = True
while changed:
    changed = False
    for name, productions in GRAMMAR.items():
        for production in productions:
            for index, symbol in enumerate(production):
                if symbol not in NONTERMINALS:
                    continue
                trailing = _first_of_sequence(production[index + 1:])
                before = len(FOLLOW[symbol])
                FOLLOW[symbol] |= trailing - {"ε"}
                if "ε" in trailing:
                    FOLLOW[symbol] |= FOLLOW[name]
                changed |= len(FOLLOW[symbol]) != before


def build_predictive_table():
    table = {}
    for nonterminal, productions in GRAMMAR.items():
        for production in productions:
            first = _first_of_sequence(production)
            lookaheads = first - {"ε"}
            if "ε" in first:
                lookaheads |= FOLLOW[nonterminal]
            for lookahead in lookaheads:
                if lookahead in table.setdefault(nonterminal, {}):
                    raise ValueError(f"LL(1) conflict at {nonterminal}, {lookahead}")
                table[nonterminal][lookahead] = production
    return table


PREDICTIVE_TABLE = build_predictive_table()


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.position = 0
        self.errors = []
        self.recovering = False
        self.poisoned_names = set()

    def production(self, nonterminal):
        return PREDICTIVE_TABLE.get(nonterminal, {}).get(self.current()["type"])

    def current(self):
        return self.tokens[self.position]

    def check(self, token_type):
        return self.current()["type"] == token_type

    def advance(self):
        token = self.current()
        if token["type"] != "EOF":
            self.position += 1
        return token

    def synchronize(self):
        invalid_line = self.current()["line"] if self.check("INVALID") else None
        while not self.check("EOF"):
            if (
                invalid_line is not None
                and self.current()["line"] > invalid_line
                and self.current()["type"] in SYNCHRONIZATION_STARTERS
            ):
                return

            if self.check("SEMICOLON"):
                self.advance()
                return

            if self.check("RBRACE") or self.check("END"):
                return

            if self.current()["type"] in SYNCHRONIZATION_STARTERS:
                return

            self.advance()

    def expect(self, token_type):
        token = self.current()

        if token["type"] != token_type:
            insertion_follow = {
                "SEMICOLON": STATEMENT_STARTERS | {"RBRACE", "END"},
                "RPAREN": {"LBRACE"},
                "RBRACE": {"END", "EOF"},
                "END": {"EOF"},
                "START": set(STATEMENT_STARTERS) | {"END", "EOF"},
            }
            if self.recovering and token["type"] in insertion_follow.get(token_type, set()):
                display = token["value"] or "end of file"
                self.errors.append(
                    f"Line {token['line']}: inserted missing {token_type}; found {display}"
                )
                return {"type": token_type, "value": "", "line": token["line"], "synthetic": True}
            raise ParserError(
                f"Line {token['line']}: expected {token_type}, "
                f"found {token['value'] or 'EOF'}"
            )

        return self.advance()

    def parse(self):
        return self._parse_program(recovering=False)

    def parse_recovering(self):
        """Return a partial AST and syntax diagnostics, recovering around bad statements."""
        self.recovering = True
        ast = self._parse_program(recovering=True)
        ast["poisoned_names"] = sorted(self.poisoned_names)
        return ast, self.errors

    def _parse_program(self, recovering):
        self.expect("START")
        statements = self.parse_statement_list()

        try:
            self.expect("END")
            self.expect("EOF")
        except ParserError as error:
            self.errors.append(str(error))

        if self.errors and not recovering:
            raise ParserError("\n".join(self.errors))

        return {
            "type": "PROGRAM",
            "statements": statements
        }

    def parse_statement_list(self):
        statements = []

        while self.production("StmtList") == ("Stmt", "StmtList") or self.check("INVALID"):
            if self.check("INVALID"):
                self.remember_poisoned_name()
                self.synchronize()
                continue
            try:
                statement = self.parse_statement()
                statements.append(statement)

            except ParserError as error:
                if self.check("INVALID"):
                    self.remember_poisoned_name()
                else:
                    self.errors.append(str(error))
                self.synchronize()

        return statements

    def remember_poisoned_name(self):
        """Remember a likely declaration/assignment target before an INVALID token."""
        start = self.position - 1
        while start >= 0 and self.tokens[start]["type"] not in {
            "SEMICOLON", "LBRACE", "RBRACE", "START", "END"
        }:
            start -= 1
        prefix = self.tokens[start + 1:self.position]
        if prefix and prefix[0]["type"] in {"TYPE_INT", "TYPE_FLOAT", "TYPE_STRING", "TYPE_BOOL"}:
            if len(prefix) > 1 and prefix[1]["type"] == "IDENTIFIER":
                self.poisoned_names.add(prefix[1]["value"])
        elif prefix and prefix[0]["type"] == "IDENTIFIER":
            self.poisoned_names.add(prefix[0]["value"])

    def parse_statement(self):
        production = self.production("Stmt")
        if production == ("Decl",):
            return self.parse_declaration()

        if production == ("Assign",):
            return self.parse_assignment()

        if production == ("Print",):
            return self.parse_print()

        if production == ("IfStmt",):
            return self.parse_if()

        if production == ("WhileStmt",):
            return self.parse_while()

        if production == ("Block",):
            return self.parse_block()

        token = self.current()
        raise ParserError(
            f"Line {token['line']}: unexpected token {token['value'] or 'EOF'}"
        )

    def parse_declaration(self):
        type_token = self.advance()
        name_token = self.expect("IDENTIFIER")

        value = None

        if self.production("InitOpt") == ("ASSIGN", "Expr"):
            self.advance()
            value = self.parse_expression()

        self.expect("SEMICOLON")

        return {
            "type": "DECLARATION",
            "data_type": type_token["value"],
            "name": name_token["value"],
            "value": value,
            "line": type_token["line"]
        }

    def parse_assignment(self):
        name_token = self.expect("IDENTIFIER")
        self.expect("ASSIGN")
        value = self.parse_expression()
        self.expect("SEMICOLON")

        return {
            "type": "ASSIGNMENT",
            "name": name_token["value"],
            "value": value,
            "line": name_token["line"]
        }

    def parse_print(self):
        print_token = self.expect("PRINT")
        self.expect("LPAREN")
        value = self.parse_expression()
        self.expect("RPAREN")
        self.expect("SEMICOLON")

        return {
            "type": "PRINT",
            "value": value,
            "line": print_token["line"]
        }

    def parse_if(self):
        if_token = self.expect("IF")
        self.expect("LPAREN")
        condition = self.parse_expression()
        self.expect("RPAREN")

        then_block = self.parse_block()
        else_block = None

        if self.production("ElseOpt") == ("ELSE", "Block"):
            self.advance()
            else_block = self.parse_block()

        return {
            "type": "IF",
            "condition": condition,
            "then_block": then_block,
            "else_block": else_block,
            "line": if_token["line"]
        }

    def parse_while(self):
        while_token = self.expect("WHILE")
        self.expect("LPAREN")
        condition = self.parse_expression()
        self.expect("RPAREN")
        body = self.parse_block()

        return {
            "type": "WHILE",
            "condition": condition,
            "body": body,
            "line": while_token["line"]
        }

    def parse_block(self):
        brace_token = self.expect("LBRACE")
        statements = self.parse_statement_list()
        self.expect("RBRACE")

        return {
            "type": "BLOCK",
            "statements": statements,
            "line": brace_token["line"]
        }

    def make_binary(self, operator_token, left, right):
        return {
            "type": "BINARY",
            "operator": operator_token["value"],
            "left": left,
            "right": right,
            "line": operator_token["line"]
        }

    def parse_expression(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()

        while self.production("OrTail") == ("OR", "AndExpr", "OrTail"):
            operator = self.advance()
            right = self.parse_and()
            left = self.make_binary(operator, left, right)

        return left

    def parse_and(self):
        left = self.parse_equality()

        while self.production("AndTail") == ("AND", "EqExpr", "AndTail"):
            operator = self.advance()
            right = self.parse_equality()
            left = self.make_binary(operator, left, right)

        return left

    def parse_equality(self):
        left = self.parse_relational()

        if self.production("EqTail") in {("EQ", "RelExpr"), ("NE", "RelExpr")}:
            operator = self.advance()
            right = self.parse_relational()
            left = self.make_binary(operator, left, right)

        return left

    def parse_relational(self):
        left = self.parse_additive()

        if self.production("RelTail") in {
            ("LT", "AddExpr"), ("GT", "AddExpr"), ("LE", "AddExpr"), ("GE", "AddExpr")
        }:
            operator = self.advance()
            right = self.parse_additive()
            left = self.make_binary(operator, left, right)

        return left

    def parse_additive(self):
        left = self.parse_multiplicative()

        while self.production("AddTail") in {
            ("PLUS", "MulExpr", "AddTail"), ("MINUS", "MulExpr", "AddTail")
        }:
            operator = self.advance()
            right = self.parse_multiplicative()
            left = self.make_binary(operator, left, right)

        return left

    def parse_multiplicative(self):
        left = self.parse_unary()

        while self.production("MulTail") in {
            ("STAR", "UnaryExpr", "MulTail"), ("SLASH", "UnaryExpr", "MulTail"),
            ("MOD", "UnaryExpr", "MulTail")
        }:
            operator = self.advance()
            right = self.parse_unary()
            left = self.make_binary(operator, left, right)

        return left

    def parse_unary(self):
        if self.production("UnaryExpr") in {("NOT", "UnaryExpr"), ("MINUS", "UnaryExpr")}:
            operator = self.advance()
            operand = self.parse_unary()

            return {
                "type": "UNARY",
                "operator": operator["value"],
                "operand": operand,
                "line": operator["line"]
            }

        return self.parse_primary()

    def parse_primary(self):
        token = self.current()

        primary_production = self.production("Primary")
        if primary_production and len(primary_production) == 1 and primary_production[0] != "LPAREN":
            self.advance()

            return {
                "type": "LITERAL" if token["type"] != "IDENTIFIER"
                        else "IDENTIFIER",
                "value": token["value"],
                "line": token["line"]
            }

        if primary_production == ("LPAREN", "Expr", "RPAREN"):
            self.advance()
            expression = self.parse_expression()
            self.expect("RPAREN")
            return expression

        raise ParserError(
            f"Line {token['line']}: expected an expression, "
            f"found {token['value'] or 'EOF'}"
        )


def parse(tokens):
    """Convenience entry point used by the Streamlit interface."""
    return Parser(tokens).parse()
