# WeChat Favorites Exporter

A macOS-only tool that exports WeChat Favorites official-account article links to CSV by automating the logged-in Mac WeChat client UI.

这个工具用于导出 Mac 微信「收藏」里的公众号文章链接。它不破解数据库、不读取微信私有加密文件、不打开文章页面，而是复用你已经登录的 Mac 微信客户端，通过辅助功能自动进入收藏页、右键条目、点击「复制链接」，再把复制到剪贴板的公众号链接写入 CSV。

## Features

- Export real links from the Mac WeChat Favorites UI.
- Copy links through the official right-click menu item `复制链接`.
- Filter copied URLs to `mp.weixin.qq.com/s?...` article links.
- Scroll with overlap to reduce skipped items near the top or bottom of the window.
- Deduplicate by URL before writing CSV.
- Use only Python standard library plus the system Swift runtime.

## What this tool does not do

- It does not crack, decrypt, or parse private WeChat databases.
- It does not treat browser cache links as favorites.
- It does not open article pages.
- It does not require PyObjC or third-party Python packages.
- It does not export non-link favorites such as images, notes, files, or chats.

## Requirements

- macOS.
- Mac WeChat installed and logged in.
- Python 3.10+.
- Swift available from the system or Xcode Command Line Tools.
- macOS Accessibility permission for the terminal app that runs this script.

Check Python and Swift:

```bash
python3 --version
swift --version
```

## Accessibility permission

The Swift helper controls the Mac WeChat UI through macOS Accessibility APIs.

Before running the exporter, grant Accessibility permission to your terminal app:

1. Open **System Settings**.
2. Go to **Privacy & Security** → **Accessibility**.
3. Enable your terminal app, such as Terminal, iTerm2, Warp, or the IDE terminal host.
4. Keep Mac WeChat running and logged in.

If permission is missing, the script exits with:

```text
Accessibility permission is not trusted
```

## Usage

Export the latest 20 favorite article links:

```bash
python3 export_wechat_ui_favorites.py \
  --max-items 20 \
  --max-screens 8 \
  --delay 0.5 \
  --output wechat-favorites-ui-latest-20.csv
```

Export a large collection:

```bash
python3 export_wechat_ui_favorites.py \
  --max-items 10000 \
  --max-screens 3000 \
  --delay 0.5 \
  --output wechat-favorites-ui-full.csv
```

If your machine is slow or WeChat reacts slowly, increase the delay:

```bash
python3 export_wechat_ui_favorites.py \
  --max-items 10000 \
  --max-screens 3000 \
  --delay 0.8 \
  --output wechat-favorites-ui-full.csv
```

## Output format

The CSV header is:

```csv
收藏时间,标题,链接
```

Example row:

```csv
,链接Example article title...,https://mp.weixin.qq.com/s?__biz=...#rd
```

`收藏时间` is currently empty because the Mac WeChat Favorites list UI does not expose a reliable machine-readable favorite timestamp for each visible item through this automation path.

`标题` preserves the original visible WeChat UI text. It usually starts with `链接` and may include the article summary, account name, and date. This is intentional: the exporter prefers traceable raw UI text over aggressive cleanup.

## How it works

The project has two layers:

- `export_wechat_ui_favorites.py` and `wechat_favorites/ui_favorites_export.py` provide the Python CLI, run the Swift helper, parse JSONL events, validate copied URLs, deduplicate them, and write CSV.
- `wechat_favorites/swift_helpers/wechat_favorites_probe.swift` activates Mac WeChat, clicks the Favorites button, scans visible Accessibility elements, right-clicks link favorite rows, clicks `复制链接`, reads the clipboard, and scrolls the content area with overlap.

The Swift helper emits JSON lines such as:

```json
{"type":"copied","title":"链接Example...","url":"https://mp.weixin.qq.com/s?...#rd","screen":0,"index":1}
```

The Python layer only accepts copied WeChat article URLs whose host is `mp.weixin.qq.com` and whose path is `/s` or `/s/`.

## Why not read WeChat local files directly?

This project started with local file investigation, but that route produced false positives.

Useful findings:

- Many `mp.weixin.qq.com` links inside the WeChat container come from Chromium/WebView browsing data, such as Favicons, Share Data, Session Storage, Local Storage, Service Worker CacheStorage, and WebStorage CacheStorage.
- Those links can look like公众号文章 links, but they represent browsing/cache history, not Favorites semantics.
- Real Favorites-related paths exist under WeChat's container, including `business/favorite` and `db_storage/favorite`, but the database files are not normal SQLite databases in this environment.
- Treating any URL found inside the WeChat container as a favorite link is incorrect.

For that reason, this repository only ships the UI-based exporter: it copies links from the actual Favorites page that the user can see in the logged-in Mac WeChat client.

## Reliability notes

The exporter is intentionally conservative:

- It uses a safe content area and avoids rows too close to the window top or bottom.
- It scrolls with overlap, so rows skipped near an edge can appear again in the middle on the next screen.
- It deduplicates URLs, so overlapping screens do not create duplicate CSV rows.

During export:

- Do not use the mouse or keyboard.
- Keep WeChat in the foreground.
- Avoid resizing the WeChat window while the script is running.
- If copying becomes unstable, increase `--delay`.

## Troubleshooting

### `WeChat is not running`

Open Mac WeChat and log in before running the script.

### `Favorites button not found`

Make sure WeChat is visible and using a UI language/layout where the sidebar button is named `收藏`.

### `copied: 0`

Possible causes:

- Accessibility permission is missing for the terminal app.
- WeChat is not logged in.
- The Favorites page has no visible公众号文章 link favorites.
- The UI layout changed in a newer WeChat version.
- The delay is too short; try `--delay 0.8` or `--delay 1.0`.

### Export misses some rows

Use a larger `--max-screens` value. The exporter scrolls with overlap, so larger values are safer for full export.

## Development

Run tests:

```bash
python3 -m unittest discover -v
```

Run CLI help:

```bash
python3 export_wechat_ui_favorites.py --help
```

## Privacy and safety

This tool operates locally. It does not upload your data anywhere.

Generated CSV files may contain private reading interests and share tokens embedded in WeChat article URLs. Do not publish exported CSV files unless you intentionally want to share them.

## License

MIT
