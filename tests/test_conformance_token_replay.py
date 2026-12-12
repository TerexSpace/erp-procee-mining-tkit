"""
Tests for the token-based replay conformance checking algorithm.
"""

import pandas as pd
from erp_processminer.eventlog.serialization import dataframe_to_log
from erp_processminer.models.petri_net import PetriNet, Place, Transition, Arc
from erp_processminer.conformance.token_replay import calculate_conformance

def test_token_replay():
    """
    Tests that token-based replay produces a high fitness for a conforming
    trace and a lower fitness for a deviant trace.
    """
    # 1. Create a simple Petri net: start -> A -> p1 -> B -> end
    p_start = Place('start')
    p_end = Place('end')
    p1 = Place('p1')
    t_a = Transition('A', label='A')
    t_b = Transition('B', label='B')
    
    net = PetriNet(
        name='SimpleNet',
        places={p_start, p_end, p1},
        transitions={t_a, t_b},
        arcs={
            Arc(p_start, t_a),
            Arc(t_a, p1),
            Arc(p1, t_b),
            Arc(t_b, p_end)
        }
    )
    net._build_arc_maps()

    # 2. Create a conforming and a deviant event log
    conforming_log_df = pd.DataFrame([
        ['C-01', 'A', '2023-01-01 10:00:00'],
        ['C-01', 'B', '2023-01-01 11:00:00'],
    ], columns=['case_id', 'activity', 'timestamp'])
    conforming_log = dataframe_to_log(conforming_log_df)

    deviant_log_df = pd.DataFrame([
        ['C-02', 'A', '2023-01-02 10:00:00'],
        ['C-02', 'C', '2023-01-02 11:00:00'], # Deviant activity
    ], columns=['case_id', 'activity', 'timestamp'])
    deviant_log = dataframe_to_log(deviant_log_df)

    # 3. Calculate conformance
    conforming_fitness, _ = calculate_conformance(conforming_log, net)
    deviant_fitness, _ = calculate_conformance(deviant_log, net)

    # 4. Assert that conforming fitness is high and deviant is lower
    assert conforming_fitness > 0.99
    assert deviant_fitness < 0.8

def _chain_net():
    """start -> A -> p1 -> B -> p2 -> C -> end"""
    places = {n: Place(n) for n in ['start', 'p1', 'p2', 'end']}
    t = {n: Transition(n, label=n) for n in 'ABC'}
    net = PetriNet(name='Chain', places=set(places.values()), transitions=set(t.values()), arcs={
        Arc(places['start'], t['A']), Arc(t['A'], places['p1']),
        Arc(places['p1'], t['B']), Arc(t['B'], places['p2']),
        Arc(places['p2'], t['C']), Arc(t['C'], places['end'])})
    net._build_arc_maps()
    return net


def _log(case, activities):
    df = pd.DataFrame([[case, a, f'2023-01-01 {10 + i}:00:00'] for i, a in enumerate(activities)],
                      columns=['case_id', 'activity', 'timestamp'])
    return dataframe_to_log(df)


def test_skipped_activity_counts_tokens_during_replay():
    # Trace A, C skips B: C finds p2 empty (1 missing token) and p1 keeps 1 token.
    # produced = 1 (initial) + 1 (A) + 1 (C) = 3; consumed = 1 (A) + 1 (C) + 1 (final) = 3
    fitness, results = calculate_conformance(_log('C-1', ['A', 'C']), _chain_net())
    r = results[0]
    assert (r['produced_tokens'], r['consumed_tokens'], r['missing_tokens'], r['remaining_tokens']) == (3, 3, 1, 1)
    assert abs(fitness - (0.5 * (1 - 1 / 3) + 0.5 * (1 - 1 / 3))) < 1e-12


def test_perfect_trace_has_fitness_one_and_balanced_tokens():
    fitness, results = calculate_conformance(_log('C-1', ['A', 'B', 'C']), _chain_net())
    assert fitness == 1.0
    assert results[0]['produced_tokens'] == results[0]['consumed_tokens'] == 4


def test_matches_pm4py_token_replay_on_converted_net():
    pm4py = __import__('pytest').importorskip('pm4py')
    from erp_processminer.integration.pm4py_adapter import to_pm4py_petri_net, to_pm4py_log
    net = _chain_net()
    for acts in (['A', 'B', 'C'], ['A', 'C'], ['B', 'A', 'C'], ['A', 'B', 'B', 'C']):
        log = _log('C-1', acts)
        ours, res = calculate_conformance(log, net)
        pm_net, im, fm = to_pm4py_petri_net(net)
        from pm4py.algo.conformance.tokenreplay import algorithm as token_replay
        theirs = token_replay.apply(to_pm4py_log(log), pm_net, im, fm)[0]
        assert (res[0]['missing_tokens'], res[0]['remaining_tokens'],
                res[0]['produced_tokens'], res[0]['consumed_tokens']) == (
                theirs['missing_tokens'], theirs['remaining_tokens'],
                theirs['produced_tokens'], theirs['consumed_tokens']), acts
        assert abs(ours - theirs['trace_fitness']) < 1e-12, acts
