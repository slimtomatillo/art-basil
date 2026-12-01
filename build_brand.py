"""Build a re-branded copy of the site, so two names can be live at the same time.

    python build_brand.py peachtart        # reads brands/peachtart.json, writes dist/peachtart/

The site in docs/ is never changed. The copy gets the new name, domain, storage keys, logo,
favicon and share image, and (while the brand file says "noindex") a noindex tag and header so
search engines skip it until it is ready. Both copies read the same event data. The build fails
if the old name is still anywhere in the copy, so a missed spot can't ship.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEXT_SUFFIXES = {'.html', '.js', '.css', '.md', '.svg', '.txt', '.xml'}
SKIP_DIRS = {'vendor', 'data'}            # third-party code and event data are copied as they are


def _is_text_target(rel, also_rewrite):
    if rel.as_posix() in also_rewrite:
        return True
    return rel.suffix in TEXT_SUFFIXES and not (set(rel.parts) & SKIP_DIRS)


def rewrite(text, replace, keep):
    for i, k in enumerate(keep):
        text = text.replace(k, f'\x00K{i}\x00')
    for old, new in replace:
        text = text.replace(old, new)
    for i, k in enumerate(keep):
        text = text.replace(f'\x00K{i}\x00', k)
    return text


def build(brand, src, dst, root=ROOT):
    """Write the branded copy of `src` into `dst` (replaced if it exists). Returns a list of
    leftover old-name hits as 'path: text' strings; empty means the copy is clean."""
    src, dst = Path(src), Path(dst)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    for name in brand.get('drop', []):
        target = dst / name
        if target.is_file():
            target.unlink()
    for rel_path in sorted(p for p in dst.rglob('*') if p.is_file()):
        rel = rel_path.relative_to(dst)
        if not _is_text_target(rel, brand.get('also_rewrite', [])):
            continue
        original = rel_path.read_text(encoding='utf-8')
        changed = rewrite(original, brand['replace'], brand.get('keep', []))
        if brand.get('noindex') and rel.suffix == '.html':
            changed = re.sub(r'<head>', '<head>\n    <meta name="robots" content="noindex">', changed, count=1)
        if changed != original:
            rel_path.write_text(changed, encoding='utf-8')
    for target, source in brand.get('overlay', {}).items():
        out = dst / target
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(root) / source, out)
    if brand.get('noindex'):
        (dst / '_headers').write_text('/*\n  X-Robots-Tag: noindex\n', encoding='utf-8')
    return leftovers(brand, dst)


def leftovers(brand, dst):
    pattern = re.compile(brand['forbidden'], re.IGNORECASE)
    keep = brand.get('keep', [])
    hits = []
    for rel_path in sorted(p for p in Path(dst).rglob('*') if p.is_file()):
        rel = rel_path.relative_to(dst)
        if not _is_text_target(rel, brand.get('also_rewrite', [])):
            continue
        text = rel_path.read_text(encoding='utf-8')
        for k in keep:
            text = text.replace(k, '')
        for m in pattern.finditer(text):
            line = text.count('\n', 0, m.start()) + 1
            hits.append(f'{rel}:{line}: {m.group(0)}')
    return hits


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    brand = json.loads((ROOT / 'brands' / f'{argv[1]}.json').read_text(encoding='utf-8'))
    out = ROOT / brand['output']
    hits = build(brand, ROOT / 'docs', out)
    if hits:
        print('The old name is still in the copy:')
        print('\n'.join(hits))
        return 1
    print(f'Built {out.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
