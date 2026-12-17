"""Deterministic context selection from operator-approved text files only."""
import json
import re
from collections import Counter
from logos_code_architecture import analyze
from logos_code_engineering import validate_path
from logos_code_integration import module_name
from logos_code_neural_bridge import request, MAX_CONTEXT


def terms(text):
    text = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', text)
    return {x for x in re.findall(r'[^\W_]+', text.casefold()) if len(x) >= 2}


def select_context(files, role, task, allowed, writable=(), *, byte_budget=32768, max_files=16):
    """Select complete files, never truncate. No backend call, writes or token claims."""
    if type(byte_budget) is not int or not 1 <= byte_budget <= MAX_CONTEXT:
        raise ValueError('invalid byte budget')
    if type(max_files) is not int or not 1 <= max_files <= 32:
        raise ValueError('invalid file budget')
    allowed, writable = tuple(allowed), tuple(writable)
    if len(allowed) > 2000 or len(set(allowed)) != len(allowed):
        raise ValueError('invalid allowed paths')
    for path in allowed:
        validate_path(path)
        if path not in files:
            raise ValueError('unknown allowed path')
    mandatory = sorted(p for p in writable if p in files)
    if not set(mandatory) <= set(allowed) or len(mandatory) > max_files:
        raise ValueError('mandatory files outside context authorization or budget')
    _, text = request(files, role, task, mandatory, writable)
    used = len(text.encode('utf-8'))
    if used > byte_budget:
        raise ValueError('mandatory context exceeds byte budget')
    words = terms(task)
    scores = {p: 4 * len(words & terms(p)) + len(words & terms(files[p])) for p in allowed}
    # Resolve dependencies only in the authorized subset.
    sources = {p: files[p] for p in allowed if p.endswith('.py')}
    graph = analyze(sources)['dependencies']
    names = {module_name(p): p for p in sources}
    seeds = set(mandatory)
    seeds.update(sorted((p for p in allowed if scores[p]), key=lambda p: (-scores[p], p))[:8])
    related = Counter()
    for source, targets in graph.items():
        for target in targets:
            if names[source] in seeds:
                related[names[target]] += 1
            if names[target] in seeds:
                related[names[source]] += 1
    selected = list(mandatory)
    ranked = sorted((p for p in allowed if p not in mandatory and (scores[p] or related[p])),
                    key=lambda p: (-(4 * scores[p] + min(related[p], 3)), p))
    skipped = 0
    for path in ranked:
        if len(selected) >= max_files:
            skipped += 1
            continue
        # The bridge uses default JSON separators and sorted keys. Adding a
        # member changes byte length by its encoded key/value plus separator.
        entry = json.dumps(path, ensure_ascii=False) + ': ' + json.dumps(files[path], ensure_ascii=False)
        extra = len(entry.encode('utf-8')) + (2 if selected else 0)
        if used + extra > byte_budget:
            skipped += 1
            continue
        selected.append(path)
        used += extra
    _, text = request(files, role, task, selected, writable)
    if len(text.encode('utf-8')) != used:
        raise RuntimeError('context serialization changed')
    return {'selected': selected, 'serialized_bytes': len(text.encode('utf-8')),
            'byte_budget': byte_budget, 'skipped_relevant': skipped,
            'token_count': None, 'runtime_verified': False}
