"""Citation integrity is deterministic; factual support needs a semantic judge."""
import hashlib
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from ..database import audit, connect, get, new_id, now
from ..provider import Provider

STATUSES = {'SUPPORTED', 'PARTIALLY SUPPORTED', 'CONTRADICTED', 'NOT VERIFIED'}

class JudgeResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['SUPPORTED', 'PARTIALLY SUPPORTED', 'CONTRADICTED', 'NOT VERIFIED']
    explanation: str = Field(min_length=12, max_length=2000)
    quote: str = Field(max_length=3000)

def check_claim(text, item, baseline=False, request_id=None, provider=None):
    stored = get('SELECT * FROM passages WHERE passage_id=?', (item['passage_id'],))
    integrity = bool(stored and stored['text'] == item['text'] and hashlib.sha256(stored['text'].encode()).hexdigest() == item['passage_hash'])
    warnings = []
    if not item.get('effective_date'):
        warnings.append('Reference version date unknown; currency of the range or instruction not established.')
    if not item.get('publication_date'):
        warnings.append('Report or collection date unknown.')
    if not item.get('region'):
        warnings.append('Region unknown; applicability of the reference range requires review.')
    result = {'status': 'NOT VERIFIED', 'explanation': 'Semantic verification unavailable. A real citation is not proof of support.',
              'verifier_method': 'citation_integrity_only', 'citation_integrity': integrity, 'warnings': warnings}
    if not integrity:
        result['explanation'] = 'Citation integrity failed: stored text or SHA-256 does not match.'
    elif baseline:
        result['explanation'] = 'B1 baseline: citation recorded; semantic verification not attempted.'
    else:
        provider = provider or Provider()
        if provider.available:
            try:
                verdict = provider.structured(
                    'Independently judge the atomic claim against the original report passage. SUPPORTED requires every material part; PARTIALLY SUPPORTED only some parts; CONTRADICTED requires explicit opposing text; otherwise NOT VERIFIED. Provide an exact source quote. Do not infer a clinical finding or a current reference range from document presence.',
                    {'claim': text, 'passage': item['text'], 'region': item.get('region'), 'warnings': warnings}, JudgeResult, request_id)
                if verdict.status != 'NOT VERIFIED' and (not verdict.quote.strip() or verdict.quote not in item['text']):
                    raise ValueError('Judge quote not found')
                result.update(status=verdict.status, explanation=verdict.explanation, verifier_method='structured_model_judge')
            except ValueError:
                result['explanation'] = 'Semantic verification failed or returned an invalid quote. Claim remains unverified.'
    return result

def verify(request_id, evidence, workflow, proposed=None):
    # Offline candidate excerpts are explicitly source statements, not synthesized conclusions.
    proposed = proposed if proposed is not None else [
        {'claim_text': item['text'], 'passage_id': item['passage_id']} for item in evidence[:6]]
    items = {e['passage_id']: e for e in evidence}
    claims = []
    for candidate in proposed:
        item = items.get(candidate['passage_id'])
        if not item:
            audit(request_id, 'Evidence Verification Agent', 'invalid_citation_rejected', {'passage_id': candidate['passage_id']})
            continue
        result = check_claim(candidate['claim_text'], item, workflow == 'B1', request_id)
        claim = {**candidate, **result, 'claim_id': new_id('CLM'), 'human_review_required': True}
        claims.append(claim)
    if not claims:
        claims = [{'claim_id': new_id('CLM'), 'claim_text': 'No verified answer can be established from the retrieved evidence.',
                   'passage_id': None, 'status': 'NOT VERIFIED', 'explanation': 'Evidence gap; human review or additional sources needed.',
                   'verifier_method': 'abstention', 'human_review_required': True, 'citation_integrity': False, 'warnings': []}]
    with connect() as db:
        for c in claims:
            db.execute('INSERT INTO claims VALUES (?,?,?,?,?,?,?,?,?)', (c['claim_id'], request_id, c['claim_text'], c['passage_id'], c['status'], c['explanation'] + ' ' + ' '.join(c['warnings']), c['verifier_method'], 1, now()))
    audit(request_id, 'Evidence Verification Agent', 'claims_checked', {'count': len(claims), 'labels': [c['status'] for c in claims], 'citation_integrity': [c['citation_integrity'] for c in claims]})
    return claims

def detect_conflicts(request_id, evidence):
    # Flag potential conflicts for human review; lexical opposition is not contradiction proof.
    conflicts = []
    for i, first in enumerate(evidence):
        for second in evidence[i+1:]:
            a, b = first['text'].lower(), second['text'].lower()
            shared = set(re.findall(r'\w+', a)) & set(re.findall(r'\w+', b))
            dose_conflict = (('twice daily' in a and 'once daily' in b) or ('once daily' in a and 'twice daily' in b))
            if len(shared) >= 6 and dose_conflict:
                record = {'conflict_id': new_id('CON'), 'passage_a': first['passage_id'], 'passage_b': second['passage_id'],
                          'explanation': 'Potential conflict: overlapping report content with opposing twice-daily and once-daily dose wording. Heuristic flag, not a verified contradiction.'}
                conflicts.append(record)
                with connect() as db:
                    db.execute('INSERT INTO conflicts VALUES (?,?,?,?,?,?)', (record['conflict_id'], request_id, record['passage_a'], record['passage_b'], record['explanation'], now()))
    audit(request_id, 'Evidence Verification Agent', 'conflict_screening', {'potential_conflicts': len(conflicts), 'method': 'lexical_opposition_flag'})
    return conflicts
