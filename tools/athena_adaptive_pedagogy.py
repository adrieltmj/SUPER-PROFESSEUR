"""In-memory guided practice with scoped transfer checks, not mastery certification."""
from fractions import Fraction
from copy import deepcopy
from athena_fundamental_advanced import lesson, exercise, grade, coverage
from logos_code_execution_policy import sha

# Fixed conceptual questions need different prompts, not shuffled copies.
ALTERNATES = {
    'biology:1': ('Quel processus utilise la lumière pour former de la matière organique chez les plantes vertes ?',
                  ['Photosynthèse', 'Évaporation', 'Érosion'], 'Photosynthèse'),
    'biology:2': ('Dans un croisement Aa × Aa selon le modèle mendélien simple, quelle est la probabilité du génotype AA ?',
                  [], '1/4'),
    'astronomy:1': ('Quand un hémisphère terrestre est incliné vers le Soleil, comment évolue généralement la durée du jour par rapport à l’hiver ?',
                    ['Elle augmente', 'Elle diminue', 'Elle reste toujours identique'], 'Elle augmente'),
}


class ScienceTutor:
    def __init__(self, target, seed):
        if not isinstance(target, str) or target not in coverage()['targets_with_example']:
            raise ValueError('unknown target')
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('invalid seed')
        self._target, self._seed = target, seed
        self._practice = exercise(target, seed)
        self._transfer_seed = None
        if target in ALTERNATES:
            q, options, _ = ALTERNATES[target]
            public = {'target': target, 'question': q, 'options': list(options),
                      'unit': 'sans unité', 'answer_format': 'option_exacte' if options else 'nombre_ou_fraction'}
            self._transfer = {**public, 'id': sha(public)}
        else:
            for offset in range(1, 129):
                candidate = (seed+offset) % 2**32
                p = exercise(target, candidate)
                if p['question'] != self._practice['question']:
                    self._transfer_seed, self._transfer = candidate, p
                    break
            else:
                raise ValueError('no distinct transfer question')
        self._phase = 'practice'
        self._attempts = self._hints = 0
        self._assisted = False
        self._results = {}

    def status(self):
        question = self._practice if self._phase == 'practice' else self._transfer
        return {'target': self._target, 'phase': self._phase,
                'question': deepcopy(question) if self._phase != 'complete' else None,
                'attempts': self._attempts, 'hints': self._hints,
                'results': dict(self._results), 'near_transfer_observed': self._results.get('transfer') == 'unassisted_first_attempt',
                'mastery_certified': False, 'reasoning_verified': False}

    def _finish(self, result):
        self._results[self._phase] = result
        self._phase = 'transfer' if self._phase == 'practice' else 'complete'
        self._attempts = self._hints = 0
        self._assisted = False

    def act(self, action, question_id, response=None):
        s = self.status()
        if s['question'] is None or question_id != s['question']['id']:
            raise ValueError('stale or completed exercise')
        if action not in ('hint', 'attempt', 'skip') or (action != 'attempt' and response is not None):
            raise ValueError('invalid action')
        if action == 'hint':
            if self._hints >= 1:
                raise ValueError('hint already provided')
            self._hints += 1
            self._assisted = True
            return {**self.status(), 'feedback': lesson(self._target)['explanation']}
        if action == 'skip':
            self._finish('skipped')
            return {**self.status(), 'feedback': 'Exercice passé; aucune réussite enregistrée.'}
        if not isinstance(response, str) or not 1 <= len(response.strip()) <= 64:
            raise ValueError('invalid response')
        if self._phase == 'transfer' and self._target in ALTERNATES:
            _, options, answer = ALTERNATES[self._target]
            if options:
                passed = response.strip() == answer
            else:
                import re
                if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?', response.strip()):
                    raise ValueError('bounded numeric answer required')
                passed = Fraction(response.strip().replace(',', '.')) == Fraction(answer)
        else:
            seed = self._seed if self._phase == 'practice' else self._transfer_seed
            result = grade(self._target, seed, question_id, response)
            passed = result['passed']
        self._attempts += 1
        if passed:
            outcome = 'unassisted_first_attempt' if self._attempts == 1 and not self._assisted else 'correct_after_support_or_retry'
            self._finish(outcome)
            feedback = 'Correct. Explique maintenant pourquoi la méthode fonctionne.'
        elif self._attempts >= 3:
            self._finish('not_demonstrated')
            feedback = 'Trois essais incorrects. Revoir le concept; aucune réussite enregistrée.'
        else:
            feedback = 'Réponse incorrecte. Vérifie les données et la méthode. Un indice est disponible.'
        return {**self.status(), 'feedback': feedback}
