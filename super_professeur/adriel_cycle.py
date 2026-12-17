"""Operator commands for versioned bibliography, curation and local evaluation."""
import argparse
import asyncio
import json
import re
import time
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote
from .config import Settings
from .contracts import ModelRequest
from .knowledge import Document, Knowledge
from .providers import LocalModel
from .storage import Store
from tools.athena_adriel import TARGETS, references, reserved, sha


def scan(kb, target, search=references):
    if target not in TARGETS:
        raise ValueError('Objectif inconnu')
    result = search(target)
    previous = {d.id:d for d in kb.latest()}
    groups = {}
    for item in result['candidates'].values():
        doi, _, title = item['text'].partition(' — ')
        if re.fullmatch(r'10\.\d{4,9}/[^\s]+', doi) and title.strip():
            groups.setdefault(doi, {}).setdefault(title.strip(), set()).update(item['sources'])
    changes, conflicts = [], []
    for doi, variants in groups.items():
        key = 'ref-' + sha([target,doi])
        old = previous.get(key)
        if old:
            for title, sources in json.loads(old.body)['titles'].items():
                variants.setdefault(title,set()).update(sources)
        if len(variants)>1:
            conflicts.append(key)
        body = json.dumps(dict(doi=doi, titles={k:sorted(v) for k,v in variants.items()}),
                          sort_keys=True, ensure_ascii=False)
        if old and old.body==body:
            continue
        if len(body)>12000:
            result['errors'].append([key,'metadata too long'])
            continue
        changes.append(Document(key, sorted(variants)[0][:200], target, body,
                                'https://doi.org/'+quote(doi,safe='/'),
                                revision=old.revision+1 if old else 1))
    if changes:
        kb.add(changes)
    return dict(target=target, revisions=[d.id for d in changes], conflicts=conflicts,
                errors=result['errors'], checked_at=int(time.time()), promoted=False)


def curate(kb, record):
    """Only an operator can submit a separately written, attributed synthesis."""
    source = next(d for d in kb.latest() if d.id==record['reference'] and d.id.startswith('ref-'))
    if (source.digest != record['digest'] or len(json.loads(source.body)['titles'])!=1
            or record['rights_checked'] is not True or record['evidence_checked'] is not True):
        raise ValueError('Référence modifiée, contradictoire ou non vérifiée')
    key = 'note-'+source.id[4:]
    old = next((d for d in kb.latest() if d.id==key),None)
    doc = Document(key, source.title, source.domain, record['summary'], source.source,
                   'curated_reference', old.revision+1 if old else 1, record['reviewer'])
    if old and old.body == doc.body and old.reviewer == doc.reviewer:
        return old.id
    kb.add([doc])
    return doc.id


def restore(kb, key, revision):
    if not key.startswith('note-'):
        raise ValueError('Seules les synthèses sont restaurables')
    current = next(d for d in kb.latest() if d.id==key)
    with kb.store.connect() as db:
        row = db.execute('SELECT payload,digest FROM knowledge WHERE id=? AND revision=?',
                         (key,revision)).fetchone()
    if not row or revision >= current.revision:
        raise ValueError('Révision antérieure absente')
    doc = Document(**json.loads(row['payload']))
    if doc.digest != row['digest']:
        raise ValueError('Empreinte invalide')
    kb.add([replace(doc,revision=current.revision+1)])
    return current.revision+1


async def evaluate(provider, output):
    prompts = reserved()
    answers = {}
    with Path(output).open('x',encoding='utf8') as log:
        for p in prompts:
            request = ModelRequest('Donne uniquement le nombre ou la fraction exacte sans unité. '
                                   +p['question']+' Unité attendue '+p['unit'],64)
            response = await provider.generate(request)
            answers[p['id']] = response.text.strip()
            print(json.dumps(dict(id=p['id'],provider=response.provider,
                                  answer=response.text, timestamp=int(time.time()))),
                  file=log,flush=True)
    return reserved(answers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--scan',choices=list(TARGETS))
    mode.add_argument('--queue',action='store_true')
    mode.add_argument('--curate',type=Path)
    mode.add_argument('--restore',nargs=2)
    mode.add_argument('--benchmark',type=Path)
    parser.add_argument('--rounds',type=int,choices=range(1,25),default=1)
    args = parser.parse_args()
    config = Settings.from_env()
    if args.benchmark:
        if not config.local_model:
            parser.error('SP_LOCAL_MODEL requis. Aucun modèle lancé.')
        print(json.dumps(asyncio.run(evaluate(LocalModel(config.local_model),args.benchmark))))
        return
    store = Store(config.database)
    store.initialize()
    kb = Knowledge(store)
    kb.initialize()
    if args.scan:
        for i in range(args.rounds):
            result = scan(kb,args.scan)
            print(json.dumps(result,ensure_ascii=False),flush=True)
            if result['errors'] or i+1==args.rounds:
                break
            time.sleep(3600)
    elif args.queue:
        print(json.dumps([dict(reference=d.id,digest=d.digest,source=d.source,
                               metadata=json.loads(d.body),target=d.domain)
                          for d in kb.latest() if d.id.startswith('ref-')],ensure_ascii=False))
    elif args.curate:
        print(curate(kb,json.loads(args.curate.read_text(encoding='utf8'))))
    else:
        print(restore(kb,args.restore[0],int(args.restore[1])))


if __name__=='__main__':
    main()
