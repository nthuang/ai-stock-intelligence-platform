"""Deterministic visible-HTML extraction and section-local exact-span chunks.

Offsets address immutable canonical extracted text, not HTML byte positions.
Raw HTML is retained separately by ingestion. Tables are preserved but excluded
from ordinary prose chunks because cell/footnote interpretation is not reliable.
External instructions remain untrusted evidence; nothing here executes them.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
import re
import unicodedata

PARSER_VERSION = 'sec-visible-html-v3'
CHUNKER_VERSION = 'section-paragraph-token-offset-v1'
ITEM = re.compile(r'^item\s+(\d{1,2}[a-c]?)\s*[.\-:—–]?\s*(.*)$', re.I)
PART = re.compile(r'^part\s+(i{1,3}|iv)\b[.\s:—–-]*(.*)$', re.I)


def digest(*values):
    return sha256(json.dumps(values, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split()).casefold()


@dataclass(frozen=True)
class Block:
    start: int
    end: int
    kind: str
    heading_level: int | None = None


@dataclass(frozen=True)
class Section:
    id: str
    heading: str | None
    parent_id: str | None
    item: str | None
    start: int
    end: int
    ambiguous: bool


@dataclass(frozen=True)
class ParsedDocument:
    raw_hash: str
    source_hash: str
    source_text: str
    blocks: tuple[Block, ...]
    sections: tuple[Section, ...]
    parser_version: str = PARSER_VERSION
    limitations: tuple[str, ...] = ('Tables retained separately; excluded from prose retrieval.',
        'Canonical extraction does not evaluate external CSS, images or PDF text.')


@dataclass(frozen=True)
class Chunk:
    id: str
    filing_id: str
    company: str
    section_id: str
    section_heading: str | None
    parent_section: str | None
    start: int
    end: int
    original_text: str
    normalized_text: str
    token_count: int
    content_hash: str
    parser_version: str
    chunking_version: str
    tokenizer_version: str


def parse_html(raw: bytes) -> ParsedDocument:
    if not isinstance(raw, bytes) or not raw or len(raw) > 30_000_000:
        raise ValueError('Supply a nonempty HTML document within 30 MB')
    from bs4 import BeautifulSoup, NavigableString, Tag
    # Inline XBRL can have an XML declaration but the visible body is HTML.
    from bs4 import XMLParsedAsHTMLWarning
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(raw, 'lxml')
    # Decompose parents before children without revisiting destroyed tags.
    for tag in list(soup.find_all(True)):
        if tag.decomposed or tag.attrs is None or tag.name is None:
            continue
        name = tag.name.lower()
        style = re.sub(r'\s+', '', tag.get('style', '')).lower()
        page_furniture = any(re.fullmatch(r'page[-_]?(?:header|footer|number|num)', value, re.I)
                             for value in tag.get('class', [])) or tag.get('role') in {'doc-pageheader','doc-pagefooter'}
        if (name in {'script','style','noscript','template','nav','header','footer','svg','form','ix:hidden','ix:header'}
                or page_furniture
                or tag.has_attr('hidden') or tag.get('aria-hidden', '').lower() == 'true'
                or re.search(r'(?:^|;)display:none(?:;|!important|$)', style)
                or re.search(r'(?:^|;)visibility:hidden(?:;|!important|$)', style)):
            tag.decompose()
    # DFIN small-type running headers can repeat on every page. Preserve
    # the first Part label if there is no separate body heading.
    body_parts = set()
    small = re.compile(r'font-size:\s*7\.5pt', re.I)
    for paragraph in soup.find_all('p'):
        match = PART.match(normalized(paragraph.get_text()))
        if match and not paragraph.find_parent('table') and not paragraph.find('span',style=small):
            body_parts.add('part '+match.group(1))
    last_part = None
    for label in list(soup.find_all('p')):
        if label.decomposed:
            continue
        part = normalized(label.get_text())
        if not re.fullmatch(r'part (?:i{1,3}|iv)(?:, (?:i{1,3}|iv))*', part):
            continue
        item = label.find_next_sibling('p')
        if (item and re.fullmatch(r'items? \d+[a-c]?(?:, \d+[a-c]?)*', normalized(item.get_text()))
                and all(p.find('span', style=small) for p in (label,item))):
            item.decompose()
            if part in body_parts or part == last_part or ',' in part:
                label.decompose()
        last_part = part
    for anchor in list(soup.find_all('a', href=True)):
        if str(anchor['href']).startswith('#') and normalized(anchor.get_text(' ',strip=True)) in {
            'table of contents','back to top','next page','previous page'}:
            anchor.decompose()
    for table in list(soup.find_all('table')):
        if table.decomposed:
            continue
        text = table.get_text(' ', strip=True)
        link_text = ' '.join(a.get_text(' ', strip=True) for a in table.find_all('a', href=True))
        item_links = [a for a in table.find_all('a', href=True)
                      if str(a['href']).startswith('#') and ITEM.match(a.get_text(' ', strip=True))]
        if text and len(link_text)/len(text) > .6 and len(item_links) >= 2:
            table.decompose()  # linked table of contents, not financial data
    pieces = []
    def clean(value):
        return re.sub(r'\s+', ' ', value).strip()
    def emit(value, kind='paragraph', level=None):
        value = clean(value) if kind != 'table' else value.strip()
        if value:
            pieces.append((value, kind, level))
    containers = {'html','body','main','article','section','div','center','blockquote','ul','ol','li','dl','dd','dt'}
    def inline(node):
        # Formatting spans can split a word. Only markup with an actual
        # line break or text whitespace should introduce a space.
        return ''.join(' ' if child.name == 'br' else str(child) if type(child) is NavigableString else ''
                       for child in node.descendants)
    def walk(node):
        if not isinstance(node, Tag):
            return
        if node.name == 'table':
            rows = []
            for row in node.find_all('tr'):
                # Nested tables are serialized by their outer cell, once only.
                if row.find_parent('table') is not node:
                    continue
                cells = [clean(cell.get_text(' ', strip=True)) for cell in row.find_all(['td','th'], recursive=False)]
                if cells:
                    rows.append('\t'.join(cells))
            emit('\n'.join(rows) if rows else node.get_text(' ', strip=True), 'table')
        elif re.fullmatch(r'h[1-6]', node.name or ''):
            emit(inline(node), 'heading', int(node.name[1]))
        elif node.name in containers or node.find(['p','div','table','h1','h2','h3','h4','h5','h6']):
            pending = []
            def flush():
                if pending:
                    emit(''.join(pending)); pending.clear()
            for child in node.children:
                if type(child) is NavigableString:
                    pending.append(str(child))
                elif isinstance(child, Tag):
                    if (child.name in containers or child.name in {'p','table','h1','h2','h3','h4','h5','h6'}
                            or child.find(['p','div','table','h1','h2','h3','h4','h5','h6'])):
                        flush(); walk(child)
                    elif child.name == 'br':
                        flush()
                    else:
                        pending.append(inline(child))
            flush()
        else:
            emit(inline(node))
    walk(soup.body or soup)
    if not pieces:
        raise ValueError('No visible filing text')
    # SEC Item/Part headings are commonly bold paragraphs rather than h-tags.
    pieces = [(value, 'heading' if kind != 'table' and len(value) <= 180 and (ITEM.match(value) or PART.match(value)) else kind,
               level or (1 if PART.match(value) else 2 if ITEM.match(value) else None))
              for value, kind, level in pieces]
    source = '\n\n'.join(value for value, _, _ in pieces)
    blocks, cursor = [], 0
    for value, kind, level in pieces:
        blocks.append(Block(cursor, cursor+len(value), kind, level))
        cursor += len(value)+2
    raw_hash = sha256(raw).hexdigest()
    headings = [(i, block, pieces[i][0]) for i, block in enumerate(blocks) if block.kind == 'heading']
    # Duplicate item labels within one Part are ambiguous; never select one as definitive.
    contexts, part = [], ''
    for i, block, value in headings:
        if PART.match(value):
            part = normalized(value)
        contexts.append((part, ITEM.match(value).group(1).lower() if ITEM.match(value) else normalized(value)))
    frequencies = Counter(contexts)
    sections, stack = [], []
    if not headings or headings[0][1].start > 0:
        sections.append(Section(digest(raw_hash, PARSER_VERSION, 'preamble'), None, None, None,
            0, headings[0][1].start if headings else len(source), True))
    for index, (_, block, heading) in enumerate(headings):
        while stack and stack[-1][0] >= block.heading_level:
            stack.pop()
        identifier = digest(raw_hash, PARSER_VERSION, block.start, heading)
        sections.append(Section(identifier, heading, stack[-1][1] if stack else None,
            ITEM.match(heading).group(1).lower() if ITEM.match(heading) else None,
            block.start, headings[index+1][1].start if index+1 < len(headings) else len(source),
            frequencies[contexts[index]] > 1))
        stack.append((block.heading_level, identifier))
    return ParsedDocument(raw_hash, sha256(source.encode()).hexdigest(), source, tuple(blocks), tuple(sections))


class PinnedTokenizer:
    """Local tokenizer-only loading; does not load ONNX or download assets."""
    def __init__(self, directory):
        from backend.filings.embeddings import validate_assets, MANIFEST
        from tokenizers import Tokenizer
        root = validate_assets(directory)
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.version = 'bge-wordpiece-' + MANIFEST['tokenizer_revision']

    def offsets(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False).offsets


def chunk_document(document, filing_id, company, tokenizer, *, size=384, overlap=48):
    """Paragraph-first windows; exact token offsets split oversized paragraphs.

    384 tokens leaves room within BGE's 512-token input for future explicit
    context presentation. The 48-token overlap keeps sentence edges recoverable.
    Tables act as hard boundaries. Overlap never crosses a section or table.
    """
    if not 16 <= size <= 480 or not 0 <= overlap < size // 2:
        raise ValueError('Chunk size must be 16–480; overlap less than half the size')
    chunks = []
    method = CHUNKER_VERSION + ':' + digest(size, overlap, tokenizer.version)[:16]
    def append(start, end, section):
        while start < end and document.source_text[start].isspace():
            start += 1
        while end > start and document.source_text[end-1].isspace():
            end -= 1
        original = document.source_text[start:end]
        count = len(tokenizer.offsets(original))
        if original and count:
            if count > size:
                raise ValueError('Tokenizer offsets produced an oversized chunk')
            content_hash = sha256(original.encode()).hexdigest()
            identifier = digest(filing_id, document.raw_hash, document.source_hash, section.id,
                                start, end, content_hash, document.parser_version, method)
            chunks.append(Chunk(identifier, filing_id, company, section.id, section.heading,
                section.parent_id, start, end, original, normalized(original), count, content_hash,
                document.parser_version, method, tokenizer.version))
    def windows(start, end, section):
        text = document.source_text[start:end]
        offsets = tokenizer.offsets(text)
        position = 0
        while position < len(offsets):
            last = min(position+size, len(offsets))
            # A WordPiece suffix can tokenize differently when it becomes the
            # beginning of a standalone substring. Count the ACTUAL embedding
            # input and shrink the endpoint while preserving exact source spans.
            while last > position:
                actual = len(tokenizer.offsets(text[offsets[position][0]:offsets[last-1][1]]))
                if actual <= size:
                    break
                last -= max(1,actual-size)
            if last <= position:
                raise ValueError('Tokenizer cannot represent a bounded exact source span')
            append(start+offsets[position][0], start+offsets[last-1][1], section)
            if last == len(offsets):
                break
            position = max(position+1,last-overlap)
    for section in document.sections:
        pending = []
        def flush():
            if pending:
                windows(pending[0].start, pending[-1].end, section)
                pending.clear()
        for block in document.blocks:
            if block.start < section.start or block.end > section.end:
                continue
            if block.kind == 'table':
                flush()
                continue
            if pending and len(tokenizer.offsets(document.source_text[pending[0].start:block.end])) > size:
                # Keep complete paragraph boundaries when possible. The last paragraph
                # overlaps only when small enough to leave room for the next block.
                previous = pending[-1]
                flush()
                if len(tokenizer.offsets(document.source_text[previous.start:previous.end])) <= overlap:
                    pending.append(previous)
            pending.append(block)
            if len(tokenizer.offsets(document.source_text[pending[0].start:pending[-1].end])) > size:
                flush()
        flush()
    return tuple(chunks)


def verify_excerpt(document, chunk, excerpt=None):
    """An ID alone is insufficient: verify offsets, immutable hashes and exact text."""
    text = document.source_text[chunk.start:chunk.end]
    if (document.source_hash != sha256(document.source_text.encode()).hexdigest()
            or text != chunk.original_text or sha256(text.encode()).hexdigest() != chunk.content_hash
            or chunk.parser_version != document.parser_version):
        raise ValueError('Filing evidence integrity failure')
    if excerpt is not None and (not excerpt or excerpt not in text):
        raise ValueError('Excerpt is not an exact stored source span')
    return text if excerpt is None else excerpt
