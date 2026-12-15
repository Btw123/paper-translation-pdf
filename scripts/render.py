"""Render translated Markdown with independently embedded scholarly figures."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pymupdf
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate


def markup(value, heading=False):
    value = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', value).replace('**', '').replace('`', '')
    for glyphs, normal, tag in [
        ('₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎', '0123456789+-=()', 'sub'),
        ('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾', '0123456789+-=()', 'sup'),
    ]:
        mapping = str.maketrans(glyphs, normal)
        value = re.sub(f'[{glyphs}]+', lambda match: f'<{tag}>' + match[0].translate(mapping) + f'</{tag}>', value)
    parts = []
    for chunk in re.split(r'(</?(?:sub|sup)>)', value):
        if re.fullmatch(r'</?(?:sub|sup)>', chunk):
            parts.append(chunk)
            continue
        times = 'TimesBold' if heading else 'TimesNR'
        chinese = 'SimHei' if heading else 'SimSun'
        current_face = None
        run = []
        for char in chunk:
            candidates = (chinese, times) if ord(char) >= 0x2e80 or char in '，。；：？！“”‘’' else (times, chinese)
            face = next((name for name in candidates if pdfmetrics.getFont(name).face.charToGlyph.get(ord(char))), None)
            if face is None:
                raise ValueError(f'No font glyph for {char!r} (U+{ord(char):04X})')
            if current_face is not None and current_face != face:
                parts.append(f'<font name="{current_face}">{escape("".join(run))}</font>')
                run = []
            current_face = face
            run.append(char)
        if run:
            parts.append(f'<font name="{current_face}">{escape("".join(run))}</font>')
    return ''.join(parts)


def crop(source, item, target, dpi):
    page_number = item['page']
    if source is None or not 1 <= page_number <= len(source):
        raise ValueError(f'Invalid source page: {page_number}')
    left, top, right, bottom = item['bbox']
    if not (0 <= left < right <= 1000 and 0 <= top < bottom <= 1000):
        raise ValueError(f'Invalid normalized bbox: {item["bbox"]}')
    page = source[page_number - 1]
    rect = page.rect
    box = pymupdf.Rect(left * rect.width / 1000, top * rect.height / 1000,
                       right * rect.width / 1000, bottom * rect.height / 1000)
    page.get_pixmap(clip=box, dpi=dpi, alpha=False).save(target)
    return box.width / mm


def asset_flow(path, width_mm, caption, styles):
    pic = Image(str(path), hAlign='CENTER')
    scale = min(min(169, width_mm) * mm / pic.imageWidth, 190 * mm / pic.imageHeight)
    pic.drawWidth = pic.imageWidth * scale
    pic.drawHeight = pic.imageHeight * scale
    pic.spaceBefore = pic.spaceAfter = 2 * mm
    flows = [pic]
    if caption:
        flows.append(Paragraph(markup(caption), styles['caption']))
    return KeepTogether(flows)


def build(args, source, work):
    for name, file in [('SimSun', 'simsun.ttc'), ('SimHei', 'simhei.ttf'),
                       ('TimesNR', 'times.ttf'), ('TimesBold', 'timesbd.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(args.fonts / file)))

    manifest = json.loads(args.assets.read_text(encoding='utf-8-sig')) if args.assets else {}
    styles = {
        'title': ParagraphStyle('Title', fontName='SimHei', fontSize=17, leading=24, alignment=TA_CENTER, spaceAfter=7*mm, wordWrap='CJK', keepWithNext=True),
        'body': ParagraphStyle('Body', fontName='SimSun', fontSize=9.5, leading=15, alignment=TA_JUSTIFY, firstLineIndent=19, spaceAfter=2.3*mm, wordWrap='CJK'),
        'caption': ParagraphStyle('Caption', fontName='SimSun', fontSize=8.2, leading=11, alignment=TA_CENTER, spaceAfter=3*mm, wordWrap='CJK'),
    }
    for level, size in [(2, 13), (3, 11.5), (4, 10.5)]:
        styles[level] = ParagraphStyle(f'Heading{level}', fontName='SimHei', fontSize=size, leading=size+5, spaceBefore=4*mm, spaceAfter=2*mm, keepWithNext=True, wordWrap='CJK')
    styles['list'] = ParagraphStyle('List', parent=styles['body'], leftIndent=7*mm, firstLineIndent=-5*mm)

    story = []
    used = set()
    image_count = 0
    title = args.markdown.stem
    markdown = args.markdown.read_text(encoding='utf-8-sig')
    for block in re.split(r'\n[ \t]*\n', markdown.strip()):
        for line in re.split(r'\n(?=#{1,4} |\[\[asset:|!\[|\d+[.)] )', block):
            line = ' '.join(line.splitlines()).strip()
            if match := re.fullmatch(r'\[\[asset:([\w.-]+)\]\]', line):
                key = match[1]
                if key in used or key not in manifest:
                    raise ValueError(f'Duplicate or undeclared asset: {key}')
                used.add(key)
                item = manifest[key]
                if 'path' in item:
                    path = args.assets.parent / item['path']
                    default_width = 169
                else:
                    path = work / f'crop-{image_count}.png'
                    default_width = crop(source, item, path, args.dpi)
                story.append(asset_flow(path, item.get('width_mm', default_width), item.get('caption'), styles))
                image_count += 1
            elif match := re.fullmatch(r'!\[([^\]]*)\]\(<?([^)>]+)>?\)', line):
                story.append(asset_flow(args.markdown.parent / match[2], 169, match[1], styles))
                image_count += 1
            elif match := re.fullmatch(r'(#{1,4})\s+(.+)', line):
                level = len(match[1])
                if level == 1:
                    title = match[2]
                story.append(Paragraph(markup(match[2], True), styles['title' if level == 1 else level]))
            elif line:
                if '[[asset:' in line or line.startswith(('$$', '<table', '|')):
                    raise ValueError(f'Unsupported or misplaced block: {line[:100]}')
                style = 'list' if re.match(r'^\d+[.)] ', line) else 'body'
                story.append(Paragraph(markup(line), styles[style]))
    if used != set(manifest):
        raise ValueError(f'Unused asset IDs: {sorted(set(manifest) - used)}')

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setStrokeGray(.72)
        canvas.setLineWidth(.35)
        if args.header:
            y = A4[1] - 12*mm
            canvas.line(18*mm, y, A4[0]-18*mm, y)
            canvas.setFont('TimesNR', 7.5)
            canvas.drawString(18*mm, y + 2.5*mm, args.header)
        canvas.setFont('TimesNR', 7.5)
        canvas.drawCentredString(A4[0]/2, 9*mm, str(doc.page))
        canvas.restoreState()

    draft = work / 'rendered.pdf'
    document = SimpleDocTemplate(str(draft), pagesize=A4, title=re.sub(r'<[^>]*>', '', title),
                                 leftMargin=18*mm, rightMargin=18*mm, topMargin=17*mm, bottomMargin=17*mm)
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    with pymupdf.open(draft) as pdf:
        body = ''.join(page.get_text() for page in pdf)
        pictures = sum(len(page.get_image_info()) for page in pdf)
        fonts = {font[0]: font[3] for page in pdf for font in page.get_fonts()}
        embedded = {name for xref, name in fonts.items() if pdf.extract_font(xref)[3]}
        if not re.search(r'[\u4e00-\u9fff]', body) or pictures != image_count:
            raise ValueError('Chinese text extraction or independent asset count failed')
        if not any('SimSun' in name for name in embedded):
            raise ValueError('SimSun was not embedded')
        print(f'Pages: {len(pdf)}, independent assets: {pictures}, embedded fonts: {sorted(embedded)}')
    with args.output.open('xb') as output:
        output.write(draft.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('markdown', type=Path)
    parser.add_argument('-o', '--output', required=True, type=Path)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--assets', type=Path)
    parser.add_argument('--fonts', type=Path, default=Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts')
    parser.add_argument('--dpi', type=int, default=450)
    parser.add_argument('--header', default='')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output already exists')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as directory:
        if args.source:
            with pymupdf.open(args.source) as source:
                build(args, source, Path(directory))
        else:
            build(args, None, Path(directory))


if __name__ == '__main__':
    main()
