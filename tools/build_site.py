"""Build the public static site from explicit sources using markdown-it-py."""
from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit, urlunsplit
import publication

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_site"
MARKER = ".sentinel-site-build"


def relative(target: Path, page: Path) -> str:
    return Path(os.path.relpath(target, page.parent)).as_posix()


def walk(tokens):
    for token in tokens:
        yield token
        yield from walk(token.children or [])


def heading_text(inline) -> str:
    """Readable navigation labels, without Markdown formatting delimiters."""
    return "".join(" " if child.type in {"softbreak", "hardbreak"} else child.content
                   for child in (inline.children or [])).strip() or inline.content


def table_of_contents(headings) -> str:
    """Keep section/subsection relationships in the navigation's list semantics."""
    groups = []
    for level, slug, label in headings:
        item = (slug, label)
        if level == "h2" or not groups:
            groups.append((item, []))
        else:
            groups[-1][1].append(item)

    def link(item):
        slug, label = item
        return f'<a href="#{html.escape(slug)}">{html.escape(label)}</a>'

    rows = []
    for section, children in groups:
        nested = '<ul>' + ''.join(f'<li>{link(child)}</li>' for child in children) + '</ul>' if children else ''
        rows.append(f'<li>{link(section)}{nested}</li>')
    return '<ul class="docs-toc">' + ''.join(rows) + '</ul>'


def breadcrumb(source: Path, page: Path, title: str) -> str:
    home = OUTPUT / "docs/index.html"
    categories = {
        "guides": ("Guides", home, "guides"),
        "wiki": ("Wiki", OUTPUT / "docs/wiki/index.html", ""),
        "reference": ("Reference", home, "reference-and-specifications"),
        "design": ("Design", home, "development-planning"),
        "research": ("Research", home, "development-planning"),
        "brand": ("Project", home, "project-information"),
    }
    parts = []
    if page != home:
        parts.append(f'<li><a href="{relative(home, page)}">Documentation</a></li>')
    category = categories.get(source.parent.name)
    if category and category[1] != page:
        label, target, fragment = category
        href = relative(target, page) + ("#" + fragment if fragment else "")
        parts.append(f'<li class="breadcrumb-category"><a href="{href}">{label}</a></li>')
    parts.append(f'<li class="breadcrumb-current"><span aria-current="page">{html.escape(title)}</span></li>')
    return '<ol>' + ''.join(parts) + '</ol>'


def build() -> None:
    public = publication.load(ROOT)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    if json.loads((ROOT / "module.json").read_text())["version"] != version:
        raise ValueError("Package and module versions disagree; refusing stale site labels")
    escaped_version = html.escape(version)
    subprocess.run([sys.executable, str(ROOT / "tools/build_product_preview.py"), "--check"], check=True)
    subprocess.run([sys.executable, str(ROOT / "tools/build_api_explorer.py"), "--check"], check=True)
    subprocess.run([sys.executable, str(ROOT / "tools/build_project_generator.py"), "--check"], check=True)
    # Refuse to erase a directory we did not create.
    if OUTPUT.is_symlink():
        raise ValueError("_site must not be a symlink")
    if OUTPUT.exists():
        if not (OUTPUT / MARKER).is_file():
            raise ValueError("_site exists without the build marker; inspect it first")
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()
    (OUTPUT / MARKER).write_text("Generated public documentation.\n")
    (OUTPUT / ".nojekyll").touch()
    mapping = {}

    def copy(source: Path, target: Path):
        if source.is_symlink():
            raise ValueError(f"Public source must not be a symlink: {source.relative_to(ROOT)}")
        if source.suffix in publication.TEXT or source.name in {"LICENSE", "NOTICE"}:
            publication.validate_text(str(source.relative_to(ROOT)), source.read_text())
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        mapping[source.resolve()] = target

    copy(ROOT / "site/index.html", OUTPUT / "index.html")
    copy(ROOT / "site/api/index.html", OUTPUT / "api/index.html")
    fragment = (ROOT / "site/assets/product-preview.html").read_text()
    homepage = (OUTPUT / "index.html").read_text()
    if homepage.count("<!-- PRODUCT_PREVIEW -->") != 1:
        raise ValueError("Homepage needs exactly one product preview slot")
    if "{{VERSION}}" not in homepage:
        raise ValueError("Homepage needs the package version placeholder")
    (OUTPUT / "index.html").write_text(homepage.replace("<!-- PRODUCT_PREVIEW -->", fragment).replace("{{VERSION}}", escaped_version))
    for source in public["assets"]:
        copy(source, OUTPUT / source.relative_to(ROOT / "site"))
    from build_api_explorer import build as build_api_explorer
    build_api_explorer(OUTPUT / "assets/api")
    for source in public["contracts"] + public["examples"] + public["references"]:
        copy(source, OUTPUT / "references" / source.relative_to(ROOT))
    for source in public["resources"]:
        copy(source, OUTPUT / source.relative_to(ROOT))

    sources = public["documents"]
    for source in sources:
        mapping[source.resolve()] = OUTPUT / source.relative_to(ROOT).with_suffix(".html")
    template = (ROOT / "site/docs-template.html").read_text()
    publication.validate_text("site/docs-template.html", template)
    for key in ("TITLE", "CONTENT", "TOC", "ROOT", "VERSION", "BREADCRUMB"):
        if "{{" + key + "}}" not in template:
            raise ValueError(f"Missing template placeholder: {key}")
    parser = MarkdownIt("commonmark", {"html": False}).enable("table")
    # Render wrappers before first paint: adding them after hash navigation can
    # change table heights and leave the restored section behind sticky bars.
    parser.renderer.rules["table_open"] = lambda tokens, index, options, env: '<div class="table-scroll" role="region" aria-label="Reference table"><table>\n'
    parser.renderer.rules["table_close"] = lambda tokens, index, options, env: '</table></div>\n'
    for source in sources:
        page = mapping[source.resolve()]
        tokens = parser.parse(source.read_text())
        title = source.stem
        toc = []
        ids = set()
        for index, token in enumerate(tokens):
            if token.type != "heading_open":
                continue
            label = heading_text(tokens[index + 1])
            # Preserve existing published anchors while improving visible labels.
            slug = re.sub(r"[^\w\s-]", "", tokens[index + 1].content.lower()).strip().replace(" ", "-") or "section"
            base, counter = slug, 0
            while slug in ids:
                counter += 1
                slug = f"{base}-{counter}"
            ids.add(slug)
            token.attrSet("id", slug)
            if token.tag == "h1":
                title = label
            if token.tag in {"h2", "h3"}:
                toc.append((token.tag, slug, label))
        for token in walk(tokens):
            for attr in ("href", "src"):
                value = token.attrGet(attr)
                if not value:
                    continue
                url = urlsplit(value)
                if url.scheme or url.netloc or not url.path:
                    continue
                target = (source.parent / unquote(url.path)).resolve()
                if target not in mapping:
                    raise ValueError(f"Unpublished link in {source.relative_to(ROOT)}: {value}")
                token.attrSet(attr, urlunsplit(("", "", relative(mapping[target], page), url.query, url.fragment)))
        content = parser.renderer.render(tokens, parser.options, {})
        has_generator = any(line.strip() == "{{PROJECT_GENERATOR}}" for line in source.read_text().splitlines())
        if has_generator:
            if content.count('<p>{{PROJECT_GENERATOR}}</p>') != 1:
                raise ValueError("Project generator marker must appear once in its own paragraph")
            schema_href = relative(OUTPUT / "references/contracts/project-init.schema.json", page)
            generator = ('<section id="project-manifest-generator" data-project-generator '
                         f'data-schema="{html.escape(schema_href)}" aria-label="Project manifest generator">'
                         '<p>Loading the local project generator.</p>'
                         '<noscript>JavaScript is required for the local form. Use the downloadable example and CLI validation in this guide.</noscript></section>')
            content = content.replace('<p>{{PROJECT_GENERATOR}}</p>', generator)
        values = {"TITLE": html.escape(title), "CONTENT": content, "TOC": table_of_contents(toc),
                  "BREADCRUMB": breadcrumb(source, page, title),
                  "ROOT": relative(OUTPUT, page) + "/", "VERSION": escaped_version}
        rendered = re.sub(r"\{\{(TITLE|CONTENT|TOC|ROOT|VERSION|BREADCRUMB)\}\}", lambda match: values[match[1]], template)
        if has_generator:
            assets = relative(OUTPUT / "assets/project-generator", page)
            rendered = rendered.replace('</head>',
                f'<link rel="stylesheet" href="{assets}/generator.css">\n'
                f'<script type="module" src="{assets}/app.js"></script>\n</head>')
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(rendered)
    print(f"Built {len(sources)} documentation pages into _site/")


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.duplicates = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                self.duplicates.append(attrs["id"])
            self.ids.add(attrs["id"])
        for attr in ("href", "src"):
            if attrs.get(attr):
                self.links.append(attrs[attr])


def check() -> None:
    pages = {}
    failures = []
    for path in sorted(OUTPUT.rglob("*.html")):
        reader = References()
        reader.feed(path.read_text())
        pages[path] = reader
        if reader.duplicates:
            failures.append(f"{path.relative_to(OUTPUT)}: duplicate IDs {reader.duplicates}")
    for path, reader in pages.items():
        for value in reader.links:
            url = urlsplit(value)
            if url.scheme or url.netloc:
                continue
            if url.path.startswith("/"):
                failures.append(f"{path.relative_to(OUTPUT)}: nonportable absolute path {value}")
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if target.is_dir():
                target /= "index.html"
            if not target.is_relative_to(OUTPUT) or not target.is_file():
                failures.append(f"{path.relative_to(OUTPUT)}: missing local target {value}")
            elif url.fragment and target in pages and unquote(url.fragment) not in pages[target].ids:
                failures.append(f"{path.relative_to(OUTPUT)}: missing anchor {value}")
    for path in OUTPUT.rglob("*.css"):
        for value in re.findall(r"url\(['\"]?([^)'\"]+)", path.read_text()):
            if not urlsplit(value).scheme and not (path.parent / value).is_file():
                failures.append(f"{path.relative_to(OUTPUT)}: missing CSS asset {value}")
    if failures:
        raise ValueError("\n".join(failures))
    print(f"Checked {len(pages)} HTML pages: local links, anchors, assets, duplicate IDs, repository-subpath paths")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Validate generated pages and local references")
    args = cli.parse_args()
    try:
        build()
        if args.check:
            check()
    except (OSError, ValueError) as error:
        cli.exit(1, f"Site build failed: {error}\n")
