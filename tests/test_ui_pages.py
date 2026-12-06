"""A page that lives outside app.py can be run on its own, with a stand-in for Streamlit."""
from waznoun import i18n, ui


class FakeSt:
    def __init__(self):
        self.calls = []

    def warning(self, *a, **k):
        self.calls.append(("warning", a[0] if a else ""))

    def write(self, *a, **k):
        self.calls.append(("write", a[0] if a else ""))

    def markdown(self, *a, **k):
        self.calls.append(("markdown", a[0] if a else ""))

    def caption(self, *a, **k):
        self.calls.append(("caption", a[0] if a else ""))

    def columns(self, n, **k):
        return [FakeSt() for _ in range(n if isinstance(n, int) else len(n))]


class FakeWeb:
    def __init__(self, online):
        self.online = online

    def is_web(self):
        return self.online


def ctx(lang="ar", online=False, page_title_calls=None):
    st = FakeSt()

    def page_title(text, ic="chart"):
        if page_title_calls is not None:
            page_title_calls.append(text)

    return ui.Ctx(
        st=st, t=lambda key, **kw: i18n.tr(lang, key, **kw), lang=lambda: lang, S=lambda k, d=None: d,
        page_title=page_title,
        require=lambda a: True, need_data=lambda *a, **k: False,
        filter_bar=lambda *a, **k: (None, None, None), frame=lambda: None,
        excluded_note=lambda: "", reports=None, brief=None, log=lambda *a, **k: None,
        webmode=FakeWeb(online), page_icons={"prv_title": "eye", "reports_title": "report"},
    )


def test_the_privacy_page_runs_outside_app_py_and_says_the_policy_links():
    titles = []
    c = ctx(page_title_calls=titles)
    ui.privacy(c)
    assert titles and titles[0] == i18n.tr("ar", "prv_title")
    text = " ".join(str(x[1]) for x in c.st.calls)
    assert "terms.ar.md" in text and "privacy.ar.md" in text


def test_the_privacy_page_switches_to_the_english_policy_links():
    c = ctx(lang="en")
    ui.privacy(c)
    text = " ".join(str(x[1]) for x in c.st.calls)
    assert "terms.en.md" in text


def test_the_privacy_page_warns_when_it_runs_on_the_web_copy():
    c = ctx(online=True)
    ui.privacy(c)
    kinds = [k for k, _ in c.st.calls]
    assert "warning" in kinds
