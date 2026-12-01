"""Display translations. Analytical columns and widget option values stay canonical."""

from pathlib import Path
from string import Formatter
import json

import altair as alt
import streamlit as st


def load_catalog(filename):
    path = Path(__file__).resolve().parent / "locales" / filename
    return dict(line.split(" => ", 1) for line in path.read_text(encoding="utf-8").splitlines())


RU = load_catalog("ru.txt")
CATEGORY_RU = load_catalog("categories_ru.txt")
LANGUAGES = ("en", "ru")
SECTIONS = ("Overview", "Sales & Categories", "Customer Cohorts", "Basket Analysis", "Recommendations",
            "Evidence & Methodology")
MONTHS = "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split()
SHORT_MONTHS = "янв фев мар апр май июн июл авг сен окт ноя дек".split()


_BROWSER_LANGUAGE = st.components.v2.component(
    "smart_basket_language",
    js="""
    export default ({ data, setTriggerValue }) => {
        document.documentElement.lang = data.language;
        document.title = data.title;
        try {
            const key = "smart-basket.language";
            const saved = localStorage.getItem(key);
            if (data.restore && saved === "ru" && saved !== data.language) {
                setTriggerValue("restore", saved);
                return;
            }
            localStorage.setItem(key, data.language);
        } catch {
            // The URL preference still works when storage is disabled.
        }
    };
    """,
)


def language():
    return st.session_state.get("lang", "en")


def _restore_language():
    saved = st.session_state["browser_language"].get("restore")
    if saved in LANGUAGES:
        st.session_state["lang"] = saved
        st.session_state["restored_language"] = True


def remember_language(restore):
    _BROWSER_LANGUAGE(
        data={"language": language(), "restore": restore, "title": tr("Smart Basket | Analytics")},
        key="browser_language", height=0, on_restore_change=_restore_language,
    )


class RussianFormatter(Formatter):
    def format_field(self, value, format_spec):
        formatted = super().format_field(value, format_spec)
        if format_spec and format_spec[-1] in "df%,":
            return formatted.translate(str.maketrans({",": "\u202f", ".": ",", "%": "\u00a0%"}))
        return formatted


RU_FORMAT = RussianFormatter()


def tr(message, **values):
    if language() == "ru":
        translated = RU.get(message, message)
        return RU_FORMAT.format(translated, **values) if values else translated
    return message.format(**values) if values else message


def number(value, spec):
    return RU_FORMAT.format_field(value, spec) if language() == "ru" else format(value, spec)


def month_label(value, short=False):
    if language() == "ru":
        name = (SHORT_MONTHS if short else MONTHS)[value.month - 1]
        return f"{name} {value.year}"
    return value.strftime("%b %Y" if short else "%B %Y")


def date_label(value):
    if language() == "ru":
        return f"{value.day:02d}.{value.month:02d}.{value.year}"
    return value.strftime("%d %b %Y")


def month_axis(**kwargs):
    if language() == "ru":
        labels = json.dumps(SHORT_MONTHS, ensure_ascii=False)
        return alt.Axis(labelExpr=f"{labels}[month(datum.value)] + timeFormat(datum.value, ' %y')", **kwargs)
    return alt.Axis(format="%b %y", **kwargs)


def category_label(value):
    return CATEGORY_RU.get(value, value) if language() == "ru" else value


def pair_label(value):
    return value.replace("Pair ", "Пара ", 1) if language() == "ru" else value


def direction_label(value):
    category, separator, prefix = value.partition(" · ")
    return category_label(category) + separator + prefix


def option_labels(values, translate=tr):
    """Capture labels for this render while keeping the widget values stable."""
    return {value: translate(value) for value in values}.__getitem__


def selectbox_key(key):
    """Remount the input text on a language switch; the selected data key is separate."""
    return f"{key}_ru" if language() == "ru" else key
