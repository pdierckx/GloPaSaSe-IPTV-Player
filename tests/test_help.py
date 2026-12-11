"""help_content*.py: every language has the same sections, built the same way."""
import unittest

import help_content


class HelpContentTest(unittest.TestCase):
    def test_languages_match_english(self):
        english = help_content.sections("en")
        for language in ("de", "es", "nl"):
            other = help_content.sections(language)
            self.assertEqual([t for t, _, _ in other], help_content.TOPICS, language)
            for (topic, _, en_text), (_, title, text) in zip(english, other):
                with self.subTest(language=language, topic=topic):
                    self.assertTrue(title)
                    kinds = [kind for kind, _ in help_content.parse(text)]
                    en_kinds = [kind for kind, _ in help_content.parse(en_text)]
                    self.assertEqual(kinds.count("heading"), en_kinds.count("heading"))
                    self.assertEqual(kinds.count("row"), en_kinds.count("row"))
                    self.assertEqual(kinds.count("bullet"), en_kinds.count("bullet"))

    def test_parse(self):
        items = help_content.parse("""
            Intro line one
            continues here.

            ## Keys
            Space :: pause
            - a bullet
            """)
        self.assertEqual(items, [("para", "Intro line one continues here."), ("heading", "Keys"),
                                 ("row", ("Space", "pause")), ("bullet", "a bullet")])

    def test_unknown_language_is_english(self):
        self.assertIs(help_content.sections("xx"), help_content.EN)


if __name__ == "__main__":
    unittest.main()
