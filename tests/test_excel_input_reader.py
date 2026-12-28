from pathlib import Path

import pytest
from openpyxl import Workbook

from excel_io.excel_input_reader import ExcelInputReader
from services.input_error import InputError, InputFileError


def test_reads_persons_from_the_configured_sheet(tmp_path: Path) -> None:
    path = tmp_path / "input.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Eingabe"
    sheet.append(["Name", "Adresse", "Zielort 1"])
    sheet.append(["Alice", "Home", "Zielort A"])
    workbook.save(path)
    workbook.close()

    persons = ExcelInputReader(str(path), "Eingabe").read_input()

    assert len(persons) == 1
    assert persons[0].name == "Alice"
    assert persons[0].address == "Home"
    assert persons[0].destinations == ["Zielort A"]


def test_reports_invalid_xls_file_as_input_file_error(tmp_path: Path) -> None:
    path = tmp_path / "old.xls"
    path.write_bytes(b"legacy excel content")

    with pytest.raises(InputFileError):
        ExcelInputReader(str(path), "Eingabe").read_input()


def test_reports_corrupt_xlsx_file_as_input_file_error(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.xlsx"
    path.write_bytes(b"not a zip archive")

    with pytest.raises(InputFileError):
        ExcelInputReader(str(path), "Eingabe").read_input()


def test_missing_sheet_is_an_input_error(tmp_path: Path) -> None:
    path = tmp_path / "input.xlsx"
    workbook = Workbook()
    workbook.save(path)
    workbook.close()

    with pytest.raises(InputFileError):
        ExcelInputReader(str(path), "Eingabe").read_input()

    assert issubclass(InputFileError, InputError)
