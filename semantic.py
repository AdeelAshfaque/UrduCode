
ERROR_TYPE = "<error>"


class SemanticAnalyzer:
    def __init__(self):
        self.symbol_table = {}
        self.errors = []
        self.poisoned_names = set()

    def analyze(self, ast):
        self.symbol_table = {}
        self.errors = []
        self.poisoned_names = set(ast.get("poisoned_names", []))

        for statement in ast["statements"]:
            self.check_statement(statement)

        return self.errors

    def add_error(self, message, node=None):
        if node is not None and node.get("line") is not None:
            message = f"Line {node['line']}: {message}"

        self.errors.append(message)

    def compatible(self, expected, actual):
        if expected == ERROR_TYPE or actual == ERROR_TYPE:
            return True
        if expected == actual:
            return True

        if expected == "float" and actual == "int":
            return True

        return False

    def check_statement(self, node):
        node_type = node["type"]

        if node_type == "DECLARATION":
            name = node["name"]
            data_type = node["data_type"]
            already_declared = name in self.symbol_table

            if already_declared:
                self.add_error(
                    f"Variable '{name}' is already declared",
                    node
                )

            if node["value"] is not None:
                actual_type = self.check_expression(node["value"])

                if actual_type and not self.compatible(data_type, actual_type):
                    self.add_error(
                        f"Cannot assign {actual_type} to {data_type} variable '{name}'",
                        node
                    )

            if not already_declared:
                self.symbol_table[name] = data_type

        elif node_type == "ASSIGNMENT":
            name = node["name"]
            actual_type = self.check_expression(node["value"])

            if name not in self.symbol_table:
                if name not in self.poisoned_names:
                    self.add_error(
                        f"Variable '{name}' is not declared",
                        node
                    )
            elif actual_type and not self.compatible(
                self.symbol_table[name], actual_type
            ):
                self.add_error(
                    f"Cannot assign {actual_type} to {self.symbol_table[name]} variable '{name}'",
                    node
                )

        elif node_type == "PRINT":
            self.check_expression(node["value"])

        elif node_type == "BLOCK":
            for statement in node["statements"]:
                self.check_statement(statement)

        elif node_type == "IF":
            condition_type = self.check_expression(node["condition"])

            if condition_type not in {None, ERROR_TYPE, "bool"}:
                self.add_error(
                    "IF condition must be bool",
                    node["condition"]
                )

            self.check_statement(node["then_block"])

            if node["else_block"] is not None:
                self.check_statement(node["else_block"])

        elif node_type == "WHILE":
            condition_type = self.check_expression(node["condition"])

            if condition_type not in {None, ERROR_TYPE, "bool"}:
                self.add_error(
                    "WHILE condition must be bool",
                    node["condition"]
                )

            self.check_statement(node["body"])

    def check_expression(self, node):
        node_type = node["type"]

        if node_type == "IDENTIFIER":
            name = node["value"]

            if name not in self.symbol_table:
                if name in self.poisoned_names:
                    return ERROR_TYPE
                self.add_error(
                    f"Variable '{name}' is not declared",
                    node
                )
                return ERROR_TYPE

            return self.symbol_table[name]

        if node_type == "LITERAL":
            value = node["value"]

            if value.startswith('"'):
                return "string"

            if value in {"sach", "jhoot"}:
                return "bool"

            if "." in value:
                return "float"

            return "int"

        if node_type == "UNARY":
            operand_type = self.check_expression(node["operand"])

            if operand_type == ERROR_TYPE:
                return ERROR_TYPE

            if node["operator"] == "!":
                if operand_type and operand_type != "bool":
                    self.add_error("NOT operator requires bool", node)
                    return ERROR_TYPE
                return "bool"

            if operand_type and operand_type not in {"int", "float"}:
                self.add_error("Unary minus requires a numeric value", node)
                return ERROR_TYPE

            return operand_type

        if node_type == "BINARY":
            left_type = self.check_expression(node["left"])
            right_type = self.check_expression(node["right"])
            operator = node["operator"]

            if left_type in {None, ERROR_TYPE} or right_type in {None, ERROR_TYPE}:
                return ERROR_TYPE

            if operator in {"+", "-", "*", "/", "%"}:
                if left_type not in {"int", "float"} or right_type not in {"int", "float"}:
                    self.add_error(
                        f"Operator '{operator}' requires numeric values",
                        node
                    )
                    return ERROR_TYPE

                if operator == "%":
                    if left_type != "int" or right_type != "int":
                        self.add_error(
                            "Operator '%' requires integer operands",
                            node
                        )
                        return ERROR_TYPE

                    return "int"

                if "float" in {left_type, right_type}:
                    return "float"

                return "int"

            if operator in {"<", ">", "<=", ">="}:
                if left_type not in {"int", "float"} or right_type not in {"int", "float"}:
                    self.add_error(
                        f"Operator '{operator}' requires numeric values",
                        node
                    )
                    return ERROR_TYPE
                return "bool"

            if operator in {"==", "!="}:
                if not self.compatible(left_type, right_type) and not self.compatible(right_type, left_type):
                    self.add_error(
                        f"Cannot compare {left_type} with {right_type}",
                        node
                    )
                    return ERROR_TYPE
                return "bool"

            if operator in {"&&", "||"}:
                if left_type != "bool" or right_type != "bool":
                    self.add_error(
                        f"Operator '{operator}' requires bool values",
                        node
                    )
                    return ERROR_TYPE
                return "bool"

        return None


def analyze(ast):
    """Return the symbol table and semantic diagnostics for an AST."""
    analyzer = SemanticAnalyzer()
    errors = analyzer.analyze(ast)
    return analyzer.symbol_table, errors
