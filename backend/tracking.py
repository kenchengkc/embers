"""Convert detector track IDs into stable inventory labels."""

from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Track:
    votes: Counter = field(default_factory=Counter)
    observations: int = 0
    misses: int = 0

    def observe(self, label):
        self.votes[label] += 1
        self.observations += 1
        self.misses = 0
        return max(self.votes, key=self.votes.get)


class Inventory:
    def __init__(self):
        self.active = {}
        self.counts = Counter()
        self.confirmed = {}

    def observe(self, track_id, label):
        if track_id not in self.active:
            self.active[track_id] = Track()
        track = self.active[track_id]
        winner = track.observe(label)
        if track.observations == 3 and track_id not in self.confirmed:
            self.counts[winner] += 1
            # Freeze the label and ordinal together. Later crops may have a
            # different top class, and track IDs need not arrive in order.
            self.confirmed[track_id] = (winner, self.counts[winner])
        return self.confirmed.get(track_id) if track.observations >= 3 else None

    def finish_frame(self, visible):
        for track_id in self.active.keys() - visible:
            track = self.active[track_id]
            track.misses += 1
            if track.misses > 5:
                del self.active[track_id]
