from django.test import SimpleTestCase

from files.disposition import (
    content_disposition_attachment,
    safe_download_content_type,
    safe_download_filename,
)


class DownloadDispositionUnitTests(SimpleTestCase):
    def test_only_allowlisted_content_types_are_served(self) -> None:
        self.assertEqual(safe_download_content_type("application/pdf"), "application/pdf")
        self.assertEqual(safe_download_content_type("image/png"), "image/png")
        self.assertEqual(safe_download_content_type("image/jpeg"), "image/jpeg")
        self.assertEqual(safe_download_content_type("text/html"), "application/octet-stream")
        self.assertEqual(
            safe_download_content_type("application/javascript"),
            "application/octet-stream",
        )

    def test_filenames_cannot_break_content_disposition(self) -> None:
        self.assertEqual(
            safe_download_filename('invoice".pdf\r\nX-Injected: 1', fallback="file"),
            "invoice.pdfX-Injected: 1",
        )
        self.assertEqual(safe_download_filename("../etc/passwd", fallback="file"), "passwd")
        self.assertEqual(
            content_disposition_attachment("photo.png", fallback="file"),
            'attachment; filename="photo.png"',
        )
