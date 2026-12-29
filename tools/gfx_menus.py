"""The system_test menu atlas: gfx/menus.tsv -> gfx/out/menus/*.png.

  python -X utf8 tools/gfx_menus.py
"""
from gfx_keyguides import NARROW, SANS, SERIF, pixel_mask, run, text_mask

GREY, WHITE, TAG = (128, 128, 128), (255, 255, 255), (81, 58, 55)


def draw(sheet, rect, text, style):
    x, y, w, h = rect
    box = sheet.ink(rect)
    if style in ('pix', 'box'):
        sheet.erase(rect)
        mask = pixel_mask(text, 9)
        at = (x + (w - mask.width) // 2, y + (h - mask.height) // 2)
        if style == 'pix':
            sheet.put(at, mask, GREY)
        else:  # grey plate with the word cut out of it
            sheet.img.paste(GREY + (255,), (x, y + 1, x + w, y + h - 1))
            sheet.img.paste(sheet.clear, at, mask)
        return
    sheet.erase(rect)
    if style == 'tag':
        # narrow sans, as on the field tags: the serif was unreadable condensed into 40 px
        base, size = h - 7, 12 if w >= 40 else 10
        outline, scale = text_mask(text, NARROW, size, w, h, base, w, cx=w / 2, stroke=2)
        fill, _ = text_mask(text, NARROW, size, w, h, base, w - 4, cx=w / 2)
        sheet.put((x, y), outline, WHITE)
        sheet.put((x, y), fill, TAG)
        return scale
    font, size, colour = {'white': (SANS, 12, WHITE), 'grey11': (NARROW, 11, GREY), 'grey13': (SERIF, 13, GREY),
                          'grey18': (SERIF, 16, GREY)}[style]
    mask, scale = text_mask(text, font, size, w, h, box[3] - 1 - (style != 'white'), w, cx=w / 2)
    sheet.put((x, y), mask, colour)
    return scale


if __name__ == '__main__':
    run('menus', draw)
