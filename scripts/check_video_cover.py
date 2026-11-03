#!/usr/bin/env python3
# coding: utf-8
"""Read-only cover dimensions and opacity check. Requires Pillow, no image edits.

Exit 0: covered file checks complete; 2: dimensions/opacity failed; 1: input error.
This does not assess composition, expression, wording, or platform upload.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path


def inspect_cover(path, width, height):
    from PIL import Image
    path = Path(path)
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    with Image.open(io.BytesIO(payload)) as picture:
        picture.load()
        actual_size, mode, fmt = picture.size, picture.mode, picture.format
        histogram = picture.convert('RGBA').getchannel('A').histogram()
    nonopaque = sum(histogram[:255])
    flags = []
    if actual_size != (width, height):
        flags.append('dimensions_mismatch')
    if nonopaque:
        flags.append('nonopaque_pixels')
    return {
        'status': 'cover_file_checks_failed' if flags else 'cover_file_checks_complete',
        'path': str(path.resolve()), 'sha256': digest,
        'format': fmt, 'mode': mode, 'size': list(actual_size),
        'expectedSize': [width, height], 'nonopaquePixels': nonopaque,
        'fullyTransparentPixels': histogram[0],
        'partlyTransparentPixels': sum(histogram[1:255]), 'flags': flags,
        'limits': 'Dimensions and decoded opacity only; no image changes, visual quality or upload verdict.'
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cover', required=True)
    parser.add_argument('--width', required=True, type=int)
    parser.add_argument('--height', required=True, type=int)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    if args.width <= 0 or args.height <= 0:
        parser.error('width and height must be positive')
    try:
        result = inspect_cover(args.cover, args.width, args.height)
        code = 2 if result['flags'] else 0
    except Exception as error:
        result = {'status': 'input_error', 'path': args.cover,
                  'error': f'{type(error).__name__}: {error}'}
        code = 1
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
