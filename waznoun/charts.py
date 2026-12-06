"""Plotly figures with the Waznoun theme, plus the automatic chart picker."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .theme import BLUE, GREEN, NAVY, ORANGE, PALETTE, RED

FONT = "Plex Arabic, Plex, system-ui, sans-serif"


def _style(fig: go.Figure, dark: bool, height: int = 340, rtl: bool = False) -> go.Figure:
    fg = "#E9E4D8" if dark else "#0F211C"
    grid = "#223A32" if dark else "#E2D9C6"
    fig.update_layout(
        template="plotly_dark" if dark else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=fg, size=13), height=height,
        margin=dict(l=10, r=10, t=44, b=10), colorway=PALETTE,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right" if not rtl else "left", x=1 if not rtl else 0),
        title=dict(x=0.0 if not rtl else 1.0, xanchor="left" if not rtl else "right", font=dict(size=15, color=fg)),
    )
    fig.update_xaxes(gridcolor=grid, zeroline=False, tickfont=dict(size=11, color=fg))
    fig.update_yaxes(gridcolor=grid, zeroline=False, tickfont=dict(size=11, color=fg))
    return fig


def _thin(vals: list, labels: list, max_ticks: int = 7) -> tuple[list, list]:
    """Keep the axis readable on a phone: at most max_ticks labels, always including the last month."""
    n = len(vals)
    if n <= max_ticks:
        return vals, labels
    step = -(-n // max_ticks)          # ceil division
    keep = list(range(0, n, step))
    if (n - 1) - keep[-1] >= step:          # add the last month only if it will not crowd its neighbour
        keep.append(n - 1)
    return [vals[i] for i in keep], [labels[i] for i in keep]


def trend(ts: pd.DataFrame, value: str, title: str, dark=False, rtl=False, compare: pd.DataFrame | None = None,
          cmp_label: str = "", labels: list[str] | None = None, tickvals: list | None = None) -> go.Figure:
    fig = go.Figure()
    if compare is not None and not compare.empty:
        n = min(len(ts), len(compare))
        fig.add_trace(go.Scatter(x=ts["period"].iloc[:n], y=compare[value].iloc[:n].values, name=cmp_label, mode="lines",
                                 line=dict(color="#9FB0A6", width=2, dash="dot")))
    fig.add_trace(go.Scatter(x=ts["period"], y=ts[value], name=title, mode="lines", line=dict(color=BLUE, width=3),
                             fill="tozeroy", fillcolor="rgba(47,128,237,.10)"))
    fig.update_layout(title=title, showlegend=compare is not None)
    fig.update_yaxes(tickformat=",.0f")     # full numbers, never 200k, so Arabic readers see the real amount
    fig.update_xaxes(tickformat=",.0f")     # horizontal bars carry the value on x: same rule there
    two_line = False
    if labels and tickvals and len(labels) == len(tickvals):
        v, l = _thin(list(tickvals), list(labels))
        fig.update_xaxes(tickvals=v, ticktext=l, tickangle=0, automargin=True)
        two_line = True
    elif labels is not None and len(labels) == len(ts):
        v, l = _thin(list(ts["period"]), list(labels))
        fig.update_xaxes(tickvals=v, ticktext=l, tickangle=0, automargin=True)
        two_line = True
    out = _style(fig, dark, 340, rtl)
    if two_line:
        # a month on two lines needs the room; _style's own bottom margin cuts the second line off
        # automargin only grows the bottom margin; the first and last month still get cut at the sides
        out.update_layout(margin=dict(l=30, r=30, t=44, b=44))
    return out


def bars(df: pd.DataFrame, x: str, y: str, title: str, dark=False, rtl=False, horizontal=True, color: str | None = None, top: int = 10) -> go.Figure:
    d = df.head(top)
    if horizontal:
        d = d.iloc[::-1]
        fig = px.bar(d, x=y, y=x, orientation="h", title=title, color_discrete_sequence=[color or BLUE])
    else:
        fig = px.bar(d, x=x, y=y, title=title, color_discrete_sequence=[color or BLUE])
    fig.update_traces(marker_line_width=0)
    fig.update_yaxes(tickformat=",.0f")
    fig.update_xaxes(tickformat=",.0f")     # horizontal bars put the value on x: same full-number rule
    fig.update_layout(yaxis_title=None, xaxis_title=None)
    if horizontal:
        fig.update_yaxes(categoryorder="array", categoryarray=d[x].tolist(), autorange=True)
        if rtl:
            fig.update_xaxes(autorange="reversed")
            # the names have to sit on the side the bars start from, or a short bar ends up
            # hundreds of pixels away from its own label
            fig.update_yaxes(side="right", ticklabelposition="outside right")
    return _style(fig, dark, max(300, 28 * len(d) + 110) if horizontal else 340, rtl)


def profit_bars(df: pd.DataFrame, x: str, y: str, title: str, dark=False, rtl=False, top: int = 12) -> go.Figure:
    d = df.head(top).iloc[::-1]
    colors = [GREEN if v >= 0 else RED for v in d[y]]
    fig = go.Figure(go.Bar(x=d[y], y=d[x], orientation="h", marker_color=colors))
    fig.update_xaxes(tickformat=",.0f")
    fig.update_layout(title=title, yaxis_title=None, xaxis_title=None)
    if rtl:
        fig.update_xaxes(autorange="reversed")
    return _style(fig, dark, max(300, 28 * len(d) + 110), rtl)


def donut(df: pd.DataFrame, names: str, values: str, title: str, dark=False, rtl=False) -> go.Figure:
    fig = px.pie(df, names=names, values=values, hole=0.58, title=title, color_discrete_sequence=PALETTE)
    fig.update_traces(textposition="inside", textinfo="percent")
    return _style(fig, dark, 320, rtl)


def scatter_margin(t: pd.DataFrame, title: str, dark=False, rtl=False) -> go.Figure:
    fig = px.scatter(t, x="revenue", y="margin_pct", size=t["revenue"].clip(lower=1), hover_name="product", title=title,
                     color=np.where(t["margin_pct"] < 0, "loss", np.where(t["margin_pct"] < 10, "thin", "ok")),
                     color_discrete_map={"loss": RED, "thin": ORANGE, "ok": GREEN})
    fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title=None)
    fig.add_hline(y=0, line_dash="dot", line_color="#9FB0A6")
    return _style(fig, dark, 360, rtl)


def forecast_fig(hist: pd.DataFrame, fcast: pd.DataFrame, title: str, labels: dict, dark=False, rtl=False) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist["period"], y=hist["actual"], name=labels["actual"], mode="lines", line=dict(color=NAVY if not dark else "#E9E4D8", width=2.5)))
    if not fcast.empty:
        fig.add_trace(go.Scatter(x=pd.concat([fcast["period"], fcast["period"][::-1]]), y=pd.concat([fcast["upper"], fcast["lower"][::-1]]),
                                 fill="toself", fillcolor="rgba(47,128,237,.16)", line=dict(color="rgba(0,0,0,0)"), name=labels["range"], hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=fcast["period"], y=fcast["forecast"], name=labels["forecast"], mode="lines", line=dict(color=BLUE, width=3, dash="dash")))
    fig.update_layout(title=title)
    return _style(fig, dark, 380, rtl)


def weekday_fig(wd: pd.DataFrame, names: list[str], title: str, dark=False, rtl=False) -> go.Figure:
    d = wd.copy()
    d["name"] = [names[i] for i in d["weekday"]]
    if rtl:
        # an Egyptian week starts on Saturday; a Monday-first axis reads backwards on an RTL page
        seq = [5, 6, 0, 1, 2, 3, 4]
        rank = {w: i for i, w in enumerate(seq)}
        d = d.assign(_o=d["weekday"].map(rank)).sort_values("_o")
    return bars(d, "name", "revenue", title, dark, rtl, horizontal=False, top=7)


def heatmap(df: pd.DataFrame, x: str, y: str, z: str, title: str, dark=False, rtl=False) -> go.Figure:
    p = df.pivot_table(index=y, columns=x, values=z, aggfunc="sum", fill_value=0)
    fig = px.imshow(p, aspect="auto", color_continuous_scale=[[0, "#F1ECDF"], [1, BLUE]], title=title)
    return _style(fig, dark, 360, rtl)


def monthly_compare(df: pd.DataFrame, a_label: str, b_label: str, a: float, b: float, title: str, dark=False, rtl=False) -> go.Figure:
    fig = go.Figure(go.Bar(x=[a_label, b_label], y=[a, b], marker_color=[BLUE_GREY, BLUE]))
    fig.update_layout(title=title)
    return _style(fig, dark, 300, rtl)


BLUE_GREY = "#9FB0A6"


def auto_chart(df: pd.DataFrame, x: str, y: str | None, title: str, dark=False, rtl=False) -> go.Figure | None:
    """Pick a sensible chart from column types. Dates -> line, few categories -> bar/donut, two numbers -> scatter."""
    if x not in df:
        return None
    xs = df[x]
    ys = df[y] if y and y in df else None
    if pd.api.types.is_datetime64_any_dtype(xs):
        if ys is None or not pd.api.types.is_numeric_dtype(ys):
            return None
        d = df.groupby(pd.Grouper(key=x, freq="MS" if (xs.max() - xs.min()).days > 120 else "D"))[y].sum().reset_index()
        return trend(d.rename(columns={x: "period"}), y, title, dark, rtl)
    if pd.api.types.is_numeric_dtype(xs):
        if ys is not None and pd.api.types.is_numeric_dtype(ys):
            fig = px.scatter(df.sample(min(len(df), 3000), random_state=1), x=x, y=y, title=title, opacity=.6)
            return _style(fig, dark, 340, rtl)
        fig = px.histogram(df, x=x, nbins=30, title=title)
        return _style(fig, dark, 340, rtl)
    if ys is not None and pd.api.types.is_numeric_dtype(ys):
        d = df.groupby(x)[y].sum().sort_values(ascending=False).reset_index()
        if len(d) <= 6:
            return donut(d, x, y, title, dark, rtl)
        return bars(d, x, y, title, dark, rtl)
    d = df[x].value_counts().reset_index()
    d.columns = [x, "count"]
    return bars(d, x, "count", title, dark, rtl)


def _plain(s: str) -> str:
    return "".join(c for c in s if c not in "\u2066\u2067\u2068\u2069")


def bridge_waterfall(labels, deltas, start, end, start_label, end_label, title: str, fmt, dark=False, rtl=False) -> go.Figure:
    """A real bridge: first month, the four steps, last month. The value axis is cut to the range the bars use
    (a note under the chart says so) so the steps stay readable next to the two totals. In Arabic the value axis is
    mirrored so the bars grow leftwards like the rest of the RTL layout; the tick numbers themselves stay LTR."""
    deltas = list(deltas)
    run = [float(start)]
    for d in deltas:
        run.append(run[-1] + float(d))
    lo, hi = min(run + [float(end)]), max(run + [float(end)])
    pad = max((hi - lo) * 0.25, abs(hi) * 0.01, 1.0)
    cats = [str(start_label)] + [str(c) for c in labels] + [str(end_label)]
    vals = [float(start)] + [float(d) for d in deltas] + [float(end)]
    cats = [c + "<br>" + str(fmt(v)) for c, v in zip(cats, vals)]
    names = [str(i) for i in range(len(cats))]
    fig = go.Figure(go.Waterfall(
        orientation="h", measure=["absolute"] + ["relative"] * len(deltas) + ["total"],
        x=[float(start)] + [float(d) for d in deltas] + [float(end)], y=names, cliponaxis=False,
        connector=dict(line=dict(color="#9FB0A6", width=1)),
        increasing=dict(marker=dict(color=GREEN)), decreasing=dict(marker=dict(color=RED)),
        totals=dict(marker=dict(color=NAVY))))
    fig.update_yaxes(tickmode="array", tickvals=names, ticktext=cats, automargin=True, autorange="reversed",
                     tickfont=dict(size=12))
    fig.update_xaxes(range=[hi + pad, lo - pad] if rtl else [lo - pad, hi + pad])
    fig.update_xaxes(tickformat=",.0f")
    fig.update_layout(title=title, showlegend=False)
    _style(fig, dark, 360, rtl)
    fig.update_layout(margin=dict(l=200, r=16, t=20, b=10))
    return fig


def bridge_deltas(labels, deltas, title: str, fmt, dark=False, rtl=False) -> go.Figure:
    """The four steps of the bridge on their own scale.

    A waterfall that includes the two totals has to start at zero, which flattens every step next to them;
    the totals are better said in a sentence than drawn as two walls.
    """
    # the label and its value on two lines: on one line the pair is wider than the plot and the
    # first word of the Arabic label gets cut off at the edge
    # the isolate characters stay in: stripping them moves the minus to the end of an Arabic amount
    cats = [str(c) + "<br>" + str(fmt(v)) for c, v in zip(labels, deltas)]
    names = [str(i) for i in range(len(cats))]
    fig = go.Figure(go.Bar(orientation="h", x=list(deltas), y=names, cliponaxis=False,
                           marker=dict(color=[GREEN if v >= 0 else RED for v in deltas])))
    fig.update_yaxes(tickmode="array", tickvals=names, ticktext=cats, automargin=True, autorange="reversed",
                     tickfont=dict(size=12))
    if rtl:
        fig.update_xaxes(autorange="reversed")
    fig.update_layout(title=title, showlegend=False)
    _style(fig, dark, 300, rtl)
    fig.update_layout(margin=dict(l=200, r=16, t=20, b=10))
    return fig


def waterfall(labels, deltas, start, end, title: str, fmt, dark=False, rtl=False) -> go.Figure:
    """Bridge chart: where the money started, what moved it, where it ended.

    labels: 4 category names for the deltas. deltas: 4 signed numbers.
    fmt: callable turning a number into a display string.
    """
    cats = list(labels)
    x = [start] + list(deltas) + [end]
    measures = ["absolute"] + ["relative"] * len(deltas) + ["total"]
    names = [str(i) for i in range(len(cats))]
    cats = [c + " · " + _plain(fmt(v)) for c, v in zip(cats, x)]
    fig = go.Figure(go.Waterfall(
        orientation="h", measure=measures, x=x, y=names,
        text=None, cliponaxis=False,
        connector=dict(line=dict(color="#9FB0A6", width=1)),
        increasing=dict(marker=dict(color=GREEN)), decreasing=dict(marker=dict(color=RED)),
        totals=dict(marker=dict(color=NAVY)),
    ))
    fig.update_yaxes(tickmode="array", tickvals=names, ticktext=cats, automargin=True,
                     autorange="reversed")
    if rtl:
        fig.update_xaxes(autorange="reversed")
    fig.update_layout(title=title, showlegend=False)
    return _style(fig, dark, 360, rtl)
