"""Upload archived BDI pages only. No data collection, messages or search pings.

First run `python seo_pages/build_index.py out` in a complete checkout.
Preview: python seo_pages/publish_bdi_website.py out --dates 2026-12-15,2026-12-16
Add --publish to upload the selected pages, then their index and the full sitemap.
"""

import argparse
import json
import shutil
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from publish import upload_oss

ARCHIVE = Path(__file__).resolve().parent / "data" / "bdi-market"
HUB = Path("reports/bdi-market")


def selected_pages(raw_dates):
    days = list(dict.fromkeys(value.strip() for value in raw_dates.split(",")))
    pages = []
    for day in days:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError(f"Expected YYYY-MM-DD, got {day!r}")
        row = json.loads((ARCHIVE / f"{day}.json").read_text(encoding="utf-8"))
        if row.get("date") != day or row.get("report_type") != "bdi-market":
            raise ValueError(f"Wrong report in {day}.json")
        if not all(row["indices"][k].get("val") for k in ("BDI", "BCI", "BPI", "BSI", "BHSI")):
            raise ValueError(f"Incomplete indices for {day}")
        pages.append(HUB / day / "index.html")
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dates", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    pages = selected_pages(args.dates)
    indexes = [HUB / "index.html", Path("sitemap-reports.xml")]
    with TemporaryDirectory() as tmp:
        # Stage every input before the first write to OSS. Never upload the full build.
        groups = []
        for name, paths in (("pages", pages), ("indexes", indexes)):
            group = Path(tmp) / name
            groups.append(group)
            for path in paths:
                src, dest = args.out / path, group / path
                if not src.is_file() or not src.stat().st_size:
                    raise ValueError(f"Missing or empty build file: {path}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
                print(path)
        if args.publish:
            for group in groups:
                if not upload_oss(group):
                    raise SystemExit("OSS upload skipped or failed")
        else:
            print("Dry run. No files uploaded.")


if __name__ == "__main__":
    main()
