"""Plotly charts in the MagicBook neutral palette with one restrained accent."""
import plotly.graph_objects as go
import streamlit as st

ACCENT, NEUTRAL, TEXT, MUTED, GRID = "#9DB8D5", "#59616D", "#F2F3F5", "#A0A5AF", "rgba(235,239,245,.08)"


def _style(fig, height):
    fig.update_layout(height=height, margin=dict(l=0, r=16, t=8, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color=MUTED, size=11),
                      showlegend=False, hoverlabel=dict(bgcolor="#242831", font=dict(color=TEXT)), bargap=0.55)
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def hbars(pairs: list, unit: str = "", colors=None, accent_first=True):
    """pairs: [(label, value)] largest first. Direct value labels, no legend."""
    if not pairs:
        return
    labels, values = [p[0] for p in pairs][::-1], [p[1] for p in pairs][::-1]
    cols = [NEUTRAL] * len(values)
    if accent_first and cols:
        cols[-1] = ACCENT
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker=dict(color=cols, cornerradius=4), text=values,
                           textposition="outside", textfont=dict(color=TEXT), cliponaxis=False,
                           hovertemplate="%{y}: %{x}" + unit + "<extra></extra>"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)")
    _style(fig, max(120, 36 * len(pairs) + 24))


def category_bars(counts: dict):
    hbars(sorted(counts.items(), key=lambda kv: -kv[1]))


def monthly(pairs: list):
    if not pairs:
        return
    labels = [p[0] for p in pairs]
    values = [p[1] for p in pairs]
    fig = go.Figure(go.Scatter(x=labels, y=values, mode="lines+markers",
                               line=dict(color=ACCENT, width=2), marker=dict(color=ACCENT, size=6),
                               hovertemplate="%{x}: %{y} показов<extra></extra>"))
    fig.update_xaxes(type="category", gridcolor="rgba(0,0,0,0)")
    fig.update_yaxes(rangemode="tozero", dtick=1 if max(values) < 6 else None)
    _style(fig, 240)
