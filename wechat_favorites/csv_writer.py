import csv
from pathlib import Path
from typing import Iterable

from wechat_favorites.models import FavoriteRecord


CSV_HEADER = ["收藏时间", "标题", "链接"]


def write_favorites_csv(records: Iterable[FavoriteRecord], output_path: str | Path) -> dict[str, int]:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    seen_urls: set[str] = set()
    written = 0
    duplicates = 0

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(CSV_HEADER)

        for record in records:
            if record.url in seen_urls:
                duplicates += 1
                continue

            seen_urls.add(record.url)
            writer.writerow([record.favorite_time, record.title, record.url])
            written += 1

    return {"written": written, "duplicates": duplicates}
