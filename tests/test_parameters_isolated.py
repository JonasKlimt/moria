"""Every parameter alone changes exactly the flows in expected_changes.py, and nothing else."""

import pytest

from conftest import changed_amounts
from expected_changes import EXPECTED_CHANGES


def _production_amounts(activities):
    return {
        (activity["name"], activity["location"]): exchange["amount"]
        for activity in activities
        for exchange in activity["exchanges"]
        if exchange["type"] == "production"
    }


@pytest.mark.parametrize("parameter", list(EXPECTED_CHANGES))
def test_parameter_changes_exactly_the_expected_flows(run_scenario, parameter):
    before, after = run_scenario(f"only_{parameter}")
    changed = changed_amounts(before, after)
    expected = EXPECTED_CHANGES[parameter]

    unexpected = sorted(set(changed) - set(expected))
    not_changed = sorted(set(expected) - set(changed))
    assert not unexpected, f"Changed but not expected: {unexpected}"
    assert not not_changed, f"Expected but not changed: {not_changed}"
    for key, amount in expected.items():
        assert changed[key] == pytest.approx(amount, rel=1e-6), key


@pytest.mark.parametrize("parameter", list(EXPECTED_CHANGES))
def test_parameter_keeps_activities_and_production(run_scenario, parameter):
    before, after = run_scenario(f"only_{parameter}")
    assert len(after) == len(before)
    assert _production_amounts(after) == _production_amounts(before)


def test_changed_exchanges_are_commented(run_scenario):
    """Matched exchanges and added substitutes record which parameter changed them."""
    _, after = run_scenario("only_on-site renewable electricity")
    mining = next(a for a in after if a["name"].startswith("[M] Nickel") and a["location"] == "ID")
    commented = [
        exc["name"] for exc in mining["exchanges"] if "on-site renewable" in exc.get("comment", "")
    ]
    assert sorted(commented) == [
        "electricity production, renewable energy system, on-site, with LFP battery storage",
        "market for electricity, medium voltage",
    ]
