"""Ingest local Markdown/text education documents with explicit source metadata.

Usage: python -m src.core.ingest --directory path/to/articles
A document needs a first '# Title', a 'Source: https://...' line, and a 'Category: ...' line.
This command only reads local files; it does not fetch arbitrary URLs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from src.core.knowledge import CORPUS

def parse_document(path: Path, root: Path):
    text = path.read_text(encoding="utf-8-sig")
    title = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    source = re.search(r"^Source:\s*(https://\S+)\s*$", text, re.MULTILINE)
    category = re.search(r"^Category:\s*([a-z][a-z0-9_-]*)\s*$", text, re.MULTILINE)
    if not title or not source or not category:
        raise ValueError(f"{path.name}: require a title, HTTPS Source, and Category.")
    url = source[1]
    if not urlparse(url).hostname:
        raise ValueError(f"{path.name}: invalid source URL.")
    body = re.sub(r"^(?:#\s+.+|Source:.*|Category:.*)$", "", text, flags=re.MULTILINE).strip()
    if len(body.split()) < 30:
        raise ValueError(f"{path.name}: document needs at least 30 words.")
    identifier = hashlib.sha256(path.relative_to(root).as_posix().encode()).hexdigest()[:16]
    return {"id": "local-" + identifier, "title": title[1].strip(), "url": url,
            "category": category[1], "text": body, "publisher": urlparse(url).hostname,
            "content_type": "locally ingested document", "review_status": "draft; human review recommended"}

def ingest(directory: Path, output: Path):
    directory = directory.resolve()
    paths = sorted(p for p in directory.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt"})
    if not paths:
        raise ValueError("No Markdown or text files found.")
    # Validate the entire batch before changing the corpus.
    documents = [parse_document(path, directory) for path in paths]
    existing = json.loads(output.read_text(encoding="utf-8")) if output.exists() else []
    by_id = {article["id"]: article for article in existing}
    by_id.update({article["id"]: article for article in documents})
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(list(by_id.values()), indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    return len(documents)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args()
    print(f"Ingested {ingest(args.directory, CORPUS / 'articles.json')} documents. Rebuild the index and restart the backend.")
