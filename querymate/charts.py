"""Chooses a chart for a result, or none when a table or number is clearer."""
import altair as alt

BLUE = "#257de0"  # clear on both light and dark backgrounds
TIME = {"month", "year"}


def pretty(name):
    return name.replace("_", " ").capitalize()


def chart_for(df):
    """One label column plus one number column gives a chart; anything else gives None."""
    if len(df.columns) != 2 or not 2 <= len(df) <= 40:
        return None
    label, value = df.columns
    if df[label].duplicated().any() or df[value].dtype.kind not in "if" or df[label].dtype.kind in "if":
        return None
    tooltip = [alt.Tooltip(f"{label}:N", title=pretty(label)), alt.Tooltip(f"{value}:Q", title=pretty(value), format=",")]
    y_value = alt.Y(f"{value}:Q", title=pretty(value), scale=alt.Scale(zero=True), axis=alt.Axis(format="~s", tickCount=5))
    if label in TIME and len(df) > 2:
        x = alt.X(f"{label}:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True))
        base = alt.Chart(df).encode(x=x, y=y_value, tooltip=tooltip)
        points = base.mark_point(size=70, filled=True, color=BLUE, opacity=1)
        return (base.mark_line(strokeWidth=2, color=BLUE) + points).properties(height=320)
    y = alt.Y(f"{label}:N", title=None, sort=None, axis=alt.Axis(labelLimit=220))
    x = alt.X(f"{value}:Q", title=pretty(value), scale=alt.Scale(zero=True), axis=alt.Axis(format="~s", tickCount=5))
    return (alt.Chart(df).mark_bar(color=BLUE, size=18, cornerRadiusEnd=4)
            .encode(x=x, y=y, tooltip=tooltip).properties(height=max(120, 34 * len(df) + 40)))
