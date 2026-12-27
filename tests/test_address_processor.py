from unittest.mock import Mock, call, create_autospec

import pytest

from address_processing.address_decider import AddressDecider, AddressSelectionCancelled
from address_processing.address_processor import AddressProcessor
from address_processing.geocoder import AddressNotFoundError, Geocoder
from domain.address_location import AddressLocation
from domain.person import Person
from domain.person_with_locations import PersonWithLocations


@pytest.fixture
def geocoder() -> Mock:
    return create_autospec(Geocoder, instance=True)


@pytest.fixture
def decider() -> Mock:
    return create_autospec(AddressDecider, instance=True)


@pytest.fixture
def processor(geocoder: Mock, decider: Mock) -> AddressProcessor:
    return AddressProcessor(geocoder, decider)


@pytest.fixture
def home() -> AddressLocation:
    return AddressLocation("Home", 47.0, 8.0)


@pytest.fixture
def first() -> AddressLocation:
    return AddressLocation("First", 47.1, 8.1)


@pytest.fixture
def second() -> AddressLocation:
    return AddressLocation("Second", 47.2, 8.2)


def test_processes_person_and_preserves_destination_order(
        processor: AddressProcessor,
        geocoder: Mock,
        decider: Mock,
        home: AddressLocation,
        first: AddressLocation,
        second: AddressLocation) -> None:
    geocoder.search.side_effect = [
        [home], [first, second], [first]
    ]
    decider.decide.return_value = second

    result = processor.process_person(Person("Name", "Home", ["Work", "School"]))

    assert result == PersonWithLocations("Name", home, [second, first])
    assert geocoder.search.call_args_list == [
        call("Home"), call("Work"), call("School")
    ]
    decider.decide.assert_called_once_with(
        "Name", "Work", [first, second]
    )


def test_missing_candidates_raise_address_not_found(
        processor: AddressProcessor,
        geocoder: Mock,
        decider: Mock) -> None:
    geocoder.search.return_value = []

    with pytest.raises(AddressNotFoundError, match="Unknown"):
        processor.process_address("Name", "Unknown")
    decider.decide.assert_not_called()


def test_geocoder_error_propagates(
        processor: AddressProcessor,
        geocoder: Mock,
        decider: Mock) -> None:
    error = AddressNotFoundError("No matching address")
    geocoder.search.side_effect = error

    with pytest.raises(AddressNotFoundError) as caught:
        processor.process_address("Name", "Unknown")
    assert caught.value is error
    decider.decide.assert_not_called()


def test_cancelled_selection_propagates(
        processor: AddressProcessor,
        geocoder: Mock,
        decider: Mock,
        first: AddressLocation,
        second: AddressLocation) -> None:
    geocoder.search.return_value = [first, second]
    decider.decide.side_effect = AddressSelectionCancelled("Selection cancelled")

    with pytest.raises(AddressSelectionCancelled):
        processor.process_person(Person("Name", "Home", []))


def _select_none(home: AddressLocation, candidates: list[AddressLocation]) -> None:
    return None


def _select_candidate_added_to_candidates(
        home: AddressLocation, candidates: list[AddressLocation]) -> AddressLocation:
    candidates.append(home)
    return home


@pytest.mark.parametrize("select", [
    pytest.param(_select_none, id="none"),
    pytest.param(_select_candidate_added_to_candidates, id="candidate_added_to_candidates"),
])
def test_rejects_selection_outside_original_candidates(
        processor: AddressProcessor,
        geocoder: Mock,
        decider: Mock,
        home: AddressLocation,
        first: AddressLocation,
        second: AddressLocation,
        select) -> None:
    geocoder.search.return_value = [first, second]
    decider.decide.side_effect = lambda person_name, address, candidates: select(home, candidates)

    with pytest.raises(ValueError, match="supplied candidates"):
        processor.process_address("Name", "Home")
