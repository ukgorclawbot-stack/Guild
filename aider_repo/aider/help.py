#!/usr/bin/env python

import json
import re
import warnings
from collections import Counter
from pathlib import Path

import importlib_resources

from aider import __version__
from aider.dump import dump  # noqa: F401
from aider.help_pats import exclude_website_pats

warnings.simplefilter("ignore", category=FutureWarning)


def install_help_extra(io):
    return True


def get_package_files():
    for path in importlib_resources.files("aider.website").iterdir():
        if path.is_file():
            yield path
        elif path.is_dir():
            for subpath in path.rglob("*.md"):
                yield subpath


def fname_to_url(filepath):
    website = "website"
    index = "index.md"
    md = ".md"

    # Convert backslashes to forward slashes for consistency
    filepath = filepath.replace("\\", "/")

    # Convert to Path object for easier manipulation
    path = Path(filepath)

    # Split the path into parts
    parts = path.parts

    # Find the 'website' part in the path
    try:
        website_index = [p.lower() for p in parts].index(website.lower())
    except ValueError:
        return ""  # 'website' not found in the path

    # Extract the part of the path starting from 'website'
    relevant_parts = parts[website_index + 1 :]

    # Handle _includes directory
    if relevant_parts and relevant_parts[0].lower() == "_includes":
        return ""

    # Join the remaining parts
    url_path = "/".join(relevant_parts)

    # Handle index.md and other .md files
    if url_path.lower().endswith(index.lower()):
        url_path = url_path[: -len(index)]
    elif url_path.lower().endswith(md.lower()):
        url_path = url_path[: -len(md)] + ".html"

    # Ensure the URL starts and ends with '/'
    url_path = url_path.strip("/")

    return f"https://aider.chat/{url_path}"


def get_index():
    dname = Path.home() / ".aider" / "caches" / ("help." + __version__ + ".json")

    docs = None
    try:
        if dname.exists():
            docs = json.loads(dname.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        if dname.exists():
            dname.unlink()

    if docs is None:
        docs = []
        for fname in get_package_files():
            fname = Path(fname)
            if any(fname.match(pat) for pat in exclude_website_pats):
                continue

            text = (
                importlib_resources.files("aider.website")
                .joinpath(fname)
                .read_text(encoding="utf-8")
            )
            docs.append(
                {
                    "text": text,
                    "url": fname_to_url(str(fname)),
                    "filename": fname.name,
                }
            )

        dname.parent.mkdir(parents=True, exist_ok=True)
        dname.write_text(json.dumps(docs), encoding="utf-8")

    return docs


class Help:
    def __init__(self):
        self.docs = get_index()
        self.retriever = self

    @staticmethod
    def _tokens(text):
        return re.findall(r"[A-Za-z0-9_]{2,}", text.lower())

    def retrieve(self, question, similarity_top_k=20):
        query_tokens = self._tokens(question)
        query_terms = set(query_tokens)

        ranked = []
        for doc in self.docs:
            text = doc["text"]
            lowered = text.lower()
            tokens = self._tokens(text)
            counts = Counter(tokens)
            overlap = sum(counts.get(tok, 0) for tok in query_terms)
            phrase_bonus = 4 if question.lower() in lowered else 0
            score = overlap + phrase_bonus
            if score <= 0:
                continue
            ranked.append((score, doc))

        ranked.sort(key=lambda item: item[0], reverse=True)
        docs = [doc for _score, doc in ranked[:similarity_top_k]]

        if not docs:
            docs = self.docs[:similarity_top_k]

        return docs

    def ask(self, question):
        docs = self.retrieve(question)

        context = f"""# Question: {question}

# Relevant docs:

"""  # noqa: E231

        for doc in docs:
            url = doc.get("url", "")
            if url:
                url = f' from_url="{url}"'

            context += f"<doc{url}>\n"
            context += doc["text"]
            context += "\n</doc>\n\n"

        return context
