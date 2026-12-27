from pathlib import Path

import pytest
from openpyxl import load_workbook

from domain.person import Person
from excel_io.excel_output_writer import ExcelOutputWriter
from excel_io.excel_result_gateway import ExcelResultGateway
from services.needed_zones import NeededZones
from services.result_gateway import ResultGateway


def read_rows(path: Path) -> list[tuple]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        return list(workbook["Auswertung"].iter_rows(values_only=True))
    finally:
        workbook.close()


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "output.xlsx"


@pytest.fixture
def writer(path: Path) -> ExcelOutputWriter:
    return ExcelOutputWriter(str(path))


def test_writes_aligned_destination_and_zone_columns_for_all_people(
        writer: ExcelOutputWriter, path: Path) -> None:
    results = [
        NeededZones(
            Person("Alice", "Home", ["A", "B", "A", "D"]),
            [[110, 120], [130], [], [140, 150]],
        ),
        NeededZones(Person("Bob", "Other", ["C"]), [[160, 170]]),
    ]

    writer.save_to_file(results)

    workbook = load_workbook(path, data_only=True)
    try:
        assert workbook.sheetnames == ["Auswertung"]
        sheet = workbook["Auswertung"]
        assert sheet.freeze_panes == "A2"
        assert sheet.column_dimensions["A"].width == 22
        assert sheet.column_dimensions["F"].width == 32
        assert sheet.column_dimensions["G"].width == 23
        rows = list(sheet.iter_rows(values_only=True))
    finally:
        workbook.close()
    assert rows == [
        ("Name", "Adresse", "Zielort 1", "Zielort 2", "Zielort 3", "Zielort 4",
         "Zonen 1", "Zonen 2", "Zonen 3", "Zonen 4"),
        ("Alice", "Home", "A", "B", "A", "D", "110, 120", "130", None, "140, 150"),
        ("Bob", "Other", "C", None, None, None, "160, 170", None, None, None),
    ]


def test_treats_person_text_as_literal_not_excel_formula(
        writer: ExcelOutputWriter, path: Path) -> None:
    result = NeededZones(Person("=1+1", "Home", ["=2+2"]), [[110]])

    writer.save_to_file([result])

    workbook = load_workbook(path, read_only=True, data_only=False)
    try:
        sheet = workbook["Auswertung"]
        assert sheet["A2"].value == "=1+1"
        assert sheet["A2"].data_type == "s"
        assert sheet["C2"].value == "=2+2"
        assert sheet["C2"].data_type == "s"
    finally:
        workbook.close()


def test_empty_batch_has_name_and_address_headers(
        writer: ExcelOutputWriter, path: Path) -> None:
    writer.save_to_file([])

    assert read_rows(path) == [("Name", "Adresse")]


def test_does_not_overwrite_existing_file(
        writer: ExcelOutputWriter, path: Path) -> None:
    path.write_bytes(b"existing")

    with pytest.raises(FileExistsError):
        writer.save_to_file([])

    assert path.read_bytes() == b"existing"


def test_rejects_mismatched_destination_and_zone_counts(
        writer: ExcelOutputWriter, path: Path) -> None:
    result = NeededZones(Person("Alice", "Home", ["A"]), [[110]])
    result.zone_packages.clear()

    with pytest.raises(ValueError, match="number of destinations"):
        writer.save_to_file([result])

    assert not path.exists()


def test_rejects_more_destination_columns_than_excel_supports(
        writer: ExcelOutputWriter, path: Path) -> None:
    destinations = ["A"] * 8192
    result = NeededZones(Person("Alice", "Home", destinations), [[] for _ in destinations])

    with pytest.raises(ValueError, match="Excel.*column"):
        writer.save_to_file([result])

    assert not path.exists()


def test_gateway_saves_results_with_the_supplied_writer_and_propagates_errors(
        tmp_path: Path) -> None:
    path = tmp_path / "output.xlsx"
    gateway = ExcelResultGateway(ExcelOutputWriter(str(path)))
    results = [
        NeededZones(Person("Alice", "Home", ["A", "B"]), [[110], [120, 130]]),
        NeededZones(Person("Bob", "Other", ["C"]), [[140]]),
    ]

    assert isinstance(gateway, ResultGateway)
    gateway.save_result(results)

    assert read_rows(path) == [
        ("Name", "Adresse", "Zielort 1", "Zielort 2", "Zonen 1", "Zonen 2"),
        ("Alice", "Home", "A", "B", "110", "120, 130"),
        ("Bob", "Other", "C", None, "140", None),
    ]

    with pytest.raises(FileExistsError):
        gateway.save_result(results)
