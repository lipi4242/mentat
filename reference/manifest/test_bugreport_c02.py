"""The redactor's C-02 remainder: five shapes that used to pass, and the over-redaction of harmless
counts and states. What must go is gone (and residue() flags it raw); what is harmless stays word
for word, so a bug report about an LLM still carries its token counts. Dummy values only."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))
import mentat_bugreport_redact as red  # noqa: E402

# (shape, text, the dummy value that must never leave)
MISSED = [
    ("reversed name/value json", '{"value": "Rozsa88", "name": "API_KEY"}', "Rozsa88"),
    ("reversed name/value yaml", "env:\n  - value: Kerti66\n    name: DB_PASSWORD\n", "Kerti66"),
    ("key/value pair", '{"Key": "DB_PASSWORD", "Value": "Liliom42"}', "Liliom42"),
    ("unicode-escaped key", '{"pass\\u0077ord": "Ibolya31"}', "Ibolya31"),
    ("full-width colon", "password：Tulipan57", "Tulipan57"),
    ("full-width equals", "api_key＝Narcisz19", "Narcisz19"),
    ("mid-line token header", 'curl -H "Authorization: token Abc9x" https://api.example.test', "Abc9x"),
]

# harmless: must come out exactly as it went in
KEEP = [
    '{"max_tokens": 4096, "input_tokens": 1234, "output_tokens": "87"}',
    "usage: input_tokens=1234 output_tokens=87",
    '"sessions": 3',
    "TOKEN_TTL=3600",
    "session=expired",
    "token: null, session: none",
]

# still secrets: the exceptions above must not open a hole
STILL = [
    ("numeric password", "password=123456", "123456"),
    ("numeric singular token", '"token": "20261209"', "20261209"),
    ("word plural tokens", '{"tokens": ["Nyar2026x"]}', "Nyar2026x"),
    ("session value", "session=abc123def456", "abc123def456"),
    ("ttl with a word value", "TOKEN_TTL=Sas2026x", "Sas2026x"),
]


class Missed(unittest.TestCase):
    def test_each_shape_is_redacted_and_leaves_no_residue(self):
        for shape, text, value in MISSED + STILL:
            with self.subTest(shape):
                out = red.redact(text)[0]
                self.assertNotIn(value, out)
                self.assertEqual(red.residue(out), [], out)

    def test_residue_flags_each_shape_raw(self):
        for shape, text, _ in MISSED + STILL:
            with self.subTest(shape):
                self.assertNotEqual(red.residue(text), [], text)


class NotOverRedacted(unittest.TestCase):
    def test_counts_and_states_survive_word_for_word(self):
        for text in KEEP:
            with self.subTest(text):
                self.assertEqual(red.redact(text), (text, {}))
                self.assertEqual(red.residue(text), [])


if __name__ == "__main__":
    unittest.main()
