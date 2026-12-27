from collections.abc import Iterator
from unittest.mock import Mock, patch

import pytest
import requests

from api_opendata.opendata_route_gateway import OpendataRouteGateway
from domain.address_location import AddressLocation
from transport_route.route_load.route import GeocodedRoute, Station
from transport_route.route_load.route_gateway import RouteGatewayError


def connection(stops):
    endpoint = {"station": {"name": "Endpoint"}}
    return {
        "from": endpoint,
        "to": endpoint,
        "sections": [{"journey": {"passList": stops}}],
    }


@pytest.fixture
def gateway() -> Iterator[OpendataRouteGateway]:
    gateway = OpendataRouteGateway()
    yield gateway
    gateway.session.close()


@pytest.fixture
def start() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def destination() -> AddressLocation:
    return AddressLocation("Work", 47.1, 8.1)


@pytest.fixture
def response() -> Mock:
    return Mock()


@pytest.fixture
def get(gateway: OpendataRouteGateway, response: Mock) -> Iterator[Mock]:
    with patch.object(gateway.session, "get", return_value=response) as get:
        yield get


def test_requests_ten_routes_and_parses_zero_coordinate(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock) -> None:
    stop = {"station": {"name": "Stop", "coordinate": {"x": 0, "y": 8.5}}}
    result = connection([stop])
    result["sections"].insert(0, {"journey": None})
    response.json.return_value = {"connections": [result]}

    routes = gateway.get_possible_routes(start, destination)

    get.assert_called_once_with(
        gateway.BASE_URL,
        params={"from": "47.0,8.0", "to": "47.1,8.1", "limit": 10},
        timeout=15,
    )
    response.raise_for_status.assert_called_once_with()
    assert routes[0].stations[0].name == "Stop"
    assert routes[0].stations[0].latitude == 0.0
    assert routes[0].stations[0].longitude == 8.5


@pytest.mark.parametrize("error", [
    pytest.param(requests.HTTPError("HTTP failure"), id="http-error"),
    pytest.param(requests.Timeout("timeout"), id="timeout"),
    pytest.param(requests.ConnectionError("connection failure"), id="connection-error"),
])
def test_request_failures_are_translated_and_chained(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock,
        error: Exception) -> None:
    if isinstance(error, requests.HTTPError):
        response.raise_for_status.side_effect = error
    else:
        get.side_effect = error

    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert caught.value.__cause__ is error


@pytest.mark.parametrize("station", [
    pytest.param(None, id="missing-station"),
    pytest.param({"name": "Stop"}, id="missing-coordinate"),
    pytest.param({"name": "Stop", "coordinate": None}, id="null-coordinate"),
    pytest.param({"name": "Stop", "coordinate": {"x": None, "y": 8.5}}, id="missing-latitude"),
    pytest.param({"name": "Stop", "coordinate": {"x": 47.0, "y": None}}, id="missing-longitude"),
])
def test_missing_station_or_coordinates_fail_instead_of_skipping(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock,
        station) -> None:
    valid_stop = {"station": {"name": "Valid", "coordinate": {"x": 47.0, "y": 8.5}}}
    response.json.return_value = {
        "connections": [connection([valid_stop, {"station": station}])]
    }

    with pytest.raises(RouteGatewayError):
        gateway.get_possible_routes(start, destination)


def test_invalid_json_and_missing_pass_list_fail(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock) -> None:
    response.json.side_effect = ValueError("invalid JSON")
    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert isinstance(caught.value.__cause__, ValueError)

    response.json.side_effect = None
    result = connection([])
    result["sections"][0]["journey"].pop("passList")
    response.json.return_value = {"connections": [result]}
    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert isinstance(caught.value.__cause__, KeyError)


@pytest.mark.parametrize("endpoint", ["from", "to"])
def test_missing_endpoint_fails(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock,
        endpoint: str) -> None:
    result = connection([])
    del result[endpoint]
    response.json.return_value = {"connections": [result]}

    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert isinstance(caught.value.__cause__, KeyError)


@pytest.mark.parametrize("endpoint, station, cause", [
    pytest.param("from", {}, KeyError, id="from-missing-station"),
    pytest.param("from", None, TypeError, id="from-null-station"),
    pytest.param("to", {}, KeyError, id="to-missing-station"),
    pytest.param("to", None, TypeError, id="to-null-station"),
])
def test_invalid_endpoint_station_fails(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock,
        endpoint: str,
        station,
        cause: type[Exception]) -> None:
    result = connection([])
    result[endpoint] = {"station": station}
    response.json.return_value = {"connections": [result]}

    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert isinstance(caught.value.__cause__, cause)


def test_geo_routes_use_coordinates_and_keep_requested_addresses(
        gateway: OpendataRouteGateway, response: Mock, get: Mock) -> None:
    start = AddressLocation("Home", 0.0, 8.5)
    destination = AddressLocation("Work", 47.2, 8.6)
    stop = {"station": {"name": "Stop", "coordinate": {"x": 47.0, "y": 8.5}}}
    response.json.return_value = {"connections": [connection([stop]), connection([])]}

    routes = gateway.get_possible_routes(start, destination)

    get.assert_called_once_with(
        gateway.BASE_URL,
        params={"from": "0.0,8.5", "to": "47.2,8.6", "limit": 10},
        timeout=15,
    )
    assert routes == [
        GeocodedRoute(start, destination, [Station("Stop", 47.0, 8.5)]),
        GeocodedRoute(start, destination, []),
    ]
    assert routes[0].start is start
    assert routes[0].end is destination


def test_geo_routes_propagate_empty_results_and_gateway_errors(
        gateway: OpendataRouteGateway,
        start: AddressLocation,
        destination: AddressLocation,
        response: Mock,
        get: Mock) -> None:
    response.json.return_value = {"connections": []}
    assert gateway.get_possible_routes(start, destination) == []

    error = requests.Timeout("timeout")
    get.side_effect = error
    with pytest.raises(RouteGatewayError) as caught:
        gateway.get_possible_routes(start, destination)
    assert caught.value.__cause__ is error

    get.side_effect = None
    response.json.return_value = {"connections": [connection([{"station": None}])]}
    with pytest.raises(RouteGatewayError):
        gateway.get_possible_routes(start, destination)
