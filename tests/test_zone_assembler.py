from unittest.mock import Mock, call, create_autospec

import pytest

from domain.address_location import AddressLocation
from transport_route.route_load.route import GeocodedRoute, Station
from zone_extraction.zone_assembler import ZoneAssembler, ZoneAssemblyError
from zone_extraction.zone_extractor import ZoneExtractionError, ZoneExtractor


@pytest.fixture
def extractor() -> Mock:
    return create_autospec(ZoneExtractor, instance=True)


@pytest.fixture
def assembler(extractor: Mock) -> ZoneAssembler:
    return ZoneAssembler(extractor)


@pytest.fixture
def start() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def end() -> AddressLocation:
    return AddressLocation("Work", 47.4, 8.4)


@pytest.fixture
def stations() -> list[Station]:
    return [
        Station("A", 47.1, 8.1),
        Station("B", 47.2, 8.2),
        Station("C", 47.3, 8.3),
    ]


def test_rejects_route_without_stations(
        extractor: Mock, assembler: ZoneAssembler, start: AddressLocation, end: AddressLocation) -> None:
    empty_route = GeocodedRoute(start, end, [])

    with pytest.raises(ZoneAssemblyError):
        assembler.assemble_geocoded_zones(empty_route)

    extractor.extract_zone.assert_not_called()


def test_wraps_extraction_error_with_station_and_cause(
        extractor: Mock,
        assembler: ZoneAssembler,
        start: AddressLocation,
        end: AddressLocation) -> None:
    station = Station("B", 47.2, 8.2)
    error = ZoneExtractionError("No matching zone")
    extractor.extract_zone.side_effect = error

    route = GeocodedRoute(start, end, [station])
    with pytest.raises(ZoneAssemblyError) as caught:
        assembler.assemble_geocoded_zones(route)

    assert "B" in str(caught.value)
    assert caught.value.__cause__ is error


def test_does_not_hide_unexpected_errors(
        extractor: Mock,
        assembler: ZoneAssembler,
        start: AddressLocation,
        end: AddressLocation,
        stations: list[Station]) -> None:
    error = RuntimeError("Unexpected failure")
    extractor.extract_zone.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        assembler.assemble_geocoded_zones(GeocodedRoute(start, end, stations))

    assert caught.value is error


def test_extracts_unique_geocoded_route_zones_in_station_order(
        extractor: Mock,
        assembler: ZoneAssembler,
        start: AddressLocation,
        end: AddressLocation,
        stations: list[Station]) -> None:
    extractor.extract_zone.side_effect = [[110, 120], [120, 130], [110]]

    zones = assembler.assemble_geocoded_zones(GeocodedRoute(start, end, stations))

    assert zones == [110, 120, 130]
    assert extractor.extract_zone.call_args_list == [call(station) for station in stations]


def test_rejects_geocoded_route_without_stations(
        extractor: Mock, assembler: ZoneAssembler, start: AddressLocation, end: AddressLocation) -> None:
    with pytest.raises(ZoneAssemblyError):
        assembler.assemble_geocoded_zones(GeocodedRoute(start, end, []))

    extractor.extract_zone.assert_not_called()


def test_geocoded_route_wraps_extraction_error_with_station_and_cause(
        extractor: Mock,
        assembler: ZoneAssembler,
        start: AddressLocation,
        end: AddressLocation) -> None:
    station = Station("B", 47.2, 8.2)
    error = ZoneExtractionError("No matching zone")
    extractor.extract_zone.side_effect = error

    with pytest.raises(ZoneAssemblyError) as caught:
        assembler.assemble_geocoded_zones(GeocodedRoute(start, end, [station]))

    assert "B" in str(caught.value)
    assert caught.value.__cause__ is error
