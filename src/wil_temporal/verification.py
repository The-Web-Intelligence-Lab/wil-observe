"""Replay one field at a time. Only simultaneous agreement confirms a change."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    observation_id: int
    field: str
    previous: str | int | None
    candidates: tuple
    status: str
    observed_at: str


@dataclass(frozen=True)
class Event:
    event: str
    previous: str | int
    current: str | int
    currency: str | None
    first_detected_at: str
    confirmed_at: str
    evidence_ids: tuple[int, ...]
    baseline_id: int
    identity: tuple[tuple[str, str], ...]
    sources: tuple[str, ...] = ("rendered_html", "network_json")
    status: str = "confirmed"

    @property
    def evidence_count(self):
        return len(self.evidence_ids)


def qualify(history, field, identity):
    confirmed = None
    baseline_id = None
    pending = {}
    changes, events = [], []
    for obs in history:
        candidates = tuple(
            (proof.source, f.value)
            for proof in obs.evidence
            if not proof.error and dict(proof.identity) == identity
            for f in proof.facts
            if f.field == field
        )
        values = {value for _, value in candidates}
        previous = confirmed
        if not values:
            status = "failed"
        elif len(obs.evidence) == 1:
            status = "observed"
        elif len(candidates) < 2:
            status = "partial"
        elif len(values) > 1:
            status = (
                "persistent_conflict"
                if changes and changes[-1].candidates == candidates
                else "conflict"
            )
        else:
            confirmed = candidates[0][1]
            status = "stable"
            if previous is not None and previous != confirmed:
                status = "confirmed"
                trail = pending.get(confirmed, []) + [obs]
                events.append(
                    Event(
                        field + ".changed",
                        previous,
                        confirmed,
                        identity.get("currency") if field == "price" else None,
                        trail[0].observed_at,
                        obs.observed_at,
                        tuple(o.id for o in trail),
                        baseline_id,
                        tuple(sorted(identity.items())),
                    )
                )
            baseline_id = obs.id
            pending.clear()
        if (
            status in {"partial", "conflict", "persistent_conflict"}
            and confirmed is not None
        ):
            pending = {v: pending.get(v, []) + [obs] for v in values if v != confirmed}
        changes.append(
            Change(obs.id, field, previous, candidates, status, obs.observed_at)
        )
    return confirmed, changes, events
