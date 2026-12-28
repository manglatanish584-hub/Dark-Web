"""Idempotently seed the four feed SOURCE DEFINITIONS.

Safety contract:
- Creates/updates definition metadata only (name, description, auth flag,
  environment variable NAME).
- Never sets `enabled=True`, `last_synced_at`, or `sync_interval_minutes` on
  existing rows: operational user settings are preserved.
- Never creates sync history or provenance records, never calls an external API,
  and never stores a secret value (only env var names).
"""

from django.core.management.base import BaseCommand

from apps.feeds.models import FeedSource

SOURCE_DEFINITIONS = [
    {
        "name": "CISA KEV",
        "slug": "cisa-kev",
        "description": (
            "CISA Known Exploited Vulnerabilities catalog (public CC0 JSON of CVEs; "
            "vulnerability records, not domain/IP/URL/hash indicators). "
            "Definition only - not connected or synchronized."
        ),
        "authentication_required": False,
        "credential_env_var_name": "",
    },
    {
        "name": "URLhaus",
        "slug": "urlhaus",
        "description": (
            "abuse.ch URLhaus API (requires a free Auth-Key header from auth.abuse.ch; "
            "text metadata only, never payload downloads). "
            "Definition only - not connected or synchronized."
        ),
        "authentication_required": True,
        "credential_env_var_name": "URLHAUS_AUTH_KEY",
    },
    {
        "name": "ThreatFox",
        "slug": "threatfox",
        "description": (
            "abuse.ch ThreatFox API (shares the free abuse.ch Auth-Key; numeric "
            "confidence_level 0-100, 6-month IOC expiry). "
            "Definition only - not connected or synchronized."
        ),
        "authentication_required": True,
        "credential_env_var_name": "THREATFOX_AUTH_KEY",
    },
    {
        "name": "AlienVault OTX",
        "slug": "alienvault-otx",
        "description": (
            "LevelBlue AlienVault OTX API (requires X-OTX-API-KEY; community pulses, "
            "modified_since pagination, 429 backoff; ignore attribution fields). "
            "Definition only - not connected or synchronized."
        ),
        "authentication_required": True,
        "credential_env_var_name": "OTX_API_KEY",
    },
]

DEFINITION_FIELDS = (
    "name",
    "description",
    "authentication_required",
    "credential_env_var_name",
)


class Command(BaseCommand):
    help = "Idempotently seed the four external feed source definitions (no connections, no sync runs)."

    def handle(self, *args, **options):
        created = 0
        updated = 0
        unchanged = 0

        for spec in SOURCE_DEFINITIONS:
            obj, was_created = FeedSource.objects.get_or_create(
                slug=spec["slug"],
                defaults={
                    **{field: spec[field] for field in DEFINITION_FIELDS},
                    "enabled": False,
                },
            )
            if was_created:
                obj.full_clean()
                created += 1
                self.stdout.write(f"Created feed source definition: {obj.slug}")
                continue

            changed_fields = [
                field for field in DEFINITION_FIELDS if getattr(obj, field) != spec[field]
            ]
            if changed_fields:
                for field in changed_fields:
                    setattr(obj, field, spec[field])
                obj.full_clean()
                obj.save(update_fields=[*changed_fields, "updated_at"])
                updated += 1
                self.stdout.write(
                    f"Updated feed source definition: {obj.slug} ({', '.join(changed_fields)})"
                )
            else:
                unchanged += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Feed source definitions: created={created} updated={updated} unchanged={unchanged}. "
                "Definitions only - no external feed was connected or synchronized."
            )
        )
