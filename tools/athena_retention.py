"""Persistent spaced practice on completed sessions, not certified retention."""
from contextlib import closing
import hashlib
import hmac
import json
import time
from athena_progress import ProgressStore
from athena_fundamental_advanced import exercise, grade
from logos_code_execution_policy import canonical, sha

DAY = 86400
INTERVALS = (1, 3, 7, 14, 30)
MAX_REVIEWS = 8
# Fixed concepts need genuinely different question text, not shuffled options.
CONCEPTS = {
    'biology:1': (
        ('Quel apport énergétique permet la photosynthèse ?', ('Lumière', 'Gravité', 'Son'), 'Lumière'),
        ('Quelle substance organique une plante peut-elle synthétiser par photosynthèse ?', ('Glucose', 'Hélium', 'Sable'), 'Glucose'),
    ),
    'biology:2': (
        ('Dans le modèle Aa × Aa, quelle proportion attendue est hétérozygote ?', ('1/2', '1/4', '1'), '1/2'),
        ('Dans ce croisement, quelle probabilité a un descendant de porter au moins un A ?', ('3/4', '1/4', '0'), '3/4'),
    ),
    'astronomy:1': (
        ('Pourquoi le rayonnement solaire chauffe-t-il davantage une surface lorsqu’il arrive plus perpendiculairement ?', ('Énergie concentrée sur une surface plus petite', 'Soleil plus proche de la Lune', 'Rotation terrestre arrêtée'), 'Énergie concentrée sur une surface plus petite'),
        ('Lorsque l’hémisphère nord connaît l’été, quelle saison connaît généralement l’hémisphère sud ?', ('Hiver', 'Été', 'Printemps'), 'Hiver'),
    ),
}


def next_question(state):
    target = state['target']
    used = set(state['used'])
    if target in CONCEPTS:
        for i, (question, options, _) in enumerate(CONCEPTS[target]):
            if question not in used:
                p = {'target':target, 'question':question, 'options':list(options),
                     'unit':'sans unité', 'answer_format':'option_exacte'}
                return i, {**p, 'id':sha(p)}
    else:
        for offset in range(128):
            seed = (state['seed']+100+len(state['history'])*128+offset) % 2**32
            p = exercise(target, seed)
            if p['question'] not in used:
                return seed, p
    return None, None


class RetentionStore(ProgressStore):
    def __init__(self, path, key, *, clock=lambda: int(time.time())):
        super().__init__(path, key)
        if not callable(clock):
            raise ValueError('clock required')
        self._clock = clock
        with closing(self._connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, payload BLOB NOT NULL, tag TEXT NOT NULL)')

    def _now(self):
        t = self._clock()
        if type(t) is not int or not 0 <= t <= 2**63-1-30*DAY:
            raise ValueError('invalid clock')
        return t

    def _review_tag(self, raw):
        return hmac.new(self._key, b'athena-retention-v1\0'+raw, hashlib.sha256).hexdigest()

    def _read(self, db, ident):
        # Revalidate the original completed practice on every use.
        original, tutor = self._load(db, ident)
        if not self._view(original,tutor)['practice_and_near_transfer_observed']:
            raise ValueError('completed successful practice required')
        row = db.execute('SELECT payload,tag FROM reviews WHERE id=?',(ident,)).fetchone()
        if (row is None or not isinstance(row[0], bytes) or len(row[0]) > 32768
                or not isinstance(row[1],str) or not hmac.compare_digest(self._review_tag(row[0]),row[1])):
            raise ValueError('missing or unauthenticated review')
        s = json.loads(row[0])
        if (s['id'] != ident or s['version'] != 'athena-retention-v1' or s['origin'] != sha(original)
                or len(s['history']) > MAX_REVIEWS):
            raise ValueError('review scope mismatch')
        return s

    def _write(self, db, s, *, new=False):
        raw = canonical(s)
        db.execute('INSERT INTO reviews (payload,tag,id) VALUES (?,?,?)' if new else
                   'UPDATE reviews SET payload=?,tag=? WHERE id=?', (raw,self._review_tag(raw),s['id']))

    def _status(self, s, now):
        if now < s['last_at']:
            raise ValueError('clock moved backwards')
        exhausted = len(s['history']) >= MAX_REVIEWS or next_question(s)[1] is None
        due = not exhausted and now >= s['due_at']
        return {'session_id':s['id'], 'target':s['target'], 'revision':len(s['history']),
                'due_at':None if exhausted else s['due_at'], 'due':due, 'exhausted':exhausted,
                'question':next_question(s)[1] if due else None,
                'consecutive_correct':s['streak'], 'review_count':len(s['history']),
                'delayed_correct_count':sum(r['passed'] for r in s['history']),
                'learner_identity_verified':False,'retention_certified':False,'mastery_certified':False}

    def enroll(self, ident):
        now = self._now()
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            original,tutor = self._load(db,ident)
            if not self._view(original,tutor)['practice_and_near_transfer_observed']:
                raise ValueError('completed successful practice required')
            if db.execute('SELECT 1 FROM reviews WHERE id=?',(ident,)).fetchone():
                raise ValueError('already enrolled')
            s = {'id':ident,'version':'athena-retention-v1','origin':sha(original),
                 'target':original['target'],'seed':original['seed'],'last_at':now,'due_at':now+DAY,
                 'used':[tutor._practice['question'],tutor._transfer['question']], 'history':[], 'streak':0}
            self._write(db,s,new=True)
            return self._status(s,now)

    def review_status(self, ident):
        with closing(self._connect()) as db:
            return self._status(self._read(db,ident),self._now())

    def submit(self, ident, revision, question_id, response):
        if type(revision) is not int or not isinstance(response,str) or not 1 <= len(response.strip()) <= 64:
            raise ValueError('invalid review response')
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            s = self._read(db,ident)
            now = self._now()
            status = self._status(s,now)
            if revision != status['revision'] or not status['due'] or question_id != status['question']['id']:
                raise ValueError('stale or premature review')
            seed,p = next_question(s)
            if s['target'] in CONCEPTS:
                passed = response.strip() == CONCEPTS[s['target']][seed][2]
            else:
                passed = grade(s['target'],seed,p['id'],response)['passed']
            s['streak'] = s['streak']+1 if passed else 0
            s['last_at'], s['due_at'] = now, now+DAY*INTERVALS[min(s['streak'],len(INTERVALS)-1)]
            s['used'].append(p['question'])
            s['history'].append({'at':now,'passed':passed,'question_id':p['id']})
            self._write(db,s)
            return {**self._status(s,now),'passed':passed}
