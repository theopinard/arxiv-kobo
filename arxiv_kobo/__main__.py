"""Command line entry point for the arXiv-to-Kobo workflow."""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import pymupdf
import requests

from . import instapaper
from .publishing import public_base_url, publish
from .arxiv import ARXIV_ID_PATTERN, VERSION_PATTERN, paper_slug


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish arXiv papers for Instapaper and Kobo.")
    parser.add_argument("--site-dir", type=Path, default=os.environ.get("ARXIV_KOBO_SITE_DIR", "site"))
    parser.add_argument("--public-base-url", default=os.environ.get("ARXIV_KOBO_PUBLIC_BASE_URL"))
    parser.add_argument("--wait", type=float, default=60, help="Seconds to retry public verification (default: 60)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="Build and publish a paper without saving it").add_argument("url")
    commands.add_parser("send", help="Build, publish, and save a paper to Instapaper").add_argument("url")
    commands.add_parser("save", help="Save a previously built paper by its versioned arXiv ID").add_argument("identifier")
    args = parser.parse_args(argv)
    if not args.public_base_url:
        parser.error("set --public-base-url or ARXIV_KOBO_PUBLIC_BASE_URL")
    if not math.isfinite(args.wait) or args.wait < 0:
        parser.error("--wait must be a finite nonnegative number")

    try:
        base_url = public_base_url(args.public_base_url)
        username = os.environ.get("INSTAPAPER_USERNAME", "")
        if args.command != "build" and not username.strip():
            raise ValueError("Set INSTAPAPER_USERNAME and, if required, INSTAPAPER_PASSWORD")

        if args.command == "save":
            identifier = args.identifier
            if not ARXIV_ID_PATTERN.fullmatch(identifier) or not VERSION_PATTERN.search(identifier):
                raise ValueError("Expected a versioned arXiv ID such as 2607.12246v1")
            page = args.site_dir / "articles" / paper_slug(identifier) / "index.html"
        else:
            page = publish(args.url, args.site_dir, base_url)

        if args.command == "build":
            print(page)
        else:
            url = instapaper.send(
                page, base_url, username, os.environ.get("INSTAPAPER_PASSWORD", ""), args.wait
            )
            print(f"Saved to Instapaper: {url}")
    except (OSError, ValueError, requests.RequestException, pymupdf.FileDataError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
