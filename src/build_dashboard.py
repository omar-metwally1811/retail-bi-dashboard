"""Render the interactive dashboard to docs/index.html (served by GitHub Pages).

Run: python -m src.build_dashboard
"""
import json
import shutil
from pathlib import Path

import plotly

from src.metrics import build_all

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "dashboard_template.html"


def main():
    data = build_all()
    html = TEMPLATE.read_text().replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html)
    # Ship plotly.js (MIT) with the page so the dashboard works without a CDN.
    assets = out.parent / "assets"
    assets.mkdir(exist_ok=True)
    shutil.copy(Path(plotly.__file__).parent / "package_data" / "plotly.min.js", assets / "plotly.min.js")
    print(f"wrote {out} ({len(html) / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
