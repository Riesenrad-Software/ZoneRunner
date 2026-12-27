from unittest.mock import Mock, create_autospec

import pytest

from gpkg_zone_extraction.gpkg_zone_adapter import GpkgZoneAdapter
from gpkg_zone_extraction.gpkg_zone_extractor import GpkgZoneExtractor
from transport_route.route_load.route import Station


@pytest.fixture
def adapter() -> Mock:
    return create_autospec(GpkgZoneAdapter, instance=True)


@pytest.fixture
def extractor(adapter: Mock) -> GpkgZoneExtractor:
    return GpkgZoneExtractor(adapter)


@pytest.fixture
def station() -> Station:
    return Station("Stop", latitude=47.1, longitude=8.2)


def test_passes_coordinates_and_returns_all_matching_zones(
        adapter: Mock, extractor: GpkgZoneExtractor, station: Station) -> None:
    adapter.get_zone.return_value = [110, 120]

    assert extractor.extract_zone(station) == [110, 120]
    adapter.get_zone.assert_called_once_with(latitude=47.1, longitude=8.2)
