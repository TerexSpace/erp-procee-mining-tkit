"""
Incremental directly-follows graph (DFG) for event streams with late events.

Events arrive one at a time and may be late or out of order. The DFG must
equal the DFG of the same events sorted by (case, timestamp) for every case
whose events all arrived within the allowed lateness.

State kept per open case
------------------------
The case's events seen so far, as a list of (timestamp, sequence, activity)
in time order, plus the stream time of its last event. A late event is
inserted with binary search; the edge between its two new neighbours
(if any) is removed and the two edges through the late event are added. An
event that arrives in order only appends, so the update is O(1) apart from
the insertion search, which is O(log k) for a case with k events.

When a case's state can be deleted
----------------------------------
The stream keeps a watermark: the largest event time seen minus
``allowed_lateness``. A case is *closed* when its last event is an end
activity (if ``end_activities`` is given) or when it has had no event for
``idle_timeout``. A closed case is deleted once the watermark passes its last
event time, because from then on no event for it can be accepted. Events that
arrive for a deleted case, or that are older than the watermark, are not
added to the graph; they are counted in ``late_events_dropped``. Of a deleted
case only its identifier is kept, so that such events can be recognised.

Memory therefore grows with the number of open cases times their length,
and is released as cases close. Without ``end_activities`` and
``idle_timeout`` no case ever closes and all events are kept.
"""

from bisect import bisect_right
from collections import Counter
import heapq
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional, Set, Tuple


@dataclass
class _CaseState:
    events: List[Tuple[datetime, int, str]] = field(default_factory=list)
    last_seen: Optional[datetime] = None
    version: int = 0


class StreamingDFG:
    """Directly-follows counts maintained over a stream of (case, activity, time) events."""

    def __init__(
        self,
        allowed_lateness: timedelta = timedelta(0),
        end_activities: Optional[Iterable[str]] = None,
        idle_timeout: Optional[timedelta] = None,
    ):
        self.allowed_lateness = allowed_lateness
        self.end_activities: Set[str] = set(end_activities or ())
        self.idle_timeout = idle_timeout
        self.edges: Counter = Counter()
        self.start_activities: Counter = Counter()
        self.end_counts: Counter = Counter()
        self._cases: Dict[str, _CaseState] = {}
        self._deleted: Set[str] = set()
        self._due: List[Tuple[datetime, int, str]] = []
        self._max_time: Optional[datetime] = None
        self._seq = 0
        self.late_events_corrected = 0
        self.late_events_dropped = 0

    # ------------------------------------------------------------------ API
    @property
    def watermark(self) -> Optional[datetime]:
        return None if self._max_time is None else self._max_time - self.allowed_lateness

    @property
    def open_cases(self) -> int:
        return len(self._cases)

    def add(self, case_id: str, activity: str, timestamp: datetime) -> bool:
        """Add one event. Returns False if it was too late to be accepted."""
        wm = self.watermark
        if case_id in self._deleted or (wm is not None and timestamp < wm):
            self.late_events_dropped += 1
            return False

        state = self._cases.setdefault(case_id, _CaseState())
        events = state.events
        self._seq += 1
        item = (timestamp, self._seq, activity)
        pos = bisect_right(events, item)
        before = events[pos - 1][2] if pos > 0 else None
        after = events[pos][2] if pos < len(events) else None

        if before is not None and after is not None:      # inserted in the middle
            self._dec(self.edges, (before, after))
        if before is not None:
            self.edges[(before, activity)] += 1
        if after is not None:
            self.edges[(activity, after)] += 1
        if before is None:                                  # new first event
            if after is not None:
                self._dec(self.start_activities, after)
            self.start_activities[activity] += 1
        if after is not None:
            self.late_events_corrected += 1

        events.insert(pos, item)
        state.last_seen = max(state.last_seen or timestamp, timestamp)
        state.version += 1
        if self._max_time is None or timestamp > self._max_time:
            self._max_time = timestamp
        due = self._due_time(state)
        if due is not None:
            heapq.heappush(self._due, (due, state.version, case_id))
        self._evict()
        return True

    def end_activity_counts(self) -> Counter:
        """End activities of closed (deleted) cases plus current last events of open cases."""
        counts = Counter(self.end_counts)
        for state in self._cases.values():
            if state.events:
                counts[state.events[-1][2]] += 1
        return counts

    # ------------------------------------------------------------- internal
    @staticmethod
    def _dec(counter: Counter, key) -> None:
        counter[key] -= 1
        if counter[key] == 0:
            del counter[key]

    def _closed(self, state: _CaseState) -> bool:
        if not state.events:
            return False
        if self.end_activities and state.events[-1][2] in self.end_activities:
            return True
        if self.idle_timeout is not None and self._max_time is not None:
            return self._max_time - state.last_seen >= self.idle_timeout
        return False

    def _due_time(self, state: _CaseState) -> Optional[datetime]:
        """Earliest stream time at which the case may be closed and deleted."""
        if self.end_activities and state.events[-1][2] in self.end_activities:
            return state.last_seen + self.allowed_lateness
        if self.idle_timeout is not None:
            return state.last_seen + max(self.allowed_lateness, self.idle_timeout)
        return None

    def _evict(self) -> None:
        """Delete closed cases whose last event is older than the watermark.

        Each event pushes at most one entry on a heap ordered by due time, so
        eviction costs O(log n) amortised per event for n pending entries.
        """
        wm = self.watermark
        while self._due and self._due[0][0] <= self._max_time:
            due, version, case_id = self._due[0]
            state = self._cases.get(case_id)
            if state is None or state.version != version:
                heapq.heappop(self._due)          # superseded entry
                continue
            if self._closed(state) and state.last_seen < wm:
                heapq.heappop(self._due)
                del self._cases[case_id]
                self.end_counts[state.events[-1][2]] += 1
                self._deleted.add(case_id)
                continue
            break                                   # boundary case; re-checked on the next event
