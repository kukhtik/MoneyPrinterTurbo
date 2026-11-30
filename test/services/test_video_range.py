import unittest

from app.controllers.v1.video import _parse_byte_range
from app.models.exception import HttpException


class TestParseByteRange(unittest.TestCase):
    """Malformed or unsatisfiable Range headers must yield 416, not 500."""

    def test_no_range_returns_whole_file(self):
        self.assertEqual((0, 999), _parse_byte_range(None, 1000, "req"))

    def test_closed_range(self):
        self.assertEqual((0, 99), _parse_byte_range("bytes=0-99", 1000, "req"))

    def test_open_ended_range(self):
        self.assertEqual((100, 999), _parse_byte_range("bytes=100-", 1000, "req"))

    def test_suffix_range(self):
        self.assertEqual((900, 999), _parse_byte_range("bytes=-100", 1000, "req"))

    def test_end_clamped_to_file_size(self):
        self.assertEqual((0, 999), _parse_byte_range("bytes=0-5000", 1000, "req"))

    def test_missing_bytes_unit_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("items=0-1", 1000, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_non_numeric_range_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("bytes=abc-def", 1000, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_multi_range_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("bytes=0-1,5-6", 1000, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_start_past_eof_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("bytes=1000-1001", 1000, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_reversed_range_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("bytes=500-100", 1000, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_range_on_empty_file_is_rejected(self):
        with self.assertRaises(HttpException) as ctx:
            _parse_byte_range("bytes=0-0", 0, "req")
        self.assertEqual(416, ctx.exception.status_code)

    def test_no_range_on_empty_file_is_allowed(self):
        self.assertEqual((0, -1), _parse_byte_range(None, 0, "req"))


if __name__ == "__main__":
    unittest.main()
