# Database Design (Planned)

> This document describes the **planned** initial data model. No migrations with domain models are created in the basic structure phase.

## Principles

- Store only data from public sources or fictional/simulated datasets.
- Avoid storing personal/private identifying information.
- Keep entities modular to support future relationship analysis.

## Planned Entities

### actors.ThreatActor (planned)
- `id` (UUID/PK)
- `alias` (string, unique) — fictional/public alias only
- `actor_type` (string)
- `risk_level` (enum: low/medium/high/critical)
- `status` (enum: active/monitoring/dormant)
- `description` (text)
- `first_seen` (date, nullable)
- `last_seen` (date, nullable)
- `source` (string) — public/simulated source reference
- `created_at`, `updated_at`

### intelligence.Indicator (planned)
- `id` (UUID/PK)
- `indicator_type` (enum: domain/ip/hash/email/artifact/url/other)
- `value` (string)
- `confidence` (enum: low/medium/high)
- `source` (string)
- `reported_at` (datetime/date)
- `notes` (text)
- `created_at`, `updated_at`

### relationships.Relationship (planned)
- `id` (UUID/PK)
- `source_type` (string) / `source_id` (UUID)
- `target_type` (string) / `target_id` (UUID)
- `relationship_type` (string, e.g. uses/linked/observed)
- `confidence` (enum)
- `evidence` (text)
- `created_at`

*Note: A generic relation model is a placeholder idea; final design may use explicit foreign keys.*

### analysis.AnalysisResult (planned)
- `id` (UUID/PK)
- `analysis_type` (string)
- `subject_type` / `subject_id`
- `result` (JSON)
- `model_version` (string, nullable)
- `created_at`

### reports.Report (planned)
- `id` (UUID/PK)
- `title` (string)
- `status` (draft/ready)
- `summary` (text)
- `generated_by` (string, placeholder)
- `created_at`, `updated_at`

## Relationships (Conceptual)

- ThreatActor **linked to** Indicators (many-to-many via Relationship).
- ThreatActor **participates in** Campaign (future entity).
- Reports may reference actors/indicators/analysis results.

## Next Steps

- Confirm schema against chosen public datasets.
- Implement models and migrations in a dedicated phase.
- Add indexes for indicator value/type and actor alias.
