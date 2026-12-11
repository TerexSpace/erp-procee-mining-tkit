"""
Token-based replay for conformance checking.
"""

from typing import Tuple, List, Dict
from erp_processminer.eventlog.structures import EventLog, Trace
from erp_processminer.models.petri_net import PetriNet, Marking, Place, Transition

def get_enabled_transitions(net: PetriNet, marking: Marking) -> List[Transition]:
    """
    Identifies all transitions that are enabled in the current marking.
    A transition is enabled if all its input places have at least one token.
    """
    enabled = []
    for t in net.transitions:
        is_enabled = True
        # Check if all preset places have tokens
        input_places = {arc.source for arc in net.in_arcs(t) if isinstance(arc.source, Place)}
        if not input_places: # Transition with no input places
            continue
            
        for p in input_places:
            if marking[p] < 1:
                is_enabled = False
                break
        if is_enabled:
            enabled.append(t)
    return enabled

def execute_transition(net: PetriNet, marking: Marking, trans: Transition) -> Marking:
    """
    Executes a transition, consuming tokens from input places and producing
    tokens in output places.
    """
    new_marking = Marking(marking.tokens.copy())
    
    # Consume tokens
    input_places = {arc.source for arc in net.in_arcs(trans) if isinstance(arc.source, Place)}
    for p in input_places:
        new_marking[p] -= 1
        
    # Produce tokens
    output_places = {arc.target for arc in net.out_arcs(trans) if isinstance(arc.target, Place)}
    for p in output_places:
        new_marking[p] += 1
        
    return new_marking

def replay_trace(
    net: PetriNet, trace: Trace, initial_marking: Marking, final_marking: Marking
) -> Dict:
    """
    Token-based replay of one trace (Rozinat and van der Aalst, 2008).

    Tokens are counted while the trace is replayed:

    * ``produced`` starts with the tokens of the initial marking and grows by
      the output places of every transition that fires;
    * ``consumed`` grows by the input places of every transition that fires and
      by the tokens of the final marking, which are consumed at the end;
    * ``missing`` counts tokens that had to be created because a place was
      empty when a transition fired or when the final marking was consumed;
    * ``remaining`` counts the tokens left over after the final marking has
      been consumed.

    An event whose activity has no transition in the net cannot be replayed;
    it is counted as one missing and one consumed token.

    fitness = 0.5 * (1 - missing / consumed) + 0.5 * (1 - remaining / produced)
    """
    label_to_trans = {t.label: t for t in net.transitions if t.label is not None}
    marking: Dict = {p: c for p, c in initial_marking.tokens.items() if c}

    produced = sum(marking.values())
    consumed = 0
    missing = 0

    for event in trace:
        t = label_to_trans.get(event.activity)
        if t is None:
            missing += 1
            consumed += 1
            continue
        inputs = {arc.source for arc in net.in_arcs(t) if isinstance(arc.source, Place)}
        outputs = {arc.target for arc in net.out_arcs(t) if isinstance(arc.target, Place)}
        for place in inputs:
            if marking.get(place, 0) < 1:
                missing += 1
                marking[place] = marking.get(place, 0) + 1
            marking[place] -= 1
            consumed += 1
        for place in outputs:
            marking[place] = marking.get(place, 0) + 1
            produced += 1

    for place, count in final_marking.tokens.items():
        have = marking.get(place, 0)
        if have < count:
            missing += count - have
            have = count
        marking[place] = have - count
        consumed += count

    remaining = sum(c for c in marking.values() if c > 0)

    fitness = (
        0.5 * (1 - missing / consumed if consumed > 0 else 1)
        + 0.5 * (1 - remaining / produced if produced > 0 else 1)
    )

    return {
        'fitness': fitness,
        'produced_tokens': produced,
        'consumed_tokens': consumed,
        'missing_tokens': missing,
        'remaining_tokens': remaining,
    }


def calculate_conformance(
    log: EventLog, net: PetriNet
) -> Tuple[float, List[Dict]]:
    """
    Calculates the overall conformance of an event log with respect to a
    Petri net using token-based replay.

    :param log: The event log.
    :param net: The Petri net model.
    :return: A tuple with the average fitness and a list of results per trace.
    """
    # Find the source and sink places of the model
    source_places = [p for p in net.places if not net.in_arcs(p)]
    sink_places = [p for p in net.places if not net.out_arcs(p)]
    
    if not source_places or not sink_places:
        raise ValueError("Petri net must have at least one source and one sink place.")

    initial_marking = Marking({p: 1 for p in source_places})
    final_marking = Marking({p: 1 for p in sink_places})
    
    trace_results = []
    total_fitness = 0.0
    for trace in log:
        result = replay_trace(net, trace, initial_marking, final_marking)
        trace_results.append(result)
        total_fitness += result['fitness']
        
    avg_fitness = total_fitness / len(log) if log else 1.0
    
    return avg_fitness, trace_results