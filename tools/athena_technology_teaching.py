"""Unified backward-compatible facade for the 36 illustrative technology targets."""
if __package__:
    from . import athena_advanced_technologies as intro
    from . import athena_technology_advanced as advanced
    from .athena_universal_mastery import curriculum
else:
    import athena_advanced_technologies as intro
    import athena_technology_advanced as advanced
    from athena_universal_mastery import curriculum


def _module(target):
    if not isinstance(target, str):
        raise ValueError('unknown technology target')
    if target in intro.LESSONS:
        return intro
    if target in advanced.ADVANCED:
        return advanced
    raise ValueError('unknown technology target')


def lesson(target):
    return _module(target).lesson(target)


def exercise(target, seed):
    return _module(target).exercise(target, seed)


def grade(target, seed, exercise_id, response, unit):
    return _module(target).grade(target, seed, exercise_id, response, unit)


def coverage():
    first, second = set(intro.LESSONS), set(advanced.ADVANCED)
    expected = {r['id'] for r in curriculum()['targets'] if r['family'] == 'technology'}
    if first & second or first | second != expected:
        raise ValueError('technology curriculum mismatch')
    return {'targets_with_example': sorted(expected), 'family_targets': len(expected),
            'intro_targets': len(first), 'advanced_targets': len(second),
            'independent_reviewed': False, 'mastery_certified': False}
