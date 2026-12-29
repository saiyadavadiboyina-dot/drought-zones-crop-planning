import numpy as np
import plotly.graph_objects as go

ZONES = {
    1: ("Dry and hot stress", "#B4500B"),
    2: ("Slightly dry", "#E0A32E"),
    3: ("Good moisture", "#5BA4D9"),
    4: ("Wet and cool", "#1F5FA8"),
}
INK, MUTED, GRID = "#1E2A36", "#5B6875", "#E3E8ED"
DIVERGING = [[0, "#B4500B"], [0.25, "#E6B98A"], [0.5, "#EEF0F2"], [0.75, "#9CC4E4"], [1, "#1F5FA8"]]


def style(fig, height, title_y=None, title_x=None):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=30, b=8), paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(color=INK, size=13), legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                      hoverlabel=dict(bgcolor="white", font_color=INK))
    fig.update_xaxes(showgrid=False, linecolor=GRID, title=title_x)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title=title_y)
    return fig


def steps(colours):
    n = len(colours)
    return [[p, c] for i, c in enumerate(colours) for p in (i / n, (i + 1) / n)]


def india(s, values, colours, names, height=620, box=None, marker=None):
    """Map of whole-number classes starting at 1."""
    n = len(colours)
    z = s.grid(values)
    text = np.full(z.shape, "", dtype=object)
    text[s.iy, s.ix] = np.array(names, dtype=object)[np.asarray(values, int) - 1]
    fig = go.Figure(go.Heatmap(x=s.lons, y=s.lats, z=z, text=text, zmin=0.5, zmax=n + 0.5, colorscale=steps(colours),
                               showscale=False, hoverongaps=False,
                               hovertemplate="%{text}<br>%{y:.1f} N, %{x:.1f} E<extra></extra>"))
    for name, colour in zip(names, colours):
        fig.add_scatter(x=[None], y=[None], mode="markers", marker=dict(size=12, symbol="square", color=colour), name=name)
    return finish_map(fig, s, height, box, marker)


def anomaly_map(s, values, title, reverse=False, height=620, box=None, marker=None):
    scale = [[p, DIVERGING[-1 - i][1]] for i, (p, _) in enumerate(DIVERGING)] if reverse else DIVERGING
    fig = go.Figure(go.Heatmap(x=s.lons, y=s.lats, z=s.grid(values), zmin=-2.5, zmax=2.5, colorscale=scale, hoverongaps=False,
                               colorbar=dict(title=dict(text=title, side="right"), thickness=12, len=0.7),
                               hovertemplate="%{z:.2f}<br>%{y:.1f} N, %{x:.1f} E<extra></extra>"))
    return finish_map(fig, s, height, box, marker)


def finish_map(fig, s, height, box, marker):
    fig.add_scatter(x=s.outline["x"], y=s.outline["y"], mode="lines", line=dict(color="#51606E", width=1),
                    hoverinfo="skip", showlegend=False)
    if box:
        a, b, w, e = box
        fig.add_shape(type="rect", x0=w, x1=e, y0=a, y1=b, line=dict(color=INK, width=2))
    if marker:
        fig.add_scatter(x=[marker[1]], y=[marker[0]], mode="markers", name="Selected place", hoverinfo="skip",
                        marker=dict(size=13, color="white", line=dict(color=INK, width=3)))
    style(fig, height)
    fig.update_xaxes(visible=False, range=[67.5, 98])
    fig.update_yaxes(visible=False, range=[6.2, 37.6], scaleanchor="x", scaleratio=1.08)
    return fig


def yearly(table, highlight, title):
    colours = [ZONES[1][1] if y in highlight else "#D9B79C" for y in table.index]
    fig = go.Figure(go.Bar(x=table.index, y=table[1], marker=dict(color=colours, cornerradius=4),
                           text=[f"{v:.0f}%" if y in highlight else "" for y, v in table[1].items()], textposition="outside",
                           hovertemplate="%{x}: %{y:.0f}%<extra></extra>"))
    style(fig, 330, title)
    fig.update_yaxes(range=[0, 112], ticksuffix="%", tickvals=[0, 25, 50, 75, 100])
    fig.update_layout(bargap=0.25)
    return fig


def lines(x, series, title, limit=True, height=330):
    fig = go.Figure()
    for name, (y, colour) in series.items():
        fig.add_scatter(x=x, y=y, name=name, mode="lines", line=dict(color=colour, width=2), hovertemplate="%{y:.2f}")
    if limit:
        fig.add_hline(y=-1, line=dict(color=MUTED, width=1, dash="dot"), annotation_text="Drought threshold (-1)",
                      annotation_font_color=MUTED, annotation_position="bottom left")
    style(fig, height, title)
    fig.update_layout(hovermode="x unified")
    return fig


def stacked(table, colours, names):
    fig = go.Figure()
    for i, (colour, name) in enumerate(zip(colours, names)):
        fig.add_bar(x=table.index, y=table[i], name=name, marker=dict(color=colour, line=dict(color="white", width=2)),
                    hovertemplate="%{x}: %{y:.0f}%<extra>" + name + "</extra>")
    style(fig, 330)
    fig.update_layout(barmode="stack", bargap=0.35, legend=dict(font_size=11))
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    return fig


def strength_map(s, values):
    fig = go.Figure(go.Heatmap(x=s.lons, y=s.lats, z=s.grid(values), zmin=0, zmax=1, hoverongaps=False,
                               colorscale=[[0, "#EEF3F8"], [0.5, "#7DB2DC"], [1, "#12406F"]],
                               colorbar=dict(title=dict(text="Strength of link (correlation)", side="right"), thickness=12, len=0.7),
                               hovertemplate="%{z:.2f}<br>%{y:.1f} N, %{x:.1f} E<extra></extra>"))
    return finish_map(fig, s, 540, None, None)


def fading(series):
    fig = go.Figure()
    for name, (y, colour) in series.items():
        fig.add_scatter(x=["Same month", "1 month later", "2 months later", "3 months later"], y=y, name=f"Soil moisture, {name}",
                        mode="lines+markers", line=dict(color=colour, width=2), marker=dict(size=9), hovertemplate="%{y:.2f}")
    style(fig, 320, "Median correlation")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(range=[0, 0.8])
    return fig


def columns(values, highlight, title):
    fig = go.Figure(go.Bar(x=values.index, y=values, marker=dict(color=["#B4500B" if y in highlight else "#B9C4CE" for y in values.index], cornerradius=4),
                           text=[str(y) if y in highlight else "" for y in values.index], textposition="outside",
                           hovertemplate="%{x}: %{y:.2f}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1))
    style(fig, 330, title)
    fig.update_yaxes(range=[-1.35, 1])
    fig.update_layout(bargap=0.25)
    return fig
