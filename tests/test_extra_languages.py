"""Rust, PHP, C#, TypeScript, JavaScript, Ruby, C++ and Kotlin in the code map."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / ".agent" / "skills" / "skill-code-map" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import code_mapper as cm  # noqa: E402
import graph_builder as gb  # noqa: E402
import semantic_query as sq  # noqa: E402

FILES = {
    "r/src/main.rs": "mod quote;\nuse crate::quote::get;\nuse actix_web::App;\nfn main() {}\n",
    "r/src/quote.rs": "pub trait Priced {}\npub struct Q {}\nimpl Priced for Q {}\n"
    "impl Q { pub fn total(&self) {} }\npub fn get() {}\n",
    "p/app/Base.php": "<?php\nnamespace App\\Core;\nclass Base {}\n",
    "p/app/Quote.php": "<?php\nnamespace App;\nuse App\\Core\\Base;\nuse Slim\\App as Web;\n"
    "class Quote extends Base { public function total() {} }\nfunction helper() {}\n",
    "c/Cart.cs": "using Shop.Store;\nnamespace Shop.Api;\npublic class Cart : Repo { public void Add() {} }\n",
    "c/Repo.cs": "namespace Shop.Store;\npublic class Repo { }\n",
    "t/gw/Checkout.ts": "import Base from './Base';\nimport { z } from 'zod';\n"
    "export class Checkout extends Base { placeOrder() {} }\n"
    "const Gateway = () => ({ listAds() { function inner() {} } });\nexport const pay = async () => {};\n",
    "t/gw/Base.ts": "export default class Base {}\n",
    "t/gw/index.tsx": "import { pay } from './Checkout';\nexport function Page() { return <b/>; }\n",
    "j/index.js": "const { charge } = require('./charge');\nfunction serve() {}\n",
    "j/charge.js": "module.exports.charge = async r => {};\n",
    "b/server.rb": "require_relative 'lib/mail'\nrequire 'sinatra'\n"
    "class Api < Mail\n  def send_it; end\nend\ndef top; end\n",
    "b/lib/mail.rb": "class Mail; end\n",
    "x/server.cpp": '#include "money.h"\n#include <vector>\n'
    "class Cur : public Money { int Convert(int a) { return a; } };\n"
    "int Cur::Later() { return 1; }\nint main() { return 0; }\n",
    "x/money.h": "class Money {};\n",
    "k/Main.kt": "package shop.fraud\nimport shop.core.Rule\nimport java.util.UUID\n"
    "class Check : Rule() { fun run() {} }\nfun main() {}\n",
    "k/Rule.kt": "package shop.core\nopen class Rule\n",
}


SYMBOLS = [
    ("rs:r/src/quote.rs#Q", "rust-type", 2),
    ("rs:r/src/quote.rs#Q.total", "rust-function", 4),
    ("rs:r/src/quote.rs#get", "rust-function", 5),
    ("php:p/app/Quote.php#Quote.total", "php-function", 5),
    ("php:p/app/Quote.php#helper", "php-function", 6),
    ("cs:c/Cart.cs#Cart.Add", "csharp-function", 3),
    ("ts:t/gw/Checkout.ts#Checkout.placeOrder", "typescript-function", 3),
    ("ts:t/gw/Checkout.ts#Gateway.listAds", "typescript-function", 4),
    ("ts:t/gw/Checkout.ts#pay", "typescript-function", 5),
    ("ts:t/gw/index.tsx#Page", "typescript-function", 2),
    ("js:j/charge.js#charge", "javascript-function", 1),
    ("rb:b/server.rb#Api.send_it", "ruby-function", 4),
    ("rb:b/server.rb#top", "ruby-function", 6),
    ("cpp:x/server.cpp#Cur.Convert", "cpp-function", 3),
    ("cpp:x/server.cpp#Cur.Later", "cpp-function", 4),
    ("kt:k/Main.kt#Check.run", "kotlin-function", 4),
    ("kt:k/Main.kt#main", "kotlin-function", 5),
]

IMPORTS = [
    ("rs:r/src/main.rs", "rs:r/src/quote.rs"),
    ("php:p/app/Quote.php", "php:p/app/Base.php"),
    ("cs:c/Cart.cs", "cs:c/Repo.cs"),
    ("ts:t/gw/Checkout.ts", "ts:t/gw/Base.ts"),
    ("ts:t/gw/index.tsx", "ts:t/gw/Checkout.ts"),
    ("js:j/index.js", "js:j/charge.js"),
    ("rb:b/server.rb", "rb:b/lib/mail.rb"),
    ("cpp:x/server.cpp", "cpp:x/money.h"),
    ("kt:k/Main.kt", "kt:k/Rule.kt"),
]

INHERITS = [
    ("rs:r/src/quote.rs#Q", "rs:r/src/quote.rs#Priced"),
    ("php:p/app/Quote.php#Quote", "php:p/app/Base.php#Base"),
    ("cs:c/Cart.cs#Cart", "cs:c/Repo.cs#Repo"),
    ("ts:t/gw/Checkout.ts#Checkout", "ts:t/gw/Base.ts#Base"),
    ("rb:b/server.rb#Api", "rb:b/lib/mail.rb#Mail"),
    ("cpp:x/server.cpp#Cur", "cpp:x/money.h#Money"),
    ("kt:k/Main.kt#Check", "kt:k/Rule.kt#Rule"),
]


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def edges(graph, kind):
    return {(e["from"], e["to"]) for e in graph["edges"] if e["type"] == kind}


class ExtraLanguages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def graph(self, files):
        return gb.GraphBuilder(str(write(self.tmp / "repo", files))).build_graph()

    def test_symbols_with_exact_lines(self):
        nodes = self.graph(FILES)["nodes"]
        for node, kind, line in SYMBOLS:
            with self.subTest(node):
                self.assertEqual((nodes[node]["type"], nodes[node]["line"]), (kind, line))

    def test_imports_inside_the_repo_and_nothing_guessed_about_libraries(self):
        """Sinatra, zod, Slim, actix, <vector> and java.util are not in the repo, so they get no edge."""
        self.assertEqual(edges(self.graph(FILES), "imports"), set(IMPORTS))

    def test_inheritance(self):
        self.assertEqual(edges(self.graph(FILES), "inherits"), set(INHERITS))

    def test_every_edge_joins_two_known_nodes(self):
        g = self.graph(FILES)
        self.assertEqual([e for e in g["edges"] if e["from"] not in g["nodes"] or e["to"] not in g["nodes"]], [])

    def test_functions_inside_functions_are_left_out(self):
        self.assertEqual([n for n in self.graph(FILES)["nodes"] if n.endswith("inner")], [])

    def test_line_is_the_name_not_the_attribute_above_it(self):
        nodes = self.graph(
            {
                "a.cs": "class Log {\n  [LoggerMessage(\n    Level = 1)]\n  public void Info() {}\n}\n",
                "b.kt": "@Deprecated\nfun old() {}\n",
            }
        )["nodes"]
        self.assertEqual((nodes["cs:a.cs#Log.Info"]["line"], nodes["kt:b.kt#old"]["line"]), (4, 2))

    def test_found_by_plain_name(self):
        g = self.graph(FILES)
        path = self.tmp / "graph.json"
        path.write_text(json.dumps(g))
        query = sq.SemanticQuery(str(path))
        self.assertEqual(query._matches("get"), ["rs:r/src/quote.rs#get"])
        self.assertEqual(query._matches("Quote"), ["php:p/app/Quote.php#Quote"])
        self.assertEqual(query._matches("placeOrder"), ["ts:t/gw/Checkout.ts#Checkout.placeOrder"])
        self.assertEqual(query._matches("quote"), [])

    def test_stubs_and_bundles_are_ignored(self):
        self.assertEqual(self.graph({"a.d.ts": "declare class A {}\n", "b.min.js": "function b(){}"})["nodes"], {})

    def test_same_base_name_in_two_files_is_not_guessed(self):
        g = self.graph({"a.rb": "class Base; end\n", "b.rb": "class Base; end\n", "c.rb": "class C < Base; end\n"})
        self.assertEqual(edges(g, "inherits"), set())

    def test_broken_file_is_marked_not_dropped(self):
        nodes = self.graph({"bad.php": "<?php\nfunction ok() {}\nclass { ((( \n"})["nodes"]
        self.assertTrue(nodes["php:bad.php"]["partial"])
        self.assertIn("php:bad.php#ok", nodes)

    def test_imports_cannot_leave_the_repo(self):
        write(self.tmp, {"secret.js": "const a = 1;\n"})
        g = self.graph({"a.js": "require('../secret');\nrequire('../../../../etc/passwd');\n"})
        self.assertEqual((list(g["nodes"]), g["edges"]), (["js:a.js"], []))

    def test_code_map_lists_them_too(self):
        root = write(self.tmp / "repo", FILES)
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.tmp)}):
            mapper = cm.CodeMapper(str(root), cache_dir=str(self.tmp / "c"))
            got = mapper.map_repo()
        self.assertEqual(got["p/app/Quote.php"]["public_functions"], ["Quote.total", "helper"])
        self.assertEqual(got["c/Cart.cs"]["public_types"], ["Cart"])
        self.assertEqual(got["r/src/quote.rs"]["public_types"], ["Priced", "Q"])
        self.assertEqual(mapper.missing_parsers, set())


if __name__ == "__main__":
    unittest.main()
