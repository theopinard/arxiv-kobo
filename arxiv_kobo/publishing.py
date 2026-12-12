"""Install complete article builds into a static web root."""

from __future__ import annotations

import fcntl
import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from .arxiv import republish
from .rendering import read_generated_article, render_index


def public_base_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("The public base URL must be an HTTPS URL without credentials, a query, or a fragment")
    return value.rstrip("/") + "/"


def publish(source_url: str, site_dir: Path, base_url: str) -> Path:
    site_dir.mkdir(parents=True, exist_ok=True)
    articles = site_dir / "articles"
    with tempfile.TemporaryDirectory(dir=site_dir, prefix=".build-") as directory:
        staging = Path(directory)
        page = republish(source_url, staging, base_url + "articles/")
        # mkdtemp creates a private parent. The moved article directory and
        # files must be readable by the static web server.
        page.parent.chmod(0o755)
        for file in page.parent.iterdir():
            file.chmod(0o644)

        with (site_dir / ".publish.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            articles.mkdir(exist_ok=True)
            destination = articles / page.parent.name
            library_pages = [
                current for current in articles.glob("*/index.html")
                if current.parent != destination
            ]
            library_pages.append(page)
            homepage = staging / "index.html"
            homepage.write_text(
                render_index(read_generated_article(str(current)) for current in library_pages),
                encoding="utf-8",
            )
            homepage.chmod(0o644)

            backup = staging / "previous"
            if destination.exists():
                os.replace(destination, backup)
            try:
                os.replace(page.parent, destination)
                os.replace(homepage, site_dir / "index.html")
            except OSError:
                if destination.exists():
                    shutil.rmtree(destination)
                if backup.exists():
                    os.replace(backup, destination)
                raise
            return destination / "index.html"
