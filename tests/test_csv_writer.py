import csv
import tempfile
import unittest
from pathlib import Path

from wechat_favorites.csv_writer import write_favorites_csv
from wechat_favorites.models import FavoriteRecord


class CsvWriterTest(unittest.TestCase):
    def test_write_utf8_csv_with_fixed_header_and_records(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "nested" / "favorites.csv"
            records = [
                FavoriteRecord("2026年05月28日 14:30", "第一篇文章", "https://example.com/one"),
                FavoriteRecord("2026年05月28日 15:00", "第二篇文章", "https://example.com/two"),
            ]

            stats = write_favorites_csv(records, output_path)

            self.assertEqual(stats, {"written": 2, "duplicates": 0})
            with output_path.open("r", encoding="utf-8", newline="") as csv_file:
                rows = list(csv.reader(csv_file))
            self.assertEqual(
                rows,
                [
                    ["收藏时间", "标题", "链接"],
                    ["2026年05月28日 14:30", "第一篇文章", "https://example.com/one"],
                    ["2026年05月28日 15:00", "第二篇文章", "https://example.com/two"],
                ],
            )

    def test_deduplicate_records_by_url_and_return_stats(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "favorites.csv"
            records = [
                FavoriteRecord("2026年05月28日 14:30", "第一篇文章", "https://example.com/same"),
                FavoriteRecord("2026年05月28日 15:00", "重复文章", "https://example.com/same"),
                FavoriteRecord("2026年05月28日 16:00", "另一篇文章", "https://example.com/other"),
            ]

            stats = write_favorites_csv(records, output_path)

            self.assertEqual(stats, {"written": 2, "duplicates": 1})
            with output_path.open("r", encoding="utf-8", newline="") as csv_file:
                rows = list(csv.reader(csv_file))
            self.assertEqual(
                rows,
                [
                    ["收藏时间", "标题", "链接"],
                    ["2026年05月28日 14:30", "第一篇文章", "https://example.com/same"],
                    ["2026年05月28日 16:00", "另一篇文章", "https://example.com/other"],
                ],
            )


if __name__ == "__main__":
    unittest.main()
