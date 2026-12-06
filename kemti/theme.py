"""Visual identity: navy + blue, green for success, orange for warnings. Cairo for Arabic, Inter for English."""
from __future__ import annotations

NAVY = "#0B1F3A"
NAVY_2 = "#12294B"
BLUE = "#2F80ED"
BLUE_SOFT = "#DCE9FD"
GREEN = "#27AE60"
ORANGE = "#F2994A"
RED = "#E5484D"
PALETTE = [BLUE, NAVY, GREEN, ORANGE, "#9B51E0", "#56CCF2", "#EB5757", "#6FCF97"]


def css(dark: bool, rtl: bool, menu: str = "Menu", up_drop: str = "", up_browse: str = "",
        up_limit: str = "") -> str:
    bg = "#0A1424" if dark else "#F5F8FC"
    card = "#12233D" if dark else "#FFFFFF"
    text = "#E8EEF8" if dark else "#0B1F3A"
    muted = "#9FB0CC" if dark else "#5B6B85"
    border = "#223556" if dark else "#E2E8F2"
    side = "#08111F" if dark else NAVY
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
@font-face {{ font-family: 'Cairo'; src: url('app/static/Cairo.ttf') format('truetype'); font-weight: 200 900; }}
html, body, [class*="css"], .stApp {{ font-family: 'Cairo', 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif !important; }}
.stApp {{ background: {bg}; color: {text}; }}
[data-testid="stMainBlockContainer"], [data-testid="stAppViewContainer"] .main .block-container {{ direction: {direction}; text-align: {align}; padding-top: 1.4rem; max-width: 1280px; }}
[data-testid="stSidebar"] {{ background: {side}; }}
[data-testid="stSidebar"] * {{ color: #E8EEF8 !important; }}
[data-testid="stSidebar"] [data-testid="stSelectbox"] * {{ background-color: #1B3358 !important; color: #fff !important; -webkit-text-fill-color: #fff !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{ background: rgba(255,255,255,.10) !important; border-color: rgba(255,255,255,.25) !important; }}
[data-testid="stSidebar"] .stRadio label {{ padding: 6px 10px; border-radius: 10px; }}
[data-testid="stSidebar"] .stRadio label:hover {{ background: rgba(255,255,255,.08); }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none !important; }}
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {{ display: none !important; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {{ padding-inline-start: 0 !important; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) {{ background: rgba(255,255,255,.16); font-weight: 700; }}
[data-testid="stExpandSidebarButton"] {{ background: {NAVY}; border-radius: 12px; padding: 8px 14px; min-height: 44px; min-width: 44px; display: inline-flex; align-items: center; gap: 8px; }}
[data-testid="stExpandSidebarButton"] * {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stExpandSidebarButton"]::after {{ content: "{menu}"; color: #fff; font-weight: 700; }}
h1, h2, h3, h4, p, label, span, div {{ color: inherit; }}
h1 {{ font-weight: 800; letter-spacing: -0.01em; }}
.bl-card {{ background: {card}; border: 1px solid {border}; border-radius: 16px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(11,31,58,.05); margin-bottom: 12px; }}
.bl-kpi {{ background: {card}; border: 1px solid {border}; border-radius: 16px; padding: 14px 16px; min-height: 104px; }}
.bl-ic {{ width: 22px; height: 22px; display: block; margin-bottom: 8px; color: {BLUE}; }}
.bl-h1 {{ display: flex; align-items: center; gap: 10px; margin: 0 0 10px; font-size: 2rem; font-weight: 800; color: {text}; line-height: 1.35; }}
.bl-h1 .bl-ic-svg {{ width: 34px; height: 34px; flex: 0 0 34px; color: {BLUE}; }}
.bl-h1 .bl-h1-text {{ min-width: 0; }}
.bl-ic-inline {{ width: 15px; height: 15px; flex: 0 0 15px; color: {muted}; }}
.bl-lockline {{ display: flex; align-items: center; gap: 6px; justify-content: flex-start; }}
[dir="rtl"] .bl-ic[data-dir="1"] {{ transform: scaleX(-1); }}
.bl-kpi .lbl {{ color: {muted}; font-size: .82rem; font-weight: 600; display: flex; align-items: center; gap: 6px; }}
.bl-ic-k {{ width: 15px; height: 15px; flex: 0 0 15px; color: {BLUE}; opacity: .9; }}
[dir="rtl"] .bl-ic-k[data-dir="1"] {{ transform: scaleX(-1); }}
.bl-kpi .val {{ font-size: 1.65rem; font-weight: 800; line-height: 1.25; margin-top: 2px; }}
.bl-kpi .dlt {{ font-size: .82rem; font-weight: 700; margin-top: 2px; }}
.bl-up {{ color: {GREEN}; }} .bl-down {{ color: {RED}; }} .bl-flat {{ color: {muted}; }}
.bl-hero {{ background: linear-gradient(135deg, {NAVY} 0%, {NAVY_2} 55%, #1B4F9C 100%); color: #fff; border-radius: 22px; padding: 34px 32px; margin-bottom: 18px; }}
.bl-hero h1 {{ color: #fff; margin: 0 0 6px 0; font-size: 2.2rem; }}
.bl-hero p {{ color: #CFE0FA; font-size: 1.05rem; margin: 0; }}
.bl-pill {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .75rem; font-weight: 700; }}
.bl-risk {{ background: #FDE8E8; color: #B42318; }} .bl-warn {{ background: #FFF1E0; color: #B54708; }}
.bl-good {{ background: #E3F6EA; color: #1B7F46; }} .bl-info {{ background: {BLUE_SOFT}; color: #1849A9; }}
.bl-rec {{ background: {card}; border: 1px solid {border}; border-radius: 14px; padding: 12px 14px; margin-bottom: 8px; }}
.bl-muted {{ color: {muted}; }}
.stButton > button, .stDownloadButton > button {{ border-radius: 12px; font-weight: 700; min-height: 42px; }}
.stButton > button[kind="primary"] {{ background: {BLUE}; border: 0; }}
{rtl_side}{rtl_menu}{up}
{main_dir}
@media (max-width: 760px) {{ .bl-hero {{ padding: 22px 18px; }} .bl-hero h1 {{ font-size: 1.6rem; }} .bl-kpi .val {{ font-size: 1.3rem; }} }}
</style>
"""
