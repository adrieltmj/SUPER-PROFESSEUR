"""Bounded JSON tool proposals; no model invocation or authorization by model text."""
import json
from math import lcm
from .veritas_supreme import decode, digest
from .mathematical_discovery import discover, rational
from .transcendence import build_lesson
from .identitas_physics import oscillator_cycle
from .theoria import rational as physical_rational

MAX_BYTES = 16384


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key')
        out[key] = value
    return out


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('Invalid integer')


def prepare(raw):
    """Validate proposal only. Digest is a binding, not an authentication token."""
    if not isinstance(raw, str) or len(raw) > MAX_BYTES or len(raw.encode()) > MAX_BYTES:
        raise ValueError('Proposal size exceeded')
    try:
        proposal = json.loads(raw, object_pairs_hook=_pairs)
    except (ValueError, RecursionError) as exc:
        raise ValueError('Invalid JSON proposal') from exc
    if not isinstance(proposal, dict) or set(proposal) != {'tool', 'arguments'}:
        raise ValueError('Invalid proposal schema')
    tool, args = proposal['tool'], proposal['arguments']
    if not isinstance(args, dict):
        raise ValueError('Invalid arguments')
    if tool == 'polynomial_identity':
        if set(args) != {'left','right','variables','language'} or args['language'] not in ('fr','en'):
            raise ValueError('Invalid identity arguments')
        _integer(args['variables'], 1, 3)
        terms = decode(args['left'], args['variables']) + decode(args['right'], args['variables'])
        if lcm(*(c.denominator for _, c in terms)).bit_length() > 4096:
            raise ValueError('Denominator budget exceeded')
    elif tool == 'sequence_discovery':
        if set(args) != {'training','reserved','max_degree'}:
            raise ValueError('Invalid sequence arguments')
        _integer(args['max_degree'], 0, 8)
        a,b = args['training'],args['reserved']
        if not isinstance(a,list) or not isinstance(b,list) or len(a)<4 or len(b)<2 or len(a)+len(b)>64:
            raise ValueError('Invalid sample count')
        for v in a+b:
            rational(v)
    elif tool == 'oscillator_cycle':
        if set(args) != {'fitting','reserved','duration','steps','tolerance'}:
            raise ValueError('Invalid oscillator arguments')
        a,b = args['fitting'],args['reserved']
        if not isinstance(a,list) or not isinstance(b,list) or not 3<=len(a)<=8 or not 2<=len(b)<=8:
            raise ValueError('Invalid amplitude count')
        for v in a+b:
            _integer(v,1,100)
        if len(set(a+b)) != len(a+b):
            raise ValueError('Repeated amplitudes')
        _integer(args['duration'],1,20)
        _integer(args['steps'],20,1000)
        if args['duration']*4 > args['steps'] or not 0<=physical_rational(args['tolerance'])<=1:
            raise ValueError('Invalid resolution or tolerance')
    else:
        raise ValueError('Unsupported tool')
    return dict(proposal=proposal, proposal_sha256=digest(proposal), execution_authorized=False,
                model_invoked=False, training_authorized=False, network_authorized=False)


def execute(raw, approved_sha256=None):
    """Caller must authenticate an operator and bind approval to this proposal.

    This pure offline dispatcher does not authenticate users or enforce single use.
    Never pass a digest supplied by model text as approval.
    """
    prepared = prepare(raw)
    if approved_sha256 != prepared['proposal_sha256']:
        raise PermissionError('Explicit matching caller approval required')
    tool, args = prepared['proposal']['tool'], prepared['proposal']['arguments']
    if tool == 'polynomial_identity':
        result = build_lesson(**args)
    elif tool == 'sequence_discovery':
        result = discover(**args)
    else:
        result = oscillator_cycle(**args)
    report = dict(protocol='sapiens-science-bridge-v1', proposal_sha256=approved_sha256,
                  tool=tool, result=result, model_invoked=False, model_intent_verified=False,
                  training_authorized=False, network_authorized=False,
                  automatic_publication=False, novelty_verified=False)
    return dict(report, report_sha256=digest(report))
