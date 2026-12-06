# 0001 — People are stored separately from ventures

**Date:** 2026-12-06 · **Status:** accepted

**Context.** The later-stage vision includes several founders per venture, people on several ventures, and co-founder candidates who don't have a venture yet. If founders were embedded inside `venture.yaml`, each of those would need a data migration later.

**Decision.** Each person is one file in `data/people/<id>.yaml`. A venture's `team` refers to people by `person_id`. A team member we know exists but can't identify has no `person_id`, and must have a `description` instead.

**Consequences.** It costs one extra file per founder and one lookup in the loader. In return, evidence about a person can be reused across ventures.
