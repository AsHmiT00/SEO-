"""
Module: image_analyzer.py

Purpose:
Production-grade Image SEO analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from collections import Counter

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import IMAGE_RULES

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult


class ImageAnalyzer(BaseAnalyzer):

    analyzer_name = "Image Analyzer"

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        images = page.images or []

        metrics = self._collect_metrics(images)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, images: list) -> dict:

        metrics = {
            "image_count": len(images)
        }

        if not images:
            return metrics

        missing_alt = 0
        empty_alt = 0
        generic_alt = 0
        decorative = 0

        missing_width = 0
        missing_height = 0

        lazy_loaded = 0

        bad_filename = 0
        legacy_format = 0
        oversized = 0

        filenames = []
        alts = []
        broken = 0

        for image in images:

            alt_present = "alt" in image
            alt = (image.get("alt") or "").strip()
            filename = (image.get("filename") or "").lower()
            src = (image.get("src") or "").strip()

            filenames.append(filename)
            alts.append(alt)

            # ALT text
            if not alt_present:
                missing_alt += 1
            elif alt == "":
                decorative += 1
                empty_alt += 1
            elif alt.lower() in IMAGE_RULES["GENERIC_ALT"]:
                generic_alt += 1

            # Dimensions
            if image.get("width", "") == "":
                missing_width += 1

            if image.get("height", "") == "":
                missing_height += 1

            # Lazy loading
            if image.get("loading", "") == "lazy":
                lazy_loaded += 1

            # Filename quality
            if filename:

                extension = filename.rsplit(".", 1)[-1] if "." in filename else ""

                if extension in IMAGE_RULES["LEGACY_FORMATS"]:
                    legacy_format += 1

                if "_" in filename or len(filename) < IMAGE_RULES["MIN_FILENAME_LENGTH"]:
                    bad_filename += 1

            # Broken / missing source
            if not src:
                broken += 1

            # Oversized dimensions (unoptimized, hurts page weight/CWV)
            if self._is_oversized(image.get("width"), image.get("height")):
                oversized += 1

        duplicate_alt = 0

        counter = Counter(alts)

        for alt, count in counter.items():
            if alt.strip() and count > 1:
                duplicate_alt += count

        metrics.update({

            "missing_alt": missing_alt,
            "empty_alt": empty_alt,
            "generic_alt": generic_alt,
            "decorative_images": decorative,
            "duplicate_alt": duplicate_alt,

            "missing_width": missing_width,
            "missing_height": missing_height,

            "lazy_loaded": lazy_loaded,

            "bad_filename": bad_filename,
            "legacy_format": legacy_format,

            "oversized_images": oversized,

            "broken_images": broken

        })

        return metrics

    # --------------------------------------------------
    # Store Metrics
    # --------------------------------------------------

    def _store_metrics(self, metrics: dict):

        for key, value in metrics.items():
            self.add_detail(key, value)

    # --------------------------------------------------
    # Validation Pipeline
    # --------------------------------------------------

    def _run_validations(self, metrics: dict):

        if metrics["image_count"] == 0:

            self.penalize(
                code="IMAGE_NONE",
                issue="No images found.",
                recommendation="Consider adding relevant images to improve engagement.",
                penalty=IMAGE_RULES["PENALTIES"]["no_images"],
                evidence={}
            )

            return

        self._check_missing_alt(metrics)

        self._check_empty_alt(metrics)

        self._check_generic_alt(metrics)

        self._check_duplicate_alt(metrics)

        self._check_dimensions(metrics)

        self._check_filenames(metrics)

        self._check_legacy_format(metrics)

        self._check_lazy_loading(metrics)

        self._check_oversized_dimensions(metrics)

        self._check_broken_images(metrics)

    # --------------------------------------------------
    # Rules
    # --------------------------------------------------

    def _check_missing_alt(self, metrics):

        count = metrics["missing_alt"]

        if count == 0:
            return

        penalties = IMAGE_RULES["PENALTIES"]

        self.penalize(
            code="IMAGE_MISSING_ALT",
            issue=f"{count} image(s) missing ALT attribute.",
            recommendation="Every image should contain an ALT attribute.",
            penalty=min(penalties["missing_alt_cap"], count * penalties["missing_alt"]),
            evidence={"missing_alt": count}
        )

    def _check_empty_alt(self, metrics):

        count = metrics["empty_alt"]

        if count == 0:
            return

        penalties = IMAGE_RULES["PENALTIES"]

        self.penalize(
            code="IMAGE_EMPTY_ALT",
            issue=f"{count} image(s) have empty ALT text.",
            recommendation="Avoid empty ALT text unless the image is purely decorative.",
            penalty=min(penalties["empty_alt_cap"], count * penalties["empty_alt"]),
            evidence={"empty_alt": count}
        )

    def _check_generic_alt(self, metrics):

        count = metrics["generic_alt"]

        if count == 0:
            return

        penalties = IMAGE_RULES["PENALTIES"]

        self.penalize(
            code="IMAGE_GENERIC_ALT",
            issue=f"{count} image(s) use generic ALT text.",
            recommendation="Use descriptive, keyword-relevant ALT text.",
            penalty=min(penalties["generic_alt_cap"], count * penalties["generic_alt"]),
            evidence={"generic_alt": count}
        )

    def _check_duplicate_alt(self, metrics):

        if metrics["duplicate_alt"] == 0:
            return

        self.penalize(
            code="IMAGE_DUPLICATE_ALT",
            issue="Duplicate ALT text detected across multiple images.",
            recommendation="Use unique, descriptive ALT text for each image.",
            penalty=IMAGE_RULES["PENALTIES"]["duplicate_alt"],
            evidence={"duplicate_alt": metrics["duplicate_alt"]}
        )

    def _check_dimensions(self, metrics):

        penalties = IMAGE_RULES["PENALTIES"]

        if metrics["missing_width"] > 0:

            self.penalize(
                code="IMAGE_MISSING_WIDTH",
                issue="Some images lack a width attribute.",
                recommendation="Specify explicit image width to prevent layout shift.",
                penalty=penalties["missing_width"],
                evidence={"missing_width": metrics["missing_width"]}
            )

        if metrics["missing_height"] > 0:

            self.penalize(
                code="IMAGE_MISSING_HEIGHT",
                issue="Some images lack a height attribute.",
                recommendation="Specify explicit image height to prevent layout shift.",
                penalty=penalties["missing_height"],
                evidence={"missing_height": metrics["missing_height"]}
            )

    def _check_filenames(self, metrics):

        if metrics["bad_filename"] == 0:
            return

        self.penalize(
            code="IMAGE_BAD_FILENAME",
            issue="Poor image filenames detected.",
            recommendation="Use descriptive filenames separated with hyphens.",
            penalty=IMAGE_RULES["PENALTIES"]["bad_filename"],
            evidence={"bad_filename": metrics["bad_filename"]}
        )

    def _check_legacy_format(self, metrics):

        if metrics["legacy_format"] == 0:
            return

        self.penalize(
            code="IMAGE_LEGACY_FORMAT",
            issue="Some images use legacy formats instead of modern formats.",
            recommendation="Convert images to modern formats such as WebP or AVIF.",
            penalty=IMAGE_RULES["PENALTIES"]["legacy_format"],
            evidence={"legacy_format": metrics["legacy_format"]}
        )

    def _check_lazy_loading(self, metrics):

        if metrics["lazy_loaded"] > 0:
            return

        if metrics["image_count"] <= IMAGE_RULES["LAZY_LOAD_IMAGE_THRESHOLD"]:
            return

        self.penalize(
            code="IMAGE_NO_LAZY_LOADING",
            issue="Images are not lazy loaded.",
            recommendation="Enable native lazy loading (loading=\"lazy\") for below-the-fold images.",
            penalty=IMAGE_RULES["PENALTIES"]["no_lazy_loading"],
            evidence={"image_count": metrics["image_count"]}
        )

    def _is_oversized(self, width, height) -> bool:

        try:
            w = int(width) if width not in (None, "") else 0
            h = int(height) if height not in (None, "") else 0
        except (TypeError, ValueError):
            return False

        limit = IMAGE_RULES["MAX_REASONABLE_DIMENSION"]

        return w > limit or h > limit

    def _check_oversized_dimensions(self, metrics):

        count = metrics.get("oversized_images", 0)

        if count == 0:
            return

        self.penalize(
            code="IMAGE_OVERSIZED",
            issue=f"{count} image(s) have unusually large dimensions.",
            recommendation=(
                "Resize and compress large images to reduce page weight "
                "and improve Core Web Vitals."
            ),
            penalty=IMAGE_RULES["PENALTIES"]["oversized_dimension"],
            evidence={"oversized_images": count}
        )

    def _check_broken_images(self, metrics):

        count = metrics["broken_images"]

        if count == 0:
            return

        penalties = IMAGE_RULES["PENALTIES"]

        self.penalize(
            code="IMAGE_BROKEN",
            issue=f"{count} image(s) have a missing or empty source.",
            recommendation="Fix or remove images with broken/missing sources.",
            penalty=min(penalties["broken_image_cap"], count * penalties["broken_image"]),
            evidence={"broken_images": count}
        )
