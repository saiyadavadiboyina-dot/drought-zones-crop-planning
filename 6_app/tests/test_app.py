"""Opens every page and use case, runs the live step, and fails on any error."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def open_page(fn):
    text = APP.read_text(encoding="utf-8").split("PAGES = {")[0] + f"\n{fn}()\n"
    at = AppTest.from_string(text, default_timeout=60).run()
    assert not at.exception, at.exception
    return at


@pytest.mark.parametrize("fn", ["overview", "zone_map", "data_page", "evidence"])
def test_page(fn):
    open_page(fn)


def test_every_use_case():
    at = open_page("cases")
    for name in at.radio[0].options:
        at.radio[0].set_value(name).run()
        assert not at.exception, name


def test_place_and_edges():
    at = open_page("place")
    at.selectbox[0].set_value("Enter coordinates").run()
    at.number_input[0].set_value(10.0).run()
    at.number_input[1].set_value(68.0).run()
    assert not at.exception and "no result" in at.warning[0].value
    at.selectbox[0].set_value("Nagpur, Maharashtra").run()
    at.selectbox(key="place_y").set_value(2000).run()
    assert not at.exception
    at.session_state["place_m"] = 3
    at.run()
    assert not at.exception and at.info


def test_live_run():
    at = open_page("method")
    for k in (2, 5, 6):
        at.slider[1].set_value(k)
        at.button[0].click().run()
        assert not at.exception, k
    at.multiselect[0].set_value(["spei3"])
    at.button[0].click().run()
    assert not at.exception and at.warning


def test_every_season_and_edge_years():
    at = open_page("planner")
    for season in at.selectbox[1].options:
        at.selectbox[1].set_value(season).run()
        assert not at.exception, season
        slider = at.select_slider[1]
        for year in (slider.options[0], slider.options[-1]):
            at.select_slider[1].set_value(int(year)).run()
            assert not at.exception, (season, year)


def test_compare_months_and_layers():
    at = open_page("zone_map")
    at.toggle[0].set_value(True).run()
    assert not at.exception and len(at.metric) == 3
    at.session_state["layer"] = "Temperature"
    at.session_state["map2_y"], at.session_state["map2_m"] = 2023, 8  # same month twice
    at.run()
    assert not at.exception
    at.session_state["map_y"], at.session_state["map_m"] = 2000, 1  # month that does not exist
    at.run()
    assert not at.exception


def test_season_figures_match_raw_data():
    import numpy as np
    import store
    s = store.Store()
    cells = s.around(21.15, 79.09, 50)
    t = [s.index(2018, m) for m in (6, 7, 8, 9)]
    want = 100 * (np.asarray(s.raw["zone"][np.ix_(t, cells)]) == 1).mean()
    got = store.season_table(s, tuple(cells.tolist()), ((0, 6), (0, 7), (0, 8), (0, 9))).zone1[2018]
    assert got == pytest.approx(want)
    winter = store.season_times(s, ((0, 12), (1, 1)), 2018)
    assert [s.months[i] for i in winter] == ["2018-12", "2019-01"]
    assert store.season_times(s, ((0, 12), (1, 1)), 2025) is None
