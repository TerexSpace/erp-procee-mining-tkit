"""
Incremental directly-follows graph (DFG) for event streams with late events.

Events arrive one at a time and may be late or out of order. The DFG must
equal the DFG of the same events sorted by (case, timestamp) for every case
whose events all arrived within the allowed lateness.

State kept per open case
------------------------
The case's events seen so far, as a list of (timestamp, sequence, activity)
in time order, plus the stream time of its last event.

Cost per event, for a case with k buffered events and m open cases:

* **In-order event** (timestamp not earlier than the case's last event): the
  event is appended and at most one edge is incremented, O(1). The eviction
  heap adds O(log m) amortised (see below).
* **Late event** (earlier than the case's last event): its position is found
  by binary search, O(log k); the edge between its two new neighbours is
  removed and the two edges through it are added, O(1); inserting into the
  Python list shifts the later events, O(k) in the worst case. Case length k
  is small for ERP processes (tens of events), so the shift is a short memmove.

When a case's state can be deleted
----------------------------------
The stream keeps a watermark: the largest event time seen minus
``allowed_lateness``. A case is *closed* when its last event is an end
activity (if ``end_activities`` is given) or when it has had no event for
``idle_timeout``. A closed case is deleted once the watermark passes its last
event time, because from then on no event for it can be accepted. Events that
are older than the watermark are not added to the graph; they are counted in
``late_events_dropped``.

Each open case has at most one live entry on a heap ordered by the stream
time at which it may next be deleted (plus at most one superseded entry per
end event), so the heap holds O(m) entries and eviction costs O(log m)
amortised per event.

Identifiers of deleted cases are kept for ``deleted_retention`` of stream time
so that an event arriving for a case that was just closed is dropped (and
counted in ``events_after_close``) instead of silently starting a new case.
After the retention period the identifier is forgotten; a later event with the
same identifier then starts a new case. The default retention is
``allowed_lateness + idle_timeout`` (``idle_timeout`` counted as zero if not
set). Memory therefore grows with the number of open cases times their length
plus the number of cases deleted within the retention window, and is released
as cases close and retention expires. Without ``end_activities`` and
``idle_timeout`` no case ever closes and all events are kept.
"""

from bisect import bisect_right
from collections import Counter, deque
import heapq
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Deque, Dict, Iterable, List, Optional, Set, Tuple


@dataclass
class _CaseState:
    events: List[Tuple[datetime, int, str]] = field(default_factory=list)
    last_seen: Optional[datetime] = None
    due: Optional[datetime] = None        # current earliest deletion time
    heap_due: Optional[datetime] = None   # due time of the newest heap entry


class StreamingDFG:
    """Directly-follows counts maintained over a stream of (case, activity, time) events.

    :param allowed_lateness: how far behind the largest event time seen an
        event may be and still be accepted.
    :param end_activities: activities that close a case.
    :param idle_timeout: stream time without events after which a case is closed.
    :param deleted_retention: how long (in stream time) the identifiers of
        deleted cases are remembered; see the module docstring.
    """

    def __init__(
        self,
        allowed_lateness: timedelta = timedelta(0),
        end_activities: Optional[Iterable[str]] = None,
        idle_timeout: Optional[timedelta] = None,
        deleted_retention: Optional[timedelta] = None,
    ):
        self.allowed_lateness = allowed_lateness
        self.end_activities: Set[str] = set(end_activities or ())
        self.idle_timeout = idle_timeout
        self.deleted_retention = (
            deleted_retention if deleted_retention is not None
            else allowed_lateness + (idle_timeout or timedelta(0))
        )
        self.edges: Counter = Counter()
        self.start_activities: Counter = Counter()
        self.end_counts: Counter = Counter()
        self._cases: Dict[str, _CaseState] = {}
        self._deleted: Dict[str, datetime] = {}           # case id -> forget time
        self._deleted_order: Deque[Tuple[datetime, str]] = deque()
        self._due: List[Tuple[datetime, int, str]] = []
        self._max_time: Optional[datetime] = None
        self._seq = 0
        self.late_events_corrected = 0
        self.late_events_dropped = 0
        self.events_after_close = 0

    # ------------------------------------------------------------------ API
    @property
    def watermark(self) -> Optional[datetime]:
        return None if self._max_time is None else self._max_time - self.allowed_lateness

    @property
    def open_cases(self) -> int:
        return len(self._cases)

    @property
    def retained_deleted_ids(self) -> int:
        """Number of deleted case identifiers currently remembered."""
        return len(self._deleted)

    @property
    def heap_size(self) -> int:
        return len(self._due)

    def add(self, case_id: str, activity: str, timestamp: datetime) -> bool:
        """Add one event. Returns False if it was too late to be accepted."""
        wm = self.watermark
        if wm is not None and timestamp < wm:
            self.late_events_dropped += 1
            return False
        if case_id in self._deleted:
            self.late_events_dropped += 1
            self.events_after_close += 1
            return False

        state = self._cases.get(case_id)
        if state is None:
            state = self._cases[case_id] = _CaseState()
        events = state.events
        self._seq += 1
        item = (timestamp, self._seq, activity)

        if not events or timestamp >= events[-1][0]:        # in order: append
            if events:
                self.edges[(events[-1][2], activity)] += 1
            else:
                self.start_activities[activity] += 1
            events.append(item)
        else:                                               # late: insert
            pos = bisect_right(events, item)
            before = events[pos - 1][2] if pos > 0 else None
            after = events[pos][2]
            if before is not None:
                self._dec(self.edges, (before, after))
                self.edges[(before, activity)] += 1
            else:                                           # new first event
                self._dec(self.start_activities, after)
                self.start_activities[activity] += 1
            self.edges[(activity, after)] += 1
            self.late_events_corrected += 1
            events.insert(pos, item)

        if state.last_seen is None or timestamp > state.last_seen:
            state.last_seen = timestamp
        if self._max_time is None or timestamp > self._max_time:
            self._max_time = timestamp
        self._schedule(case_id, state)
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

    def _schedule(self, case_id: str, state: _CaseState) -> None:
        """Keep one live heap entry per case; push only when the due time moves earlier.

        A later due time is handled lazily in :meth:`_evict`: the old entry
        surfaces first and is re-pushed with the current due time.
        """
        state.due = self._due_time(state)
        if state.due is None:
            return
        if state.heap_due is None or state.due < state.heap_due:
            heapq.heappush(self._due, (state.due, self._seq, case_id))
            state.heap_due = state.due

    def _evict(self) -> None:
        """Delete closed cases whose last event is older than the watermark."""
        wm = self.watermark
        now = self._max_time
        while self._deleted_order and self._deleted_order[0][0] <= now:
            _, case_id = self._deleted_order.popleft()
            self._deleted.pop(case_id, None)

        while self._due and self._due[0][0] <= now:
            due, _, case_id = self._due[0]
            state = self._cases.get(case_id)
            if state is None or due != state.heap_due:
                heapq.heappop(self._due)          # deleted case or superseded entry
                continue
            if state.due is None:
                heapq.heappop(self._due)
                state.heap_due = None
                continue
            if state.due > due:                    # due time moved later: re-push
                heapq.heapreplace(self._due, (state.due, self._seq, case_id))
                state.heap_due = state.due
                continue
            if self._closed(state) and state.last_seen < wm:
                heapq.heappop(self._due)
                del self._cases[case_id]
                self.end_counts[state.events[-1][2]] += 1
                forget_at = now + self.deleted_retention
                self._deleted[case_id] = forget_at
                self._deleted_order.append((forget_at, case_id))
                continue
            break                                   # boundary case; re-checked on the next event
