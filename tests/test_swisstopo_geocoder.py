from collections.abc import Iterator
from unittest.mock import Mock, patch

import pytest
import requests

from address_processing.geocoder import AddressNotFoundError, Geocoder
from api_geoadmin.swisstopo_address_adapter import SwisstopoAddressAdapter
from api_geoadmin.swisstopo_geocoder import SwisstopoGeocoder
from domain.address_location import AddressLocation


@pytest.fixture
def adapter() -> Iterator[SwisstopoAddressAdapter]:
    adapter = SwisstopoAddressAdapter()
    yield adapter
    adapter.session.close()


@pytest.fixture
def geocoder(adapter: SwisstopoAddressAdapter) -> Geocoder:
    return SwisstopoGeocoder(adapter)


@pytest.fixture
def response() -> Mock:
    return Mock()


@pytest.fixture
def get(adapter: SwisstopoAddressAdapter, response: Mock) -> Iterator[Mock]:
    with patch.object(adapter.session, "get", return_value=response) as get:
        yield get


def test_returns_all_candidates_in_order(
        geocoder: Geocoder, response: Mock, get: Mock) -> None:
    response.json.return_value = {"results": [
        {"attrs": {
            "origin": "address", "lat": 47.1, "lon": 8.1,
            "label": "<b>Main</b> 1",
        }},
        {"attrs": {
            "origin": "address", "lat": 47.2, "lon": 8.2,
            "label": "<b>Main</b> 2",
        }},
    ]}

    assert geocoder.search("Main") == [
        AddressLocation("Main 1", 47.1, 8.1),
        AddressLocation("Main 2", 47.2, 8.2),
    ]
    assert get.call_args.kwargs["params"]["searchText"] == "Main"


def test_no_candidates_raises_address_not_found(
        geocoder: Geocoder, response: Mock, get: Mock) -> None:
    response.json.return_value = {"results": []}

    with pytest.raises(AddressNotFoundError):
        geocoder.search("Unknown")


def test_adapter_failures_propagate(geocoder: Geocoder, get: Mock) -> None:
    error = requests.Timeout("timeout")
    get.side_effect = error

    with pytest.raises(requests.Timeout) as caught:
        geocoder.search("Main")
    assert caught.value is error
