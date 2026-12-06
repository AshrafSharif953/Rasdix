"""Visual identity: the Waznoun brand kit (direction 01, "The Plumb").

Deep green, brass and warm paper, with Alexandria for headings and IBM Plex Sans Arabic for text.
Every value here comes from docs/brand/tokens/tokens.css, so the app and the landing page, the report
and the social cards read as one product. Brass never carries small text (2.1:1 on paper): text that
has to be brass uses ACCENT_INK, which passes. One accent per screen: the brand green carries the
chrome, brass is a rule, a mark or a chart series.
"""
from __future__ import annotations

BRAND = "#0E3B2E"
BRAND_HOVER = "#14493A"
BRAND_PRESS = "#0A2E24"
BRAND_SOFT = "#E7EEE8"
ACCENT = "#C9A24B"
ACCENT_INK = "#6B5320"
INK = "#0F211C"
MUTED = "#5C6B62"
LINE = "#E2D9C6"
PAPER = "#F6F1E6"
CARD = "#FFFDF7"
OK = "#1F7A55"
WARN = "#C9852A"
WARN_INK = "#8A5A14"
BAD = "#A93A2C"
INFO = "#2E6E8E"
# chart series, in the order the charts take them
PALETTE = [BRAND, ACCENT, "#7FA08F", "#B0724F", "#46606F", "#D9C79B"]

# the dark theme, straight from the kit's [data-theme="dark"] block
DARK_BRAND = "#1C5C48"
DARK_INK = "#E9E4D8"
DARK_MUTED = "#9FB0A6"
DARK_LINE = "#223A32"
DARK_PAPER = "#0B1815"
DARK_CARD = "#10231D"

FONT_DISPLAY = "'Alexandria', 'Plex Arabic', system-ui, sans-serif"
FONT_TEXT = "'Plex Arabic', 'Plex', system-ui, sans-serif"
FONT_NUM = "'Plex Mono', 'Plex', ui-monospace, monospace"

# The older names, kept so every module speaks the same colour language. They now resolve to the
# brand: the primary surface and the first chart series are the deep green, brass is the accent.
NAVY = BRAND
NAVY_2 = BRAND_HOVER
BLUE = BRAND
BLUE_SOFT = BRAND_SOFT
GREEN = OK
ORANGE = WARN
RED = BAD

_FACES = """
@font-face {{ font-family: 'Alexandria'; src: url('app/static/Alexandria.ttf') format('truetype'); font-weight: 100 900; font-display: swap; }}
@font-face {{ font-family: 'Plex Arabic'; src: url('app/static/IBMPlexSansArabic-Regular.ttf') format('truetype'); font-weight: 400; font-display: swap; }}
@font-face {{ font-family: 'Plex Arabic'; src: url('app/static/IBMPlexSansArabic-SemiBold.ttf') format('truetype'); font-weight: 600; font-display: swap; }}
@font-face {{ font-family: 'Plex Arabic'; src: url('app/static/IBMPlexSansArabic-Bold.ttf') format('truetype'); font-weight: 700; font-display: swap; }}
@font-face {{ font-family: 'Plex Mono'; src: url('app/static/IBMPlexMono-Regular.ttf') format('truetype'); font-weight: 400; font-display: swap; }}
@font-face {{ font-family: 'Plex'; src: url('app/static/IBMPlexSans.ttf') format('truetype'); font-weight: 100 700; font-display: swap; }}
"""


def css(dark: bool, rtl: bool, menu: str = "Menu", up_drop: str = "", up_browse: str = "",
        up_limit: str = "") -> str:
    bg = DARK_PAPER if dark else PAPER
    card = DARK_CARD if dark else CARD
    text = DARK_INK if dark else INK
    muted = DARK_MUTED if dark else MUTED
    border = DARK_LINE if dark else LINE
    side = DARK_BRAND if dark else BRAND
    brand = DARK_BRAND if dark else BRAND
    accent_ink = "#E0BE72" if dark else ACCENT_INK
    direction = "rtl" if rtl else "ltr"
    main_dir = ('[data-testid="stMain"] [data-testid="stMarkdownContainer"], [data-testid="stMain"] [data-testid="stHeading"], '
                '[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stAlert"] '
                '{ direction: rtl; text-align: right; } '
                '[data-testid="stMain"] ul, [data-testid="stMain"] ol { direction: rtl; text-align: right; '
                'padding-inline-start: 1.4rem; padding-inline-end: 0; margin-inline-start: 0; margin-inline-end: 0; } '
                '[data-testid="stMain"] li { direction: rtl; text-align: right; margin-inline-start: 0; } '
                '[data-testid="stMain"] li::marker { unicode-bidi: isolate; } '
                '[data-testid="stMain"] .bl-h1 { direction: rtl; }') if rtl else ""
    rtl_side = ('@media (min-width: 761px) { [data-testid="stAppViewContainer"] { flex-direction: row-reverse; } '
                '[data-testid="stSidebar"] { direction: rtl; text-align: right; } }') if rtl else ""
    align = "right" if rtl else "left"
    rtl_menu = ('@media (max-width: 760px) { [data-testid="stExpandSidebarButton"] { position: fixed !important; '
                'top: .5rem; right: .5rem; left: auto !important; z-index: 1000000; } }') if rtl else ""
    # Streamlit paints its own widgets from a theme it reads once at page load: changing theme.*
    # at runtime does not repaint a running page, so a secondary button keeps its light surface
    # and inherits our light text on top of it (white on white). These rules repaint the widgets
    # that showed that in dark mode.
    dk = "" if not dark else (
        f'.stButton > button[kind="secondary"], [data-testid="stBaseButton-secondary"], '
        f'.stDownloadButton > button[kind="secondary"] {{ background: {card} !important; color: {text} !important; '
        f'border: 1px solid {border} !important; }} '
        f'.stButton > button[kind="secondary"]:hover, [data-testid="stBaseButton-secondary"]:hover '
        f'{{ background: {DARK_LINE} !important; color: {text} !important; }} '
        f'[data-testid="stExpander"] {{ border-color: {border} !important; background: {card} !important; }} '
        f'[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {{ color: {text} !important; }} '
        f'[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, '
        f'[data-testid="stNumberInput"] input {{ background: {card} !important; color: {text} !important; }} '
        f'[data-baseweb="select"] > div {{ background: {card} !important; color: {text} !important; '
        f'border-color: {border} !important; }} '
        f'[data-testid="stTabs"] button[role="tab"] {{ color: {muted} !important; }} '
        f'[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{ color: {text} !important; }} '
        f'[data-testid="stFileUploaderDropzone"] {{ background: {card} !important; border-color: {border} !important; }} '
        f'[data-testid="stAlertContainer"] {{ background: {card} !important; border: 1px solid {border} !important; }} '
        f'[data-testid="stAlertContainer"] * {{ color: {accent_ink} !important; }} '
        f'[data-testid="stAlertContainer"] svg {{ fill: {accent_ink} !important; color: {accent_ink} !important; }} '
    )
    up = ""
    if rtl and up_drop and up_browse and up_limit:
        up = (f'[data-testid="stFileUploaderDropzoneInstructions"] > div > span {{ display: none !important; }} '
              f'[data-testid="stFileUploaderDropzoneInstructions"]::after {{ content: "{up_limit}"; font-size: .78rem; opacity: .8; }} '
              f'[data-testid="stFileUploaderDropzone"] button {{ font-size: 0 !important; }} '
              f'[data-testid="stFileUploaderDropzone"] button * {{ font-size: 0 !important; }} '
              f'[data-testid="stFileUploaderDropzone"] button::after {{ content: "{up_browse}"; font-size: .85rem; font-weight: 700; white-space: nowrap; }} '
              f'[data-testid="stFileUploaderDropzone"] button {{ min-width: 8.5rem; }} ')
    return f"""
<style>
{_FACES}
html, body, [class*="css"], .stApp {{ font-family: {FONT_TEXT} !important; }}
.stApp {{ background: {bg}; color: {text}; }}
h1, h2, h3, .bl-hero h1 {{ font-family: {FONT_DISPLAY} !important; }}
[data-testid="stMainBlockContainer"], [data-testid="stAppViewContainer"] .main .block-container {{ direction: {direction}; text-align: {align}; padding-top: 1.4rem; max-width: 1280px; }}
[data-testid="stSidebar"] {{ background: {side}; }}
[data-testid="stSidebar"] * {{ color: #F3EFE4 !important; }}
[data-testid="stSidebar"] [data-testid="stSelectbox"] * {{ background-color: {brand} !important; color: #fff !important; -webkit-text-fill-color: #fff !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{ background: rgba(255,255,255,.10) !important; border-color: rgba(255,255,255,.25) !important; }}
[data-testid="stSidebar"] .stRadio label {{ padding: 6px 10px; border-radius: 10px; }}
[data-testid="stSidebar"] .stRadio label:hover {{ background: rgba(255,255,255,.08); }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none !important; }}
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {{ display: none !important; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {{ padding-inline-start: 0 !important; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) {{ background: rgba(201,162,75,.22); font-weight: 700; box-shadow: inset 3px 0 0 {ACCENT}; }}
[data-testid="stExpandSidebarButton"] {{ background: {brand}; border-radius: 12px; padding: 8px 14px; min-height: 44px; min-width: 44px; display: inline-flex; align-items: center; gap: 8px; }}
[data-testid="stExpandSidebarButton"] * {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stExpandSidebarButton"]::after {{ content: "{menu}"; color: #fff; font-weight: 700; }}
h1, h2, h3, h4, p, label, span, div {{ color: inherit; }}
h1 {{ font-weight: 800; letter-spacing: -0.01em; }}
.bl-card {{ background: {card}; border: 1px solid {border}; border-radius: 14px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,33,28,.06), 0 1px 1px rgba(15,33,28,.04); margin-bottom: 12px; }}
.bl-kpi {{ background: {card}; border: 1px solid {border}; border-radius: 14px; padding: 14px 16px; min-height: 104px; }}
.bl-ic {{ width: 22px; height: 22px; display: block; margin-bottom: 8px; color: {brand}; }}
.bl-h1 {{ display: flex; align-items: center; gap: 10px; margin: 0 0 10px; font-family: {FONT_DISPLAY}; font-size: 2rem; font-weight: 800; color: {text}; line-height: 1.35; }}
.bl-h1 .bl-ic-svg {{ width: 34px; height: 34px; flex: 0 0 34px; color: {brand}; }}
.bl-h1 .bl-h1-text {{ min-width: 0; }}
.bl-ic-inline {{ width: 15px; height: 15px; flex: 0 0 15px; color: {muted}; }}
.bl-lockline {{ display: flex; align-items: center; gap: 6px; justify-content: flex-start; }}
[dir="rtl"] .bl-ic[data-dir="1"] {{ transform: scaleX(-1); }}
.bl-kpi .lbl {{ color: {muted}; font-size: .82rem; font-weight: 600; display: flex; align-items: center; gap: 6px; }}
.bl-ic-k {{ width: 15px; height: 15px; flex: 0 0 15px; color: {brand}; opacity: .9; }}
[dir="rtl"] .bl-ic-k[data-dir="1"] {{ transform: scaleX(-1); }}
.bl-kpi .val {{ font-family: {FONT_NUM}; font-size: 1.65rem; font-weight: 800; line-height: 1.25; margin-top: 2px; font-variant-numeric: tabular-nums; }}
.bl-kpi .dlt {{ font-size: .82rem; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums; }}
.bl-up {{ color: {OK}; }} .bl-down {{ color: {BAD}; }} .bl-flat {{ color: {muted}; }}
.bl-hero {{ background: {brand}; color: #fff; border-radius: 20px; padding: 34px 32px; margin-bottom: 18px; border-bottom: 4px solid {ACCENT}; }}
.bl-hero h1 {{ color: #fff; margin: 0 0 6px 0; font-size: 2.2rem; }}
.bl-hero p {{ color: #E4E9DE; font-size: 1.05rem; margin: 0; }}
.bl-pill {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .75rem; font-weight: 700; }}
.bl-risk {{ background: #FBE9E6; color: #8C2F22; }} .bl-warn {{ background: #FBF0DC; color: {WARN_INK}; }}
.bl-good {{ background: #E6F1EA; color: {OK}; }} .bl-info {{ background: #E4EEF2; color: {INFO}; }}
.bl-rec {{ background: {card}; border: 1px solid {border}; border-radius: 12px; padding: 12px 14px; margin-bottom: 8px; }}
.bl-muted {{ color: {muted}; }}
.wz-logo img {{ height: 30px; width: auto; display: block; margin: 2px 0 12px; }}
[data-testid="stDataFrame"] {{ background: {card} !important; }}
[data-testid="stDataFrame"] > div {{ background: {card} !important; }}
.js-plotly-plot .plotly .modebar {{ display: none !important; }}
.bl-accent-text {{ color: {accent_ink}; font-weight: 700; }}
.stButton > button, .stDownloadButton > button {{ border-radius: 10px; font-weight: 700; min-height: 42px; }}
.stButton > button[kind="primary"] {{ background: {brand}; border: 0; }}
.stButton > button[kind="primary"]:hover {{ background: {BRAND_HOVER}; }}
[data-testid="stDataFrame"] {{ border: 1px solid {border}; border-radius: 12px; }}
{rtl_side}{rtl_menu}{up}{dk}
{main_dir}
@media (max-width: 760px) {{ .bl-hero {{ padding: 22px 18px; }} .bl-hero h1 {{ font-size: 1.6rem; }} .bl-kpi .val {{ font-size: 1.3rem; }} }}
</style>
"""
