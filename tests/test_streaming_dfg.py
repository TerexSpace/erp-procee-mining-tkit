"""Tests for the incremental DFG with late and out-of-order events."""
from collections import Counter
from datetime import datetime, timedelta
import random

from erp_processminer.discovery.streaming import StreamingDFG

T0 = datetime(2024, 1, 1)


def _batch_edges(events):
    by_case = {}
    for case, act, ts in sorted(events, key=lambda e: (e[0], e[2])):
        by_case.setdefault(case, []).append(act)
    edges = Counter()
    for acts in by_case.values():
        edges.update(zip(acts, acts[1:]))
    return edges


def _events(n_cases=50, seed=1):
    rng = random.Random(seed)
    events = []
    for c in range(n_cases):
        t = T0 + timedelta(hours=rng.randint(0, 200))
        for a in ['A', 'B', 'C', 'D'][:rng.randint(2, 4)]:
            events.append((f'c{c}', a, t))
            t += timedelta(hours=rng.randint(1, 5))
    return events


def test_in_order_stream_equals_batch_dfg():
    events = sorted(_events(), key=lambda e: e[2])
    s = StreamingDFG()
    for e in events:
        assert s.add(*e)
    assert s.edges == _batch_edges(events)


def test_shuffled_stream_within_lateness_equals_batch_dfg():
    events = _events()
    shuffled = events[:]
    random.Random(7).shuffle(shuffled)
    s = StreamingDFG(allowed_lateness=timedelta(days=365))
    for e in shuffled:
        assert s.add(*e)
    assert s.edges == _batch_edges(events)
    assert s.late_events_corrected > 0 and s.late_events_dropped == 0


def test_late_event_in_the_middle_replaces_one_edge():
    s = StreamingDFG(allowed_lateness=timedelta(hours=10))
    s.add('c1', 'A', T0)
    s.add('c1', 'C', T0 + timedelta(hours=2))
    assert s.edges == Counter({('A', 'C'): 1})
    s.add('c1', 'B', T0 + timedelta(hours=1))           # arrives late
    assert s.edges == Counter({('A', 'B'): 1, ('B', 'C'): 1})
    s.add('c1', 'Z', T0 - timedelta(hours=1))           # new first event
    assert s.start_activities == Counter({'Z': 1})
    assert s.edges[('Z', 'A')] == 1


def test_event_older_than_watermark_is_dropped():
    s = StreamingDFG(allowed_lateness=timedelta(hours=1))
    s.add('c1', 'A', T0)
    s.add('c2', 'A', T0 + timedelta(hours=5))
    assert not s.add('c1', 'B', T0 + timedelta(hours=2))  # watermark is T0 + 4h
    assert s.late_events_dropped == 1 and s.edges == Counter()


def test_closed_case_is_deleted_after_watermark_passes():
    s = StreamingDFG(allowed_lateness=timedelta(hours=1), end_activities={'END'})
    s.add('c1', 'A', T0)
    s.add('c1', 'END', T0 + timedelta(hours=1))
    assert s.open_cases == 1                              # still within lateness
    s.add('c2', 'A', T0 + timedelta(hours=3))             # watermark moves past c1
    assert s.open_cases == 1 and s.end_activity_counts()['END'] == 1
    assert not s.add('c1', 'X', T0 + timedelta(hours=4))  # case already deleted
    assert s.edges == Counter({('A', 'END'): 1})


def test_idle_case_is_deleted():
    s = StreamingDFG(allowed_lateness=timedelta(hours=1), idle_timeout=timedelta(hours=10))
    s.add('c1', 'A', T0)
    s.add('c2', 'A', T0 + timedelta(hours=5))
    assert s.open_cases == 2
    s.add('c2', 'B', T0 + timedelta(hours=11))
    assert s.open_cases == 1


def _long_stream(n_cases=2000, seed=3):
    """Cases start one hour apart and end with END; small random jitter."""
    rng = random.Random(seed)
    events = []
    for c in range(n_cases):
        t = T0 + timedelta(hours=c)
        for a in ['A', 'B', 'C', 'END']:
            events.append((f'c{c}', a, t))
            t += timedelta(minutes=rng.randint(1, 30))
    return events


def test_memory_is_bounded_on_a_long_stream():
    events = sorted(_long_stream(), key=lambda e: e[2])
    s = StreamingDFG(allowed_lateness=timedelta(hours=2), end_activities={'END'})
    peak_open = peak_ids = peak_heap = 0
    for e in events:
        assert s.add(*e)
        peak_open = max(peak_open, s.open_cases)
        peak_ids = max(peak_ids, s.retained_deleted_ids)
        peak_heap = max(peak_heap, s.heap_size)
    # Only cases within a few hours of the stream front are held.
    assert peak_open <= 6 and peak_ids <= 6 and peak_heap <= 12
    assert s.edges == _batch_edges(events)


def test_late_events_with_eviction_match_batch_dfg_of_accepted_events():
    events = _long_stream(500)
    rng = random.Random(11)
    # Delay each event by up to 90 minutes of arrival jitter (< allowed lateness).
    arrival = sorted(events, key=lambda e: e[2] + timedelta(minutes=rng.randint(0, 90)))
    s = StreamingDFG(allowed_lateness=timedelta(hours=2), end_activities={'END'})
    accepted = [e for e in arrival if s.add(*e)]
    assert len(accepted) == len(events)
    assert s.edges == _batch_edges(events)
    assert s.late_events_corrected > 0


def test_event_after_close_is_dropped_within_retention_then_starts_new_case():
    s = StreamingDFG(allowed_lateness=timedelta(hours=1), end_activities={'END'},
                     deleted_retention=timedelta(hours=5))
    s.add('c1', 'A', T0)
    s.add('c1', 'END', T0 + timedelta(hours=1))
    s.add('c2', 'A', T0 + timedelta(hours=3))             # c1 deleted at stream time 3h
    assert not s.add('c1', 'X', T0 + timedelta(hours=4))
    assert s.events_after_close == 1
    s.add('c3', 'A', T0 + timedelta(hours=9))             # retention of c1 expires (3h + 5h)
    assert s.retained_deleted_ids == 0                    # c1 forgotten; c2 never closed
    assert s.add('c1', 'A', T0 + timedelta(hours=9))      # identifier reused: new case
