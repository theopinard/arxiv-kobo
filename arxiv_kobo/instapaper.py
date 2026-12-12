"""Verify the deployed files, then save the article to Instapaper."""

from __future__ import annotations

import time
from pathlib import Path

import requests

from .rendering import read_generated_article

ADD_URL = "https://www.instapaper.com/api/add"


def verify_public_copy(
    page: Path,
    base_url: str,
    wait_seconds: float,
    session: requests.Session,
) -> str:
    article_url = f"{base_url}articles/{page.parent.name}/"
    files = {article_url: page.read_bytes()}
    files.update({article_url + image.name: image.read_bytes() for image in page.parent.glob("*.jpg")})
    deadline = time.monotonic() + wait_seconds

    while True:
        try:
            for url, expected in files.items():
                response = session.get(url, timeout=15)
                response.raise_for_status()
                if response.content != expected:
                    raise ValueError(f"Public file differs from the local build: {url}")
            return article_url
        except (requests.RequestException, ValueError) as error:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError(f"Public article is not ready: {error}") from error
            time.sleep(min(5, remaining))


def send(
    page: Path,
    base_url: str,
    username: str,
    password: str,
    wait_seconds: float,
) -> str:
    article = read_generated_article(str(page))
    with requests.Session() as session:
        url = verify_public_copy(page, base_url, wait_seconds, session)
        response = session.post(
            ADD_URL,
            data={"url": url, "title": article.title},
            auth=(username, password),
            allow_redirects=False,
            timeout=30,
        )
        if response.status_code == 403:
            raise ValueError("Instapaper rejected the credentials")
        if response.status_code != 201:
            raise ValueError(f"Instapaper returned HTTP {response.status_code}")
    return url
