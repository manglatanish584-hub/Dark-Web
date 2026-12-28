"""Seed a complete, consistent, entirely fictional/simulated demo dataset.

Idempotent: every record is created with get_or_create / existence guards and
no records are ever deleted. Running this command repeatedly never produces
duplicates and never modifies existing user accounts.

Safety contract:
- All records are explicitly marked [FICTIONAL DEMO SIMULATED DATA].
- Uses only RFC 2606 reserved domains and RFC 5737 TEST-NET IP ranges.
- Synthetic hashes only; no real malware, no private personal information.
- No external network access, no dark-web marketplace access, no attribution.
"""

from datetime import date, datetime, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.actors.models import ThreatActor
from apps.analysis.models import RiskAssessment, RiskEntityType
from apps.analysis.risk import compute_risk_assessment
from apps.cases.models import (
    CaseActivity,
    CaseActivityAction,
    CaseEvidence,
    CaseNote,
    CasePriority,
    CaseStatus,
    InvestigationCase,
)
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.notifications.models import NotificationSeverity, NotificationType
from apps.notifications.services import (
    notify_case_assigned,
    notify_risk_assessment,
    notify_users,
)
from apps.relationships.models import Relationship

NOTE = "[FICTIONAL DEMO SIMULATED DATA - NOT A REAL THREAT] "


class Command(BaseCommand):
    help = "Idempotently seed the full fictional demo dataset (actors, indicators, evidence, activities, relationships, cases, risk scores, notifications)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--no-risk",
            action="store_false",
            dest="risk",
            default=True,
            help="Skip calculating risk assessments for seeded records.",
        )

    def handle(self, *args, **options):
        stats = {}

        def tally(kind, created):
            new, existing = stats.get(kind, (0, 0))
            stats[kind] = (new + int(created), existing + int(not created))

        # Baseline fictional records (shared with load_fictional_samples).
        call_command("load_fictional_samples", verbosity=0)

        # 1) Additional fictional threat actors (total 5).
        actor_specs = [
            {
                "name": "Cobalt Finch (Fictional)",
                "aliases": "CF-DEMO, BlueFinch-SIM",
                "description": NOTE + "Fictional demo actor for recent simulated correlation exercises.",
                "confidence_level": "high",
            },
            {
                "name": "Obsidian Quill (Fictional)",
                "aliases": "OQ-DEMO",
                "description": NOTE + "Fictional demo actor for simulated phishing tabletop exercises.",
                "confidence_level": "medium",
            },
            {
                "name": "Amber Hollow (Fictional)",
                "aliases": "AH-DEMO",
                "description": NOTE + "Low-confidence placeholder profile with no correlated records (demonstrates missing-data warnings).",
                "confidence_level": "low",
            },
        ]
        actors = {a.name: a for a in ThreatActor.objects.all()}
        for spec in actor_specs:
            obj, created = ThreatActor.objects.get_or_create(
                name=spec["name"],
                defaults={k: v for k, v in spec.items() if k != "name"},
            )
            actors[obj.name] = obj
            tally("ThreatActor", created)

        # 2) Additional simulated indicators (total 8).
        indicator_specs = [
            {
                "indicator_type": "domain",
                "value": "cobalt-finch.example.net",
                "description": NOTE + "RFC 2606 reserved domain used in a fictional exercise.",
                "confidence_level": "high",
                "first_seen": date(2026, 11, 10),
                "last_seen": date(2026, 12, 12),
            },
            {
                "indicator_type": "ip",
                "value": "203.0.113.77",
                "description": NOTE + "RFC 5737 TEST-NET-3 documentation IP (not routable).",
                "confidence_level": "medium",
                "first_seen": date(2026, 11, 15),
                "last_seen": date(2026, 12, 10),
            },
            {
                "indicator_type": "url",
                "value": "https://drill.example.org/portal/login",
                "description": NOTE + "RFC 2606 reserved URL for a simulated phishing drill.",
                "confidence_level": "medium",
                "first_seen": date(2026, 11, 18),
                "last_seen": date(2026, 12, 8),
            },
            {
                "indicator_type": "file_hash",
                "value": "cafebabe" * 8,
                "description": NOTE + "Synthetic SHA-256-shaped hash; not a real file.",
                "confidence_level": "high",
                "first_seen": date(2026, 12, 1),
                "last_seen": date(2026, 12, 10),
            },
            {
                "indicator_type": "ip",
                "value": "203.0.113.99",
                "description": NOTE + "Low-confidence uncorrelated TEST-NET-3 address (demonstrates missing-data warnings).",
                "confidence_level": "low",
                "first_seen": date(2026, 1, 5),
                "last_seen": date(2026, 1, 6),
            },
        ]
        indicators = {i.value: i for i in Indicator.objects.all()}
        for spec in indicator_specs:
            obj, created = Indicator.objects.get_or_create(
                indicator_type=spec["indicator_type"],
                value=spec["value"],
                defaults={k: v for k, v in spec.items() if k not in ("indicator_type", "value")},
            )
            indicators[obj.value] = obj
            tally("Indicator", created)

        # 3) Additional simulated evidence records (total 6).
        collected_at = datetime(2026, 12, 12, 9, 30, tzinfo=dt_timezone.utc)
        evidence_specs = [
            ("Demo Evidence E - November Tabletop", collected_at),
            ("Demo Evidence F - December Correlation Drill", collected_at),
        ]
        evidence = {e.title: e for e in Evidence.objects.all()}
        for title, when in evidence_specs:
            obj, created = Evidence.objects.get_or_create(
                title=title,
                defaults={
                    "source_name": "Simulated Dataset (Fictional)",
                    "source_url": "",
                    "description": NOTE + "Generated locally for the demo; no external source.",
                    "collected_at": when,
                    "data_classification": "simulated",
                },
            )
            evidence[obj.title] = obj
            tally("Evidence", created)

        # 4) Additional activities so the timeline and trend cover recent months.
        activity_specs = [
            {
                "title": "Simulated November Phishing Tabletop",
                "activity_type": "observation",
                "event_date": date(2026, 11, 18),
                "description": NOTE + "Fictional tabletop observation aligned with demo indicators.",
                "actors": ["Night Viper (Fictional)", "Obsidian Quill (Fictional)"],
                "indicators": ["https://drill.example.org/portal/login"],
                "evidence": ["Demo Evidence E - November Tabletop"],
            },
            {
                "title": "Simulated December Correlation Drill",
                "activity_type": "campaign",
                "event_date": date(2026, 12, 10),
                "description": NOTE + "Fictional correlation exercise across demo actors and indicators.",
                "actors": ["Cobalt Finch (Fictional)", "Obsidian Quill (Fictional)", "Azure Mantis (Fictional)"],
                "indicators": [
                    "cobalt-finch.example.net",
                    "203.0.113.77",
                    "cafebabe" * 8,
                    "198.51.100.42",
                ],
                "evidence": [
                    "Demo Evidence F - December Correlation Drill",
                    "Demo Evidence E - November Tabletop",
                    "Fictional Report C - Malware Lab Notes",
                ],
            },
        ]
        activities = {a.title: a for a in Activity.objects.all()}
        for spec in activity_specs:
            obj, created = Activity.objects.get_or_create(
                title=spec["title"],
                defaults={
                    "description": spec["description"],
                    "activity_type": spec["activity_type"],
                    "event_date": spec["event_date"],
                },
            )
            obj.actors.add(*(actors[n] for n in spec["actors"]))
            obj.indicators.add(*(indicators[v] for v in spec["indicators"]))
            obj.evidence.add(*(evidence[t] for t in spec["evidence"]))
            activities[obj.title] = obj
            tally("Activity", created)

        # 5) Additional relationships (associations only; never identity proof).
        rel_specs = [
            ("uses", "Cobalt Finch (Fictional)", "cobalt-finch.example.net", None, "Demo Evidence F - December Correlation Drill", "high"),
            ("linked_to", "Cobalt Finch (Fictional)", "203.0.113.77", None, "Demo Evidence F - December Correlation Drill", "medium"),
            ("uses", "Cobalt Finch (Fictional)", "cafebabe" * 8, None, "Demo Evidence F - December Correlation Drill", "high"),
            ("associated_with", "Obsidian Quill (Fictional)", "https://drill.example.org/portal/login", None, "Demo Evidence E - November Tabletop", "medium"),
            ("observed_in", "Obsidian Quill (Fictional)", None, "Simulated November Phishing Tabletop", "Demo Evidence E - November Tabletop", "medium"),
            ("observed_in", "Cobalt Finch (Fictional)", None, "Simulated December Correlation Drill", "Demo Evidence F - December Correlation Drill", "high"),
            ("observed_in", "Azure Mantis (Fictional)", None, "Simulated December Correlation Drill", "Demo Evidence F - December Correlation Drill", "medium"),
            ("observed_in", None, "cobalt-finch.example.net", "Simulated December Correlation Drill", "Demo Evidence F - December Correlation Drill", "high"),
            ("supported_by", "Azure Mantis (Fictional)", "198.51.100.42", None, "Fictional Report C - Malware Lab Notes", "medium"),
        ]
        for rtype, actor_name, ind_value, act_title, ev_title, confidence in rel_specs:
            _, created = Relationship.objects.get_or_create(
                relationship_type=rtype,
                actor=actors[actor_name] if actor_name else None,
                indicator=indicators[ind_value] if ind_value else None,
                activity=activities[act_title] if act_title else None,
                evidence=evidence[ev_title],
                defaults={
                    "description": NOTE + "Simulated association for the demo; not proof of identity or attribution.",
                    "confidence_level": confidence,
                },
            )
            tally("Relationship", created)

        # Resolve a staff user for ownership/calculation (never create or alter users).
        User = get_user_model()
        staff = User.objects.filter(is_active=True, is_staff=True).order_by("id").first()
        recipient = staff or User.objects.filter(is_active=True).order_by("id").first()

        # 6) Investigation cases referencing existing evidence only.
        case_specs = [
            {
                "case_id": "DEMO-CASE-001",
                "title": "Fictional Cobalt Finch Correlation Review",
                "description": NOTE + "Review simulated December correlation records and supporting evidence.",
                "priority": CasePriority.HIGH,
                "status": CaseStatus.IN_PROGRESS,
                "evidence": [
                    "Demo Evidence F - December Correlation Drill",
                    "Demo Evidence E - November Tabletop",
                    "Fictional Report C - Malware Lab Notes",
                ],
                "notes": [
                    "Analyst note (fictional): Cross-check the simulated December drill indicators before prioritizing follow-up.",
                    "Analyst note (fictional): Similarity suggestions are lexical only and require human review.",
                ],
            },
            {
                "case_id": "DEMO-CASE-002",
                "title": "Fictional Phishing Tabletop Follow-up",
                "description": NOTE + "Track simulated phishing tabletop observations and evidence.",
                "priority": CasePriority.MEDIUM,
                "status": CaseStatus.OPEN,
                "evidence": [
                    "Demo Evidence E - November Tabletop",
                    "Fictional Report B - Phishing Drill",
                ],
                "notes": [
                    "Analyst note (fictional): Confirm that all linked indicators use reserved example domains.",
                ],
            },
        ]
        cases = {}
        for spec in case_specs:
            case, created = InvestigationCase.objects.get_or_create(
                case_id=spec["case_id"],
                defaults={
                    "title": spec["title"],
                    "description": spec["description"],
                    "priority": spec["priority"],
                    "status": spec["status"],
                    "created_by": staff,
                    "assigned_to": staff,
                },
            )
            cases[case.case_id] = case
            tally("InvestigationCase", created)

            if created:
                CaseActivity.objects.create(
                    case=case,
                    performed_by=staff,
                    action=CaseActivityAction.CREATED,
                    description=NOTE + "Demo case created by seed_demo_dataset.",
                )

            for title in spec["evidence"]:
                _, link_created = CaseEvidence.objects.get_or_create(
                    case=case,
                    evidence=evidence[title],
                    defaults={"added_by": staff, "notes": NOTE + "Linked for fictional demo."},
                )
                tally("CaseEvidence", link_created)
                if link_created:
                    CaseActivity.objects.create(
                        case=case,
                        performed_by=staff,
                        action=CaseActivityAction.EVIDENCE_ADDED,
                        description=f"Linked existing evidence: {title}",
                    )

            for text in spec["notes"]:
                if not CaseNote.objects.filter(case=case, note=text).exists():
                    CaseNote.objects.create(case=case, author=staff, note=text)
                    tally("CaseNote", True)
                    CaseActivity.objects.create(
                        case=case,
                        performed_by=staff,
                        action=CaseActivityAction.NOTE_ADDED,
                        description=text[:160],
                    )
                else:
                    tally("CaseNote", False)

            if staff:
                tally("Notification", bool(notify_case_assigned(case, actor=staff)))

        # 7) Explainable risk assessment snapshots for all seeded entities.
        if options["risk"]:
            for actor in ThreatActor.objects.all().order_by("pk"):
                if RiskAssessment.objects.filter(
                    entity_type=RiskEntityType.ACTOR, entity_id=actor.pk, is_latest=True
                ).exists():
                    tally("RiskAssessment", False)
                    continue
                result = compute_risk_assessment(RiskEntityType.ACTOR, actor)
                with transaction.atomic():
                    assessment = RiskAssessment.objects.create(
                        entity_type=RiskEntityType.ACTOR,
                        entity_id=actor.pk,
                        entity_label=result["entity_label"],
                        actor=actor,
                        overall_score=result["overall_score"],
                        risk_category=result["risk_category"],
                        factors=result["factors"],
                        evidence_references=result["evidence_references"],
                        missing_data_warnings=result["missing_data_warnings"],
                        formula_version=result["formula_version"],
                        result_label=result["result_label"],
                        disclaimer=result["disclaimer"],
                        calculated_by=staff,
                    )
                tally("RiskAssessment", True)
                tally("Notification", bool(notify_risk_assessment(assessment)))

            for indicator in Indicator.objects.all().order_by("pk"):
                if RiskAssessment.objects.filter(
                    entity_type=RiskEntityType.INDICATOR, entity_id=indicator.pk, is_latest=True
                ).exists():
                    tally("RiskAssessment", False)
                    continue
                result = compute_risk_assessment(RiskEntityType.INDICATOR, indicator)
                with transaction.atomic():
                    assessment = RiskAssessment.objects.create(
                        entity_type=RiskEntityType.INDICATOR,
                        entity_id=indicator.pk,
                        entity_label=result["entity_label"],
                        indicator=indicator,
                        overall_score=result["overall_score"],
                        risk_category=result["risk_category"],
                        factors=result["factors"],
                        evidence_references=result["evidence_references"],
                        missing_data_warnings=result["missing_data_warnings"],
                        formula_version=result["formula_version"],
                        result_label=result["result_label"],
                        disclaimer=result["disclaimer"],
                        calculated_by=staff,
                    )
                tally("RiskAssessment", True)
                tally("Notification", bool(notify_risk_assessment(assessment)))

        # 8) Stable demo informational notifications (dedupe_key prevents repeats).
        if recipient:
            created_alerts = notify_users(
                [recipient],
                title="Fictional demo dataset ready",
                message=(
                    "Simulated demo records are loaded. All entities, cases, risk scores, "
                    "and alerts are fictional and for defensive demonstration only."
                ),
                alert_type=NotificationType.SYSTEM,
                severity=NotificationSeverity.INFO,
                related_case=cases["DEMO-CASE-001"],
                dedupe_key="demo:dataset:ready:v1",
            )
            tally("Notification", bool(created_alerts))
            created_alerts = notify_users(
                [recipient],
                title="Demo review: high-priority fictional case",
                message=(
                    "DEMO-CASE-001 contains linked simulated evidence and analyst notes. "
                    "Review the explainable risk breakdown before presenting."
                ),
                alert_type=NotificationType.INVESTIGATION,
                severity=NotificationSeverity.MEDIUM,
                related_case=cases["DEMO-CASE-001"],
                dedupe_key="demo:case:review:v1",
            )
            tally("Notification", bool(created_alerts))

        for kind, (new, existing) in stats.items():
            self.stdout.write(f"{kind}: created={new}, already_existed={existing}")
        self.stdout.write(
            self.style.SUCCESS(
                "Fictional demo dataset ready (idempotent; no records deleted or users modified)."
            )
        )
