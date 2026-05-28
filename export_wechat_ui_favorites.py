#!/usr/bin/env python3
from __future__ import annotations

import sys

from wechat_favorites.ui_favorites_export import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
