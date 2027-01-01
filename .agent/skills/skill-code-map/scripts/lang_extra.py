"""Rust, PHP, C#, TypeScript, JavaScript, Ruby, C++ and Kotlin for the code map.

Java, Go, Python and Terraform have their own richer extractors in graph_builder.py. This module covers the rest at one
level: a node per file, class and function, plus `defines`, `imports` and `inherits` edges. Call sites are not tracked.

An edge exists only when the target is in the repository and there is exactly one candidate. Anything else is left out
rather than guessed: outside libraries, a base class name defined in two places, a namespace spread over several files.
"""

import posixpath
import re
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple


class Lang(NamedTuple):
    grammar: str
    prefix: str  # node ids look like `rs:src/main.rs#Quote.total`
    name: str
    types: Tuple[str, ...]
    functions: Tuple[str, ...]


_JS_FUNCS = ("function_declaration", "generator_function_declaration", "method_definition")
_JS_TYPES = ("class_declaration", "abstract_class_declaration", "interface_declaration", "enum_declaration")
_CPP = Lang("cpp", "cpp", "cpp", ("class_specifier", "struct_specifier"), ("function_definition",))
_TS = Lang("typescript", "ts", "typescript", _JS_TYPES + ("type_alias_declaration",), _JS_FUNCS)
_JS = Lang("javascript", "js", "javascript", _JS_TYPES, _JS_FUNCS)
_CS_TYPES = tuple(f"{k}_declaration" for k in ("class", "interface", "struct", "record", "enum"))
_PHP_TYPES = tuple(f"{k}_declaration" for k in ("class", "interface", "trait", "enum"))

LANGS: Dict[str, Lang] = {
    ".rs": Lang("rust", "rs", "rust", ("struct_item", "enum_item", "trait_item"), ("function_item",)),
    ".php": Lang("php", "php", "php", _PHP_TYPES, ("function_definition", "method_declaration")),
    ".cs": Lang("c_sharp", "cs", "csharp", _CS_TYPES, ("method_declaration", "constructor_declaration")),
    ".ts": _TS,
    ".tsx": _TS._replace(grammar="tsx"),
    ".js": _JS,
    ".jsx": _JS,
    ".mjs": _JS,
    ".cjs": _JS,
    ".rb": Lang("ruby", "rb", "ruby", ("class", "module"), ("method", "singleton_method")),
    ".cpp": _CPP,
    ".cc": _CPP,
    ".cxx": _CPP,
    ".h": _CPP,
    ".hpp": _CPP,
    ".kt": Lang("kotlin", "kt", "kotlin", ("class_declaration", "object_declaration"), ("function_declaration",)),
}
GRAMMARS = tuple(sorted({lang.grammar for lang in LANGS.values()}))
_JS_NAMES = ("javascript", "typescript")
_NAME_TYPES = ("type_identifier", "simple_identifier", "identifier", "constant", "name")


class Unit(NamedTuple):
    package: str
    types: List[Tuple[str, int]]
    functions: List[Tuple[str, int]]
    bases: List[Tuple[str, str]]  # (type, base as written)
    imports: List[Tuple[str, str, List[Tuple[str, str]]]]  # (kind, target, [(name there, name here)])


def language(path_name: str) -> Optional[Lang]:
    """Type stubs and minified bundles are output, not source."""
    name = path_name.lower()
    if name.endswith((".d.ts", ".min.js")):
        return None
    return LANGS.get("." + name.rsplit(".", 1)[-1])


def _txt(node: Any, src: bytes) -> str:
    return src[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")


def _name(lang: Lang, node: Any, src: bytes) -> Tuple[str, int]:
    """The name and the line it is on, which is below any attributes or annotations."""
    if lang is _CPP and node.type == "function_definition":
        named = _cpp_name(node)
    else:
        named = node.child_by_field_name("name")
        if named is None:  # Kotlin's grammar has no field names
            named = next((c for c in node.children if c.type in _NAME_TYPES), None)
    return (_txt(named, src).replace("::", "."), named.start_point[0] + 1) if named is not None else ("", 0)


def _cpp_name(node: Any) -> Any:
    """`Status Cur::Convert(int a)` names the function two levels down, inside its declarator."""
    while node is not None and node.type != "function_declarator":
        node = node.child_by_field_name("declarator")
    return node.child_by_field_name("declarator") if node is not None else None


def _bases(node: Any, src: bytes) -> List[str]:
    """Names after `extends`, `implements`, `:` or `<`, without type arguments or constructor arguments."""
    out = []
    clauses = ("base_clause", "class_interface_clause", "base_list", "superclass", "base_class_clause")
    for c in node.children:
        if c.type in clauses + ("class_heritage", "delegation_specifier", "extends_type_clause"):
            text = re.sub(r"<[^<>]*>|\([^()]*\)", "", _txt(c, src).lstrip("<"))
            text = re.sub(r"\b(extends|implements|public|private|protected|virtual)\b", ",", text)
            out += [p.strip(" :<>{}\n") for p in text.split(",")]
    return [b for b in out if re.fullmatch(r"[\w.:\\]+", b)]


def extract(lang: Lang, root: Any, src: bytes) -> Unit:
    unit = Unit(_package(lang, root, src), [], [], [], [])
    # (node, enclosing type or object, whether a function body encloses it)
    stack: List[Tuple[Any, str, bool]] = [(root, "", False)]
    while stack:
        n, owner, inside = stack.pop()
        found = _import(lang, n, src)
        if found:
            unit.imports.append(found)
        if n.type in lang.types and (n.child_by_field_name("body") is not None or lang is not _CPP):
            name, line = _name(lang, n, src)
            if name:
                unit.types.append((name, line))
                unit.bases.extend((name, b) for b in _bases(n, src))
                owner, inside = name, False
        elif n.type == "impl_item":  # Rust: `impl Trait for Type`
            kind, trait = n.child_by_field_name("type"), n.child_by_field_name("trait")
            owner = re.sub(r"<.*", "", _txt(kind, src)) if kind is not None else owner
            if trait is not None:
                unit.bases.append((owner, re.sub(r"<.*", "", _txt(trait, src))))
        elif n.type in lang.functions:
            name, line = _name(lang, n, src)
            method = n.type == "method_definition"  # also a function in an object literal: `const Api = { get() {} }`
            if name and (not inside or (method and owner)):
                unit.functions.append((f"{owner}.{name}" if owner and "." not in name else name, line))
            inside = True
        elif lang.name in _JS_NAMES and n.type in ("variable_declarator", "assignment_expression") and not inside:
            left = n.child_by_field_name("name") or n.child_by_field_name("left")
            value = n.child_by_field_name("value") or n.child_by_field_name("right")
            name = _txt(left, src) if left is not None else ""
            if re.fullmatch(r"\w+|(module\.)?exports\.\w+", name):
                owner = name.rsplit(".", 1)[-1]
                if value is not None and value.type in ("arrow_function", "function", "function_expression"):
                    unit.functions.append((owner, left.start_point[0] + 1))
                    inside = True
        stack.extend((c, owner, inside) for c in reversed(n.children))
    return unit


def _package(lang: Lang, root: Any, src: bytes) -> str:
    kinds = ("namespace_definition", "namespace_declaration", "file_scoped_namespace_declaration", "package_header")
    if lang.name not in ("php", "csharp", "kotlin"):
        return ""
    found = [n for n in root.children if n.type in kinds]
    if len(found) != 1:  # several namespaces in one file: do not claim any one of them
        return ""
    m = re.match(r"(?:namespace|package)\s+([\w.\\]+)", _txt(found[0], src))
    return m.group(1).replace("\\", ".") if m else ""


def _import(lang: Lang, n: Any, src: bytes) -> Optional[Tuple[str, str, List[Tuple[str, str]]]]:
    if lang.name in _JS_NAMES:
        return _js_import(n, src)
    text = _txt(n, src) if n.type in _IMPORTS.get(lang.name, {}) else ""
    if not text:
        return None
    kind, pattern = _IMPORTS[lang.name][n.type]
    m = re.match(pattern, text, re.S)
    if not m:
        return None
    target = m.group(1).replace("\\", ".").strip(".")
    alias = m.group(2) if m.lastindex and m.lastindex > 1 else None
    last = re.split(r"[.:]+", target)[-1]
    return kind, target, [(last, alias or last)]


_IMPORTS: Dict[str, Dict[str, Tuple[str, str]]] = {
    "rust": {
        "mod_item": ("mod", r"(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;$"),
        "use_declaration": ("use", r".*?use\s+([\w:]+)"),
    },
    "php": {"namespace_use_clause": ("name", r"([\w\\]+)(?:\s+as\s+(\w+))?$")},
    "csharp": {"using_directive": ("namespace", r"(?:global\s+)?using\s+([\w.]+)\s*;$")},
    "ruby": {"call": ("path", r"""require_relative[\s(]+["']([^"'#]+)["']""")},
    "cpp": {"preproc_include": ("path", r'#\s*include\s+"([^"]+)"')},
    "kotlin": {"import_header": ("name", r"import\s+([\w.]+)(?:\s+as\s+(\w+))?\s*$")},
}


def _js_import(n: Any, src: bytes) -> Optional[Tuple[str, str, List[Tuple[str, str]]]]:
    if n.type in ("import_statement", "export_statement"):
        source = n.child_by_field_name("source")
        if source is None:
            return None
        clause = _txt(n, src)[: source.start_byte - n.start_byte]
        names = [(a, b or a) for a, b in re.findall(r"(\w+)(?:\s+as\s+(\w+))?\s*(?=[,}])", clause)]
        default = re.match(r"import\s+(?:type\s+)?(\w+)\s*(?:,|from)", clause)
        return "path", _txt(source, src).strip("'\"`"), names + ([("default", default.group(1))] if default else [])
    if n.type == "call_expression":
        m = re.fullmatch(r"""(?:require|import)\(\s*["']([^"']+)["']\s*\)""", _txt(n, src))
        return ("path", m.group(1), []) if m else None
    return None


# ---- linking: turn what a file wrote into another file in the repository ----


def _path_target(rel: str, want: str, files: Dict[str, Any], lang: Lang) -> Optional[str]:
    if lang.name in _JS_NAMES and not want.startswith("."):
        return None  # a package name, not a file
    base = posixpath.normpath(posixpath.join(posixpath.dirname(rel), want))
    ends = {"ruby": (".rb",), "cpp": ()}.get(lang.name, (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"))
    tries = [base, *(base + e for e in ends)]
    if lang.name in _JS_NAMES:
        tries += [f"{base}/index{e}" for e in ends] + [re.sub(r"\.js$", ".ts", base)]
    return next((t for t in tries if t in files), None)


def _rust_target(rel: str, want: str, files: Dict[str, Any]) -> Optional[str]:
    """Follow `mod x;` and `use crate::x::Y` to a file, dropping trailing item names until one matches."""
    here, stem = posixpath.dirname(rel), posixpath.basename(rel)[:-3]
    inside = here if stem in ("main", "lib", "mod") else posixpath.join(here, stem)
    parts = want.split("::")
    if parts[0] == "crate":
        start = here
        while not any(posixpath.join(start, f) in files for f in ("main.rs", "lib.rs")):
            if not start:
                return None
            start = posixpath.dirname(start)
    elif parts[0] in ("self", "super"):
        start = inside if parts[0] == "self" else posixpath.dirname(inside)
    else:
        start, parts = inside, ["", *parts]
    for end in range(len(parts), 1, -1):
        base = posixpath.join(start, *parts[1:end])
        hit = next((t for t in (f"{base}.rs", f"{base}/mod.rs") if t in files), None)
        if hit:
            return hit
    return None


def _only(items: List[Any]) -> Optional[Any]:
    return items[0] if len(items) == 1 else None


def build(
    files: Dict[str, Tuple[Lang, Unit, bool]], nodes: Dict[str, Any], add_edge: Callable[[str, str, str, str], None]
) -> None:
    """`files` maps a repository path to (language, what extract() found, whether the file had syntax errors)."""
    ids = {rel: f"{lang.prefix}:{rel}" for rel, (lang, _, _) in files.items()}
    by_name: Dict[Tuple[str, str], List[str]] = {}  # (language, `package.Type`) -> files
    by_package: Dict[Tuple[str, str], List[str]] = {}
    for rel, (lang, unit, partial) in files.items():
        nodes[ids[rel]] = {"file": rel, "line": 1, "type": f"{lang.name}-module", "package": unit.package}
        if partial:
            nodes[ids[rel]]["partial"] = True  # syntax the grammar does not know: some symbols may be missing
        if unit.package:
            by_package.setdefault((lang.name, unit.package), []).append(rel)
        for kind, found in (("type", unit.types), ("function", unit.functions)):
            for name, line in found:
                nid = f"{ids[rel]}#{name}"
                if nid not in nodes:  # overloads share one node, at the first
                    nodes[nid] = {"file": rel, "line": line, "type": f"{lang.name}-{kind}", "package": ids[rel]}
                    add_edge(ids[rel], nid, "defines", rel)
        for name in {t for t, _ in unit.types}:
            by_name.setdefault((lang.name, f"{unit.package}.{name}".lstrip(".")), []).append(rel)

    for rel, (lang, unit, _) in files.items():
        local: Dict[str, Tuple[str, str]] = {}  # name used here -> (file, name there)
        reached: List[str] = []
        for kind, want, names in unit.imports:
            if kind == "path":
                target = _path_target(rel, want, files, lang)
            elif kind in ("mod", "use"):
                target = _rust_target(rel, want, files)
            elif kind == "namespace":
                target = _only(by_package.get((lang.name, want), []))
            else:
                target = _only(by_name.get((lang.name, want), []))
            if target and target != rel:
                add_edge(ids[rel], ids[target], "imports", rel)
                reached.append(target)
                local.update({here: (target, there) for there, here in names})
        for name, base in unit.bases:
            to = _base_target(rel, base, files, local, reached, by_name)
            frm = f"{ids[rel]}#{name}"
            if to and frm in nodes and frm != f"{ids[to[0]]}#{to[1]}":
                add_edge(frm, f"{ids[to[0]]}#{to[1]}", "inherits", rel)


def _base_target(
    rel: str,
    base: str,
    files: Dict[str, Tuple[Lang, Unit, bool]],
    local: Dict[str, Tuple[str, str]],
    reached: List[str],
    by_name: Dict[Tuple[str, str], List[str]],
) -> Optional[Tuple[str, str]]:
    """This file first, then what it imports, then its own package."""
    lang, unit, _ = files[rel]

    def types(f: str) -> List[str]:
        return [t for t, _ in files[f][1].types]

    if base in types(rel):
        return rel, base
    if base in local:
        target, there = local[base]
        if there == "default":  # a default export has no name to match, so accept it only if there is one class
            there = base if base in types(target) else (_only(types(target)) or "")
        return (target, there) if there in types(target) else None
    if not re.fullmatch(r"\w+", base):
        return None
    if lang.name in ("ruby", "cpp", "csharp"):  # these import a file or namespace, not a name
        hit = _only(sorted({f for f in reached if base in types(f)}))
        if hit:
            return hit, base
    if unit.package:
        hit = _only(by_name.get((lang.name, f"{unit.package}.{base}"), []))
        return (hit, base) if hit else None
    return None
