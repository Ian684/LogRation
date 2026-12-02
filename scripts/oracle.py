"""Literal reference for canonical replay. Keep independent of the Rust engine."""

from itertools import combinations
import re

MISSING = object()


def field(event, name):
    if name.startswith("fields."):
        return event["fields"].get(name[7:], MISSING)
    return event.get(name, MISSING)


def typed_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(typed_equal(a, b) for a, b in zip(left, right))
    return left == right


def atom(operator, actual, expected):
    if operator == "eq":
        return typed_equal(actual, expected)
    if operator == "in":
        return any(typed_equal(actual, candidate) for candidate in expected)
    if not isinstance(actual, str):
        return False
    if operator == "contains":
        return expected in actual
    if operator == "startswith":
        return actual.startswith(expected)
    if operator == "endswith":
        return actual.endswith(expected)
    if operator == "glob":
        parts = re.findall(r"\\[?*\\]|[\s\S]", expected)
        pattern = "".join(".*" if token == "*" else "." if token == "?" else
                          re.escape(token[-1] if len(token) == 2 else token) for token in parts)
        return re.fullmatch(pattern, actual, re.S) is not None
    raise ValueError(operator)


def predicate(rule, event):
    (operator, body), = rule.items()
    if operator == "always":
        return body
    if operator == "not":
        match = predicate(body, event)
        return None if match is None else not match
    if operator in ("and", "or"):
        values = [predicate(term, event) for term in body]
        if (operator == "or") in values:
            return operator == "or"
        return None if None in values else operator == "and"
    name, expected = body
    actual = field(event, name)
    if operator == "exists":
        return (actual is not MISSING) == expected
    return None if actual is MISSING else atom(operator, actual, expected)


def apply_policy(events, policy):
    result = []
    for event in events:
        protected = any(item["type"] == "event" and predicate(item["when"], event) is not False
                        for item in policy.get("protected_constraints", []))
        if not protected:
            for action in policy.get("filters", []):
                verdict = predicate(action["when"], event)
                if verdict is not False:
                    break
            else:
                verdict, action = None, None
            if verdict is True and action["action"] == "drop":
                continue
        removed = set(policy.get("projection", {}).get("remove_fields", []))
        result.append(dict(event, fields={name: value for name, value in event["fields"].items()
                                         if f"fields.{name}" not in removed}))
    return result


def replay(events, rules, policy):
    events = sorted(apply_policy(events, policy), key=lambda event: (event["ts_ms"], event["event_id"]))
    catalog = {rule["rule_id"]: rule for rule in rules}
    alerts = []

    def match(rule, event):
        source = rule.get("source_scope")
        return (source is None or event["source"] == source) and predicate(rule["predicate"], event) is True

    for index, trigger in enumerate(events):
        for rule in rules:
            if not match(rule, trigger):
                continue
            fields = rule.get("group_by", [])
            group = [field(trigger, name) for name in fields]
            if MISSING in group:
                continue
            config = rule.get("correlation")
            if not config:
                witness = [trigger]
            else:
                prior = [event for event in events[:index]
                         if 0 <= trigger["ts_ms"] - event["ts_ms"] <= config["window_ms"]
                         and typed_equal([field(event, name) for name in fields], group)]
                if config["type"] == "event_count":
                    matches = [event for event in prior if match(rule, event)] + [trigger]
                    threshold = config["threshold"]
                    if len(matches) < threshold:
                        continue
                    witness = matches[-threshold:]
                else:
                    *prefix, final = [catalog[key] for key in config["rule_ids"]]
                    if not match(final, trigger):
                        continue
                    selected = next((sequence for sequence in combinations(prior, len(prefix))
                                     if all(match(base, event) for base, event in zip(prefix, sequence))), None)
                    if selected is None:
                        continue
                    witness = [*selected, trigger]
            alerts.append({"key": {"rule_id": rule["rule_id"], "group_key": group,
                                   "trigger_event_id": trigger["event_id"]},
                           "witness_ids": [event["event_id"] for event in witness]})
    return alerts
