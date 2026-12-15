"""Prepare local translation batches, or assemble reviewed Markdown batches."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

import pymupdf


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in text if c.isalnum())


def locate(root, title):
    target = normalized(title)
    if not target:
        raise ValueError("Empty title")
    matches = []
    for path in root.glob("storage/*/*.pdf"):
        if target not in normalized(path.stem):
            continue
        with pymupdf.open(path) as pdf:
            if (target == normalized(pdf.metadata.get("title") or "")
                    or target in normalized(pdf[0].get_text())):
                matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Verified filename candidates: {matches}. Resolve via Zotero and pass --pdf.")
    return matches[0]


def read_cache(path, pdf_path, parent):
    with ZipFile(path) as archive:
        source = json.loads(archive.read("_llm_source.json"))
        if (source.get("attachmentKey") != pdf_path.parent.name
                or source.get("sourceFilename") != pdf_path.name
                or (parent and source.get("parentItemKey") != parent)):
            raise ValueError(f"Cache identity conflict: {path}")
        return source, archive.read("full.md").decode("utf-8-sig"), json.loads(
            archive.read("content_list.json"))


def candidates(pdf, blocks):
    assets = {}
    for index, block in enumerate(blocks):
        kind = block["type"]
        if kind not in {"equation", "chart", "image", "table"}:
            continue
        page = pdf[block["page_idx"]]
        box = list(block["bbox"])
        if kind == "equation":
            tag = re.search(r"\\tag\s*\{([^}]+)\}", block.get("text", ""))
            if tag:
                for x, y, right, bottom, word, *_ in page.get_text("words"):
                    center = 500 * (y + bottom) / page.rect.height
                    if (word == f"({tag[1]})" and box[1] <= center <= box[3]
                            and x * 1000 / page.rect.width >= box[2]):
                        box[2] = min(1000, int(right * 1000 / page.rect.width) + 3)
                        break
        assets[f"{kind}-{index}"] = {
            "page": page.number + 1, "bbox": box,
            "source_caption": block.get(f"{kind}_caption", []),
            "source_formula": block.get("text", ""),
        }
    return assets


def batches(text):
    chunk = []
    size = 0
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        if chunk and size + len(paragraph) > 6000:
            yield "\n\n".join(chunk)
            chunk, size = [], 0
        chunk.append(paragraph)
        size += len(paragraph) + 2
    if chunk:
        yield "\n\n".join(chunk)


def prepare(args):
    path = (args.pdf or locate(args.root, args.title)).resolve()
    caches = []
    if args.cache:
        caches = [args.cache]
    elif not args.pdf_only and path.parent.parent.name == "storage":
        caches = [p for p in path.parent.parent.glob("*/*.zip") if p.stem == path.stem]
    if len(caches) > 1:
        raise ValueError(f"Choose a verified --cache: {caches}")
    info = {"pdf_path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "zotero_key": args.parent, "pdf_key": None}
    if path.parent.parent.name == "storage":
        info["pdf_key"] = path.parent.name
    with pymupdf.open(path) as pdf:
        info.update(pages=len(pdf), title=pdf.metadata.get("title"))
        pages = [page.get_text() for page in pdf]
        if caches:
            source, text, blocks = read_cache(caches[0], path, args.parent)
            info.update(zotero_key=source.get("parentItemKey"), cache=str(caches[0].resolve()))
            if {b["page_idx"] for b in blocks} != set(range(len(pdf))):
                raise ValueError("Cache page coverage mismatch. Verify PDF and use --pdf-only.")
            assets = candidates(pdf, blocks)
        else:
            text = "\n\n".join(pages)
            assets = {}
    if not text.strip():
        raise ValueError("No text. OCR the source PDF first.")
    parts = list(batches(text))
    info.update(parts=len(parts), replacement_characters=text.count("\ufffd"),
                page_text_lengths=list(map(len, pages)))
    work = args.work
    work.mkdir(parents=True, exist_ok=False)
    (work / "en").mkdir()
    (work / "zh").mkdir()
    for i, part in enumerate(parts, 1):
        (work / "en" / f"{i:04}.md").write_text(part, encoding="utf-8")
    for name, data in [("source", info), ("candidates", assets)]:
        (work / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    print(info, "asset candidates:", len(assets))


def assemble(work, status_only=False):
    info = json.loads((work / "source.json").read_text(encoding="utf-8"))
    if hashlib.sha256(Path(info["pdf_path"]).read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError("Source PDF changed")
    parts = []
    missing = []
    in_references = False
    for i in range(1, info["parts"] + 1):
        path = work / "zh" / f"{i:04}.md"
        original = (work / "en" / path.name).read_text(encoding="utf-8-sig").strip()
        text = path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""
        reference_heading = re.search(r"(?im)^#{1,4}\s+(?:references|bibliography)\s*$", original)
        body = original[:reference_heading.start()] if reference_heading else original
        copied_body = not in_references and text == original and len(body.split()) > 30
        if reference_heading:
            in_references = True
        if copied_body or not text or "\ufffd" in text or re.search(r"(?m)^\s*(?:TODO|待翻译|待译)\s*$", text):
            missing.append(path.name)
        parts.append(text)
    if status_only:
        print(f"Usable files: {len(parts)-len(missing)}/{len(parts)}")
        if missing:
            print(f"Translate or repair next: en/{missing[0]} -> zh/{missing[0]}")
        else:
            print("Check coverage, assemble, render and inspect the PDF.")
        return
    if missing:
        raise ValueError(f"Missing, copied, empty or damaged translations: {missing}")
    if not re.search(r"[\u4e00-\u9fff]", "".join(parts)):
        raise ValueError("No Chinese translation found")
    with (work / "translated.md").open("x", encoding="utf-8") as output:
        output.write("\n\n".join(parts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--title")
    mode.add_argument("--pdf", type=Path)
    mode.add_argument("--assemble", action="store_true")
    mode.add_argument("--status", action="store_true", help="Show the next batch to translate or repair")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--parent")
    cache = parser.add_mutually_exclusive_group()
    cache.add_argument("--cache", type=Path)
    cache.add_argument("--pdf-only", action="store_true")
    args = parser.parse_args()
    if args.assemble or args.status:
        assemble(args.work, args.status)
    else:
        prepare(args)
