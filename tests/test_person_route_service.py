from unittest.mock import Mock, create_autospec

import pytest

from address_processing.address_processor import AddressProcessor
from address_processing.geocoder import AddressNotFoundError
from domain.address_location import AddressLocation
from domain.person import Person
from domain.person_with_locations import PersonWithLocations
from services.person_route_service import PersonRouteService
from transport_route.route_load.route import GeocodedRoute
from transport_route.route_load.route_gateway import RouteGatewayError
from transport_route.route_load.route_loader import DestinationRouteGroup, RouteLoader


@pytest.fixture
def person() -> Person:
    return Person("Person", "Home", ["Office"])


@pytest.fixture
def home() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def office() -> AddressLocation:
    return AddressLocation("Office", 47.1, 8.1)


@pytest.fixture
def person_with_locations(
        home: AddressLocation, office: AddressLocation) -> PersonWithLocations:
    return PersonWithLocations("Person", home, [office])


@pytest.fixture
def address_processor(person_with_locations: PersonWithLocations) -> Mock:
    processor = create_autospec(AddressProcessor, instance=True)
    processor.process_person.return_value = person_with_locations
    return processor


@pytest.fixture
def route_loader() -> Mock:
    return create_autospec(RouteLoader, instance=True)


@pytest.fixture
def service(address_processor: Mock, route_loader: Mock) -> PersonRouteService:
    return PersonRouteService(address_processor, route_loader)


def test_loads_routes_for_the_person_with_locations(
        service: PersonRouteService,
        address_processor: Mock,
        route_loader: Mock,
        person: Person,
        person_with_locations: PersonWithLocations,
        home: AddressLocation,
        office: AddressLocation) -> None:
    routes = [DestinationRouteGroup(
        office, [GeocodedRoute(home, office, [])]
    )]
    route_loader.load_geo_routes.return_value = routes

    result = service.load_routes(person)

    address_processor.process_person.assert_called_once_with(person)
    route_loader.load_geo_routes.assert_called_once_with(person_with_locations)
    assert result is routes


def test_address_processing_error_propagates_without_loading_routes(
        service: PersonRouteService,
        address_processor: Mock,
        route_loader: Mock,
        person: Person) -> None:
    error = AddressNotFoundError("Address not found")
    address_processor.process_person.side_effect = error

    with pytest.raises(AddressNotFoundError) as caught:
        service.load_routes(person)

    assert caught.value is error
    route_loader.load_geo_routes.assert_not_called()


def test_route_loading_error_propagates(
        service: PersonRouteService,
        route_loader: Mock,
        person: Person,
        person_with_locations: PersonWithLocations) -> None:
    error = RouteGatewayError("Route lookup failed")
    route_loader.load_geo_routes.side_effect = error

    with pytest.raises(RouteGatewayError) as caught:
        service.load_routes(person)

    assert caught.value is error
    route_loader.load_geo_routes.assert_called_once_with(person_with_locations)
