import io
import json
import zipfile
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from records.import_format import (
    MAX_IMPORT_BYTES,
    MAX_IMPORT_ROWS,
    parse_import_cell,
    parse_import_mapping,
    parse_import_table,
)

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "import-format.v1.json"
TITLE_ID = "11111111-1111-4111-8111-111111111111"
AMOUNT_ID = "22222222-2222-4222-8222-222222222222"
STATUS_ID = "33333333-3333-4333-8333-333333333333"
OPTION_ID = "44444444-4444-4444-8444-444444444444"
WHEN_ID = "55555555-5555-4555-8555-555555555555"


def _fields() -> list[dict[str, object]]:
    return [
        {"id": TITLE_ID, "fieldType": "text", "options": []},
        {
            "id": AMOUNT_ID,
            "fieldType": "currency",
            "configuration": {"precision": 18, "scale": 2, "currency": "INR"},
            "options": [],
        },
        {
            "id": STATUS_ID,
            "fieldType": "dropdown",
            "options": [{"id": OPTION_ID, "label": "Open", "status": "active"}],
        },
        {"id": WHEN_ID, "fieldType": "datetime", "options": []},
    ]


def _xlsx_bytes(rows: list[list[str]], *, formula: bool = False, macro: bool = False) -> bytes:
    def cell(ref: str, value: str) -> str:
        formula_xml = "<f>1+1</f>" if formula and ref == "A2" else ""
        return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is>{formula_xml}</c>'

    sheet_rows = []
    for row_index, row in enumerate(rows, start=1):
        cells = []
        for col_index, value in enumerate(row):
            ref = f"{chr(65 + col_index)}{row_index}"
            cells.append(cell(ref, value))
        sheet_rows.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(sheet_rows)}</sheetData></worksheet>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        archive.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            'Target="worksheets/sheet1.xml"/>'
            "</Relationships>",
        )
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
        if macro:
            archive.writestr("xl/vbaProject.bin", b"macro")
    return buffer.getvalue()


class ImportFormatFixtureTests(SimpleTestCase):
    def test_shared_fixture_limits(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(fixture["formats"], ["csv", "xlsx"])
        self.assertEqual(fixture["limits"]["maxBytes"], MAX_IMPORT_BYTES)
        self.assertEqual(fixture["limits"]["maxRows"], MAX_IMPORT_ROWS)
        self.assertEqual(fixture["emptyCell"], "missing")


class ImportFormatParserTests(SimpleTestCase):
    def test_csv_utf8_sig_headers_and_rows(self) -> None:
        table = parse_import_table(
            "requests.csv",
            "\ufeffTitle,Amount\nPaper,12.50\n".encode("utf-8"),
        )
        self.assertEqual(table["format"], "csv")
        self.assertEqual(table["headers"], ["Title", "Amount"])
        self.assertEqual(table["rows"], [["Paper", "12.50"]])

    def test_xlsx_reads_first_sheet(self) -> None:
        table = parse_import_table(
            "requests.xlsx",
            _xlsx_bytes([["Title", "Amount"], ["Paper", "12.50"]]),
        )
        self.assertEqual(table["format"], "xlsx")
        self.assertEqual(table["rows"], [["Paper", "12.50"]])

    def test_rejects_unsupported_legacy_and_macro_workbooks(self) -> None:
        with self.assertRaises(ValidationError):
            parse_import_table("requests.xls", b"not-a-csv")
        with self.assertRaises(ValidationError):
            parse_import_table("requests.xlsm", _xlsx_bytes([["Title"], ["Paper"]]))
        with self.assertRaises(ValidationError):
            parse_import_table(
                "requests.xlsx",
                _xlsx_bytes([["Title"], ["Paper"]], macro=True),
            )
        with self.assertRaises(ValidationError):
            parse_import_table(
                "requests.xlsx",
                _xlsx_bytes([["Title"], ["Paper"]], formula=True),
            )

    def test_rejects_non_utf8_csv_oversize_and_row_overflow(self) -> None:
        with self.assertRaises(ValidationError):
            parse_import_table("requests.csv", "Title\nCafé".encode("latin-1"))
        with self.assertRaises(ValidationError):
            parse_import_table("requests.csv", b"a" * (MAX_IMPORT_BYTES + 1))
        overflow = "Title\n" + "\n".join(f"Row {index}" for index in range(MAX_IMPORT_ROWS + 1))
        with self.assertRaises(ValidationError):
            parse_import_table("requests.csv", overflow.encode("utf-8"))

    def test_mapping_and_typed_cells(self) -> None:
        mapping = parse_import_mapping(
            {
                "formatVersion": 1,
                "columns": [
                    {"header": "Title", "fieldId": TITLE_ID},
                    {"header": "Amount", "fieldId": AMOUNT_ID},
                    {"header": "Status", "fieldId": STATUS_ID},
                    {"header": "Needed", "fieldId": WHEN_ID},
                ],
            },
            headers=["Title", "Amount", "Status", "Needed"],
            fields=_fields(),
        )
        self.assertEqual(
            [item["fieldId"] for item in mapping],
            [TITLE_ID, AMOUNT_ID, STATUS_ID, WHEN_ID],
        )
        fields = {field["id"]: field for field in _fields()}
        self.assertEqual(
            parse_import_cell(fields[TITLE_ID], " Paper ", timezone_name="Asia/Kolkata"),
            "Paper",
        )
        self.assertEqual(
            parse_import_cell(fields[AMOUNT_ID], "12.5", timezone_name="Asia/Kolkata"),
            "12.50",
        )
        self.assertEqual(
            parse_import_cell(fields[STATUS_ID], "Open", timezone_name="Asia/Kolkata"),
            OPTION_ID,
        )
        self.assertEqual(
            parse_import_cell(
                fields[WHEN_ID],
                "2026-01-15T09:00:00",
                timezone_name="Asia/Kolkata",
            ),
            "2026-01-15T03:30:00Z",
        )
        self.assertIsNone(parse_import_cell(fields[TITLE_ID], "", timezone_name="UTC"))
        with self.assertRaises(ValidationError):
            parse_import_cell(fields[AMOUNT_ID], "12.555", timezone_name="UTC")
        with self.assertRaises(ValidationError):
            parse_import_mapping(
                {
                    "formatVersion": 1,
                    "columns": [{"header": "Title", "fieldId": TITLE_ID}],
                },
                headers=["Title", "Amount"],
                fields=_fields(),
            )
