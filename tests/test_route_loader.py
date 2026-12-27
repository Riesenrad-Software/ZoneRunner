from unittest.mock import Mock, call

import pytest

from domain.address_location import AddressLocation
from domain.person_with_locations import PersonWithLocations
from transport_route.route_load.route import GeocodedRoute
from transport_route.route_load.route_gateway import RouteGateway, RouteGatewayError
from transport_route.route_load.route_loader import DestinationRouteGroup, RouteLoader


@pytest.fixture
def gateway() -> Mock:
    return Mock(spec=RouteGateway)


@pytest.fixture
def loader(gateway: Mock) -> RouteLoader:
    return RouteLoader(gateway)


@pytest.fixture
def home() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def office() -> AddressLocation:
    return AddressLocation("Office", 47.1, 8.1)


@pytest.fixture
def school() -> AddressLocation:
    return AddressLocation("School", 47.2, 8.2)


def test_geo_routes_group_destinations_including_repeats_and_empty_results(
        gateway: Mock,
        loader: RouteLoader,
        home: AddressLocation,
        office: AddressLocation,
        school: AddressLocation) -> None:
    first_route = GeocodedRoute(home, office, [])
    second_route = GeocodedRoute(home, office, [])
    gateway.get_possible_routes.side_effect = [[first_route], [], [second_route]]
    person = PersonWithLocations("Person", home, [office, school, office])

    result = loader.load_geo_routes(person)

    assert result == [
        DestinationRouteGroup(office, [first_route]),
        DestinationRouteGroup(school, []),
        DestinationRouteGroup(office, [second_route]),
    ]
    assert gateway.get_possible_routes.call_args_list == [
        call(home, office),
        call(home, school),
        call(home, office),
    ]


def test_geo_routes_with_no_destinations_do_not_call_gateway(
        gateway: Mock, loader: RouteLoader, home: AddressLocation) -> None:
    assert loader.load_geo_routes(PersonWithLocations("Person", home, [])) == []
    gateway.get_possible_routes.assert_not_called()


def test_geo_route_gateway_failure_propagates(
        gateway: Mock,
        loader: RouteLoader,
        home: AddressLocation,
        office: AddressLocation) -> None:
    error = RouteGatewayError("Route lookup failed")
    gateway.get_possible_routes.side_effect = error

    with pytest.raises(RouteGatewayError) as caught:
        loader.load_geo_routes(PersonWithLocations("Person", home, [office]))

    assert caught.value is error
