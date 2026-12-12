"""Plotly figures in the app's palette. One accent (gold) for the series that matters, neutral steps for the rest."""
import plotly.graph_objects as go
import streamlit as st

from components.ui import category_color

GOLD, NEUTRAL, TEXT, MUTED, GRID = "#D5AD67", "#5D6475", "#ECEEF2", "#9298A5", "rgba(236,238,242,.08)"


def _style(fig, height):
    fig.update_layout(height=height, margin=dict(l=0, r=16, t=8, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Manrope, sans-serif", color=MUTED, size=12),
                      showlegend=False, hoverlabel=dict(bgcolor="#262B36", font=dict(color=TEXT, family="Manrope")),
                      bargap=0.55)
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def hbars(pairs: list, unit: str = "", colors=None, accent_first=True):
    """pairs: [(label, value)] largest first. Direct value labels, no legend."""
    if not pairs:
        return
    labels, values = [p[0] for p in pairs][::-1], [p[1] for p in pairs][::-1]
    cols = (colors[::-1] if colors else [NEUTRAL] * len(values))
    if not colors and accent_first:
        cols[-1] = GOLD
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker=dict(color=cols, cornerradius=4), text=values,
                           textposition="outside", textfont=dict(color=TEXT), cliponaxis=False,
                           hovertemplate="%{y}: %{x}" + unit + "<extra></extra>"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)")
    _style(fig, max(120, 36 * len(pairs) + 24))


def category_bars(counts: dict):
    pairs = sorted(counts.items(), key=lambda kv: -kv[1])
    hbars(pairs, colors=[category_color(k) for k, _ in pairs])


def monthly(pairs: list):
    if not pairs:
        return
    labels = [p[0] for p in pairs]
    fig = go.Figure(go.Bar(x=labels, y=[p[1] for p in pairs], marker=dict(color=GOLD, cornerradius=4),
                           hovertemplate="%{x}: %{y} показов<extra></extra>"))
    fig.update_xaxes(type="category", gridcolor="rgba(0,0,0,0)")
    fig.update_yaxes(rangemode="tozero", dtick=1 if max(p[1] for p in pairs) < 6 else None)
    _style(fig, 260)
