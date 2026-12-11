#!/usr/bin/env python3
import argparse
from collections import Counter
from dataclasses import dataclass, field
from html import escape, unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parents[1]
CATALOGS = ROOT / "translation"
PRESENTATION = CATALOGS / "presentation"
LECTURE = re.compile(r"lecture[0-9]{2}")
LOCALE = re.compile(r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*")
SLOT = re.compile(r"<!--i18n:([a-zA-Z0-9_/-]+)-->")
TOKEN = re.compile(r"⟦(/?)([1-9][0-9]*)⟧")
INLINE_MATH = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$", re.DOTALL)
PROTECTED = re.compile(INLINE_MATH.pattern + r"|https?://[^\s<>\u00a0]+", re.DOTALL)
MATH_LABEL = re.compile(r"(?<!\\)\\text\{([^{}\\]+)\}")
TEX_TEXT_ESCAPES = {
    **{symbol: "\\" + symbol for symbol in "#$%&_{}"},
    "\\": r"\textbackslash{}",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}
ALT = re.compile(r'[ \t\r\n]alt\s*=\s*"([^"]*)"', re.IGNORECASE)
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
SKIP = {"pre", "script", "style"}
ATOMIC = VOID | {"code", "math", "svg"}
BREAKS = SKIP | set(
    "blockquote caption dd div dl dt figure figcaption h1 h2 h3 h4 h5 h6 li "
    "ol p table tbody td text textpath tfoot th thead tr ul".split()
)


@dataclass
class Element:
    tag: str
    attrs: dict
    start: int
    content_start: int
    content_end: int
    end: int
    children: list = field(default_factory=list)

    def walk(self, *, stop_at_blocks=False):
        for child in self.children:
            if stop_at_blocks and "data-block-id" in child.attrs:
                continue
            yield child
            yield from child.walk(stop_at_blocks=stop_at_blocks)

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()


class Document(HTMLParser):
    """Find spans in the original HTML without rewriting its layout or markup."""

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0, *(match.end() for match in re.finditer("\n", source))]
        self.root = Element("document", {}, 0, 0, len(source), len(source))
        self.stack = [self.root]
        self.feed(source)
        self.close()
        if len(self.stack) != 1:
            raise ValueError(f"Unclosed HTML element <{self.stack[-1].tag}>")

    def source_offset(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def add_element(self, tag, attrs, self_closing):
        start = self.source_offset()
        after = start + len(self.get_starttag_text())
        element = Element(tag, dict(attrs), start, after, after, after)
        self.stack[-1].children.append(element)
        if tag not in VOID and not self_closing:
            self.stack.append(element)

    def handle_starttag(self, tag, attrs):
        self.add_element(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self.add_element(tag, attrs, True)

    def handle_endtag(self, tag):
        if self.stack[-1].tag != tag:
            raise ValueError(f"Unexpected </{tag}> at line {self.getpos()[0]}")
        element = self.stack.pop()
        element.content_end = self.source_offset()
        element.end = self.source.index(">", element.content_end) + 1


def text_runs(element):
    """Split at structural elements while keeping each inline phrase together."""
    start = element.content_start
    inline = []
    for child in element.children:
        nested_block = "data-block-id" in child.attrs
        if child.tag in BREAKS or nested_block:
            yield start, child.start, inline
            if child.tag not in SKIP and not nested_block:
                yield from text_runs(child)
            start, inline = child.end, []
        else:
            inline.append(child)
    yield start, element.content_end, inline


def escape_text(value, *, attribute=False):
    return escape(value, quote=attribute).replace("\N{NO-BREAK SPACE}", "&nbsp;")


def replace_spans(source, replacements):
    parts = []
    cursor = 0
    for start, end, replacement in sorted(replacements):
        if start < cursor:
            raise ValueError("Overlapping replacement spans")
        parts.extend((source[cursor:start], replacement))
        cursor = end
    parts.append(source[cursor:])
    return "".join(parts)


def tokenize(source, start, end, children):
    tokens = {}
    parts = []
    translatable = False
    next_token = 0

    def plain(raw):
        nonlocal translatable
        value = unescape(raw)
        translatable |= any(character.isalpha() for character in value)
        parts.append(value)

    def put_token(raw, *, paired=False):
        nonlocal next_token
        next_token += 1
        number = str(next_token)
        token = f"⟦{number}⟧"
        tokens[token] = raw
        parts.append(token)
        if paired:
            return f"⟦/{number}⟧"

    def text(raw):
        cursor = 0
        for match in PROTECTED.finditer(raw):
            plain(raw[cursor:match.start()])
            put_token(match.group())
            cursor = match.end()
        plain(raw[cursor:])

    def inline(lo, hi, elements):
        cursor = lo
        for element in elements:
            text(source[cursor:element.start])
            if element.tag in ATOMIC or element.end == element.content_start:
                put_token(source[element.start:element.end])
            else:
                close = put_token(source[element.start:element.content_start], paired=True)
                inline(element.content_start, element.content_end, element.children)
                tokens[close] = source[element.content_end:element.end]
                parts.append(close)
            cursor = element.end
        text(source[cursor:hi])

    inline(start, end, children)
    return "".join(parts), tokens, translatable


def is_json_literal(value):
    if not value.startswith(("{", "[")):
        return False
    try:
        return isinstance(json.loads(value), (dict, list))
    except json.JSONDecodeError:
        return False


class Extractor:
    def __init__(self, source):
        self.source = source
        self.replacements = []
        self.metadata = {}

    def register(self, identifier, start, end, tokens, *, attribute=False):
        self.replacements.append((start, end, f"<!--i18n:{identifier}-->"))
        if tokens or attribute:
            self.metadata[identifier] = {"tokens": tokens, "attribute": attribute}

    def add_runs(self, section_id, block_id, roots, strings):
        count = 0
        for root in roots:
            for start, end, children in text_runs(root):
                raw = self.source[start:end]
                value = raw.strip(" \r\n\t")
                if not value or is_json_literal(unescape(value)):
                    continue
                start += len(raw) - len(raw.lstrip(" \r\n\t"))
                end = start + len(value)
                text, tokens, translatable = tokenize(self.source, start, end, children)
                if translatable:
                    count += 1
                    key = f"{block_id}/{count}"
                    self.register(f"{section_id}/{key}", start, end, tokens)
                    strings[key] = text

    def extract_slide(self, section, number):
        section_id = section.attrs["data-id"]
        strings = {}
        for block in section.walk():
            kind = block.attrs.get("data-block-type")
            if kind in {"text", "table"}:
                children = block.walk(stop_at_blocks=True)
                content = next((child for child in children if child.has_class("sl-block-content")), None)
                if content:
                    self.add_runs(section_id, block.attrs["data-block-id"], [content], strings)
            elif kind in {"shape", "drawing"}:
                labels = [child for child in block.walk(stop_at_blocks=True) if child.tag == "text"]
                self.add_runs(section_id, block.attrs["data-block-id"], labels, strings)
            elif kind == "image":
                for image in block.walk(stop_at_blocks=True):
                    if image.tag != "img" or not image.attrs.get("alt", "").strip():
                        continue
                    tag = self.source[image.start:image.content_start]
                    match = ALT.search(tag)
                    if not match or unescape(match[1]) != image.attrs["alt"]:
                        raise ValueError(f"Cannot locate image alt text in {section_id}")
                    key = f"{block.attrs['data-block-id']}/alt"
                    self.register(
                        f"{section_id}/{key}",
                        image.start + match.start(1),
                        image.start + match.end(1),
                        {},
                        attribute=True,
                    )
                    strings[key] = image.attrs["alt"]
        return {"number": number, "id": section_id, "strings": strings}

    def extract(self):
        if SLOT.search(self.source) or TOKEN.search(self.source):
            raise ValueError("The source already contains reserved translation markers")
        tree = list(Document(self.source).root.walk())
        title = next(element for element in tree if element.tag == "title")
        deck = next(element for element in tree if element.has_class("slides"))
        self.register("document/title", title.content_start, title.content_end, {})
        slides = [element for element in deck.walk() if element.tag == "section"]
        catalog = {
            "title": unescape(self.source[title.content_start:title.content_end]),
            "slides": [self.extract_slide(slide, number) for number, slide in enumerate(slides, 1)],
        }
        return replace_spans(self.source, self.replacements), catalog, self.metadata


class UniqueKeysLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            name = self.construct_object(key, deep=deep)
            if name in seen:
                raise ValueError(f"Duplicate YAML key {name!r} at line {key.start_mark.line + 1}")
            seen.add(name)
        return super().construct_mapping(node, deep=deep)


def flatten(catalog):
    if not isinstance(catalog, dict) or set(catalog) - {"math_labels"} != {"title", "slides"}:
        raise ValueError("Expected title, slides, and optional math_labels in YAML")
    if not isinstance(catalog["slides"], list):
        raise ValueError("Expected a list of slides")
    entries = {"document/title": catalog["title"]}
    slide_ids = set()
    for slide in catalog["slides"]:
        if not isinstance(slide, dict) or set(slide) != {"number", "id", "strings"}:
            raise ValueError("Each slide needs number, id, and strings")
        slide_id = slide["id"]
        if not isinstance(slide_id, str) or slide_id in slide_ids:
            raise ValueError(f"Invalid or repeated slide ID {slide_id!r}")
        slide_ids.add(slide_id)
        if not isinstance(slide["strings"], dict):
            raise ValueError(f"{slide_id}: strings must be a mapping")
        for key, value in slide["strings"].items():
            if not isinstance(key, str):
                raise ValueError(f"{slide_id}: string IDs must be text")
            identifier = f"{slide_id}/{key}"
            if identifier in entries:
                raise ValueError(f"Repeated string ID {identifier!r}")
            entries[identifier] = value
    for identifier, value in entries.items():
        if not isinstance(value, str):
            raise ValueError(f"{identifier}: expected a YAML string")
    return entries


def render_text(identifier, value, spec):
    tokens = spec.get("tokens", {})
    attribute = spec.get("attribute", False)
    matches = list(TOKEN.finditer(value))
    expected = Counter(tokens.keys())
    if Counter(match[0] for match in matches) != expected:
        raise ValueError(f"{identifier}: keep each inline placeholder exactly once")
    parts = []
    opened = []
    cursor = 0
    for match in matches:
        closing, number = match.groups()
        if closing:
            if not opened or opened.pop() != number:
                raise ValueError(f"{identifier}: inline placeholders are not properly nested")
        elif f"⟦/{number}⟧" in tokens:
            opened.append(number)
        parts.extend((escape_text(value[cursor:match.start()], attribute=attribute), tokens[match[0]]))
        cursor = match.end()
    parts.append(escape_text(value[cursor:], attribute=attribute))
    return "".join(parts)


def localize_math_labels(source, labels):
    if not isinstance(labels, dict) or not all(
        isinstance(original, str) and isinstance(translation, str)
        for original, translation in labels.items()
    ):
        raise ValueError("math_labels must map original labels to translated text")
    if not labels:
        return source
    deck = next(element for element in Document(source).root.walk() if element.has_class("slides"))
    math_blocks = [
        (element.content_start, element.content_end)
        for element in deck.walk()
        if element.has_class("math-input")
    ]
    inline_math = [
        match.span()
        for match in INLINE_MATH.finditer(source, deck.content_start, deck.content_end)
        if not any(start <= match.start() < end for start, end in math_blocks)
    ]
    found = set()
    replacements = []
    for start, end in [*math_blocks, *inline_math]:
        for match in MATH_LABEL.finditer(source, start, end):
            label = unescape(match[1])
            if label in labels:
                found.add(label)
                literal = "".join(TEX_TEXT_ESCAPES.get(char, char) for char in labels[label])
                replacements.append((*match.span(1), escape_text(literal)))
    if missing := labels.keys() - found:
        raise ValueError(f"Unknown math labels: {sorted(missing)}")
    return replace_spans(source, replacements)


def compose(template, catalog, metadata, locale):
    entries = flatten(catalog)
    slots = SLOT.findall(template)
    if len(set(slots)) != len(slots):
        raise ValueError("Duplicate text markers in the template")
    missing = set(slots) - entries.keys()
    unknown = entries.keys() - set(slots)
    if missing or unknown:
        raise ValueError(f"Catalog does not match the template (missing: {sorted(missing)}, unknown: {sorted(unknown)})")

    def substitute(match):
        identifier = match[1]
        return render_text(identifier, entries[identifier], metadata.get(identifier, {}))

    if locale != "en":
        template = re.sub(r'(<(?:html|div class="reveal")\s+lang=)"en"', rf'\1"{locale}"', template)
    return localize_math_labels(SLOT.sub(substitute, template), catalog.get("math_labels", {}))


def lecture_names(requested, directory):
    names = requested or sorted(path.name for path in directory.iterdir() if path.is_dir() and LECTURE.fullmatch(path.name))
    if not names or any(not LECTURE.fullmatch(name) for name in names):
        raise ValueError("Select lecture directories named lecture01, lecture02, and so on")
    return list(dict.fromkeys(names))


def extract_lectures(names):
    destinations = {name: CATALOGS / name for name in names}
    for name, destination in destinations.items():
        if destination.exists():
            raise ValueError(f"{name}: translation directory already exists")
    prepared = []
    for name, destination in destinations.items():
        source = (ROOT / name / "index.html").read_bytes().decode("utf-8")
        template, catalog, metadata = Extractor(source).extract()
        rendered = compose(template, catalog, metadata, "en")
        if rendered != source:
            offset = next((i for i, pair in enumerate(zip(source, rendered)) if pair[0] != pair[1]), min(len(source), len(rendered)))
            raise ValueError(f"{name}: English round trip differs near {source[offset:offset+45]!r} → {rendered[offset:offset+45]!r}")
        prepared.append((name, destination, template, catalog, metadata))
    for name, destination, template, catalog, metadata in prepared:
        destination.mkdir(parents=True)
        (destination / "template.html").write_bytes(template.encode("utf-8"))
        (destination / "en.yaml").write_text(yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")
        (destination / "inline.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{name}: extracted {len(flatten(catalog))} strings")


def write_reader(output):
    modules = [
        ("模块 1 · 课程导论与阅读", range(1, 3)),
        ("模块 2 · 开发与运行框架", range(3, 7)),
        ("模块 3 · 数据与评估", range(7, 11)),
        ("模块 4 · 反思与写作", range(11, 13)),
    ]
    sections = []
    first = None
    for module, lectures in modules:
        links = []
        for number in lectures:
            name = f"lecture{number:02}"
            path = f"{name}/index.html"
            if not (output / path).is_file():
                continue
            html = (output / path).read_text(encoding="utf-8")
            title = unescape(re.search(r"<title>(.*?)</title>", html).group(1)).split("｜", 1)[-1]
            label = title.split("：", 1)[-1]
            current = ' aria-current="page"' if first is None else ""
            first = first or {"title": title, "deck": path}
            links.append(
                f'<li><a href="{path}" data-lecture="{name}" data-title="{escape(title)}"{current}>'
                f'<span class="lecture-number">{number:02}</span><span>{escape(label)}</span></a></li>'
            )
        if links:
            sections.append(f'<section class="module"><h2>{module}</h2><ul>{"".join(links)}</ul></section>')
    if first is None:
        return
    reader = (PRESENTATION / "reader.html").read_text(encoding="utf-8")
    reader = reader.replace("<!--reader:contents-->", "\n        ".join(sections))
    for field, value in first.items():
        reader = reader.replace(f"<!--reader:{field}-->", escape(value))
    assets = output / "reader"
    assets.mkdir(exist_ok=True)
    for name in ("reader.css", "reader.js", "OFL-WenKai.txt"):
        shutil.copyfile(PRESENTATION / name, assets / name)
    shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
    shutil.copyfile(PRESENTATION / "about.html", output / "about.html")
    (output / "index.html").write_text(reader, encoding="utf-8")


def compose_lectures(names, locale):
    prepared = []
    for name in names:
        directory = CATALOGS / name
        template = (directory / "template.html").read_bytes().decode("utf-8")
        catalog = yaml.load((directory / f"{locale}.yaml").read_text(encoding="utf-8"), Loader=UniqueKeysLoader)
        metadata = json.loads((directory / "inline.json").read_text(encoding="utf-8"))
        prepared.append((name, compose(template, catalog, metadata, locale)))
    output = ROOT / "build" / locale
    output.mkdir(parents=True, exist_ok=True)
    for name, html in prepared:
        destination = output / name
        with TemporaryDirectory(dir=output) as temporary:
            temporary = Path(temporary)
            deck = temporary / "deck"
            deck.mkdir()
            shutil.copytree(ROOT / name / "assets", deck / "assets")
            if locale == "zh-Hans":
                for asset in ("deck.css", "layout.css", "course-kai.woff2", "OFL-WenKai.txt"):
                    shutil.copyfile(PRESENTATION / asset, deck / "assets" / asset)
                html = html.replace("</head>", '  <link rel="stylesheet" href="assets/deck.css">\n</head>', 1)
                html = html.replace(
                    "Reveal.initialize({",
                    'Reveal.initialize({\n      "scrollActivationWidth": null,\n      "controlsTutorial": false,',
                    1,
                )
            (deck / "index.html").write_bytes(html.encode("utf-8"))
            previous = temporary / "previous"
            if destination.exists():
                destination.rename(previous)
            try:
                deck.rename(destination)
            except OSError:
                if previous.exists():
                    previous.rename(destination)
                raise
        print(f"{name}: {destination.relative_to(ROOT) / 'index.html'}")
    if locale == "zh-Hans":
        write_reader(output)


def main():
    parser = argparse.ArgumentParser(description="Extract and compose slide translations.")
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract", help="create templates and English catalogs")
    extract.add_argument("lectures", nargs="*")
    build = commands.add_parser("compose", help="render the specified locale into build/")
    build.add_argument("lectures", nargs="*")
    build.add_argument("--locale", default="en")
    args = parser.parse_args()
    try:
        if args.command == "extract":
            extract_lectures(lecture_names(args.lectures, ROOT))
        else:
            if not LOCALE.fullmatch(args.locale):
                raise ValueError(f"Invalid locale {args.locale!r}")
            compose_lectures(lecture_names(args.lectures, CATALOGS), args.locale)
    except (ValueError, KeyError, OSError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
