"""
Module: schema_analyzer.py

Purpose:
Production-grade JSON-LD / Structured Data analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import SCHEMA_RULES

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult


class SchemaAnalyzer(BaseAnalyzer):

    analyzer_name = "Schema Analyzer"

    REQUIRED_FIELDS = {

        "Organization": {"name", "url"},

        "Article": {"headline", "author"},

        "Product": {"name"},

        "FAQPage": {"mainEntity"},

        "BreadcrumbList": {"itemListElement"},

        "LocalBusiness": {"name", "address"}

    }

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        schemas = page.schemas or []

        metrics = self._collect_metrics(schemas)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, schemas: list) -> dict:

        metrics = {
            "schema_count": len(schemas)
        }

        if not schemas:

            metrics.update({
                "schema_types": [],
                "missing_recommended": list(SCHEMA_RULES["IMPORTANT_SCHEMAS"]),
                "invalid_schema": 0,
                "incomplete_schemas": [],
                "coverage": 0.0
            })

            return metrics

        schema_types = []
        invalid = 0
        incomplete = []

        for schema in schemas:

            items = schema if isinstance(schema, list) else [schema]

            for item in items:

                try:

                    schema_type = item.get("@type") if isinstance(item, dict) else None

                    if not schema_type:
                        invalid += 1
                        continue

                    schema_types.append(schema_type)

                    required = self.REQUIRED_FIELDS.get(schema_type)

                    if required:

                        missing_fields = required - set(item.keys())

                        if missing_fields:

                            incomplete.append({
                                "type": schema_type,
                                "missing_fields": list(missing_fields)
                            })

                except (AttributeError, TypeError):

                    invalid += 1

        missing_recommended = list(
            SCHEMA_RULES["IMPORTANT_SCHEMAS"].difference(set(schema_types))
        )

        coverage = round(
            len(
                SCHEMA_RULES["IMPORTANT_SCHEMAS"] & set(schema_types)
            ) / len(SCHEMA_RULES["IMPORTANT_SCHEMAS"]),
            2
        )

        metrics.update({
            "schema_types": schema_types,
            "missing_recommended": missing_recommended,
            "invalid_schema": invalid,
            "incomplete_schemas": incomplete,
            "coverage": coverage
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

        if metrics["schema_count"] == 0:

            self.penalize(
                code="SCHEMA_MISSING",
                issue="No structured data found.",
                recommendation="Add JSON-LD structured data (schema.org markup).",
                penalty=SCHEMA_RULES["PENALTIES"]["missing_schema"],
                evidence={}
            )

            return

        self._check_invalid(metrics)

        self._check_single_type(metrics)

        self._check_breadcrumb(metrics)

        self._check_organization(metrics)

        self._check_incomplete(metrics)

        self._check_coverage(metrics)

    # --------------------------------------------------
    # Rules
    # --------------------------------------------------

    def _check_invalid(self, metrics):

        if metrics["invalid_schema"] == 0:
            return

        self.penalize(
            code="SCHEMA_INVALID",
            issue="Invalid schema detected (missing or malformed @type).",
            recommendation="Validate JSON-LD using Google's Rich Results Test.",
            penalty=SCHEMA_RULES["PENALTIES"]["invalid_schema"],
            evidence={"invalid_schema": metrics["invalid_schema"]}
        )

    def _check_single_type(self, metrics):

        if len(metrics["schema_types"]) != 1:
            return

        self.penalize(
            code="SCHEMA_SINGLE_TYPE",
            issue="Only one schema type detected.",
            recommendation="Use multiple relevant schema types where applicable.",
            penalty=SCHEMA_RULES["PENALTIES"]["single_schema_type"],
            evidence={"schema_types": metrics["schema_types"]}
        )

    def _check_breadcrumb(self, metrics):

        if "BreadcrumbList" in metrics["schema_types"]:
            return

        self.penalize(
            code="SCHEMA_MISSING_BREADCRUMB",
            issue="Missing Breadcrumb schema.",
            recommendation="Add BreadcrumbList schema to improve SERP navigation display.",
            penalty=SCHEMA_RULES["PENALTIES"]["missing_breadcrumb"],
            evidence={}
        )

    def _check_organization(self, metrics):

        if "Organization" in metrics["schema_types"]:
            return

        self.penalize(
            code="SCHEMA_MISSING_ORGANIZATION",
            issue="Missing Organization schema.",
            recommendation="Add Organization schema to strengthen brand entity signals.",
            penalty=SCHEMA_RULES["PENALTIES"]["missing_organization"],
            evidence={}
        )

    def _check_incomplete(self, metrics):

        for item in metrics["incomplete_schemas"]:

            self.penalize(
                code="SCHEMA_INCOMPLETE",
                issue=(
                    f"{item['type']} schema is missing recommended "
                    f"fields: {', '.join(item['missing_fields'])}."
                ),
                recommendation=f"Add the missing fields to the {item['type']} schema.",
                penalty=SCHEMA_RULES["PENALTIES"]["invalid_schema"],
                evidence=item
            )

    def _check_coverage(self, metrics):

        if metrics["coverage"] >= 0.5:
            return

        self.penalize(
            code="SCHEMA_LOW_COVERAGE",
            issue="Structured data covers few of the recommended schema types.",
            recommendation="Expand structured data coverage across recommended schema types.",
            penalty=SCHEMA_RULES["PENALTIES"]["low_coverage"],
            evidence={"coverage": metrics["coverage"]}
        )
