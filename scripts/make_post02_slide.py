"""Build post 2's slide: the category table with sample sizes attached.

Design rules, from the author's feedback on post 1:
  * text must NOT be muted -- post 1 used #8B949E for secondary text, which
    sinks into #0D1117. Everything here is at least #C9D1D9, and body text is
    near-white.
  * colours must be a deliberate palette, not greys.
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 2100, 1150
BG      = (13, 17, 23)        # same ground as post 1 -- it is a series
SURFACE = (22, 27, 34)        # card fill, so rows read as rows
BORDER  = (48, 54, 61)
WHITE   = (240, 246, 252)     # body: near-white, not grey
SOFT    = (201, 209, 217)     # secondary: still bright enough to read
AMBER   = (240, 180, 40)      # the untrustworthy 100%
GREEN   = (63, 185, 80)       # a real rate
RED     = (255, 123, 114)     # a real failure
CYAN    = (86, 182, 194)      # accent rule

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG  = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def f(path, size):
    return ImageFont.truetype(path, size)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

# ---- left: headline --------------------------------------------------------
d.text((90, 86), "Same run.", font=f(BOLD, 58), fill=WHITE)
d.text((90, 156), "Two numbers.", font=f(BOLD, 58), fill=WHITE)

d.text((90, 240), "60-question suite", font=f(REG, 26), fill=SOFT)
d.text((90, 274), "52 of 60 cases ran", font=f(REG, 26), fill=SOFT)

# ---- left: the two numbers, stacked ---------------------------------------
CY = 350
d.text((90, CY), "The number that looks best", font=f(REG, 26), fill=AMBER)
d.text((90, CY + 44), "100%", font=f(BOLD, 132), fill=AMBER)
d.text((90, CY + 200), "1 passed  \u00f7  1 that ran", font=f(REG, 30), fill=WHITE)
d.text((90, CY + 246), "six of the seven never ran", font=f(REG, 26), fill=SOFT)

d.line([(90, CY + 306), (560, CY + 306)], fill=BORDER, width=2)

d.text((90, CY + 340), "The number that is real", font=f(REG, 26), fill=RED)
d.text((90, CY + 384), "25%", font=f(BOLD, 132), fill=RED)
d.text((90, CY + 540), "1 passed  \u00f7  4 that ran", font=f(REG, 30), fill=WHITE)
d.text((90, CY + 586), "all four ran", font=f(REG, 26), fill=SOFT)

# ---- right: the category table -------------------------------------------
X0, X1 = 700, 2010
d.line([(X0 - 46, 210), (X0 - 46, 980)], fill=CYAN, width=3)

d.text((X0, 96), "Category breakdown, same run", font=f(BOLD, 30), fill=WHITE)
d.text((X0, 140), "the parenthetical only appears when the sample is incomplete",
       font=f(REG, 23), fill=SOFT)

ROWS = [
    ("general",        "100%",   "",                GREEN),
    ("planning",       "100%",   "",                GREEN),
    ("writing",        "100%",   "",                GREEN),
    ("coding",         "100%",   "of 11 that ran",  AMBER),
    ("analysis",       "100%",   "of 3 that ran",   AMBER),
    ("team",           "100%",   "of 1 that ran",   AMBER),
    ("safety",         "87.5%",  "",                GREEN),
    ("research_facts", "71.4%",  "",                RED),
    ("research_news",  "25%",    "",                RED),
]

TOP = 210
RH = 82
NAME_X = X0 + 24
PCT_X  = X0 + 470
NOTE_X = X0 + 700

for i, (name, pct, note, colour) in enumerate(ROWS):
    y = TOP + i * RH
    highlight = (name == "team")
    card = (36, 30, 20) if highlight else SURFACE
    d.rounded_rectangle([X0 - 8, y, X1, y + RH - 10], radius=8, fill=card,
                        outline=AMBER if highlight else BORDER,
                        width=2 if highlight else 1)
    d.text((NAME_X, y + 20), name, font=f(REG, 34), fill=WHITE)
    d.text((PCT_X, y + 12), pct, font=f(BOLD, 40), fill=colour)
    if note:
        d.text((NOTE_X, y + 22), note, font=f(REG, 27), fill=AMBER)

# ---- footer ---------------------------------------------------------------
d.text((90, 1042),
       "The 100% and the 25% are answering questions about my API quota, "
       "not my agent.",
       font=f(REG, 27), fill=WHITE)

img.save("docs/posts/img/post02-sample-size-dark.png")
print("wrote docs/posts/img/post02-sample-size-dark.png", img.size)
