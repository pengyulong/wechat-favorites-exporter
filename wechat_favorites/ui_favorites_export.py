from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from wechat_favorites.csv_writer import write_favorites_csv
from wechat_favorites.models import FavoriteRecord


@dataclass(frozen=True)
class UiFavoriteEvent:
    title: str
    url: str
    screen: int
    index: int


def parse_swift_jsonl(output: str) -> list[UiFavoriteEvent]:
    events: list[UiFavoriteEvent] = []
    seen_urls: set[str] = set()
    for line in output.splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if payload.get("type") != "copied":
            continue
        url = str(payload.get("url", ""))
        if not _is_mp_article_url(url):
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        events.append(
            UiFavoriteEvent(
                title=str(payload.get("title", "")),
                url=url,
                screen=int(payload.get("screen", 0)),
                index=int(payload.get("index", 0)),
            )
        )
    return events


def write_ui_favorites_csv(events: list[UiFavoriteEvent], output_path: Path) -> dict[str, int]:
    records = [FavoriteRecord(favorite_time="", title=event.title, url=event.url) for event in events]
    return write_favorites_csv(records, output_path)


def run_swift_export(
    max_items: int,
    max_screens: int,
    delay_seconds: float,
) -> tuple[list[UiFavoriteEvent], dict[str, str]]:
    helper_path = Path(__file__).parent / "swift_helpers" / "wechat_favorites_probe.swift"
    completed = subprocess.run(
        [
            "swift",
            str(helper_path),
            "--max-items",
            str(max_items),
            "--max-screens",
            str(max_screens),
            "--delay",
            str(delay_seconds),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    diagnostics = {
        "returncode": str(completed.returncode),
        "stderr": completed.stderr,
    }
    if completed.returncode != 0:
        raise RuntimeError(f"Swift WeChat UI export failed: {completed.stderr.strip()}")
    return parse_swift_jsonl(completed.stdout), diagnostics


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="通过 Mac 微信客户端 UI 自动复制收藏中的公众号链接")
    parser.add_argument("--output", default="wechat-favorites-ui.csv")
    parser.add_argument("--max-items", type=int, default=20)
    parser.add_argument("--max-screens", type=int, default=1)
    parser.add_argument("--delay", type=float, default=0.4)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_items <= 0:
        parser.error("--max-items must be greater than 0")
    if args.max_screens <= 0:
        parser.error("--max-screens must be greater than 0")
    if args.delay < 0.1:
        parser.error("--delay must be at least 0.1")

    try:
        events, diagnostics = run_swift_export(
            max_items=args.max_items,
            max_screens=args.max_screens,
            delay_seconds=args.delay,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    stats = write_ui_favorites_csv(events, Path(args.output))
    print({"copied": len(events), "csv_written": stats["written"], "csv_duplicates": stats["duplicates"], **diagnostics})
    return 0


def _is_mp_article_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.netloc.lower() != "mp.weixin.qq.com":
        return False
    return parsed.path in ("/s", "/s/") and (
        "__biz=" in parsed.query or "mid=" in parsed.query or "sn=" in parsed.query
    )
