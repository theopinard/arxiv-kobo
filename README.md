# arXiv to Kobo

Turn an arXiv paper into a reader-friendly web page and save it to Instapaper in one command. On your Kobo, the paper appears under **More → My Articles** after syncing over Wi-Fi.

The converter comes from [vrac](https://github.com/theopinard/vrac). It reads arXiv's semantic HTML in document order, uses the matching PDF to crop complex figures and formatted tables, and hosts all images as non-progressive RGB JPEGs. This preserves the image format that worked on Kobo in the original project. Chromium captures standalone equations as JPEGs with formula text alternatives, while inline equations are rendered as ordinary HTML text, and algorithm indentation is preserved in the article text. The first illustration is advertised as the preview image through Open Graph metadata.

## Use GitHub Pages

GitHub Actions runs the converter and hosts the article library on GitHub Pages.

1. In [Settings → Pages](https://github.com/theopinard/arxiv-kobo/settings/pages), set the publishing source to **GitHub Actions**.
2. In [Actions secrets](https://github.com/theopinard/arxiv-kobo/settings/secrets/actions), set `INSTAPAPER_USERNAME` to your account email and `INSTAPAPER_PASSWORD` if your account has a password. With the GitHub CLI, these commands prompt for values interactively.

   ```bash
   gh secret set INSTAPAPER_USERNAME -R theopinard/arxiv-kobo
   gh secret set INSTAPAPER_PASSWORD -R theopinard/arxiv-kobo
   ```

3. [Link your Kobo to Instapaper](https://help.kobo.com/hc/en-us/articles/33359968957463-Use-Instapaper-with-your-Kobo-eReader) under **More → My Articles**.

Send a paper with one command.

```bash
gh workflow run send-to-kobo.yml -R theopinard/arxiv-kobo -f url='https://arxiv.org/abs/2607.12246v1'
```

The command starts a GitHub Actions run. Check the [workflow history](https://github.com/theopinard/arxiv-kobo/actions/workflows/send-to-kobo.yml) for the result, then refresh **My Articles** on your Kobo. The workflow retains generated pages and images on the `arxiv-kobo-library` branch so later deployments preserve earlier papers. The library and its repository branch are public. Publish papers you have permission to redistribute.

## Run locally with your own host

1. Install Python 3.11 or later and [uv](https://docs.astral.sh/uv/). Run `uv sync --locked` and `uv run --locked playwright install --only-shell chromium` from this repository on Linux or macOS.
2. [Link your Kobo to Instapaper](https://help.kobo.com/hc/en-us/articles/33359968957463-Use-Instapaper-with-your-Kobo-eReader) under **More → My Articles**.
3. Set up a public HTTPS static directory that serves `index.html` at directory URLs. The CLI needs write access to this directory.
4. Copy `.env.example` to `.env` and restrict access to your copy.

   ```bash
   (umask 077 && cp -n .env.example .env)
   ```

5. Edit `.env` with the serving directory, its public URL, and your Instapaper credentials. Leave `INSTAPAPER_PASSWORD` blank for a passwordless account.

`.env` is ignored by Git. The commands below load it with `uv run --env-file .env`. For automation, you can inject the same variables directly into the process environment and omit `--env-file .env`. Exported environment variables take precedence over values in the file.

The CLI sends the credentials over HTTPS using Basic Auth with the [Instapaper Simple API](https://www.instapaper.com/developers/v1/simple-api/adding-urls). The serving directory contains the generated public library. Keep credentials and unrelated files outside it, and publish papers you have permission to redistribute.

## Send a paper

```bash
uv run --locked --env-file .env python -m arxiv_kobo send 'https://arxiv.org/abs/2607.12246v1'
```

The command accepts arXiv `/abs/`, `/html/`, and `/pdf/` URLs. Unversioned URLs resolve to the current version. The converter requires semantic HTML and the matching PDF. A paper with only a PDF needs a different conversion workflow.

The CLI stages the build, installs the HTML and JPEGs in your served directory, and updates the library index. It checks that the public page and JPEG bytes match the build before posting to Instapaper. In the example, the paper's path is `articles/2607-12246v1/`. The URL is stable for that paper version across the supported arXiv URL forms.

After the command reports success, open **More → My Articles** on your Kobo and use **Refresh** if needed. Keep the saved article in Instapaper's main list so it can sync. Check a figure or table on the first paper to verify the full reading path.

## Deploy separately or retry a save

Use `build` and `save` when you publish from a separate deployment system such as GitHub Pages. Set the public base URL before building, including the project path if there is one.

```bash
uv run --locked --env-file .env python -m arxiv_kobo \
  --site-dir ./site --public-base-url https://example.github.io/arxiv-kobo/ \
  build 'https://arxiv.org/abs/2607.12246v1'
```

Deploy `site/index.html` and the complete `site/articles/` directory to the configured URL. Serve their bytes as generated. Once the files are deployed, run:

```bash
uv run --locked --env-file .env python -m arxiv_kobo \
  --site-dir ./site --public-base-url https://example.github.io/arxiv-kobo/ \
  save 2607.12246v1
```

`save` also retries delivery after a successful `send` build if the web host or Instapaper was temporarily unavailable. The default public verification retry window is 60 seconds. Use `--wait 0` for one check, or increase it for a slow deployment. If verification keeps failing, check the site directory mapping, the HTTPS URL, and whether a CDN is serving an older or modified file.

## Development

```bash
uv sync --locked
uv run --locked python -m unittest discover -v
```

The tests cover conversion and the command-line delivery flow with local fixtures and mocked HTTP.
