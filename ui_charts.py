"""ui_charts.py - extra charts in plain language (percentages, scores)."""

import numpy as np
import plotly.graph_objects as go

TEAL, LIGHT, RED = "#2a9d8f", "#8ab6d6", "#e63946"


def battery_percent_chart(energy_profile, bus_names, slot_names, capacity, safe_min,
                          highlight=None):
    """Battery level of every bus in % of battery size, with the safe limit."""
    pct = energy_profile / capacity * 100
    x = ["Start"] + [s.split("–")[1] if "–" in s else s for s in slot_names]
    fig = go.Figure()
    for i, name in enumerate(bus_names):
        on = highlight is None or name in highlight
        fig.add_trace(go.Scatter(
            x=x, y=pct[i], mode="lines+markers", name=name,
            opacity=1 if on else 0.25, line=dict(width=3 if highlight and on else 1.5),
            hovertemplate=f"{name}<br>%{{x}}: %{{y:.0f}}%<extra></extra>"))
    fig.add_hrect(y0=0, y1=safe_min / capacity * 100, fillcolor=RED, opacity=0.08,
                  line_width=0, annotation_text="Below safe level",
                  annotation_position="bottom left")
    fig.add_hline(y=safe_min / capacity * 100, line_dash="dash", line_color=RED)
    fig.update_layout(title="Battery level of each bus during the day", yaxis_title="Battery %",
                      xaxis_title="Time", yaxis_range=[0, 105], height=430,
                      margin=dict(l=10, r=10, t=40, b=10))
    return fig


def goal_weights_chart(goals, shares):
    """How much each goal counts in the decision (% of total)."""
    order = np.argsort(shares)
    fig = go.Figure(go.Bar(x=np.array(shares)[order], y=np.array(goals)[order],
                           orientation="h", marker_color=TEAL,
                           text=[f"{v:.0f}%" for v in np.array(shares)[order]],
                           textposition="outside"))
    fig.update_layout(title="How much each goal counts in the decision", xaxis_title="Share (%)",
                      xaxis_range=[0, max(shares) * 1.25], height=300,
                      margin=dict(l=10, r=10, t=40, b=10))
    return fig


def match_score_chart(names, scores, best):
    colors = [TEAL if n == best else LIGHT for n in names]
    fig = go.Figure(go.Bar(x=names, y=scores, marker_color=colors,
                           text=[f"{s:.0f}" for s in scores], textposition="outside"))
    fig.update_layout(title="Match score with your priorities (higher = better match)",
                      yaxis_title="Match score (0–100)", yaxis_range=[0, 105], height=360,
                      margin=dict(l=10, r=10, t=40, b=10))
    return fig


def cost_vs_safety_chart(costs, lowest, names, best):
    fig = go.Figure(go.Scatter(
        x=costs, y=lowest, text=names, mode="markers+text", textposition="top center",
        marker=dict(size=[18 if n == best else 11 for n in names],
                    color=[TEAL if n == best else LIGHT for n in names]),
        hovertemplate="%{text}<br>RM %{x:,.2f} per day<br>Lowest battery %{y:.1f} kWh"
                      "<extra></extra>"))
    fig.update_layout(title="Cost vs safety", xaxis_title="Daily cost (RM)",
                      yaxis_title="Lowest battery level reached (kWh)", height=360,
                      margin=dict(l=10, r=10, t=40, b=10))
    return fig
