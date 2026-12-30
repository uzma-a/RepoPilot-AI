"""Syntax-only extraction. Names are NOT resolved here; that is the graph phase."""
from dataclasses import dataclass
import tree_sitter_javascript as tsjs
import tree_sitter_python as tspy
import tree_sitter_typescript as tsts
from tree_sitter import Language, Node, Parser

PY = Language(tspy.language())
JS = Language(tsjs.language())
TS = Language(tsts.language_typescript())
TSX = Language(tsts.language_tsx())
GRAMMARS = {"py": PY, "js": JS, "jsx": JS, "mjs": JS, "cjs": JS, "ts": TS, "tsx": TSX}

FUNCTIONS = {"function_definition", "function_declaration", "generator_function_declaration", "method_definition"}
CLASSES = {"class_definition", "class_declaration", "abstract_class_declaration"}
TYPES = {"interface_declaration": "interface", "type_alias_declaration": "type", "enum_declaration": "enum"}
FUNCTION_VALUES = {"arrow_function", "function_expression", "generator_function"}


@dataclass(frozen=True)
class Symbol:
    kind: str
    name: str
    qualified_name: str
    signature: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class Reference:
    type: str  # import | call | extends
    target: str
    source: str  # enclosing qualified name, "" at module level
    line: int


def text(node: Node) -> str:
    return node.text.decode("utf-8", "replace")


def define(node: Node) -> tuple[str, Node] | None:
    """Return (kind, body-owning node) if this node declares a symbol."""
    if node.type in FUNCTIONS:
        return "function", node
    if node.type in CLASSES:
        return "class", node
    if node.type in TYPES:
        return TYPES[node.type], node
    if node.type in {"variable_declarator", "public_field_definition", "field_definition"}:
        value = node.child_by_field_name("value")
        if value and value.type in FUNCTION_VALUES:
            return "function", value
    return None


def references(node: Node, source: str) -> list[Reference]:
    line, found = node.start_point.row + 1, []
    if node.type in {"import_statement", "import_from_statement"}:
        found.append(("import", " ".join(text(node).split())))
    elif node.type == "export_statement" and node.child_by_field_name("source"):
        found.append(("import", " ".join(text(node).split())))
    elif node.type in {"call", "call_expression"}:
        function = text(node.child_by_field_name("function"))
        found.append(("call", function))
        arguments = node.child_by_field_name("arguments")
        if function == "Depends" and arguments and arguments.named_children:
            found.append(("depends", text(arguments.named_children[0])))
    elif node.type in {"typed_parameter", "typed_default_parameter"}:
        found.append(("annotation", text(node.child_by_field_name("type"))))
    elif node.type == "new_expression":
        found.append(("call", text(node.child_by_field_name("constructor"))))
    elif node.type in {"jsx_opening_element", "jsx_self_closing_element"}:
        name = node.child_by_field_name("name")
        if name and text(name)[0].isupper():  # a component, not an HTML tag
            found.append(("call", text(name)))
    elif node.type == "class_definition" and (bases := node.child_by_field_name("superclasses")):
        found += [("extends", text(b)) for b in bases.named_children if b.type != "keyword_argument"]
    elif node.type == "class_heritage":
        for child in node.named_children:
            if child.type == "extends_clause":
                found.append(("extends", text(child.child_by_field_name("value"))))
            elif child.type != "implements_clause":
                found.append(("extends", text(child)))
    return [Reference(kind, target[:300], source, line) for kind, target in found]


def parse(path: str, content: str) -> tuple[list[Symbol], list[Reference], bool]:
    """Returns symbols, references and whether the file had syntax errors."""
    tree = Parser(GRAMMARS[path.rsplit(".", 1)[-1].lower()]).parse(content.encode())
    symbols, refs = [], []
    stack = [(tree.root_node, "", False)]  # iterative: untrusted files can nest deeply
    while stack:
        node, scope, in_class = stack.pop()
        inner, inner_class = scope, in_class
        if found := define(node):
            kind, owner = found
            name = text(node.child_by_field_name("name") or node.child_by_field_name("property") or node)[:200]
            inner = f"{scope}.{name}" if scope else name
            inner_class = kind == "class"
            if kind == "function" and in_class:
                kind = "method"
            outer = node
            while outer.parent and outer.parent.type in {"decorated_definition", "export_statement",
                                                         "lexical_declaration", "variable_declaration"}:
                outer = outer.parent
            body = owner.child_by_field_name("body")
            head = node.text[: body.start_byte - node.start_byte] if body else node.text.split(b"\n")[0]
            symbols.append(Symbol(kind, name, inner, " ".join(head.decode("utf-8", "replace").split())[:300],
                                  outer.start_point.row + 1, outer.end_point.row + 1))
        elif node.type == "decorated_definition":  # decorators belong to what they decorate
            name = text(node.child_by_field_name("definition").child_by_field_name("name"))
            for child in node.named_children:
                if child.type == "decorator":
                    stack.append((child, f"{scope}.{name}" if scope else name, in_class))
            stack.append((node.child_by_field_name("definition"), scope, in_class))
            continue
        elif node.type == "assignment" and not scope and b"Depends(" in node.text:
            inner = text(node.child_by_field_name("left"))  # a dependency alias, not a symbol
        refs += references(node, inner)
        stack += [(c, inner, inner_class) for c in reversed(node.named_children)]
    return symbols, refs, tree.root_node.has_error
