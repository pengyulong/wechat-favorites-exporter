import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wechat_favorites.csv_writer import CSV_HEADER
from wechat_favorites.ui_favorites_export import (
    UiFavoriteEvent,
    main,
    parse_swift_jsonl,
    run_swift_export,
    write_ui_favorites_csv,
)


class UiFavoritesExportTest(unittest.TestCase):
    def test_parse_swift_jsonl_keeps_only_copied_mp_links(self) -> None:
        lines = "\n".join(
            [
                json.dumps(
                    {
                        "type": "copied",
                        "title": "链接Hermes+Obsidian+LLM Wiki搭建本地知识库",
                        "url": "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
                        "screen": 0,
                        "index": 2,
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "type": "copied",
                        "title": "不是公众号",
                        "url": "https://example.com/article",
                        "screen": 0,
                        "index": 3,
                    },
                    ensure_ascii=False,
                ),
                json.dumps({"type": "diagnostic", "message": "visible=6"}, ensure_ascii=False),
            ]
        )

        events = parse_swift_jsonl(lines)

        self.assertEqual(
            events,
            [
                UiFavoriteEvent(
                    title="链接Hermes+Obsidian+LLM Wiki搭建本地知识库",
                    url="https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
                    screen=0,
                    index=2,
                )
            ],
        )

    def test_parse_swift_jsonl_deduplicates_by_url(self) -> None:
        payload = {
            "type": "copied",
            "title": "链接A",
            "url": "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
            "screen": 0,
            "index": 1,
        }
        lines = "\n".join([json.dumps(payload, ensure_ascii=False), json.dumps(payload, ensure_ascii=False)])

        events = parse_swift_jsonl(lines)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].title, "链接A")

    def test_write_ui_favorites_csv_uses_existing_csv_header(self) -> None:
        events = [
            UiFavoriteEvent(
                title="链接A",
                url="https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
                screen=0,
                index=1,
            )
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "favorites.csv"

            stats = write_ui_favorites_csv(events, output)

            with output.open("r", encoding="utf-8", newline="") as csv_file:
                rows = list(csv.reader(csv_file))
        self.assertEqual(stats, {"written": 1, "duplicates": 0})
        self.assertEqual(rows[0], CSV_HEADER)
        self.assertEqual(rows[1], ["", "链接A", "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd"])


class UiFavoritesSwiftRunnerTest(unittest.TestCase):
    def test_run_swift_export_invokes_helper_with_limits(self) -> None:
        completed = mock.Mock()
        completed.stdout = json.dumps(
            {
                "type": "copied",
                "title": "链接A",
                "url": "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
                "screen": 0,
                "index": 1,
            },
            ensure_ascii=False,
        )
        completed.stderr = ""
        completed.returncode = 0

        with mock.patch("subprocess.run", return_value=completed) as run:
            events, diagnostics = run_swift_export(max_items=5, max_screens=1, delay_seconds=0.2)

        command = run.call_args.args[0]
        self.assertEqual(command[0], "swift")
        self.assertTrue(str(command[1]).endswith("wechat_favorites_probe.swift"))
        self.assertIn("--max-items", command)
        self.assertIn("5", command)
        self.assertIn("--max-screens", command)
        self.assertIn("1", command)
        self.assertIn("--delay", command)
        self.assertEqual(events[0].url, "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd")
        self.assertEqual(diagnostics["stderr"], "")


class UiFavoritesCliTest(unittest.TestCase):
    def test_main_writes_output_from_swift_events(self) -> None:
        events = [
            UiFavoriteEvent(
                title="链接A",
                url="https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd",
                screen=0,
                index=1,
            )
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "ui.csv"
            with mock.patch(
                "wechat_favorites.ui_favorites_export.run_swift_export",
                return_value=(events, {"returncode": "0", "stderr": ""}),
            ):
                exit_code = main(["--output", str(output), "--max-items", "5", "--max-screens", "1", "--delay", "0.2"])

            with output.open("r", encoding="utf-8", newline="") as csv_file:
                rows = list(csv.reader(csv_file))
        self.assertEqual(exit_code, 0)
        self.assertEqual(rows[0], CSV_HEADER)
        self.assertEqual(rows[1], ["", "链接A", "https://mp.weixin.qq.com/s?__biz=abc&mid=1&idx=1&sn=xyz#rd"])

    def test_main_rejects_non_positive_max_items(self) -> None:
        with self.assertRaises(SystemExit):
            main(["--max-items", "0"])


if __name__ == "__main__":
    unittest.main()
