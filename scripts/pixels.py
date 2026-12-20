"""Compact pixel lettering for the arcade SVGs. Each hex digit pair is one row."""
from html import escape

FONT = {
    '?':'0e110102040004',
    'A':'0e11111f111111', 'B':'1e11111e11111e', 'C':'0f10101010100f',
    'D':'1e11111111111e', 'E':'1f10101e10101f', 'F':'1f10101e101010',
    'G':'0f10101711110f', 'H':'1111111f111111', 'I':'1f04040404041f',
    'J':'0702020202120c', 'K':'11121418141211', 'L':'1010101010101f',
    'M':'111b1515111111', 'N':'11191515131111', 'O':'0e11111111110e',
    'P':'1e11111e101010', 'Q':'0e11111115120d', 'R':'1e11111e141211',
    'S':'0f10100e01011e', 'T':'1f040404040404', 'U':'1111111111110e',
    'V':'11111111110a04', 'W':'1111111515150a', 'X':'11110a040a1111',
    'Y':'11110a04040404', 'Z':'1f01020408101f', '0':'0e11131519110e',
    '1':'040c040404040e', '2':'1e01010e10101f', '3':'1e01010e01011e',
    '4':'02060a121f0202', '5':'1f10101e01011e', '6':'0e10101e11110e',
    '7':'1f010102040808', '8':'0e11110e11110e', '9':'0e11110f01010e',
    '-':'0000001f000000', '/':'01010204081010', '.':'00000000000c0c',
    '+':'0004041f040400', ':':'000c0c000c0c00', '>':'00100804081000',
    ' ':'00000000000000', '_':'0000000000001f', '!':'04040404040004',
}


def label(words, x, y, size, color, anchor='start', spacing=1, bold=False):
    """Render as one SVG path, independent of fonts installed on the viewer."""
    width = len(words) * (5 + spacing) - spacing
    x -= size * width * {'start': 0, 'middle': .5, 'end': 1}[anchor]
    path = []
    for index, letter in enumerate(words.upper()):
        for row, pixels in enumerate(bytes.fromhex(FONT[letter])):
            bits = f'{pixels:05b}'
            col = 0
            while '1' in bits[col:]:
                start = bits.index('1', col)
                col = (bits + '0').index('0', start)
                path.append(f'M{index * (5 + spacing) + start} {row}h{col-start}v1H{index * (5 + spacing) + start}z')
    stroke = f' stroke="{color}" stroke-width=".28"' if bold else ''
    return (f'<path transform="translate({x:g} {y:g}) scale({size:g})" fill="{color}"{stroke} '
            f'aria-label="{escape(words)}" d="{"".join(path)}"/>')
