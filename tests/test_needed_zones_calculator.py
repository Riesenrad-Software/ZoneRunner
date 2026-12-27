from pathlib import Path
from unittest.mock import Mock, call, create_autospec

import pytest
from openpyxl import load_workbook

from address_processing.address_processor import AddressProcessor
from address_processing.geocoder import AddressNotFoundError
from domain.address_location import AddressLocation
from domain.person import Person
from domain.person_with_locations import PersonWithLocations
from excel_io.excel_output_writer import ExcelOutputWriter
from excel_io.excel_result_gateway import ExcelResultGateway
from services.needed_zones import NeededZones
from services.needed_zones_calculator import NeededZonesCalculator
from services.person_route_service import PersonRouteService
from transport_route.route_deciding.route_picker import RoutePicker
from transport_route.route_deciding.route_picker_expensive import MostExpensiveRoutePicker
from transport_route.route_deciding.zoned_route import ZonedRoute
from transport_route.route_load.route import GeocodedRoute, Station
from transport_route.route_load.route_gateway import RouteGateway, RouteGatewayError
from transport_route.route_load.route_loader import DestinationRouteGroup, RouteLoader
from zone_extraction.zone_assembler import ZoneAssembler, ZoneAssemblyError
from zone_extraction.zone_extractor import ZoneExtractor


@pytest.fixture
def home() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def office() -> AddressLocation:
    return AddressLocation("Office", 47.1, 8.1)


@pytest.fixture
def school() -> AddressLocation:
    return AddressLocation("School", 47.2, 8.2)


@pytest.fixture
def gateway() -> Mock:
    return create_autospec(RouteGateway, instance=True)


@pytest.fixture
def extractor() -> Mock:
    return create_autospec(ZoneExtractor, instance=True)


@pytest.fixture
def address_processor(
        home: AddressLocation, office: AddressLocation, school: AddressLocation) -> Mock:
    addresses = {"Home": home, "Office": office, "School": school}
    processor = create_autospec(AddressProcessor, instance=True)
    processor.process_person.side_effect = lambda person: PersonWithLocations(
        person.name, addresses[person.address],
        [addresses[destination] for destination in person.destinations],
    )
    return processor


@pytest.fixture
def route_service(address_processor: Mock, gateway: Mock) -> PersonRouteService:
    return PersonRouteService(address_processor, RouteLoader(gateway))


@pytest.fixture
def assembler(extractor: Mock) -> ZoneAssembler:
    return ZoneAssembler(extractor)


@pytest.fixture
def calculator(
        route_service: PersonRouteService, assembler: ZoneAssembler) -> NeededZonesCalculator:
    return NeededZonesCalculator(route_service, assembler, MostExpensiveRoutePicker())


def test_selects_zones_per_destination_including_repeated_destinations(
        calculator: NeededZonesCalculator,
        address_processor: Mock,
        gateway: Mock,
        extractor: Mock,
        home: AddressLocation,
        office: AddressLocation,
        school: AddressLocation) -> None:
    person = Person("Person", "Home", ["Office", "School", "Office"])
    stations = [Station(str(i), 47.0, 8.0) for i in range(4)]
    routes = [
        GeocodedRoute(home, destination, [station])
        for destination, station in zip(
            [office, office, school, office], stations
        )
    ]
    gateway.get_possible_routes.side_effect = [
        routes[:2], [routes[2]], [routes[3]],
    ]
    extractor.extract_zone.side_effect = [[110], [110, 120], [130], [140]]

    result = calculator.calculate(person)

    assert result.person is person
    assert result.zone_packages == [[110, 120], [130], [140]]
    address_processor.process_person.assert_called_once_with(person)
    assert gateway.get_possible_routes.call_args_list == [
        call(home, office), call(home, school), call(home, office),
    ]
    assert extractor.extract_zone.call_args_list == [call(station) for station in stations]


def test_uses_the_injected_picker_with_all_zoned_candidates(
        home: AddressLocation, office: AddressLocation) -> None:
    route_service = create_autospec(PersonRouteService, instance=True)
    assembler = create_autospec(ZoneAssembler, instance=True)
    picker = create_autospec(RoutePicker, instance=True)
    person = Person("Person", "Home", ["Office"])
    first = GeocodedRoute(home, office, [])
    second = GeocodedRoute(home, office, [Station("Alternative", 47.0, 8.0)])
    route_service.load_routes.return_value = [DestinationRouteGroup(office, [first, second])]
    assembler.assemble_geocoded_zones.side_effect = [[110], [110, 120]]
    picker.pick.side_effect = lambda candidates: candidates[0]
    calculator = NeededZonesCalculator(route_service, assembler, picker)

    result = calculator.calculate(person)

    assert result == NeededZones(person, [[110]])
    route_service.load_routes.assert_called_once_with(person)
    assert assembler.assemble_geocoded_zones.call_args_list == [call(first), call(second)]
    picker.pick.assert_called_once_with([
        ZonedRoute(first, [110]), ZonedRoute(second, [110, 120]),
    ])


def test_empty_destinations_return_no_zone_packages(
        calculator: NeededZonesCalculator, gateway: Mock, extractor: Mock) -> None:
    person = Person("Person", "Home", [])

    assert calculator.calculate(person) == NeededZones(person, [])
    gateway.get_possible_routes.assert_not_called()
    extractor.extract_zone.assert_not_called()


def test_missing_routes_raise_error_identifying_destination(
        calculator: NeededZonesCalculator, gateway: Mock, extractor: Mock) -> None:
    gateway.get_possible_routes.return_value = []

    with pytest.raises(ValueError, match="Office"):
        calculator.calculate(Person("Person", "Home", ["Office"]))

    extractor.extract_zone.assert_not_called()


def test_route_loading_and_zone_assembly_errors_propagate(
        calculator: NeededZonesCalculator,
        gateway: Mock,
        home: AddressLocation,
        office: AddressLocation) -> None:
    person = Person("Person", "Home", ["Office"])
    gateway_error = RouteGatewayError("Route lookup failed")
    gateway.get_possible_routes.side_effect = gateway_error
    with pytest.raises(RouteGatewayError) as caught:
        calculator.calculate(person)
    assert caught.value is gateway_error

    gateway.get_possible_routes.side_effect = None
    gateway.get_possible_routes.return_value = [GeocodedRoute(home, office, [])]
    with pytest.raises(ZoneAssemblyError):
        calculator.calculate(person)


def test_address_processing_error_propagates_without_route_lookup(
        calculator: NeededZonesCalculator,
        address_processor: Mock,
        gateway: Mock) -> None:
    error = AddressNotFoundError("Address lookup failed")
    address_processor.process_person.side_effect = error

    with pytest.raises(AddressNotFoundError) as caught:
        calculator.calculate(Person("Person", "Home", ["Office"]))

    assert caught.value is error
    gateway.get_possible_routes.assert_not_called()


def test_selected_zones_can_be_saved_by_result_gateway(
        calculator: NeededZonesCalculator,
        gateway: Mock,
        extractor: Mock,
        home: AddressLocation,
        office: AddressLocation,
        tmp_path: Path) -> None:
    person = Person("Person", "Home", ["Office"])
    station = Station("Stop", 47.0, 8.0)
    gateway.get_possible_routes.return_value = [
        GeocodedRoute(home, office, [station])
    ]
    extractor.extract_zone.return_value = [110, 120]

    path = tmp_path / "output.xlsx"
    ExcelResultGateway(ExcelOutputWriter(str(path))).save_result([
        calculator.calculate(person),
    ])
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(workbook["Auswertung"].iter_rows(values_only=True))
    finally:
        workbook.close()
    assert rows[1] == ("Person", "Home", "Office", "110, 120")
