"""Consolidate fundamental-science software and preflight external exam plans."""
from collections import Counter
import json
from pathlib import Path
import unicodedata
from adriel_identity import identity
from athena_fundamental_advanced import coverage
from athena_science_labs import coverage as lab_coverage
from athena_science_corpus import generate, manifest
from athena_science_evaluation import exam, overlap_check
from athena_universal_mastery import curriculum
from logos_code_execution_policy import canonical, sha, require_sha

KINDS = ('knowledge', 'reasoning', 'transfer')
MIN_PER_KIND = 10


def normalize(prompt):
    return ' '.join(unicodedata.normalize('NFKC', prompt).casefold().split())


def check_export(directory):
    """Compare exact canonical export bytes, not just reported row counts."""
    directory = Path(directory)
    rows = generate()
    expected = manifest(rows)
    for split, values in rows.items():
        data = b''.join(canonical(r)+b'\n' for r in values)
        with (directory/(split+'.jsonl')).open('rb') as stream:
            if stream.read(len(data)+1) != data:
                raise ValueError('corpus export mismatch: '+split)
    with (directory/'manifest.json').open('rb') as stream:
        raw = stream.read(16385)
    if len(raw)>16384 or json.loads(raw)!=expected:
        raise ValueError('manifest mismatch')
    return expected


def readiness(directory):
    c = curriculum()
    targets = {r['id'] for r in c['targets'] if r['family']=='fundamentals'}
    subjects = {r['discipline'] for r in c['targets'] if r['id'] in targets}
    examples = set(coverage()['targets_with_example'])
    labs = set(lab_coverage()['laboratories'])
    diagnostic = exam()
    counts = Counter(t['subject'] for t in diagnostic['tasks'])
    corpus = check_export(directory)
    overlap = overlap_check(generate()['train'])
    if examples != targets or labs != subjects or set(counts)!=subjects or overlap['exact_overlap']:
        raise ValueError('inconsistent science coverage or diagnostic overlap')
    report = {'identity':identity(), 'curriculum_sha256':c['curriculum_sha256'],
              'subjects':sorted(subjects), 'illustrative_targets':len(examples),
              'virtual_labs':len(labs), 'corpus':corpus,
              'diagnostic_tasks':dict(sorted(counts.items())), 'diagnostic_sha256':diagnostic['exam_sha256'],
              'minimum_external_tasks':len(targets)*len(KINDS)*MIN_PER_KIND,
              'software_assets_checked':True, 'independent_exam_completed':False,
              'neural_qualified':False, 'training_authorized':False,
              'blockers':['verified V2 recovery and model loading', 'real isolated execution',
                          'independent scientific review and private exam', 'actual model evaluation']}
    return {**report,'report_sha256':sha(report)}


def preflight_external(tasks, *, model):
    """Structural checks only: caller must provide independent prompts and rubrics.

    Rubric digests do not prove quality; exact prompt checks do not prove novelty.
    Keep real exam answers and prompts outside the training repository.
    """
    require_sha(model)
    targets = set(coverage()['targets_with_example'])
    if not isinstance(tasks,list) or not len(targets)*len(KINDS)*MIN_PER_KIND <= len(tasks) <= 10000:
        raise ValueError('external plan size invalid')
    used = {normalize(r['prompt']) for rows in generate().values() for r in rows}
    used.update(normalize(t['question']) for t in exam()['tasks'])
    counts = Counter()
    private_manifest = {}
    for task in tasks:
        if not isinstance(task,dict) or set(task)!={'target','kind','prompt','rubric_sha256'}:
            raise ValueError('invalid task schema')
        target,kind,prompt = task['target'],task['kind'],task['prompt']
        if (not isinstance(target,str) or target not in targets or kind not in KINDS
                or not isinstance(prompt,str) or not 1 <= len(prompt.strip()) <= 8000):
            raise ValueError('invalid task')
        require_sha(task['rubric_sha256'])
        normalized = normalize(prompt)
        if not normalized or normalized in used:
            raise ValueError('duplicate or known prompt')
        used.add(normalized)
        counts[target,kind] += 1
        private_manifest[sha(task)] = target
    if any(counts[t,k]<MIN_PER_KIND for t in targets for k in KINDS):
        raise ValueError('insufficient assessment coverage')
    return {'model':model,'manifest':private_manifest,'manifest_sha256':sha(private_manifest),
            'tasks':len(tasks),'targets':len(targets),'structural_gate_passed':True,
            'independent_reviewed':False,'semantic_contamination_checked':False,
            'qualified':False,'training_authorized':False}
