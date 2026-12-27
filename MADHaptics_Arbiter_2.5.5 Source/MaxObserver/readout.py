"""Session-level consecutive-repeat filter for the live readout.

Raw capture files are written before this filter is consulted. A muted identity
is hidden only from the live UI for the rest of the current session.
"""
import json


class ConsecutiveNoiseFilter:
    def __init__(self, threshold=50):
        self.threshold = int(threshold)
        if self.threshold < 2:
            raise ValueError("threshold must be at least 2")
        self.last_identity = None
        self.streak = 0
        self.muted = set()
        self.suppressed_rows = 0
        self.records = []

    @staticmethod
    def identity(row):
        kind = str(row.get("kind", "unknown"))
        if kind == "animation":
            paths = tuple(str(x) for x in (row.get("paths") or []) if x)
            if paths:
                return ("animation", paths)
            return ("unresolved-animation", str(row.get("fingerprint") or row.get("display", "")))
        if kind == "event":
            return ("event", str(row.get("display", "")))
        if kind == "rumble":
            return ("rumble", str(row.get("display", "")))
        return (kind, str(row.get("display", "")))

    def accept(self, row):
        """Return True while an identity is allowed in the live readout."""
        if row.get("kind") == "note":
            self.last_identity = None
            self.streak = 0
            return True

        identity = self.identity(row)
        if identity == self.last_identity:
            self.streak += 1
        else:
            self.last_identity = identity
            self.streak = 1

        if identity in self.muted:
            self.suppressed_rows += 1
            return False

        if self.streak >= self.threshold:
            self.muted.add(identity)
            self.suppressed_rows += 1
            self.records.append({
                "category": str(row.get("kind", "unknown")),
                "identity": json.dumps(identity, ensure_ascii=False, separators=(",", ":")),
                "display": str(row.get("display", "")),
                "consecutive_count": self.streak,
                "threshold": self.threshold,
                "host_ms": row.get("host_ms"),
            })
            return False
        return True

    def summary(self):
        return {
            "threshold": self.threshold,
            "muted_identity_count": len(self.muted),
            "suppressed_readout_rows": self.suppressed_rows,
            "muted_identities": [json.dumps(x, ensure_ascii=False, separators=(",", ":"))
                                 for x in sorted(self.muted, key=repr)],
        }
