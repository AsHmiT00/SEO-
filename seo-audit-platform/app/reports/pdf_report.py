"""
Module: pdf_report.py

Purpose:
Generate PDF reports using Playwright.
"""

from concurrent.futures import ThreadPoolExecutor

from pathlib import Path

from loguru import logger

from playwright.sync_api import sync_playwright


class PDFReportGenerator:

    def __init__(self):

        logger.info(
            "Initializing PDF Generator..."
        )

    # --------------------------------------------------

    def output_pdf(self, html_file: Path) -> Path:

        return html_file.with_suffix(".pdf")

    # --------------------------------------------------

    def _render_pdf(self, html_file: Path, pdf_path: Path) -> None:
        """
        Runs the actual (sync) Playwright work.

        This must run on a thread that has no asyncio event
        loop of its own -- Playwright's sync API raises if it
        detects a running loop on the current thread, which
        happens whenever generate() is called from code under
        asyncio.run()/an async caller.
        """

        with sync_playwright() as p:

            browser = p.chromium.launch()

            page = browser.new_page()

            page.goto(
                html_file.resolve().as_uri(),
                wait_until="networkidle"
            )

            page.pdf(

                path=str(pdf_path),

                format="A4",

                print_background=True,

                margin={

                    "top": "15mm",

                    "bottom": "15mm",

                    "left": "12mm",

                    "right": "12mm"

                }

            )

            browser.close()

    # --------------------------------------------------

    def generate(self, html_file: Path) -> Path:

        pdf_path = self.output_pdf(html_file)

        logger.info(
            "Generating PDF..."
        )

        # Run in a plain worker thread (no event loop) so this
        # is safe to call whether or not we're inside asyncio.run().
        with ThreadPoolExecutor(max_workers=1) as executor:

            future = executor.submit(
                self._render_pdf,
                html_file,
                pdf_path
            )

            future.result()

        logger.success(

            f"PDF generated: {pdf_path}"

        )

        return pdf_path