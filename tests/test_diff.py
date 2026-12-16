import json
import unittest

from wil_temporal.diff import diff


class DiffTests(unittest.TestCase):
    def test_missing_null_and_pointer_order(self):
        left = {"z": None, "a/b": {"~": False}}
        right = {"a/b": {"~": 0}, "b": None}
        expected = [
            {"op": "replace", "path": "/a~1b/~0", "before": False, "after": 0},
            {"op": "add", "path": "/b", "after": None},
            {"op": "remove", "path": "/z", "before": None},
        ]
        self.assertEqual(diff(left, right), expected)
        self.assertEqual(diff(dict(reversed(left.items())), right), expected)
        self.assertEqual(left["a/b"]["~"], False)
        self.assertIn("z", left)

    def test_numeric_types_and_root(self):
        self.assertEqual(diff(1, 1.0), [])
        self.assertEqual(diff(True, 1), [
            {"op": "replace", "path": "", "before": True, "after": 1}
        ])
        self.assertEqual(diff(None, {})[0]["path"], "")

    def test_arrays(self):
        self.assertEqual(diff([True, None, 2], [1]), [
            {"op": "replace", "path": "/0", "before": True, "after": 1},
            {"op": "remove", "path": "/2", "before": 2},
            {"op": "remove", "path": "/1", "before": None},
        ])
        result = diff([], [{"price": None}])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), [
            {"op": "add", "path": "/0", "after": {"price": None}}
        ])

    def test_html_noise_and_inline_boundaries(self):
        html = (
            "<head><title>Skip</title></head><style>p{}</style><!--ignore-->"
            "<p>Ca<b>fé</b>&nbsp; &amp; tea</p><script>run()</script>"
            "<div hidden><div>secret</div><br>more</div>"
            "<template>sample</template><noscript>off</noscript><p>10</p>"
        )
        self.assertEqual(diff(html, " Café &amp;  tea\n10 ", "html"), [])

    def test_implicit_head_end(self):
        html = "<head><title>Menu</title><meta charset=utf-8><body>Lunch"
        self.assertEqual(diff(html, "Lunch", "html"), [])

    def test_html_change(self):
        self.assertEqual(diff("<div>Price<br>10</div>", "Price 12", "html"), [
            {"op": "replace", "path": "", "before": "Price 10", "after": "Price 12"}
        ])

    def test_text_line_offsets(self):
        self.assertEqual(diff("a\nb\n", "x\na\n", "text"), [
            {"op": "add", "before_line": 0, "after_line": 0, "after": "x\n"},
            {"op": "remove", "before_line": 1, "after_line": 2, "before": "b\n"},
        ])
        self.assertEqual(diff("a", "a\n", "text")[0]["op"], "replace")
        self.assertEqual(diff("", "", "text"), [])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            diff("", "", "xml")
        with self.assertRaises(TypeError):
            diff(None, "", "html")
        with self.assertRaises(TypeError):
            diff({}, {1: "bad"})
        with self.assertRaises(ValueError):
            diff([], [float("nan")])
