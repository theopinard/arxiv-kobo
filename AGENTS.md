# Working on arXiv to Kobo

- Run `uv sync --locked` and `uv run --locked python -m unittest discover -v`.
- `arxiv_kobo/arxiv.py` handles arXiv version resolution and conversion. Use the same resolved version for HTML and PDF. Preserve semantic reading order and original-source attribution.
- Keep article images next to the generated HTML, with absolute public URLs. Use baseline RGB JPEGs with transparency flattened onto white. Bound downloaded raster images to 1200 × 1600 pixels without upscaling. Failed conversion should leave the published copy available.
- `publishing.py` stages output and serializes changes to the site directory. Keep public paths stable by versioned arXiv ID.
- `instapaper.py` verifies the deployed HTML and JPEGs before sending. Read credentials from the process environment and mock external calls in tests. Use `.env.example` for blank configuration defaults and keep the real `.env` ignored and outside the served directory.
- A successful HTTP response alone does not verify how a paper renders on Kobo. Check a figure and table on a linked device when validating reader-facing changes.
- The GitHub Actions workflow deploys a Pages artifact and retains generated output on the `arxiv-kobo-library` branch. Serialize workflow runs and keep Instapaper credentials in Actions secrets.
