#!/usr/bin/env python3
"""The World in One Page -- Sunday 29 November 2026.

Draws a 1024x1024 newspaper-style summary of the day's world news with
only the Python standard library (a hand-written 5x7 bitmap font and a
minimal PNG encoder built on zlib/struct). Deterministic: no randomness,
no clock, no network.
"""

import os
import struct
import zlib

# ---------------------------------------------------------------- font ----
# A 5x7 bitmap font, drawn by hand for this entry. Each glyph is 7 rows
# of 5 cells; '#' is ink, '.' is blank.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "00000", "00000", "00000", "01100", "00000"),
    ";": ("00000", "01100", "00000", "00000", "01100", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_width(text, scale):
    """Pixel width of text drawn at the given scale (6 units per glyph)."""
    return len(text) * 6 * scale - scale


def draw_text(canvas, x, y, text, scale, color):
    """Draw upper-case text left-aligned at (x, y). Unknown chars -> space."""
    cx = x
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "1":
                    canvas.fill_rect(cx + col * scale, y + row * scale,
                                     scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_centered(canvas, x, y, width, text, scale, color):
    """Draw text centred in the band [x, x+width)."""
    w = text_width(text, scale)
    draw_text(canvas, x + max(0, (width - w) // 2), y, text, scale, color)


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    limit = max(1, max_width // (6 * scale))
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split(" ")
        line = ""
        for word in words:
            trial = word if not line else line + " " + word
            if len(trial) <= limit:
                line = trial
            else:
                if line:
                    lines.append(line)
                # A single over-long word is hard-split.
                while len(word) > limit:
                    lines.append(word[:limit])
                    word = word[limit:]
                line = word
        if line:
            lines.append(line)
    return lines


# -------------------------------------------------------------- canvas ----
class Canvas:
    """A plain RGB pixel buffer with rectangle and shape helpers."""

    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.pixels = bytearray(background * (width * height))

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            start = (yy * self.width + x0) * 3
            self.pixels[start:start + len(row)] = row

    def fill_circle(self, cx, cy, radius, color):
        for yy in range(cy - radius, cy + radius + 1):
            for xx in range(cx - radius, cx + radius + 1):
                dx = xx - cx
                dy = yy - cy
                if dx * dx + dy * dy <= radius * radius:
                    self.fill_rect(xx, yy, 1, 1, color)

    def draw_star(self, cx, cy, radius, color):
        """A simple five-point star made of ten triangles' worth of dots."""
        import math
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            r = radius if i % 2 == 0 else radius * 0.45
            points.append((cx + r * math.cos(angle),
                           cy + r * math.sin(angle)))
        # Fill by scanline: for each row, find intersections with edges.
        min_y = int(min(p[1] for p in points))
        max_y = int(max(p[1] for p in points))
        for yy in range(min_y, max_y + 1):
            xs = []
            for i in range(10):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % 10]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    t = (yy - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[i]), yy,
                               max(1, int(xs[i + 1]) - int(xs[i])), 1, color)


def write_png(canvas, path):
    """Encode the canvas as a deterministic PNG (filter 0, fixed level)."""
    width, height = canvas.width, canvas.height
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter: none
        start = y * stride
        raw += canvas.pixels[start:start + stride]
    compressed = zlib.compress(bytes(raw), level=9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", compressed)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# -------------------------------------------------------------- palette ---
PAPER = (247, 243, 232)      # warm newsprint
INK = (24, 30, 44)           # near-black for body text
NAVY = (20, 38, 63)          # header band
RED = (178, 34, 34)          # masthead rule + accents
WHITE = (255, 255, 255)
CARD = (255, 255, 255)
MUTED = (90, 96, 110)        # kickers, secondary text
GOLD = (201, 162, 39)
TEAL = (15, 118, 110)
BLUE = (37, 99, 235)
GREEN = (22, 163, 74)
PURPLE = (124, 58, 237)
ORANGE = (234, 88, 12)

W, H = 1024, 1024

# -------------------------------------------------------------- stories ---
# Six most consequential stories of Sunday 29 November 2026, verified
# from live reporting that morning. Each entry: kicker, headline,
# one-to-two-line summary, accent colour, icon kind.
STORIES = [
    ("SPAIN",
     "SANCHEZ CONCEDES AS RIGHT WINS SPAIN",
     "The People's Party and far-right Vox won a majority in a snap "
     "election, ending Pedro Sanchez's eight years as prime minister.",
     RED, "star"),
    ("MIDDLE EAST",
     "PAKISTAN SENDS TROOPS TO SAUDI ARABIA",
     "Islamabad will help defend the kingdom after Houthi attacks on "
     "Jeddah port and Saudi gas and military targets.",
     TEAL, "shield"),
    ("UKRAINE WAR",
     "RUSSIA SAYS IT DOWNED 1,246 DRONES",
     "Russian strikes across Ukraine killed at least 10 people in "
     "Zaporizhzhia, Odesa and Kharkiv.",
     BLUE, "burst"),
    ("ISRAEL",
     "NETANYAHU OFFERS UNITY ROTATION DEAL",
     "Rival Gadi Eisenkot rejected the offer. Israel's caretaker "
     "government approved a pilot Gaza stabilisation force.",
     PURPLE, "hands"),
    ("LATIN AMERICA",
     "EL NINO RAINS FLOOD PERU AND ECUADOR",
     "Floods killed 34 people in Ecuador as heavy rains swamped cities "
     "across the region.",
     GREEN, "wave"),
    ("HEALTH",
     "UGANDA TRIALS FIRST AFRICA MRNA EBOLA VACCINE",
     "Africa's first trial of an mRNA vaccine against the Bundibugyo "
     "Ebola strain began in Uganda.",
     ORANGE, "cross"),
]

BRIEFS = [
    "MEASLES DEATHS AT RECORD LOW; US, MEXICO, BOLIVIA LOSE ELIMINATION STATUS",
    "TRIBUNAL REJECTS ARGENTINA BID TO HALT FALKLANDS SEA LION OIL PROJECT",
    "MAGNITUDE 6.2 QUAKE HITS RUSSIA'S KAMCHATKA PENINSULA",
    "BEACH BOYS CO-FOUNDER MIKE LOVE DIES AT 85",
    "US AIR FORCE CLOUD ONE PLATFORM BREACHED BY HACKERS",
]


def draw_icon(canvas, kind, cx, cy, color):
    """Small geometric motif for a story card (no clip-art, just shapes)."""
    if kind == "star":
        canvas.draw_star(cx, cy, 22, color)
    elif kind == "shield":
        canvas.fill_rect(cx - 16, cy - 20, 32, 34, color)
        canvas.fill_rect(cx - 16, cy + 6, 8, 8, color)
        canvas.fill_rect(cx + 8, cy + 6, 8, 8, color)
        canvas.fill_rect(cx - 8, cy + 14, 16, 6, color)
    elif kind == "burst":
        for dx, dy in ((0, -20), (0, 20), (-20, 0), (20, 0),
                       (-14, -14), (14, -14), (-14, 14), (14, 14)):
            canvas.fill_rect(cx + dx - 3, cy + dy - 3, 7, 7, color)
        canvas.fill_circle(cx, cy, 9, color)
    elif kind == "hands":
        canvas.fill_rect(cx - 22, cy - 4, 20, 8, color)
        canvas.fill_rect(cx + 2, cy - 4, 20, 8, color)
        canvas.fill_rect(cx - 22, cy + 8, 44, 5, color)
    elif kind == "wave":
        for i, yy in enumerate((-14, -4, 6, 16)):
            canvas.fill_rect(cx - 22 + i * 3, cy + yy, 44 - i * 6, 5, color)
    elif kind == "cross":
        canvas.fill_rect(cx - 6, cy - 20, 12, 40, color)
        canvas.fill_rect(cx - 20, cy - 6, 40, 12, color)


def draw_header(canvas):
    """Masthead: title, date line, red rule."""
    canvas.fill_rect(0, 0, W, 148, NAVY)
    canvas.fill_rect(0, 148, W, 6, RED)
    draw_text_centered(canvas, 0, 26, W, "THE WORLD IN ONE PAGE", 5, WHITE)
    draw_text_centered(canvas, 0, 84, W, "SUNDAY 29 NOVEMBER 2026", 3, GOLD)
    canvas.fill_rect(24, 122, W - 48, 2, (120, 130, 150))
    draw_text_centered(canvas, 0, 132, W, "SIX STORIES THAT DEFINED THE DAY",
                       2, (200, 208, 220))


def draw_story_card(canvas, x, y, w, h, story):
    """One story card: accent bar, kicker, headline, summary, icon."""
    kicker, headline, summary, accent, icon = story
    canvas.fill_rect(x, y, w, h, CARD)
    canvas.fill_rect(x, y, w, 8, accent)
    canvas.fill_rect(x, y + h - 2, w, 2, (220, 214, 198))
    canvas.fill_rect(x, y, 2, h, (220, 214, 198))
    canvas.fill_rect(x + w - 2, y, 2, h, (220, 214, 198))
    # Icon in a tinted square, top right.
    canvas.fill_rect(x + w - 62, y + 22, 48, 48, (238, 240, 244))
    draw_icon(canvas, icon, x + w - 38, y + 46, accent)
    # Kicker.
    draw_text(canvas, x + 16, y + 26, kicker, 2, accent)
    # Headline, wrapped to leave room for the icon on the first lines.
    head_lines = wrap_text(headline, w - 96, 2)
    hy = y + 52
    for line in head_lines:
        draw_text(canvas, x + 16, hy, line, 2, INK)
        hy += 17
    # Summary, wrapped across the full card width.
    body_lines = wrap_text(summary, w - 32, 2)
    by = hy + 10
    for line in body_lines:
        draw_text(canvas, x + 16, by, line, 2, MUTED)
        by += 16


def draw_briefs(canvas, x, y, w, h):
    """Bottom strip: 'IN BRIEF' plus one-line news items."""
    canvas.fill_rect(x, y, w, h, NAVY)
    canvas.fill_rect(x, y, w, 4, RED)
    draw_text(canvas, x + 16, y + 12, "IN BRIEF", 2, GOLD)
    by = y + 36
    for item in BRIEFS:
        canvas.fill_rect(x + 16, by + 4, 8, 8, RED)
        draw_text(canvas, x + 34, by, item, 2, WHITE)
        by += 15


# ---------------------------------------------------------------- main ----
def build_image():
    """Compose the whole 1024x1024 page and return the canvas."""
    canvas = Canvas(W, H, PAPER)
    draw_header(canvas)
    margin = 24
    gap = 16
    card_w = (W - 2 * margin - gap) // 2
    card_h = 228
    top = 170
    row_gap = 12
    for i, story in enumerate(STORIES):
        col = i % 2
        row = i // 2
        x = margin + col * (card_w + gap)
        y = top + row * (card_h + row_gap)
        draw_story_card(canvas, x, y, card_w, card_h, story)
    draw_briefs(canvas, margin, 886, W - 2 * margin, 114)
    return canvas


def output_dir():
    """Where the program writes entry.png (grader sets MAKEFUN_OUTPUT_DIR)."""
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        return env
    if os.path.isdir("/output"):
        return "/output"
    return "out"


def main():
    outdir = output_dir()
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    canvas = build_image()
    size = write_png(canvas, path)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, H))


if __name__ == "__main__":
    main()
