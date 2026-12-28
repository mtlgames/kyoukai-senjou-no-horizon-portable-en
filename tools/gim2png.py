"""Decode every unique GIM of work/gim to work/gimpng/<key>.png (for OCR and contact sheets).

  python -X utf8 tools/gim2png.py
"""
import glob
import os
import sys

from PIL import Image

from skill import SKILL

sys.path.append(os.path.join(SKILL, 'scripts'))
import gim  # noqa: E402

os.makedirs('work/gimpng', exist_ok=True)
failed = 0
for path in glob.glob('work/gim/*.gim'):
    key = os.path.splitext(os.path.basename(path))[0]
    data = open(path, 'rb').read()
    try:
        img = gim.parse(data)[0]
        w, h, rows = gim.to_rgba(data, img)
        out = Image.frombytes('RGBA', (w, h), b''.join(rows))
        # flatten on mid grey so white and black lettering both show
        Image.alpha_composite(Image.new('RGBA', out.size, (96, 96, 96, 255)), out).convert('RGB').save(
            'work/gimpng/%s.png' % key)
    except Exception as e:
        failed += 1
        print(key, e)
print('failed', failed)
