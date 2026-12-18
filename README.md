# The Marethar

The books of the Marethar, a historical fantasy world around an inland sea, released under CC BY-SA 4.0. This repo makes the releases (PDF, EPUB, ODT, Markdown) and the website [projectmarethar.github.io](https://projectmarethar.github.io).

```
sources/                 the books, synced from the private repo (do not edit here)
fonts/                   EB Garamond and Cinzel (SIL OFL), for the PDFs and the website
books.yml                which books go on the website
scripts/build_pages.py   makes the chapter pages, the sidebars and the downloads page
_quarto.yml, *.qmd       the website: home, about, license
assets/                  the style of the website
```

## What happens on a push to `main`

The workflow **Release and Publish** (`.github/workflows/release-and-publish.yml`):

1. makes a GitHub release for each book whose folder in `sources/` changed. The tag is `<book>-v<version>`, from the `version` of the book's front matter; the release lists the latest change;
2. rebuilds the website from `sources/` and publishes it on GitHub Pages.

The private repo sends a book only when its text changed, so an unchanged book keeps its version and gets no new release.

## Settings

- **Pages:** Settings > Pages > Source: GitHub Actions.
- **Workflow permissions:** Settings > Actions > General > Workflow permissions: Read and write.

## Build locally

Needs Quarto 1.6 and Python with `pyyaml`.

```bash
python3 scripts/build_pages.py
quarto preview
```
