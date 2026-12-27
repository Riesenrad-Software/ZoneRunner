from pathlib import Path
from unittest.mock import Mock, call, create_autospec

import pytest
from openpyxl import load_workbook

from address_processing.address_decider import AddressDecider
from address_processing.address_processor import AddressProcessor
from address_processing.geocoder import Geocoder
from domain.address_location import AddressLocation
from domain.person import Person
from excel_io.excel_output_writer import ExcelOutputWriter
from excel_io.excel_result_gateway import ExcelResultGateway
from services.input_reader import InputReader
from services.needed_zones import NeededZones
from services.needed_zones_calculator import NeededZonesCalculator
from services.needes_zones_workfloy import NeededZonesWorkflow
from services.person_route_service import PersonRouteService
from services.result_gateway import ResultGateway
from transport_route.route_deciding.route_picker_expensive import MostExpensiveRoutePicker
from transport_route.route_load.route import GeocodedRoute, Station
from transport_route.route_load.route_gateway import RouteGateway
from transport_route.route_load.route_loader import RouteLoader
from zone_extraction.zone_assembler import ZoneAssembler
from zone_extraction.zone_extractor import ZoneExtractor


@pytest.fixture
def reader() -> Mock:
    return create_autospec(InputReader, instance=True)


@pytest.fixture
def gateway() -> Mock:
    return create_autospec(ResultGateway, instance=True)


@pytest.fixture
def calculator() -> Mock:
    return create_autospec(NeededZonesCalculator, instance=True)


@pytest.fixture
def workflow(reader: Mock, gateway: Mock, calculator: Mock) -> NeededZonesWorkflow:
    return NeededZonesWorkflow(reader, gateway, calculator)


def test_reads_calculates_in_order_and_saves_once(
        workflow: NeededZonesWorkflow,
        reader: Mock,
        gateway: Mock,
        calculator: Mock) -> None:
    people = [Person("Alice", "A", ["X"]), Person("Bob", "B", ["Y"])]
    results = [NeededZones(people[0], [[110]]), NeededZones(people[1], [[120]])]
    reader.read_input.return_value = people
    calculator.calculate.side_effect = results

    assert workflow.run() is None

    reader.read_input.assert_called_once_with()
    assert calculator.calculate.call_args_list == [call(people[0]), call(people[1])]
    gateway.save_result.assert_called_once_with(results)


def test_empty_input_is_passed_to_the_result_gateway(
        workflow: NeededZonesWorkflow, reader: Mock, gateway: Mock, calculator: Mock) -> None:
    reader.read_input.return_value = []

    workflow.run()

    calculator.calculate.assert_not_called()
    gateway.save_result.assert_called_once_with([])


def test_reader_failure_propagates_without_calculating_or_saving(
        workflow: NeededZonesWorkflow, reader: Mock, gateway: Mock, calculator: Mock) -> None:
    error = ValueError("Invalid input")
    reader.read_input.side_effect = error

    with pytest.raises(ValueError) as caught:
        workflow.run()

    assert caught.value is error
    calculator.calculate.assert_not_called()
    gateway.save_result.assert_not_called()


def test_calculation_failure_propagates_without_saving_partial_results(
        workflow: NeededZonesWorkflow,
        reader: Mock,
        gateway: Mock,
        calculator: Mock) -> None:
    people = [Person("Alice", "A", ["X"]), Person("Bob", "B", ["Y"])]
    reader.read_input.return_value = people
    error = ValueError("No routes")
    calculator.calculate.side_effect = [NeededZones(people[0], [[110]]), error]

    with pytest.raises(ValueError) as caught:
        workflow.run()

    assert caught.value is error
    gateway.save_result.assert_not_called()


def test_result_gateway_failure_propagates(
        workflow: NeededZonesWorkflow, reader: Mock, gateway: Mock) -> None:
    reader.read_input.return_value = []
    error = OSError("Cannot save")
    gateway.save_result.side_effect = error

    with pytest.raises(OSError) as caught:
        workflow.run()

    assert caught.value is error


def test_calculated_results_are_saved_to_an_excel_workbook(
        reader: Mock, tmp_path: Path) -> None:
    person = Person("Alice", "Home", ["Office"])
    reader.read_input.return_value = [person]
    route_gateway = create_autospec(RouteGateway, instance=True)
    extractor = create_autospec(ZoneExtractor, instance=True)
    geocoder = create_autospec(Geocoder, instance=True)
    decider = create_autospec(AddressDecider, instance=True)
    home = AddressLocation("Home", 47.0, 8.0)
    office = AddressLocation("Office", 47.1, 8.1)
    alternative = AddressLocation("Alternative home", 47.3, 8.3)
    geocoder.search.side_effect = [[alternative, home], [office]]
    decider.decide.return_value = home
    address_processor = AddressProcessor(geocoder, decider)
    route_gateway.get_possible_routes.return_value = [
        GeocodedRoute(home, office, [Station("Stop", 47.0, 8.0)]),
    ]
    extractor.extract_zone.return_value = [110, 120]
    calculator_instance = NeededZonesCalculator(
        PersonRouteService(address_processor, RouteLoader(route_gateway)),
        ZoneAssembler(extractor),
        MostExpensiveRoutePicker(),
    )

    path = tmp_path / "output.xlsx"
    result_gateway = ExcelResultGateway(ExcelOutputWriter(str(path)))
    NeededZonesWorkflow(reader, result_gateway, calculator_instance).run()
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(workbook["Auswertung"].iter_rows(values_only=True))
    finally:
        workbook.close()
    assert rows[1] == ("Alice", "Home", "Office", "110, 120")
    decider.decide.assert_called_once_with("Alice", "Home", [alternative, home])
    route_gateway.get_possible_routes.assert_called_once_with(home, office)
