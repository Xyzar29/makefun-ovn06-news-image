#!/usr/bin/env python3
"""The World Today - Sunday 6 December 2026.
Pure-stdlib program (no third-party packages, no network): renders one
1024x1024 newspaper front page PNG summing up the world news of Sunday
6 December 2026 (UTC) and writes it to /output/entry.png.

Every story below was verified against a named source dated 6 December
2026 (see SOURCES in each entry); stories from earlier days appear only
in the clearly labelled background strip. Text is rendered from bitmap
glyphs in font_data.py, area-sampled to each size at run time.
"""
import base64
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_data  # noqa: E402

W, H = 1024, 1024
PAPER = (250, 247, 238)
INK = (22, 22, 22)
GREY = (96, 94, 88)
RED = (172, 32, 28)
NAVY = (18, 48, 86)
BLUE = (26, 82, 118)
GREEN = (27, 110, 66)
OCHRE = (146, 96, 16)
PLUM = (122, 45, 92)
RULE = (180, 174, 162)
LIGHT = (238, 234, 224)


# ---------------------------------------------------------------- PNG output
def write_png(path, w, h, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    comp = zlib.compress(bytes(raw), 9)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        for i in range(0, w * h * 3, 3):
            self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def blend(self, x, y, color, alpha):
        """alpha 0..255; blend color over the pixel."""
        if 0 <= x < self.w and 0 <= y < self.h and alpha:
            i = (y * self.w + x) * 3
            a = alpha
            self.px[i] = (color[0] * a + self.px[i] * (255 - a)) // 255
            self.px[i + 1] = (color[1] * a + self.px[i + 1] * (255 - a)) // 255
            self.px[i + 2] = (color[2] * a + self.px[i + 2] * (255 - a)) // 255

    def rect(self, x, y, w, h, color):
        x, y, w, h = int(x), int(y), int(w), int(h)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = color

    def hline(self, x, y, w, color, t=1):
        self.rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.rect(x, y, t, h, color)

    def circle(self, cx, cy, r, color, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill and d2 <= r * r:
                    self.set(xx, yy, color)
                elif not fill and abs(d2 - r * r) <= r * 2:
                    self.set(xx, yy, color)

    def line(self, x0, y0, x1, y1, color):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def poly(self, pts, color):
        """Scanline fill of a simple polygon."""
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                    self.set(x, y, color)


# -------------------------------------------------------------- text engine
_glyph_cache = {}


def _scaled_glyph(face, size, ch):
    key = (face, size, ch)
    got = _glyph_cache.get(key)
    if got is not None:
        return got
    g = font_data.FONT[face].get(ch)
    if g is None:
        g = font_data.FONT[face]["?"]
    scale = size / font_data.MASTER
    tw = max(1, int(round(g["w"] * scale)))
    th = max(1, int(round(g["h"] * scale)))
    adv = g["adv"] * scale
    xoff = g["x"] * scale
    yoff = g["y"] * scale
    alpha = bytearray(tw * th)
    if g["w"] and g["h"]:
        bits = base64.b64decode(g["bits"])
        sw, sh = g["w"], g["h"]
        # prefix sums of the source bitmap for exact area sampling
        ps = [0] * ((sw + 1) * (sh + 1))
        for yy in range(sh):
            row = 0
            for xx in range(sw):
                bit = (bits[(yy * sw + xx) >> 3] >> (7 - ((yy * sw + xx) & 7))) & 1
                row += bit
                ps[(yy + 1) * (sw + 1) + xx + 1] = ps[yy * (sw + 1) + xx + 1] + row

        def pfrac(x, y):
            # bilinear interpolation of the prefix sum at fractional coords
            x = 0.0 if x < 0.0 else (float(sw) if x > sw else x)
            y = 0.0 if y < 0.0 else (float(sh) if y > sh else y)
            x0 = int(x)
            y0 = int(y)
            x1 = sw if x0 >= sw else x0 + 1
            y1 = sh if y0 >= sh else y0 + 1
            fx = x - x0
            fy = y - y0
            w00 = (1 - fx) * (1 - fy)
            w10 = fx * (1 - fy)
            w01 = (1 - fx) * fy
            w11 = fx * fy
            return (
                ps[y0 * (sw + 1) + x0] * w00
                + ps[y0 * (sw + 1) + x1] * w10
                + ps[y1 * (sw + 1) + x0] * w01
                + ps[y1 * (sw + 1) + x1] * w11
            )

        for ty in range(th):
            y0 = ty * sh / th
            y1 = (ty + 1) * sh / th
            for tx in range(tw):
                x0 = tx * sw / tw
                x1 = (tx + 1) * sw / tw
                s = pfrac(x1, y1) - pfrac(x0, y1) - pfrac(x1, y0) + pfrac(x0, y0)
                area = max(0.05, (x1 - x0) * (y1 - y0))
                a = int(255 * s / area)
                alpha[ty * tw + tx] = 255 if a > 255 else (0 if a < 0 else a)
    out = (tw, th, xoff, yoff, adv, bytes(alpha))
    _glyph_cache[key] = out
    return out


def text_width(text, size, face="sans"):
    return sum(_scaled_glyph(face, size, ch)[4] for ch in text)


def draw_text(cv, x, y, text, size, face="sans", color=INK):
    """Draw text with (x, y) at the top-left of the ascender line."""
    cx = x
    for ch in text:
        tw, th, xoff, yoff, adv, alpha = _scaled_glyph(face, size, ch)
        gx = int(round(cx + xoff))
        gy = int(round(y + yoff))
        for ty in range(th):
            row = ty * tw
            for tx in range(tw):
                a = alpha[row + tx]
                if a:
                    cv.blend(gx + tx, gy + ty, color, a)
        cx += adv
    return cx


def wrap_text(text, size, face, max_w):
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(trial, size, face) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_para(cv, x, y, text, size, face, max_w, color=INK, leading=None):
    lh = leading if leading is not None else int(size * 1.28)
    lines = wrap_text(text, size, face, max_w)
    for ln in lines:
        draw_text(cv, x, y, ln, size, face, color)
        y += lh
    return y, len(lines)


def centered(cv, y, text, size, face, color, x0=0, x1=W):
    w = text_width(text, size, face)
    draw_text(cv, x0 + (x1 - x0 - w) / 2, y, text, size, face, color)


# ------------------------------------------------------------------ the news
# Each story: section, headline, body, source. Every story is dated
# Sunday 6 December 2026 by its named source. Stories that happened on
# earlier days live only in BACKGROUND (clearly labelled, not today).
LEAD = {
    "kicker": "MOTOR RACING  |  SEASON FINALE, YAS MARINA",
    "head": "ANTONELLI'S CROWN, ONE LAST FIGHT FOR THIRD",
    "body": (
        "The 2026 Formula 1 season ends at Yas Marina today, lights out 13:00 UTC. "
        "Kimi Antonelli, 20, arrives as the youngest world champion in history after "
        "ten wins. The fight left is for third: Russell on 282, Hamilton on 275, "
        "Norris on 274."
    ),
    "src": "FORMULA1.COM / YALLA ABU DHABI",
}

STORIES = [
    dict(sec="WORLD", head="GAMBIA AWAITS ITS VERDICT",
         body="Gambians voted on Saturday, with incumbent Adama Barrow seeking a "
         "third term against six challengers. The result is expected tonight.",
         src="REUTERS"),
    dict(sec="WORLD", head="MODI CLOSES POLICE CHIEFS' MEET",
         body="PM Narendra Modi wraps up the 61st police chiefs' conference in "
         "Tirupati today, then travels to Madurai to pray at the Subramaniya "
         "Swamy Temple at 4:45pm.",
         src="PMO INDIA"),
    dict(sec="WORLD", head="BONDI REMEMBERS, A YEAR ON",
         body="Sydney marks a year since the Bondi Beach attack with the 'We Are "
         "One' concert tonight, 7pm AEDT, with music, tributes and a Chanukah "
         "candle lighting.",
         src="CHANNEL 7"),
    dict(sec="WORLD", head="DRONES GROUNDED OVER BONDI",
         body="Australia's aviation authority has put temporary airspace restrictions "
         "over Bondi Beach today, 3pm-10:30pm Sydney time, for the remembrance events.",
         src="CASA"),
    dict(sec="WORLD", head="BIRDSVILLE BRACES FOR 46C",
         body="Birdsville in western Queensland is forecast to reach 46C today as "
         "the heat dome over central Australia holds. Sydney gets a cooler "
         "change after a 40C Friday.",
         src="BUREAU OF METEOROLOGY / ABC"),
    dict(sec="WORLD", head="TOP COURT TO HEAR POLL CHIEF LAW CASE",
         body="A five-judge Supreme Court bench will hear on Tuesday the pleas "
         "challenging the 2023 law on appointing election commissioners.",
         src="HINDUSTAN TIMES"),
    dict(sec="WORLD", head="MODI TO VISIT CANADA NEXT WEEK",
         body="PM Modi will visit Canada on 11-12 December to seal a major bilateral "
         "trade agreement, his office said.",
         src="THE DAILY JAGRAN"),
    dict(sec="WORLD", head="INDIA AND ANGOLA SIGN SEVEN PACTS",
         body="India and Angola have signed seven memoranda of understanding and "
         "agreements after their Joint Commission meeting.",
         src="THE DAILY JAGRAN"),
    dict(sec="WORLD", head="RALLYCROSS HISTORY IN JAKARTA",
         body="The first FIA Rallycross World Cup reaches its finals today at "
         "Jakarta's Ancol circuit, with Sebastien Loeb and Johan "
         "Kristoffersson in the field.",
         src="TRAVEL AND TOUR WORLD"),
    dict(sec="SPORT", head="DERBY DAY: NORTH LONDON AND TYNE-WEAR",
         body="Everton host Fulham and Newcastle meet Sunderland in the Tyne-Wear "
         "derby, both 14:00 GMT, before Tottenham host leaders Arsenal at "
         "16:30.",
         src="SKY SPORTS"),
    dict(sec="SPORT", head="GUKESH'S LAST STAND: GAME 10 TODAY",
         body="World champion D Gukesh, trailing 3.5-5.5, has the white pieces in "
         "Game 10 against Javokhir Sindarov in Geneva today, 15:00 CET.",
         src="CHESS.COM"),
    dict(sec="SPORT", head="AUSTRALIA'S MEN OFF THE MARK IN CAPE TOWN",
         body="Australia's men beat Spain 12-0 in Cape Town for their first SVNS "
         "win of the weekend; the women face Spain next after beating Fiji "
         "42-5.",
         src="RUGBY AUSTRALIA"),
    dict(sec="SPORT", head="SENEGAL FACE MOROCCO IN BEACH FINAL",
         body="Hosts Senegal meet Morocco in the Beach Soccer Africa Cup of Nations "
         "final in Saly today.",
         src="CAF"),
    dict(sec="SPORT", head="ANDHRA CHASE MAIDEN TITLE IN MUSHTAQ ALI FINAL",
         body="Andhra, powered by Shaik Rasheed and Ashwin Hebbar, meet Baroda in the "
         "Syed Mushtaq Ali Trophy final today, chasing a maiden title.",
         src="THE DAILY JAGRAN"),
    dict(sec="SPORT", head="RAHUL NAMED INDIA'S ODI VICE-CAPTAIN",
         body="KL Rahul has been appointed India's ODI vice-captain for the Sri Lanka "
         "series, replacing Shreyas Iyer.",
         src="THE DAILY JAGRAN"),
    dict(sec="SPORT", head="BIG BLUE HEADLINES SUNDAY'S A-LEAGUE",
         body="Sydney FC host Melbourne Victory in the Big Blue at Allianz Stadium at "
         "5pm, after Wellington Phoenix meet Adelaide United at 1pm.",
         src="AUSTRALIAN ENTERTAINMENT NEWS"),
    dict(sec="SPORT", head="F2 TITLE GOES DOWN TO THE WIRE",
         body="The Formula 2 title is still live in Abu Dhabi between Alex Dunne and "
         "Nikola Tsolov, giving the finale a championship fight even with F1's "
         "crowns settled.",
         src="TOP STOCK PICKS"),
    dict(sec="BUSINESS", head="VIRGIN CREW DEAL EASES CHRISTMAS FEARS",
         body="The Transport Workers' Union has a deal in principle with Virgin "
         "Australia, with pay rises of 18-42% over three years.",
         src="TRAVEL AND TOUR WORLD"),
    dict(sec="BUSINESS", head="WORLD CUP GROUPS: HOSTS HANDED KIND DRAWS",
         body="A day after the draw in Washington: the USA meet Australia, Paraguay "
         "and a playoff winner in Group D; England face Croatia, Ghana and "
         "Panama.",
         src="PRESS DEMOCRAT / TRIBAL FOOTBALL"),
    dict(sec="BUSINESS", head="BITCOIN HOLDS NEAR $43,000 AFTER ROUT",
         body="Bitcoin traded near $42,900 after sliding to a two-year low below "
         "$50,000 this week, as an NSA warning on AI and encryption rattled "
         "markets.",
         src="FINNHUB / NY POST"),
    dict(sec="CULTURE", head="DELTA'S CHRISTMAS SPECIAL TONIGHT",
         body="Delta Goodrem's annual Christmas with Delta premieres on Stan tonight, "
         "recorded in London this year.",
         src="AUSTRALIAN ENTERTAINMENT NEWS"),
    dict(sec="CULTURE", head="SUNDAY ON THE STEPS",
         body="The Sydney Opera House's On The Steps series closes its weekend with "
         "Texan Dylan Gossett tonight.",
         src="AUSTRALIAN ENTERTAINMENT NEWS"),
    dict(sec="CULTURE", head="SELLING SUNSET RETURNS",
         body="The tenth season of Selling Sunset lands on Netflix this weekend.",
         src="AUSTRALIAN ENTERTAINMENT NEWS"),
]


# Clearly labelled background: earlier days, not today.
BACKGROUND = [
    "US F-16 downed near the Strait of Hormuz; pilot rescued by a drone boat (5 Dec, CENTCOM)",
    "Fujian tunnel fire toll confirmed at 26 after a lorry blaze trapped cars (5 Dec, CCTV)",
    "Pakistan mine attack: eight killed, hostages include two Australians (5 Dec, BBC)",
    "Trump names UN ambassador Mike Waltz press secretary from 1 Jan (5 Dec, BBC)",
    "Ex-Trump adviser John Bolton jailed for mishandling classified material (4 Dec, BBC)",
    "Blast at a Russian nuclear centre kills five (4 Dec, BBC)",
    "Kyiv daytime missile and drone strike kills six (2 Dec)",
    "Kim Jong Un and Xi Jinping hold talks in Beijing (2 Dec)",
    "Spain: PP wins with a Vox majority; Sanchez quits as Socialist leader (30 Nov-1 Dec)",
    "Saturday football: Chelsea 3-0 Liverpool; Man Utd 3-1 Coventry (5 Dec)",
]

# The day ahead, in UTC.
TIMELINE = [
    ("02:00", "Wellington v Adelaide"),
    ("04:00", "Bondi airspace curbs"),
    ("06:00", "Big Blue"),
    ("08:00", "'We Are One', Bondi"),
    ("11:15", "Modi in Madurai"),
    ("13:00", "F1 lights out"),
    ("14:00", "PL derbies + Chess G10"),
    ("16:30", "Spurs v Arsenal"),
    ("EVE", "Gambia result"),
]


# ------------------------------------------------------------------ drawing
SEC_COLORS = {"WORLD": BLUE, "SPORT": GREEN, "BUSINESS": OCHRE, "CULTURE": PLUM}
SEC_ORDER = ["WORLD", "SPORT", "BUSINESS", "CULTURE"]


def draw_f1_scene(cv, x, y, w, h):
    """Simple Yas Marina scene: dusk sky, floodlit track, three cars."""
    cv.rect(x, y, w, h, (16, 24, 48))
    # floodlights: poles, lamp heads, light cones
    for lx in (x + 18, x + w // 2, x + w - 18):
        cv.vline(lx, y + 6, 22, (120, 125, 135), 2)
        cv.rect(lx - 7, y + 28, 14, 5, (250, 235, 160))
        cv.poly([(lx - 7, y + 33), (lx + 7, y + 33), (lx + 16, y + 52),
                 (lx - 16, y + 52)], (52, 56, 84))
    # grandstand
    cv.rect(x + 8, y + 52, w - 16, 26, (52, 68, 110))
    for gx in range(x + 14, x + w - 10, 12):
        cv.rect(gx, y + 58, 6, 14, (200, 205, 215))
    # track
    cv.rect(x, y + h - 46, w, 46, (38, 38, 40))
    cv.rect(x, y + h - 46, w, 3, (250, 250, 250))
    cv.rect(x, y + h - 4, w, 3, (250, 250, 250))
    for dx in range(x + 6, x + w - 6, 34):
        cv.rect(dx, y + h - 26, 18, 3, (250, 250, 250))
    # three cars
    cars = [(x + 26, (214, 48, 44)), (x + w // 2 - 30, (250, 200, 40)),
            (x + w - 96, (60, 140, 220))]
    for cx, col in cars:
        cy = y + h - 38
        cv.rect(cx, cy, 66, 12, col)
        cv.rect(cx + 14, cy - 8, 34, 9, col)
        cv.circle(cx + 14, cy + 12, 7, (12, 12, 12))
        cv.circle(cx + 52, cy + 12, 7, (12, 12, 12))
        cv.circle(cx + 14, cy + 12, 3, (200, 200, 200))
        cv.circle(cx + 52, cy + 12, 3, (200, 200, 200))
    # checkered flag band
    for i in range(12):
        cv.rect(x + i * (w // 12), y + h - 62, w // 12, 6,
               (250, 250, 250) if i % 2 == 0 else (20, 20, 20))


def draw_section_icon(cv, x, y, sec):
    """Tiny geometric motif beside a section header."""
    if sec == "WORLD":
        cv.circle(x + 8, y + 8, 8, (255, 255, 255), fill=False)
        cv.line(x, y + 8, x + 16, y + 8, (255, 255, 255))
        cv.line(x + 8, y, x + 8, y + 16, (255, 255, 255))
    elif sec == "SPORT":
        cv.circle(x + 8, y + 8, 8, (255, 255, 255), fill=False)
        cv.rect(x + 5, y + 5, 6, 6, (255, 255, 255))
    elif sec == "BUSINESS":
        for i, bh in enumerate((5, 9, 13)):
            cv.rect(x + 2 + i * 5, y + 16 - bh, 4, bh, (255, 255, 255))
    else:  # CULTURE
        cv.poly([(x + 8, y + 1), (x + 11, y + 7), (x + 16, y + 7),
                 (x + 12, y + 11), (x + 14, y + 16), (x + 8, y + 13),
                 (x + 2, y + 16), (x + 4, y + 11), (x, y + 7),
                 (x + 5, y + 7)], (255, 255, 255))


def story_height(story, col_w):
    head_lines = wrap_text(story["head"], 12.5, "sans_bold", col_w)
    body_lines = wrap_text(story["body"], 10, "sans", col_w)
    return len(head_lines) * 14.5 + len(body_lines) * 11 + 11 + 6


def draw_story(cv, x, y, story, col_w):
    y0 = y
    for ln in wrap_text(story["head"], 12.5, "sans_bold", col_w):
        draw_text(cv, x, y, ln, 12.5, "sans_bold", INK)
        y += 14.5
    y += 1
    for ln in wrap_text(story["body"], 10, "sans", col_w):
        draw_text(cv, x, y, ln, 10, "sans", (52, 50, 46))
        y += 11
    y += 2
    draw_text(cv, x, y, "SOURCE: %s  -  6 DEC 2026" % story["src"],
              8, "sans_bold", GREY)
    y += 11
    cv.hline(x, y, col_w, (214, 210, 200), 1)
    return int(y) + 6


def build_page():
    cv = Canvas(W, H, PAPER)
    mx = 16
    # ---- masthead
    cv.hline(mx, 12, W - 2 * mx, INK, 3)
    centered(cv, 20, "THE WORLD TODAY", 56, "serif_bold", INK)
    centered(cv, 82, "SUNDAY 6 DECEMBER 2026   |   ONE DAY, ONE PAGE",
             13, "sans_bold", GREY)
    cv.hline(mx, 102, W - 2 * mx, INK, 1)
    cv.hline(mx, 105, W - 2 * mx, INK, 3)
    # ---- date-check line
    cv.rect(mx, 112, W - 2 * mx, 22, (246, 226, 222))
    draw_text(cv, mx + 8, 117,
              "DATE CHECK: every story on this page is dated Sunday 6 December 2026 "
              "and names its source. Earlier stories appear only in the labelled "
              "background strip.", 11, "sans_bold", RED)
    # ---- lead story
    ly = 142
    draw_text(cv, mx, ly, LEAD["kicker"], 11, "sans_bold", RED)
    ly += 17
    head_lines = wrap_text(LEAD["head"], 26, "sans_bold", 640)
    for ln in head_lines:
        draw_text(cv, mx, ly, ln, 26, "sans_bold", INK)
        ly += 31
    ly += 4
    ly, _ = draw_para(cv, mx, ly, LEAD["body"], 13, "sans", 640,
                       color=(52, 50, 46), leading=17)
    draw_text(cv, mx, ly + 4, "SOURCE: %s  -  6 DEC 2026" % LEAD["src"],
              9.5, "sans_bold", GREY)
    draw_f1_scene(cv, 680, 142, W - mx - 680, 132)
    draw_text(cv, 680, 278, "Yas Marina, Abu Dhabi: the 2026 season ends today, 13:00 UTC.",
              9, "sans", GREY)
    # ---- UTC timeline strip (two rows)
    ty = 298
    cv.rect(mx, ty, W - 2 * mx, 34, NAVY)
    draw_text(cv, mx + 10, ty + 5, "THE DAY IN UTC", 11, "sans_bold",
              (255, 255, 255))
    draw_text(cv, mx + 10, ty + 20, "ALL TIMES UTC", 8, "sans_bold",
              (170, 180, 195))
    tx = mx + 132
    row_y = ty + 5
    for i, (t, label) in enumerate(TIMELINE):
        if i == 5:
            tx = mx + 132
            row_y = ty + 20
        item = "%s  %s" % (t, label)
        if i not in (4, len(TIMELINE) - 1):
            item += "   |  "
        draw_text(cv, tx, row_y, item, 9.5, "sans", (220, 226, 235))
        tx += text_width(item, 9.5, "sans")
    # ---- body: three columns, flowed
    cols = [(16, 338, 928), (352, 338, 928), (688, 338, 928)]
    col_w = 320
    ci = 0
    cx, cy, cbot = cols[ci]
    cur_sec = None
    for story in STORIES:
        h = story_height(story, col_w)
        need = h + (24 if story["sec"] != cur_sec else 0)
        if cy + need > cbot and ci < 2:
            ci += 1
            cx, cy, cbot = cols[ci]
            cur_sec = None
            need = h + 24
        if story["sec"] != cur_sec:
            col = SEC_COLORS[story["sec"]]
            cv.rect(cx, cy, col_w, 20, col)
            draw_section_icon(cv, cx + 6, cy + 2, story["sec"])
            draw_text(cv, cx + 28, cy + 4, story["sec"], 12, "sans_bold",
                      (255, 255, 255))
            cy += 24
            cur_sec = story["sec"]
        cy = draw_story(cv, cx, cy, story, col_w)
    # ---- background strip
    by = 934
    cv.hline(mx, by, W - 2 * mx, INK, 2)
    draw_text(cv, mx, by + 6,
              "THE WEEK SO FAR  -  BACKGROUND, NOT TODAY", 11, "sans_bold", RED)
    by += 22
    half = (len(BACKGROUND) + 1) // 2
    for j, col_items in enumerate((BACKGROUND[:half], BACKGROUND[half:])):
        bx = mx + j * 500
        yy = by
        for item in col_items:
            draw_text(cv, bx, yy, "- " + item, 9, "sans", (74, 72, 68))
            yy += 11
    # ---- footer
    cv.hline(mx, 1014, W - 2 * mx, RULE, 1)
    centered(cv, 1017,
             "All stories verified to 6 December 2026. Sources on the page. "
             "Compiled 6 December 2026.",
             8, "sans", GREY)
    return cv


def main():
    cv = build_page()
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(outdir, exist_ok=True)
        out = os.path.join(outdir, "entry.png")
        n = write_png(out, W, H, cv.px)
    except OSError:
        out = "entry.png"
        n = write_png(out, W, H, cv.px)
    print("wrote %s (%d bytes), %d stories + lead" % (out, n, len(STORIES)))


if __name__ == "__main__":
    main()
