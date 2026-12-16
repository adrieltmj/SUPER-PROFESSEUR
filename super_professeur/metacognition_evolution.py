"""Offline correction proposals from research receipts, never neural updates."""
import hashlib
import json


def digest(value, ascii_only=True):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=ascii_only, allow_nan=False).encode()).hexdigest()


def assess(report):
    if not isinstance(report, dict):
        raise ValueError('Invalid report')
    protocol = report.get('protocol')
    if protocol not in ('identitas-polynomial-cycle-v1', 'identitas-oscillator-cycle-v1', 'prometheus-local-review-v1'):
        raise ValueError('Unsupported protocol')
    body = {k: v for k, v in report.items() if k != 'report_sha256'}
    encoded = json.dumps(body, ensure_ascii=False, allow_nan=False)
    if len(encoded.encode()) > 4*1024*1024:
        raise ValueError('Report exceeds size bound')
    if report.get('report_sha256') != digest(body, protocol != 'prometheus-local-review-v1'):
        raise ValueError('Report checksum mismatch')
    if any(report.get(k) is not False for k in ('training_authorized', 'network_authorized', 'novelty_verified')):
        raise ValueError('Unexpected permission or novelty claim')
    actions = []
    def add(code, priority, reason):
        actions.append(dict(code=code, priority=priority, reason=reason))
    if protocol == 'identitas-polynomial-cycle-v1':
        if report.get('sequence_law_proved') is not False or report.get('reference_authenticated') is not False:
            raise ValueError('Unexpected mathematical scope')
        discovery = report.get('discovery')
        if not isinstance(discovery, dict):
            raise ValueError('Missing discovery')
        status = discovery.get('status')
        lesson = report.get('lesson')
        if status == 'counterexample_found' and lesson is None:
            add('inspect_counterexample', 1, 'Reserved samples contradict candidate; retain the failed hypothesis.')
        elif status == 'no_candidate' and lesson is None:
            add('reconsider_model_family', 2, 'Bounded polynomial search found no candidate.')
        elif status == 'consistent_with_reserved_samples' and isinstance(lesson, dict):
            if lesson.get('status') == 'refuted':
                add('inspect_reference_disagreement', 1, 'Explicit polynomial identity was refuted; reference is not authenticated.')
            elif lesson.get('status') == 'proved':
                add('seek_independent_sequence_evidence', 3, 'Polynomial identity does not prove a law of an unknown sequence.')
            else:
                raise ValueError('Invalid lesson status')
        else:
            raise ValueError('Inconsistent discovery status')
    elif protocol == 'identitas-oscillator-cycle-v1':
        if report.get('simulation_only') is not True or report.get('empirical_validation') is not False:
            raise ValueError('Unexpected physical scope')
        status, adequate = report.get('status'), report.get('numerical_resolution_adequate')
        if status == 'inconclusive_numeric_resolution' and adequate is False:
            add('review_resolution', 1, 'Review convergence and tolerance before drawing conclusions.')
        elif status == 'model_not_supported' and adequate is True:
            add('inspect_model_mismatch', 1, 'Investigate numerical assumptions and model mismatch.')
        elif status == 'consistent_synthetic_model' and adequate is True:
            add('seek_empirical_evidence', 3, 'Synthetic agreement is not an independent physical observation.')
        else:
            raise ValueError('Inconsistent physical status')
    else:
        status = report.get('status')
        refs = report.get('references')
        if not isinstance(refs, list) or len(refs) > 20:
            raise ValueError('Invalid references')
        if status == 'no_matching_local_metadata' and not refs:
            add('expand_bibliography_proposal', 2, 'No matching local metadata; do not infer absence of research.')
        elif status == 'metadata_review_pending' and refs:
            add('review_full_text_and_retractions', 2, 'Bibliographic matches are not verified scientific evidence.')
        else:
            raise ValueError('Inconsistent bibliography status')
    result = dict(protocol='metacognition-correction-v1', source_sha256=report['report_sha256'],
                  actions=actions, receipt_checksum_verified=True, source_authenticated=False,
                  measured_neural_deficit=False, correction_executed=False, automatic_execution=False,
                  training_authorized=False, network_authorized=False, self_modification_authorized=False)
    return dict(result, report_sha256=digest(result))
