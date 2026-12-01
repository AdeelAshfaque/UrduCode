
class TACGenerator:
    def __init__(self):
        self.instructions = []
        self.temp_count = 0
        self.label_count = 0
        self.reserved_names = set()
        self.generated_names = set()
        self.symbol_types = {}

    def new_temp(self):
        while True:
            self.temp_count += 1
            name = f"$t{self.temp_count}"

            if name not in self.reserved_names and name not in self.generated_names:
                self.generated_names.add(name)
                return name

    def new_label(self):
        while True:
            self.label_count += 1
            name = f"$L{self.label_count}"

            if name not in self.reserved_names and name not in self.generated_names:
                self.generated_names.add(name)
                return name

    def collect_names(self, node):
        node_type = node["type"]

        if node_type in {"LITERAL", "IDENTIFIER"}:
            if node_type == "IDENTIFIER":
                self.reserved_names.add(node["value"])
            return

        if node_type == "UNARY":
            self.collect_names(node["operand"])
            return

        if node_type == "BINARY":
            self.collect_names(node["left"])
            self.collect_names(node["right"])
            return

    def collect_statement_names(self, node):
        node_type = node["type"]

        if node_type == "DECLARATION":
            self.reserved_names.add(node["name"])
            self.symbol_types.setdefault(node["name"], node["data_type"])

            if node["value"] is not None:
                self.collect_names(node["value"])

        elif node_type == "ASSIGNMENT":
            self.reserved_names.add(node["name"])
            self.collect_names(node["value"])

        elif node_type == "PRINT":
            self.collect_names(node["value"])

        elif node_type == "BLOCK":
            for statement in node["statements"]:
                self.collect_statement_names(statement)

        elif node_type == "IF":
            self.collect_names(node["condition"])
            self.collect_statement_names(node["then_block"])

            if node["else_block"] is not None:
                self.collect_statement_names(node["else_block"])

        elif node_type == "WHILE":
            self.collect_names(node["condition"])
            self.collect_statement_names(node["body"])

    def emit(self, instruction):
        self.instructions.append(instruction)

    def generate(self, ast):
        self.instructions = []
        self.temp_count = 0
        self.label_count = 0
        self.reserved_names = set()
        self.generated_names = set()
        self.symbol_types = {}

        for statement in ast["statements"]:
            self.collect_statement_names(statement)

        for statement in ast["statements"]:
            self.generate_statement(statement)

        return self.instructions

    def expression_type(self, node):
        kind = node["type"]
        if kind == "IDENTIFIER":
            return self.symbol_types.get(node["value"])
        if kind == "LITERAL":
            value = node["value"]
            if value.startswith('"'):
                return "string"
            if value in {"sach", "jhoot"}:
                return "bool"
            return "float" if "." in value else "int"
        if kind == "UNARY":
            return "bool" if node["operator"] == "!" else self.expression_type(node["operand"])
        if kind == "BINARY":
            operator = node["operator"]
            left, right = self.expression_type(node["left"]), self.expression_type(node["right"])
            if operator in {"+", "-", "*", "/"}:
                return "float" if "float" in {left, right} else "int"
            if operator == "%":
                return "int"
            return "bool"
        return None

    def convert_if_needed(self, value, expression, target_type):
        if target_type == "float" and self.expression_type(expression) == "int":
            temp = self.new_temp()
            self.emit(f"{temp} = (float) {value}")
            return temp
        return value

    def generate_expression(self, node):
        node_type = node["type"]

        if node_type in {"LITERAL", "IDENTIFIER"}:
            return node["value"]

        if node_type == "UNARY":
            operand = self.generate_expression(node["operand"])
            temp = self.new_temp()
            self.emit(f"{temp} = {node['operator']}{operand}")
            return temp

        if node_type == "BINARY":
            left = self.generate_expression(node["left"])
            right = self.generate_expression(node["right"])
            left_type = self.expression_type(node["left"])
            right_type = self.expression_type(node["right"])
            operator = node["operator"]
            numeric_comparison = operator in {"<", ">", "<=", ">=", "==", "!="}
            numeric_operation = operator in {"+", "-", "*", "/"}
            if (numeric_operation or numeric_comparison) and left_type == "int" and right_type == "float":
                left = self.convert_if_needed(left, node["left"], "float")
            elif (numeric_operation or numeric_comparison) and left_type == "float" and right_type == "int":
                right = self.convert_if_needed(right, node["right"], "float")
            temp = self.new_temp()

            self.emit(
                f"{temp} = {left} {node['operator']} {right}"
            )

            return temp

        raise ValueError(f"Unsupported expression: {node_type}")

    def generate_statement(self, node):
        node_type = node["type"]

        if node_type == "DECLARATION":
            if node["value"] is not None:
                value = self.generate_expression(node["value"])
                value = self.convert_if_needed(value, node["value"], node["data_type"])
                self.emit(f"{node['name']} = {value}")

        elif node_type == "ASSIGNMENT":
            value = self.generate_expression(node["value"])
            value = self.convert_if_needed(value, node["value"], self.symbol_types.get(node["name"]))
            self.emit(f"{node['name']} = {value}")

        elif node_type == "PRINT":
            value = self.generate_expression(node["value"])
            self.emit(f"print {value}")

        elif node_type == "BLOCK":
            for statement in node["statements"]:
                self.generate_statement(statement)

        elif node_type == "IF":
            condition = self.generate_expression(node["condition"])
            else_label = self.new_label()

            if node["else_block"] is not None:
                end_label = self.new_label()

                self.emit(f"ifFalse {condition} goto {else_label}")

                self.generate_statement(node["then_block"])

                self.emit(f"goto {end_label}")
                self.emit(f"{else_label}:")

                self.generate_statement(node["else_block"])

                self.emit(f"{end_label}:")
            else:
                self.emit(f"ifFalse {condition} goto {else_label}")

                self.generate_statement(node["then_block"])

                self.emit(f"{else_label}:")

        elif node_type == "WHILE":
            start_label = self.new_label()
            end_label = self.new_label()

            self.emit(f"{start_label}:")

            condition = self.generate_expression(node["condition"])

            self.emit(f"ifFalse {condition} goto {end_label}")

            self.generate_statement(node["body"])

            self.emit(f"goto {start_label}")
            self.emit(f"{end_label}:")

        else:
            raise ValueError(f"Unsupported statement: {node_type}")


def generate(ast):
    """Convenience entry point used by the Streamlit interface."""
    return TACGenerator().generate(ast)
