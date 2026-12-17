"""Versioned teaching targets and authenticated assessment summaries, not mastery claims."""
import hashlib
import hmac
from collections import defaultdict
if __package__:
    from .logos_code_execution_policy import canonical, sha, require_sha
else:
    from logos_code_execution_policy import canonical, sha, require_sha

VERSION = 'athena-universal-v1'
LEVELS = ('primary', 'secondary', 'university', 'professional', 'advanced', 'research')
# Six progressively scoped targets per discipline; not actual lessons or qualifications.
FAMILIES = {
    'fundamentals': {
        'mathematics': 'arithmetic|algebra and geometry|calculus and linear algebra|numerical modelling|abstract analysis|proof and conjecture',
        'physics': 'motion and matter|forces and energy|mechanics and electromagnetism|physical modelling|quantum and statistical physics|experimental theory testing',
        'chemistry': 'materials and mixtures|atoms and reactions|organic and physical chemistry|analytical methods|reaction modelling|reproducible chemical research',
        'biology': 'living organisms|cells and heredity|genetics and physiology|biological data analysis|systems biology|experimental design',
        'astronomy': 'sky and seasons|solar system|stellar physics|observational analysis|cosmology|astronomical hypothesis testing',
        'statistics': 'counts and charts|probability|inference and regression|sampling and estimation|hierarchical models|method validation',
    },
    'technology': {
        'computing': 'digital literacy|algorithms|data structures|software engineering|distributed systems|computational research',
        'ai': 'pattern recognition|classification basics|machine learning|model evaluation|neural architectures|independent AI research',
        'robotics': 'simple mechanisms|sensors and actuators|kinematics|control integration|autonomous systems|robotics experiments',
        'electronics': 'simple circuits|voltage and current|analog and digital circuits|instrumentation|signal integrity|circuit research',
        'telecommunications': 'communication signals|waves and encoding|signal processing|network design|wireless systems|communications experiments',
        'cybersecurity': 'digital hygiene|access control|secure design|defensive auditing|formal security analysis|authorized security research',
    },
    'engineering': {
        'civil': 'structures|loads and materials|structural mechanics|code-aware design|structural simulation|validated structural research',
        'mechanical': 'machines|mechanical work|thermodynamics|machine design|multiphysics simulation|mechanical research',
        'electrical': 'electrical safety|power basics|electrical machines|power systems|grid modelling|electrical research',
        'industrial': 'workflows|production basics|operations research|quality engineering|systems optimization|industrial experiments',
        'architecture': 'space and forms|technical drawing|building design|accessibility and regulations|building performance|design research',
        'energy': 'energy sources|energy conversion|thermal systems|energy audits|energy system optimization|energy research',
    },
    'nature_health': {
        'medicine': 'health literacy|body systems|clinical science concepts|case reasoning education|evidence appraisal|clinical research methodology',
        'pharmacy': 'medicine safety|drug concepts|pharmacology|medication evidence education|pharmacokinetics|pharmaceutical research',
        'agronomy': 'plants and soil|crop cycles|soil and crop science|farm systems|precision agriculture|field trial design',
        'geology': 'rocks and minerals|earth processes|geological mapping|geotechnical interpretation|geodynamics|geological research',
        'ecology': 'habitats|food webs|population ecology|ecosystem monitoring|ecosystem modelling|ecological research',
        'anatomy': 'body parts|organ systems|regional anatomy|anatomical interpretation|comparative anatomy|anatomical research',
    },
    'humanities': {
        'philosophy': 'questions and reasons|argument analysis|ethics and epistemology|applied ethical analysis|formal argumentation|philosophical inquiry',
        'psychology': 'emotions and learning|behavior concepts|cognitive science|research interpretation|psychometrics|psychological research',
        'history': 'chronology|historical sources|historiography|archival analysis|comparative history|historical research',
        'geography': 'maps and places|climate and population|spatial analysis|GIS applications|spatial modelling|geographical research',
        'sociology': 'communities|social institutions|social theory|survey analysis|comparative social methods|sociological research',
        'linguistics': 'words and sounds|grammar|syntax and phonology|language analysis|computational linguistics|linguistic research',
    },
    'economy_society': {
        'economics': 'needs and exchange|markets|micro and macroeconomics|economic analysis|econometrics|economic research',
        'finance': 'saving and budgeting|risk and interest|financial theory|valuation education|risk modelling|financial research',
        'law': 'rules and rights|legal institutions|legal reasoning|jurisdiction-specific analysis education|comparative legal research|legal scholarship',
        'management': 'teamwork|planning|organizational theory|project management|strategic analysis|management research',
        'accounting': 'income and expenses|double entry|financial statements|audit principles|accounting standards|accounting research',
        'entrepreneurship': 'ideas and needs|business basics|business models|venture planning|innovation analysis|entrepreneurship research',
    },
}


def curriculum():
    rows = []
    for family, disciplines in FAMILIES.items():
        for subject, targets in disciplines.items():
            for i, topic in enumerate(targets.split('|'), 1):
                rows.append({'id': f'{subject}:{i}', 'family': family, 'discipline': subject,
                             'level': i, 'stage': LEVELS[i-1], 'target': topic,
                             'prerequisite': f'{subject}:{i-1}' if i > 1 else None,
                             'status': 'planned'})
    return {'version': VERSION, 'targets': rows, 'curriculum_sha256': sha([VERSION, rows]),
            'expertise_certified': False}


def assessment_message(batch):
    return b'athena-assessment-v1\0' + canonical(batch)


def assess(manifest, batch, tag, key, *, model):
    """Summarize a complete predeclared evaluator batch. Never certify expertise.

    Caller must independently freeze the manifest and ensure rubric quality,
    evaluator independence, data separation and task-level evidence validity.
    """
    require_sha(model)
    require_sha(tag)
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid evaluator key')
    c = curriculum()
    ids = {r['id'] for r in c['targets']}
    if not isinstance(manifest, dict) or not 1 <= len(manifest) <= 20000:
        raise ValueError('invalid manifest')
    for task, target in manifest.items():
        require_sha(task)
        if not isinstance(target, str) or target not in ids:
            raise ValueError('unknown target')
    if (not isinstance(batch, dict) or set(batch) != {'model', 'curriculum', 'manifest', 'results'}
            or batch['model'] != model or batch['curriculum'] != c['curriculum_sha256']
            or batch['manifest'] != sha(manifest)):
        raise ValueError('assessment scope mismatch')
    rows = batch['results']
    if not isinstance(rows, list) or len(rows) != len(manifest):
        raise ValueError('incomplete assessment')
    seen = set()
    scores = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'task', 'passed', 'evidence'}:
            raise ValueError('invalid result')
        task = row['task']
        require_sha(task)
        require_sha(row['evidence'])
        if task not in manifest or task in seen or type(row['passed']) is not bool:
            raise ValueError('unknown, duplicate or invalid result')
        seen.add(task)
        scores[manifest[task]].append(row['passed'])
    expected = hmac.new(key, assessment_message(batch), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, tag):
        raise ValueError('unauthenticated assessment')
    report = {}
    for target in c['targets']:
        ident = target['id']
        values = scores[ident]
        n, passed = len(values), sum(values)
        gate = n >= 30 and passed*5 >= n*4
        prev = target['prerequisite']
        eligible = gate and (prev is None or report[prev]['progression_gate'])
        report[ident] = {'n': n, 'passed': passed, 'numeric_gate': gate,
                         'progression_gate': eligible, 'expertise_certified': False}
    return {'targets': report, 'expertise_certified': False, 'training_authorized': False}
