"""
Step 1 of the RAG pipeline.
Fetches Wikipedia articles, converts HTML → Markdown, saves to data/wikipedia/.

Run: uv run python -m scripts.fetch_wikipedia
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import wikipediaapi
from markdownify import markdownify as md

from rag.wiki_pages import WIKI_PAGES

OUT_DIR = Path("data/wikipedia")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# MediaWiki API requires a descriptive user-agent
WIKI = wikipediaapi.Wikipedia(
    language="en",
    user_agent="f1-agent/0.1 (local research project)",
    extract_format=wikipediaapi.ExtractFormat.HTML,  # fetch full HTML
)

# Sections that add noise and should be stripped
NOISE_SECTIONS = {
    "references", "external links", "see also", "further reading",
    "notes", "bibliography", "footnotes",
}

def _slug(title: str) -> str:
    """Turn an article title into a safe filename."""
    return re.sub(r"[^\w]+", "_", title.lower()).strip("_")

def _clean_markdown(raw: str) -> str:
    """Remove excessive blank lines and leading/trailing whitespace."""
    # Collapse 3+ consecutive blank lines into 2
    cleaned = re.sub(r"\n{3,}", "\n\n", raw)
    # Remove Wikipedia edit-section markers like [edit]
    cleaned = re.sub(r"\[edit\]", "", cleaned)
    return cleaned.strip()

def fetch_page(title: str, category: str) -> Path | None:
    page = WIKI.page(title)
    if not page.exists():
        print(f"  ⚠️  Page not found: '{title}' — skipping.")
        return None

    # Build markdown section by section, dropping noise sections
    sections_md: list[str] = [
        f"# {page.title}\n\n**Category:** {category}\n\n**Source:** {page.fullurl}\n"
    ]

    def _process_sections(sections, depth: int = 2):
        for section in sections:
            if section.title.lower() in NOISE_SECTIONS:
                continue
            heading = "#" * depth
            section_md = md(section.text, heading_style="ATX", bullets="-")
            sections_md.append(f"{heading} {section.title}\n\n{section_md}")
            _process_sections(section.sections, depth + 1)

    # Top-level summary (no section title)
    summary_md = md(page.text, heading_style="ATX", bullets="-")
    sections_md.append(summary_md)
    _process_sections(page.sections)

    raw = "\n\n".join(sections_md)
    content = _clean_markdown(raw)

    out_path = OUT_DIR / f"{_slug(title)}.md"
    out_path.write_text(content, encoding="utf-8")
    return out_path


def main():
    print(f"Fetching {len(WIKI_PAGES)} Wikipedia articles...\n")
    ok, failed = 0, 0
    for entry in WIKI_PAGES:
        title, category = entry["title"], entry["category"]
        print(f"  → {title}")
        path = fetch_page(title, category)
        if path:
            print(f"     ✅ Saved → {path}  ({path.stat().st_size // 1024} KB)")
            ok += 1
        else:
            failed += 1
        time.sleep(0.5)  # be polite to the MediaWiki API

    print(f"\nDone. {ok} saved, {failed} failed.")
    print(f"Markdown files are in: {OUT_DIR.resolve()}")
    print("Next step: uv run python -m scripts.ingest_wikipedia")


if __name__ == "__main__":
    main()
