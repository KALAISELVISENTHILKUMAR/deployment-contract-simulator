"""Small directional checker for flat JSON-object contracts."""
from dataclasses import dataclass

KINDS = {"string", "boolean", "integer", "number", "null", "array", "object"}


@dataclass(frozen=True)
class Contract:
    fields: dict
    required: frozenset
    accepts_unknown: bool = False


def contract(raw, *, consumer):
    if not isinstance(raw, dict) or raw.keys() - {"fields", "required", "accepts_unknown"}:
        raise ValueError("schema must contain fields, required, and optional consumer accepts_unknown")
    fields = raw.get("fields")
    required = raw.get("required")
    if not isinstance(fields, dict) or any(not field or not isinstance(kind, str) or kind not in KINDS
                                           for field, kind in fields.items()):
        raise ValueError("fields must map non-empty names to supported JSON types")
    if not isinstance(required, list) or any(not isinstance(key, str) or key not in fields for key in required):
        raise ValueError("required must list declared fields")
    if len(set(required)) != len(required):
        raise ValueError("required fields must not repeat")
    unknown = raw.get("accepts_unknown", False)
    if type(unknown) is not bool or (not consumer and "accepts_unknown" in raw):
        raise ValueError("accepts_unknown is a boolean for consumers only")
    return Contract(fields, frozenset(required), unknown)


def incompatible(emitter, reader):
    reasons = [{"field": field, "reason": "required_field_not_guaranteed"}
               for field in sorted(reader.required - emitter.required)]
    for field, kind in sorted(emitter.fields.items()):
        expected = reader.fields.get(field)
        if expected is None and not reader.accepts_unknown:
            reasons.append({"field": field, "reason": "unknown_field_rejected"})
        elif expected is not None and kind != expected and (kind, expected) != ("integer", "number"):
            reasons.append({"field": field, "reason": "type_not_accepted",
                            "emits": kind, "expects": expected})
    return reasons
