import os
import re
import unittest
from html.parser import HTMLParser

PAGE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.scripts = []
        self._current_script = None
        self.resource_references = []
        self.styles = []
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        self.elements.append((tag.lower(), attr_map))
        for key in ("src", "href"):
            value = attr_map.get(key)
            if value is not None:
                self.resource_references.append((tag.lower(), key, value))
        if tag.lower() == "script":
            self._current_script = {"attrs": attr_map, "text": ""}
        if tag.lower() == "style":
            self._in_style = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        if self._current_script is not None:
            self._current_script["text"] += data
        if self._in_style:
            self.styles.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._current_script is not None:
            self.scripts.append(self._current_script)
            self._current_script = None
        if tag.lower() == "style":
            self._in_style = False


def load_page():
    with open(PAGE_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def parsed(raw):
    parser = PageParser()
    parser.feed(raw)
    parser.close()
    return parser


class PageTests(unittest.TestCase):
    def test_exact_data_testid_elements_are_unique(self):
        parser = parsed(load_page())
        counter_values = [
            (tag, attrs)
            for tag, attrs in parser.elements
            if attrs.get("data-testid") == "counter-value"
        ]
        increment_buttons = [
            (tag, attrs)
            for tag, attrs in parser.elements
            if attrs.get("data-testid") == "increment-button"
        ]
        self.assertEqual(len(counter_values), 1)
        self.assertEqual(len(increment_buttons), 1)
        self.assertEqual(increment_buttons[0][0], "button")

    def test_counter_value_text_is_integer_only(self):
        raw = load_page()
        self.assertIn("__COUNTER_VALUE__", raw)
        pattern = re.compile(
            r'<([a-zA-Z0-9]+)\b[^>]*data-testid=["\']counter-value["\'][^>]*>(.*?)</\1>',
            re.DOTALL,
        )
        match = pattern.search(raw)
        self.assertIsNotNone(match)
        for value in (0, 7, 42, 1000000):
            rendered = match.group(2).replace("__COUNTER_VALUE__", str(value))
            self.assertRegex(rendered, r"^\d+$")
            self.assertEqual(rendered, str(value))

    def test_increment_button_is_clickable_button(self):
        parser = parsed(load_page())
        buttons = [
            (tag, attrs)
            for tag, attrs in parser.elements
            if attrs.get("data-testid") == "increment-button"
        ]
        self.assertEqual(len(buttons), 1)
        tag, attrs = buttons[0]
        self.assertEqual(tag, "button")
        self.assertNotIn("disabled", attrs)

    def test_all_assets_are_local_and_inline(self):
        raw = load_page()
        parser = parsed(raw)
        self.assertNotIn("http://", raw)
        self.assertNotIn("https://", raw)
        for tag, key, value in parser.resource_references:
            self.assertTrue(
                value.startswith("data:") or "://" not in value and not value.startswith("//"),
                msg=f"external resource reference: {tag} {key}={value}",
            )
        self.assertEqual(len(parser.scripts), 1)
        self.assertNotIn("src", parser.scripts[0]["attrs"])
        css = "".join(parser.styles)
        self.assertNotIn("@import", css)
        self.assertNotIn("url(", css)

    def test_page_script_reads_counter_and_posts_increment(self):
        parser = parsed(load_page())
        script = parser.scripts[0]["text"]
        self.assertRegex(script, r'fetch\(\s*["\']/counter["\']')
        self.assertRegex(script, r'fetch\(\s*["\']/counter/increment["\']')
        self.assertRegex(script, r'method\s*:\s*["\']POST["\']')
        self.assertIn("textContent", script)
        self.assertIn("click", script)


if __name__ == "__main__":
    unittest.main()
