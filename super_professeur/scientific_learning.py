"""Bounded, offline scientific learning journal; no training or network calls."""
import hashlib
import json
import re
from copy import deepcopy

MAX_EVENTS = 1000
KINDS = {'proposal', 'evidence', 'review', 'withdrawal'}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def text(value, limit):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit or len(value) > limit:
        raise ValueError('Invalid text')
    return value.strip()


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ValueError('Invalid evidence digest')
    return value


class LearningJournal:
    """Replayable journal. Reviews are supplied assertions, not authenticated proof."""
    def __init__(self, events=()):
        self._events = []
        self._claims = {}
        for event in events:
            if not isinstance(event, dict) or set(event) != {'kind', 'payload', 'previous', 'sha256'}:
                raise ValueError('Invalid event')
            expected = self._append(event['kind'], event['payload'])
            if expected != event:
                raise ValueError('Journal integrity mismatch')

    def _append(self, kind, payload):
        if kind not in KINDS or len(self._events) >= MAX_EVENTS:
            raise ValueError('Invalid event or journal full')
        if not isinstance(payload, dict):
            raise ValueError('Invalid payload')
        fields = {'proposal': {'id','claim','domain','author'}, 'evidence': {'id','artifact','method','outcome'},
                  'review': {'id','reviewer','evidence_head','decision'}, 'withdrawal': {'id','reason'}}
        if set(payload) != fields[kind]:
            raise ValueError('Invalid fields')
        ident = sha(payload['id'])
        if kind == 'proposal':
            claim = text(payload['claim'], 2000); domain = text(payload['domain'], 80); author = text(payload['author'], 100)
            if ident != digest([claim, domain, author]) or ident in self._claims:
                raise ValueError('Duplicate or invalid claim')
            state = {'claim': claim, 'domain': domain, 'author': author, 'status': 'hypothesis', 'evidence': []}
        else:
            if ident not in self._claims:
                raise ValueError('Unknown claim')
            state = deepcopy(self._claims[ident])
            if state['status'] == 'withdrawn':
                raise ValueError('Claim withdrawn')
            if kind == 'evidence':
                artifact = sha(payload['artifact']); text(payload['method'], 2000)
                if payload['outcome'] not in ('supports','refutes','inconclusive') or any(e['artifact'] == artifact for e in state['evidence']):
                    raise ValueError('Invalid or duplicate evidence')
                state['evidence'].append(deepcopy(payload))
                state['status'] = 'contested' if any(e['outcome']=='refutes' for e in state['evidence']) else 'awaiting_review'
            elif kind == 'review':
                reviewer = text(payload['reviewer'],100)
                if reviewer.casefold() == state['author'].casefold() or not state['evidence'] or payload['evidence_head'] != digest(state['evidence']):
                    raise ValueError('Review not independent or evidence changed')
                if payload['decision'] not in ('accept','reject'):
                    raise ValueError('Invalid decision')
                if payload['decision'] == 'accept' and (not any(e['outcome']=='supports' for e in state['evidence']) or any(e['outcome']=='refutes' for e in state['evidence'])):
                    raise ValueError('Insufficient or contradictory evidence')
                state['status'] = 'review_recorded' if payload['decision']=='accept' else 'contested'
            else:
                text(payload['reason'],2000); state['status'] = 'withdrawn'
        event = {'kind':kind,'payload':deepcopy(payload),'previous':self._events[-1]['sha256'] if self._events else '0'*64}
        event['sha256'] = digest(event)
        self._events.append(event); self._claims[ident] = state
        return deepcopy(event)

    def propose(self, claim, domain, author):
        claim,domain,author = text(claim,2000),text(domain,80),text(author,100)
        ident = digest([claim,domain,author])
        self._append('proposal',dict(id=ident,claim=claim,domain=domain,author=author))
        return ident

    def evidence(self, ident, artifact, method, outcome):
        return self._append('evidence',dict(id=ident,artifact=artifact,method=method,outcome=outcome))

    def review(self, ident, reviewer, evidence_head, decision):
        return self._append('review',dict(id=ident,reviewer=reviewer,evidence_head=evidence_head,decision=decision))

    def withdraw(self, ident, reason):
        return self._append('withdrawal',dict(id=ident,reason=reason))

    def state(self, ident):
        state = deepcopy(self._claims[ident])
        return dict(state,evidence_head=digest(state['evidence']),independent_review_authenticated=False,
                    teaching_as_fact=False,training_authorized=False,novelty_verified=False)

    def export(self):
        return deepcopy(self._events)
