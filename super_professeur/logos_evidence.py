"""Local reviewed evidence ledger: quarantine by default, no automatic learning."""
import hashlib
from pathlib import Path
from .logos_supreme import digest, HEX


def index_sources(root, manifest, reviews):
    """Only UTF-8 text with pinned hashes and explicitly reviewed source metadata."""
    if not isinstance(manifest, dict) or not 1 <= len(manifest) <= 1000 or not isinstance(reviews, dict) or not set(reviews) <= set(manifest):
        raise ValueError('Invalid source manifest')
    root=Path(root)
    if not root.is_dir() or root.is_symlink(): raise ValueError('Invalid source root')
    accepted=[]; quarantined=[]; total=0
    for name, expected in sorted(manifest.items()):
        if not isinstance(name,str) or not name or Path(name).name!=name or not name.endswith('.txt') or not isinstance(expected,str) or not HEX.fullmatch(expected):
            raise ValueError('Invalid source identity')
        p=root/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>1_000_000: raise ValueError('Unsafe source')
        raw=p.read_bytes(); total+=len(raw)
        if total>10_000_000 or hashlib.sha256(raw).hexdigest()!=expected: raise ValueError('Source budget or digest mismatch')
        text=raw.decode('utf-8',errors='strict')
        if '\x00' in text: raise ValueError('Invalid text')
        review=reviews.get(name)
        if not isinstance(review,dict) or set(review)!={'source','license','reviewer','approved'} or review['approved'] is not True or review['license'] not in ('owned','CC0-1.0','CC-BY-4.0','MIT','Apache-2.0') or any(not isinstance(review[k],str) or not 1<=len(review[k].strip())<=512 for k in ('source','reviewer')):
            quarantined.append(name); continue
        accepted.append({'name':name,'sha256':expected,'review':dict(review),'text':text})
    return {'manifest_sha256':digest(manifest),'accepted':accepted,'quarantined':quarantined,'review_authenticity_verified':False,'automatic_training':False}


def retrieve(index, query, limit=5):
    """Exact case-insensitive substring retrieval, not truth or semantic search."""
    if not isinstance(query,str) or not 1<=len(query.strip())<=200 or type(limit) is not int or not 1<=limit<=20: raise ValueError('Invalid retrieval request')
    result=[]; needle=query.strip().casefold()
    for source in index['accepted']:
        for i,line in enumerate(source['text'].splitlines(),1):
            if needle in line.casefold() and len(line)<=2000:
                result.append({'source':source['review']['source'],'sha256':source['sha256'],'line':i,'excerpt':line,'untrusted_data':True})
                if len(result)>=limit: return result
    return result
