"""Narrowly scoped cleanup for Phase 2 Step 2 CISA KEV test fixture rows.

Deletes ONLY the three fictional CVEs (CVE-2099-9001..9003) and their
associated fixture provenance references when every ownership marker matches.

Safety contract:
- Default invocation is a dry-run summary with zero deletions.
- Deletion requires the explicit `--confirm` flag.
- If ownership cannot be established for ANY candidate, nothing is deleted and
  the command exits with an error.
- Never deletes real CISA records, Indicators, Evidence, Actors, Cases,
  Reports, FeedSource definitions, or FeedSyncRun history.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from apps.common import DataClassification
from apps.feeds.connectors.cisa_kev import (
    FIXTURE_CATALOG_URL,
    FIXTURE_SOURCE_NAME,
)
from apps.feeds.models import (
    ExternalIndicatorRef,
    ExternalIndicatorType,
    Vulnerability,
    normalize_cve_id,
)

FIXTURE_CVES = frozenset({"CVE-2099-9001", "CVE-2099-9002", "CVE-2099-9003"})
FIXTURE_URL_PREFIX = FIXTURE_CATALOG_URL + "/"
CISA_KEV_SLUG = "cisa-kev"


class Command(BaseCommand):
    help = (
        "Dry-run or explicitly confirm cleanup of the three Step 2 fictional "
        "CISA KEV fixture Vulnerabilities and their provenance refs."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Actually delete the verified fixture rows (default: dry run only).",
        )

    def handle(self, *args, **options):
        selected_vulns = []
        selected_refs = []
        ambiguous = []

        candidates = Vulnerability.objects.filter(cve_id__in=FIXTURE_CVES).order_by("cve_id")
        for vuln in candidates:
            reasons = []
            try:
                normalized = normalize_cve_id(vuln.cve_id)
            except Exception:
                normalized = ""
            if normalized not in FIXTURE_CVES:
                reasons.append("CVE ID outside the exact fixture list")
            if vuln.data_classification != DataClassification.SIMULATED:
                reasons.append("data_classification is not simulated")
            if vuln.source != FIXTURE_SOURCE_NAME:
                reasons.append("source is not the Step 2 fixture source name")
            if not (vuln.source_reference_url or "").startswith(FIXTURE_URL_PREFIX):
                reasons.append("source_reference_url is not the fixture URL")
            if not isinstance(vuln.raw_metadata, dict) or vuln.raw_metadata.get("fixture") is not True:
                reasons.append("raw_metadata does not assert fixture ownership")

            linked_refs = list(
                ExternalIndicatorRef.objects.filter(
                    Q(vulnerability=vuln)
                    | Q(external_id=vuln.cve_id, feed_source__slug=CISA_KEV_SLUG)
                ).order_by("pk")
            )
            for ref in linked_refs:
                if ref.feed_source.slug != CISA_KEV_SLUG:
                    reasons.append(f"ref {ref.pk} belongs to a different feed source")
                if ref.external_id != normalized:
                    reasons.append(f"ref {ref.pk} external_id mismatch")
                if ref.external_type != ExternalIndicatorType.CVE:
                    reasons.append(f"ref {ref.pk} external_type is not cve")
                if ref.indicator_id is not None:
                    reasons.append(f"ref {ref.pk} is linked to an Indicator")
                if ref.vulnerability_id != vuln.pk:
                    reasons.append(f"ref {ref.pk} is linked to a different Vulnerability")
                if not (ref.provenance_url or "").startswith(FIXTURE_URL_PREFIX):
                    reasons.append(f"ref {ref.pk} provenance_url is not the fixture URL")
                if not isinstance(ref.raw_metadata, dict) or ref.raw_metadata.get("fixture") is not True:
                    reasons.append(f"ref {ref.pk} raw_metadata does not assert fixture ownership")

            if reasons:
                ambiguous.append((vuln.cve_id, reasons))
                continue
            selected_vulns.append(vuln)
            selected_refs.extend(linked_refs)

        # Catch any provenance ref for the fixture CVE IDs that was not accounted for.
        selected_ref_ids = {ref.pk for ref in selected_refs}
        for ref in ExternalIndicatorRef.objects.filter(external_id__in=FIXTURE_CVES).order_by("pk"):
            if ref.pk not in selected_ref_ids:
                ambiguous.append(
                    (ref.external_id, [f"unassociated provenance ref {ref.pk} failed ownership checks"])
                )

        self.stdout.write("=== Step 2 CISA KEV fixture cleanup inspection ===")
        self.stdout.write(
            f"Selected fixture Vulnerabilities: {len(selected_vulns)} "
            f"({', '.join(v.cve_id for v in selected_vulns) or 'none'})"
        )
        for vuln in selected_vulns:
            self.stdout.write(
                f"  Vulnerability pk={vuln.pk} cve_id={vuln.cve_id} "
                f"source={vuln.source!r} classification={vuln.data_classification} "
                f"url={vuln.source_reference_url}"
            )
        self.stdout.write(f"Selected fixture provenance refs: {len(selected_refs)}")
        for ref in selected_refs:
            self.stdout.write(
                f"  ExternalIndicatorRef pk={ref.pk} feed_source={ref.feed_source.slug} "
                f"external_id={ref.external_id} vulnerability_id={ref.vulnerability_id} "
                f"indicator_id={ref.indicator_id} url={ref.provenance_url}"
            )

        if ambiguous:
            self.stdout.write(self.style.ERROR("Ambiguous ownership detected:"))
            for cve_id, reasons in ambiguous:
                self.stdout.write(f"  {cve_id}: {'; '.join(reasons)}")
            raise CommandError(
                "Ownership could not be established safely; deleting nothing. "
                "Review the rows manually and approve before any deletion."
            )

        if not options["confirm"]:
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN — no records deleted. Re-run with --confirm to delete only "
                    "the verified fixture records listed above."
                )
            )
            return

        with transaction.atomic():
            ref_count, _ = ExternalIndicatorRef.objects.filter(
                pk__in=[ref.pk for ref in selected_refs]
            ).delete()
            vuln_count, _ = Vulnerability.objects.filter(
                pk__in=[vuln.pk for vuln in selected_vulns]
            ).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Fixture cleanup complete: deleted {vuln_count} Vulnerability row(s) and "
                f"{ref_count} ExternalIndicatorRef row(s). FeedSyncRun history, Indicators, "
                "Evidence, Actors, Cases, Reports, and FeedSource definitions were untouched."
            )
        )
