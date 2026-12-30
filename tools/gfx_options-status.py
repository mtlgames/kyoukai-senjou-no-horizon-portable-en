"""Status headings and option menu labels: gfx/options-status.tsv -> gfx/out/options-status/*.png.

  python -X utf8 tools/gfx_options-status.py
"""
from gfx_keyguides import NARROWR, SANS, run, text_mask

GREY = (128, 128, 128)


def draw(sheet, rect, text, style):
    x, y, w, h = rect
    box = sheet.ink(rect)
    sheet.erase(rect)
    # the status sheet's own English is heavy: thicken Liberation a little to match
    font, size, stroke = (SANS, 12, 0.3) if style == 'status' else (NARROWR, 13, 0)
    limit = w - 8             # the grey status cell is narrower than the picture; the option labels start at the screen's edge
    mask, scale = text_mask(text, font, size, w, h, min(box[3] - 1, h - 3), limit, cx=w / 2, stroke=stroke)
    sheet.put((x, y), mask, GREY)
    return scale


if __name__ == '__main__':
    run('options-status', draw)
