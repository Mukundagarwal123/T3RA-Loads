"""build_lane() formats the route the pricing engine matches loads on.

The string is compared byte for byte at the other end, so these tests pin the
exact bytes - spacing, casing, bracket and separator - not just the parts.
"""

import logging

import pytest

from t3ra_unified.completion.extractors import build_lane


def stop(sequence, city, state):
    return {"sequence": sequence, "city": city, "state": state, "zip": None}


def test_two_stops_has_no_bracket():
    stops = [stop(1, "Ripon", "CA"), stop(2, "Torrance", "CA")]
    assert build_lane(stops) == "RIPON CA - TORRANCE CA"


def test_three_stops_puts_the_middle_stop_in_brackets():
    stops = [stop(1, "Ripon", "CA"), stop(2, "Hawthorne", "CA"), stop(3, "Torrance", "CA")]
    assert build_lane(stops) == "RIPON CA - TORRANCE CA (HAWTHORNE CA)"


def test_four_stops_keeps_a_repeated_city_twice():
    stops = [stop(1, "Lathrop", "CA"), stop(2, "Tucson", "AZ"),
             stop(3, "Tucson", "AZ"), stop(4, "Tucson", "AZ")]
    assert build_lane(stops) == "LATHROP CA - TUCSON AZ (TUCSON AZ, TUCSON AZ)"


def test_case_and_padding_are_normalised():
    stops = [stop(1, "  ripon ", "ca"), stop(2, "Torrance", " cA ")]
    assert build_lane(stops) == "RIPON CA - TORRANCE CA"


def test_internal_double_space_is_collapsed():
    stops = [stop(1, "San  Jose", "CA"), stop(2, "Los   Angeles", "CA")]
    assert build_lane(stops) == "SAN JOSE CA - LOS ANGELES CA"


def test_stops_out_of_sequence_order_are_sorted_first():
    stops = [stop(3, "Torrance", "CA"), stop(1, "Ripon", "CA"), stop(2, "Hawthorne", "CA")]
    assert build_lane(stops) == "RIPON CA - TORRANCE CA (HAWTHORNE CA)"


def test_a_single_stop_is_just_its_own_label():
    assert build_lane([stop(1, "Ripon", "CA")]) == "RIPON CA"


def test_no_stops_is_null():
    assert build_lane([]) is None


def test_stop_without_city_or_state_is_skipped_and_warned(caplog):
    stops = [stop(1, "Ripon", "CA"), stop(2, None, None), stop(3, "Torrance", "CA")]
    with caplog.at_level(logging.WARNING):
        assert build_lane(stops, shipment_num="63009") == "RIPON CA - TORRANCE CA"
    assert "63009" in caplog.text
    assert "neither city nor state" in caplog.text


def test_blank_strings_count_as_no_city_or_state(caplog):
    stops = [stop(1, "Ripon", "CA"), stop(2, "   ", ""), stop(3, "Torrance", "CA")]
    with caplog.at_level(logging.WARNING):
        assert build_lane(stops) == "RIPON CA - TORRANCE CA"
    assert "neither city nor state" in caplog.text


def test_a_stop_with_only_a_city_keeps_the_city():
    stops = [stop(1, "Ripon", None), stop(2, "Torrance", "CA")]
    assert build_lane(stops) == "RIPON - TORRANCE CA"


def test_a_stop_with_only_a_state_keeps_the_state():
    stops = [stop(1, None, "CA"), stop(2, "Torrance", "CA")]
    assert build_lane(stops) == "CA - TORRANCE CA"


@pytest.mark.parametrize("count", [2, 3, 4, 7])
def test_lane_names_every_stop(count):
    stops = [stop(i, f"City{i}", "CA") for i in range(1, count + 1)]
    lane = build_lane(stops)
    assert sum(lane.count(f"CITY{i} CA") for i in range(1, count + 1)) == count


def test_stops_from_extract_stops_round_trip():
    """The shape extract_stops() actually returns, straight into build_lane."""
    from t3ra_unified.completion.extractors import extract_stops

    details = {"customerOrder": [{"route": [
        {"deleted": False, "sequence": 2, "address": {"city": "Hawthorne", "state": "CA", "zip": "90250"}},
        {"deleted": False, "sequence": 1, "address": {"city": "Ripon", "state": "CA", "zip": "95366"}},
        {"deleted": True, "sequence": 3, "address": {"city": "Deleted", "state": "CA", "zip": "00000"}},
        {"deleted": False, "sequence": 4, "address": {"city": "Torrance", "state": "CA", "zip": "90501"}},
    ]}]}
    stops = extract_stops(details)
    assert len(stops) == 3
    assert build_lane(stops) == "RIPON CA - TORRANCE CA (HAWTHORNE CA)"
