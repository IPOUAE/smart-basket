import altair as alt
import streamlit as st

from i18n import language


ACCENT = "#2265CD"
SECONDARY = "#8CACDF"
NEGATIVE = "#AD3D4B"
POSITIVE = "#247351"
MUTED = "#64748B"


def show_chart(chart, height=250):
    chart = chart.properties(
        height=height, background="transparent",
        autosize=alt.AutoSizeParams(type="fit", contains="padding", resize=True),
    ).configure_axis(labelColor="#465770", titleColor="#354761", gridColor="#E1E7F0")
    if language() == "ru":
        chart = chart.configure(
            **chart.config.to_dict(),
            locale=alt.Locale(number=alt.NumberLocale(decimal=",", thousands="\u202f",
                                                     grouping=[3], percent="\u00a0%", currency=["R$ ", ""])),
        )
    st.altair_chart(
        chart, width="stretch",
    )


def remember_widget(key, widget_key=None):
    st.session_state[key] = st.session_state[widget_key or f"_{key}"]
