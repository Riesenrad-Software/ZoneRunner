import pytest

from domain.address_location import AddressLocation
from transport_route.route_deciding.route_picker_expensive import MostExpensiveRoutePicker
from transport_route.route_deciding.zoned_route import ZonedRoute
from transport_route.route_load.route import GeocodedRoute


@pytest.fixture
def picker() -> MostExpensiveRoutePicker:
    return MostExpensiveRoutePicker()


@pytest.fixture
def start() -> AddressLocation:
    return AddressLocation("A", 47.0, 8.0)


@pytest.fixture
def end() -> AddressLocation:
    return AddressLocation("B", 47.1, 8.1)


def test_selects_route_with_most_distinct_zones(
        picker: MostExpensiveRoutePicker,
        start: AddressLocation,
        end: AddressLocation) -> None:
    repeated_zones = ZonedRoute(GeocodedRoute(start, end, []), [110, 110, 110])
    more_zones = ZonedRoute(GeocodedRoute(start, end, []), [110, 120])
    routes = [repeated_zones, more_zones]

    assert picker.pick(routes) is more_zones
    assert routes == [repeated_zones, more_zones]


def test_selects_first_route_in_tie(
        picker: MostExpensiveRoutePicker,
        start: AddressLocation,
        end: AddressLocation) -> None:
    first = ZonedRoute(GeocodedRoute(start, end, []), [110, 120])
    second = ZonedRoute(GeocodedRoute(start, end, []), [130, 140])

    assert picker.pick([first, second]) is first


def test_accepts_route_with_no_zones(
        picker: MostExpensiveRoutePicker,
        start: AddressLocation,
        end: AddressLocation) -> None:
    route = ZonedRoute(GeocodedRoute(start, end, []), [])

    assert picker.pick([route]) is route


def test_rejects_empty_route_list(picker: MostExpensiveRoutePicker) -> None:
    with pytest.raises(ValueError, match="at least one route"):
        picker.pick([])
