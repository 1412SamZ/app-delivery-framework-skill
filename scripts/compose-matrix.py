#!/usr/bin/env python3
"""Platform-agnostic screenshot matrix composer & pixel-integrity gate.

Rejects blank/solid frames, optionally verifies pairwise distinctness (so failed
scrolls or stale fixtures never pass silently), and outputs a crisp labeled grid PNG.
Requires Pillow (`PIL`).
"""
import argparse
import json
import pathlib
import sys


def require_pillow():
    try:
        from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat
        return Image, ImageChops, ImageDraw, ImageFont, ImageStat
    except ImportError:
        raise SystemExit("FAIL: Pillow (PIL) is required (`python3 -m pip install pillow`)")


def load_font(ImageFont, size: int):
    for fp in [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        try:
            return ImageFont.truetype(fp, size)
        except Exception:
            pass
    return ImageFont.load_default()


def parse_box(raw):
    if not raw:
        return None
    parts = [int(x.strip()) for x in raw.split(",")] if isinstance(raw, str) else list(raw)
    if len(parts) != 4:
        raise SystemExit(f"FAIL: crop box must have 4 ints [x0,y0,x1,y1], got {raw}")
    return tuple(parts)


def main():
    parser = argparse.ArgumentParser(description="Compose a labeled UI review matrix and check pixel integrity.")
    parser.add_argument("--spec", help="JSON spec file: {title, out, cols?, min_stddev?, min_bytes?, items:[{label,path}], distinct?:[{a,b,box?,min_diff?}]}")
    parser.add_argument("--out", help="Output matrix PNG path (when not using --spec)")
    parser.add_argument("--title", default="UI Review Matrix", help="Header title")
    parser.add_argument("--cols", type=int, default=2, help="Grid column count")
    parser.add_argument("--min-bytes", type=int, default=1000, help="Minimum file size per shot")
    parser.add_argument("--min-stddev", type=float, default=6.0, help="Minimum RGB avg stddev (rejects blank/solid shots)")
    parser.add_argument("--assert-all-distinct", action="store_true", help="Fail if any two shots look identical")
    parser.add_argument("--min-diff", type=float, default=0.8, help="Minimum mean RGB abs diff for distinctness checks")
    parser.add_argument("--images", nargs="*", help="Input images (path or 'label=path')")
    args = parser.parse_args()

    Image, ImageChops, ImageDraw, ImageFont, ImageStat = require_pillow()

    if args.spec:
        spec = json.loads(pathlib.Path(args.spec).read_text(encoding="utf-8"))
        out_path = pathlib.Path(spec["out"])
        title = spec.get("title", "UI Review Matrix")
        cols = max(1, int(spec.get("cols", 2)))
        min_bytes = int(spec.get("min_bytes", args.min_bytes))
        min_stddev = float(spec.get("min_stddev", args.min_stddev))
        items = [(it["label"], pathlib.Path(it["path"])) for it in spec["items"]]
        distinct_checks = spec.get("distinct", [])
    else:
        if not args.out or not args.images:
            raise SystemExit("Usage: provide --spec <spec.json> OR (--out <matrix.png> --images <img1> <img2> ...)")
        out_path = pathlib.Path(args.out)
        title = args.title
        cols = max(1, args.cols)
        min_bytes = args.min_bytes
        min_stddev = args.min_stddev
        items = []
        for entry in args.images:
            if "=" in entry:
                lbl, p = entry.split("=", 1)
                items.append((lbl.strip(), pathlib.Path(p.strip())))
            else:
                p = pathlib.Path(entry)
                items.append((p.stem, p))
        distinct_checks = []
        if args.assert_all_distinct:
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    distinct_checks.append({"a": str(items[i][1]), "b": str(items[j][1]), "min_diff": args.min_diff})

    loaded = {}
    rendered_items = []
    for lbl, p in items:
        if not p.is_file():
            raise SystemExit(f"FAIL: missing image: {p}")
        sz = p.stat().st_size
        if sz < min_bytes:
            raise SystemExit(f"FAIL: {p.name} too small ({sz}B < {min_bytes}B)")
        im = Image.open(p).convert("RGB")
        st = ImageStat.Stat(im)
        avg_std = sum(st.stddev) / 3.0
        if avg_std < min_stddev:
            raise SystemExit(f"FAIL: {p.name} looks blank/solid (avg_stddev={avg_std:.2f} < {min_stddev})")
        loaded[str(p)] = im
        loaded[p.name] = im
        loaded[lbl] = im
        rendered_items.append((lbl, im))

    for chk in distinct_checks:
        ka, kb = str(chk["a"]), str(chk["b"])
        if ka not in loaded or kb not in loaded:
            raise SystemExit(f"FAIL: distinct check references unknown image: {ka} vs {kb}")
        a, b = loaded[ka], loaded[kb]
        box = parse_box(chk.get("box"))
        if box:
            a, b = a.crop(box), b.crop(box)
        if a.size != b.size:
            raise SystemExit(f"FAIL: size mismatch comparing {ka} {a.size} vs {kb} {b.size}")
        md = sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3.0
        thr = float(chk.get("min_diff", args.min_diff))
        if md < thr:
            raise SystemExit(f"FAIL: {ka} vs {kb} appear visually identical (mean_diff={md:.3f} < {thr})")
        print(f"DIFF OK {ka} vs {kb} (mean_diff={md:.2f})")

    rows = (len(rendered_items) + cols - 1) // cols
    tw = max(im.width for _, im in rendered_items)
    th = max(im.height for _, im in rendered_items)
    pad, hdr, cap_h = 16, 44, 28
    canvas = Image.new("RGB", (tw * cols + pad * (cols + 1), hdr + (th + cap_h) * rows + pad * (rows + 1)), (12, 10, 18))
    dr = ImageDraw.Draw(canvas)
    ft = load_font(ImageFont, 20)
    fl = load_font(ImageFont, 15)
    dr.text((pad, 12), title, font=ft, fill=(235, 232, 246))
    for i, (lbl, im) in enumerate(rendered_items):
        r, c = i // cols, i % cols
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap_h + pad)
        canvas.paste(im, (x, y))
        dr.text((x + 4, y + th + 6), lbl, font=fl, fill=(195, 192, 214))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"MATRIX OK {out_path} ({canvas.size[0]}x{canvas.size[1]}, items={len(rendered_items)})")


if __name__ == "__main__":
    main()
