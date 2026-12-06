"""The app speaks the brand kit: its tokens, its fonts, and no leftover Streamlit navy or blue."""
from waznoun import theme


def test_the_light_theme_uses_the_brand_tokens():
    css = theme.css(False, False, "Menu")
    assert theme.BRAND in css and theme.PAPER in css and theme.CARD in css
    assert theme.LINE in css and theme.INK in css


def test_the_dark_theme_switches_every_surface():
    css = theme.css(True, False, "Menu")
    assert theme.DARK_PAPER in css and theme.DARK_CARD in css and theme.DARK_INK in css
    assert theme.PAPER not in css          # no light paper left in the dark sheet


def test_no_old_streamlit_or_navy_defaults_survive():
    for dark in (False, True):
        css = theme.css(dark, False, "Menu").lower()
        for gone in ("#0b1f3a", "#2f80ed", "#f5f8fc", "#0e1117", "#1f77b4", "#4c78a8"):
            assert gone not in css, (dark, gone)


def test_the_brand_fonts_are_served_locally():
    css = theme.css(False, False, "Menu")
    for face in ("Alexandria.ttf", "IBMPlexSansArabic-Regular.ttf", "IBMPlexSans.ttf"):
        assert f"app/static/{face}" in css
    assert "fonts.googleapis" not in css and "fonts.gstatic" not in css


def test_the_chart_series_starts_with_the_brand():
    assert theme.PALETTE[0] == theme.BRAND and theme.PALETTE[1] == theme.ACCENT
    assert len(theme.PALETTE) >= 6


def test_the_sidebar_carries_the_lockup_and_the_table_follows_the_theme():
    css = theme.css(False, False, "Menu")
    assert ".wz-logo img" in css
    assert '[data-testid="stDataFrame"]' in css


def test_the_app_points_streamlits_own_theme_at_the_brand():
    """The parts Streamlit paints itself (tables, inputs) must follow the same switch."""
    src = open("app.py", encoding="utf-8").read()
    assert "_brand_theme(dark())" in src
    assert 'set_option(f"theme.' in src


def test_dark_mode_repaints_the_widgets_streamlit_paints_itself():
    """Streamlit's runtime theme change does not repaint a live page: a secondary button kept its
    light surface and our light text on top of it. The dark sheet has to repaint it."""
    css = theme.css(True, False, "Menu")
    assert '[data-testid="stBaseButton-secondary"]' in css
    assert theme.DARK_CARD in css.split('stBaseButton-secondary')[1][:200]
    light = theme.css(False, False, "Menu")
    # both modes paint it, so a Streamlit theme that disagrees with ours cannot make it unreadable
    assert '[data-testid="stBaseButton-secondary"]' in light
    assert theme.CARD in light.split('stBaseButton-secondary')[1][:200]
