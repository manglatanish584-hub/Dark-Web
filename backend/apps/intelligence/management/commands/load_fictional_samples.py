"""Load a small, entirely fictional dataset for local DB/API verification.

Safety notes:
- All records are explicitly fictional/simulated and NOT real threats.
- Uses only RFC 2606 example domains and RFC 5737 TEST-NET IP ranges.
- No real people's personal information, no scraping, no Tor/network access.
- Idempotent: get_or_create + ManyToMany.add only. Never deletes records.
"""

from datetime import date, datetime, timezone as dt_timezone

from django.core.management.base import BaseCommand

from apps.actors.models import ThreatActor
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.relationships.models import Relationship

NOTE = "[FICTIONAL SIMULATED DATA - NOT A REAL THREAT] "


class Command(BaseCommand):
    help = "Load idempotent fictional sample records (no deletions, no real data)."

    def handle(self, *args, **options):
        counts = {}

        def record(kind, created):
            created_map, existing_map = counts.setdefault(kind, [0, 0])
            if created:
                created_map += 1
            else:
                existing_map += 1
            counts[kind] = [created_map, existing_map]

        # 1) Three fictional threat actors
        actors_data = [
            {
                "name": "Crimson Fox (Fictional)",
                "aliases": "CF-SIM, FoxLab-SIM",
                "description": NOTE + "Fictional actor profile for local API testing only.",
                "confidence_level": "low",
            },
            {
                "name": "Night Viper (Fictional)",
                "aliases": "NV-SIM",
                "description": NOTE + "Fictional phishing-themed profile for UI/API testing.",
                "confidence_level": "low",
            },
            {
                "name": "Azure Mantis (Fictional)",
                "aliases": "AM-SIM",
                "description": NOTE + "Fictional malware-themed profile for relationship testing.",
                "confidence_level": "medium",
            },
        ]
        actors = {}
        for item in actors_data:
            obj, created = ThreatActor.objects.get_or_create(
                name=item["name"],
                defaults={
                    "aliases": item["aliases"],
                    "description": item["description"],
                    "confidence_level": item["confidence_level"],
                },
            )
            actors[obj.name] = obj
            record("ThreatActor", created)

        # 2) Five fictional indicators (reserved example domains + TEST-NET IPs)
        indicators_data = [
            {
                "indicator_type": "domain",
                "value": "crimson-example.example",
                "description": NOTE + "RFC 2606 reserved .example domain (fictional).",
                "confidence_level": "low",
                "first_seen": date(2026, 1, 10),
                "last_seen": date(2026, 2, 15),
            },
            {
                "indicator_type": "domain",
                "value": "night-viper.example.org",
                "description": NOTE + "RFC 2606 reserved example.org domain (fictional).",
                "confidence_level": "low",
                "first_seen": date(2026, 1, 20),
                "last_seen": date(2026, 2, 22),
            },
            {
                "indicator_type": "ip",
                "value": "192.0.2.23",
                "description": NOTE + "RFC 5737 TEST-NET-1 documentation IP (not routable).",
                "confidence_level": "low",
                "first_seen": date(2026, 1, 12),
                "last_seen": date(2026, 2, 12),
            },
            {
                "indicator_type": "ip",
                "value": "198.51.100.42",
                "description": NOTE + "RFC 5737 TEST-NET-2 documentation IP (not routable).",
                "confidence_level": "medium",
                "first_seen": date(2026, 2, 1),
                "last_seen": date(2026, 3, 3),
            },
            {
                "indicator_type": "file_hash",
                "value": "deadbeef" * 8,
                "description": NOTE + "Synthetic SHA-256-shaped hash, not a real file.",
                "confidence_level": "low",
                "first_seen": date(2026, 2, 20),
                "last_seen": date(2026, 3, 4),
            },
        ]
        indicators = {}
        for item in indicators_data:
            obj, created = Indicator.objects.get_or_create(
                indicator_type=item["indicator_type"],
                value=item["value"],
                defaults={
                    "description": item["description"],
                    "confidence_level": item["confidence_level"],
                    "first_seen": item["first_seen"],
                    "last_seen": item["last_seen"],
                },
            )
            indicators[obj.value] = obj
            record("Indicator", created)

        # 3) Four simulated evidence records
        collected_at = datetime(2026, 3, 5, 12, 0, tzinfo=dt_timezone.utc)
        evidence_data = [
            ("Fictional Report A - Campaign Notes", "Simulated Dataset (Fictional)"),
            ("Fictional Report B - Phishing Drill", "Simulated Dataset (Fictional)"),
            ("Fictional Report C - Malware Lab Notes", "Simulated Dataset (Fictional)"),
            ("Fictional Report D - Correlation Exercise", "Simulated Dataset (Fictional)"),
        ]
        evidence = {}
        for title, source_name in evidence_data:
            obj, created = Evidence.objects.get_or_create(
                title=title,
                defaults={
                    "source_name": source_name,
                    "source_url": "",
                    "description": NOTE + "Generated locally for testing; no external source.",
                    "collected_at": collected_at,
                    "data_classification": "simulated",
                },
            )
            evidence[obj.title] = obj
            record("Evidence", created)

        # 4) Three fictional activities with ManyToMany links
        activities_data = [
            {
                "title": "Simulated Campaign Alpha",
                "activity_type": "campaign",
                "event_date": date(2026, 2, 12),
                "description": NOTE + "Fictional campaign timeline entry.",
                "actors": ["Crimson Fox (Fictional)", "Azure Mantis (Fictional)"],
                "indicators": ["crimson-example.example", "192.0.2.23"],
                "evidence": [
                    "Fictional Report A - Campaign Notes",
                    "Fictional Report D - Correlation Exercise",
                ],
            },
            {
                "title": "Simulated Phishing Drill",
                "activity_type": "observation",
                "event_date": date(2026, 2, 20),
                "description": NOTE + "Fictional phishing observation entry.",
                "actors": ["Night Viper (Fictional)"],
                "indicators": ["night-viper.example.org"],
                "evidence": ["Fictional Report B - Phishing Drill"],
            },
            {
                "title": "Simulated Malware Lab Exercise",
                "activity_type": "incident",
                "event_date": date(2026, 3, 4),
                "description": NOTE + "Fictional malware lab exercise entry.",
                "actors": ["Azure Mantis (Fictional)", "Night Viper (Fictional)"],
                "indicators": ["198.51.100.42", "deadbeef" * 8],
                "evidence": [
                    "Fictional Report C - Malware Lab Notes",
                    "Fictional Report D - Correlation Exercise",
                ],
            },
        ]
        activities = {}
        for item in activities_data:
            obj, created = Activity.objects.get_or_create(
                title=item["title"],
                defaults={
                    "description": item["description"],
                    "activity_type": item["activity_type"],
                    "event_date": item["event_date"],
                },
            )
            obj.actors.add(*(actors[name] for name in item["actors"]))
            obj.indicators.add(*(indicators[value] for value in item["indicators"]))
            obj.evidence.add(*(evidence[title] for title in item["evidence"]))
            activities[obj.title] = obj
            record("Activity", created)

        # 5) Relationships (association only, never proof of identity)
        relationships_data = [
            ("uses", actors["Crimson Fox (Fictional)"], indicators["crimson-example.example"], None, evidence["Fictional Report A - Campaign Notes"]),
            ("uses", actors["Crimson Fox (Fictional)"], indicators["192.0.2.23"], None, evidence["Fictional Report A - Campaign Notes"]),
            ("associated_with", actors["Night Viper (Fictional)"], indicators["night-viper.example.org"], None, evidence["Fictional Report B - Phishing Drill"]),
            ("observed_in", actors["Night Viper (Fictional)"], None, activities["Simulated Phishing Drill"], evidence["Fictional Report B - Phishing Drill"]),
            ("uses", actors["Azure Mantis (Fictional)"], indicators["deadbeef" * 8], None, evidence["Fictional Report C - Malware Lab Notes"]),
            ("linked_to", actors["Azure Mantis (Fictional)"], indicators["198.51.100.42"], None, evidence["Fictional Report C - Malware Lab Notes"]),
            ("observed_in", actors["Crimson Fox (Fictional)"], None, activities["Simulated Campaign Alpha"], evidence["Fictional Report A - Campaign Notes"]),
            ("observed_in", actors["Azure Mantis (Fictional)"], None, activities["Simulated Malware Lab Exercise"], evidence["Fictional Report D - Correlation Exercise"]),
            ("observed_in", None, indicators["192.0.2.23"], activities["Simulated Campaign Alpha"], evidence["Fictional Report D - Correlation Exercise"]),
        ]
        for relationship_type, actor, indicator, activity, ev in relationships_data:
            _, created = Relationship.objects.get_or_create(
                relationship_type=relationship_type,
                actor=actor,
                indicator=indicator,
                activity=activity,
                evidence=ev,
                defaults={
                    "description": NOTE + "Simulated association for API/graph testing; not identity proof.",
                    "confidence_level": "low",
                },
            )
            record("Relationship", created)

        for kind, (new, existing) in counts.items():
            self.stdout.write(f"{kind}: created={new}, already_existed={existing}")
        self.stdout.write(
            self.style.SUCCESS("Fictional sample dataset ready (no records deleted).")
        )
