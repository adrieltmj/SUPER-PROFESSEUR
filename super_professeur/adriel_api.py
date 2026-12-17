"""Authenticated practice with per-user records and a standalone local lab."""
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field


SCHEMA = 'CREATE TABLE IF NOT EXISTS adriel_practice (uid INTEGER REFERENCES users(id) ON DELETE CASCADE, qid TEXT, tries INTEGER, passed INTEGER, PRIMARY KEY(uid,qid))'


class Answer(BaseModel):
    value: str = Field(min_length=1,max_length=128)


def router(store, current_user, knowledge):
    from tools.athena_adriel import questions, correct, TARGETS
    routes = APIRouter(prefix='/adriel')
    bank = {p['id']:(p,a,n) for p,a,n in questions()}
    ordered = sorted(bank, key=lambda i: (TARGETS[bank[i][0]['target']]['level'],
                                          bank[i][0]['target']))

    @routes.get('',response_class=HTMLResponse)
    def studio():
        return Path(__file__).with_name('adriel.html').read_text(encoding='utf8')

    @routes.get('/practice')
    def practice(user=Depends(current_user)):
        with store.connect() as db:
            db.execute(SCHEMA)
            state = {row['qid']:dict(tries=row['tries'],passed=bool(row['passed']))
                     for row in db.execute('SELECT * FROM adriel_practice WHERE uid=?',(user['id'],))}
        return [dict(**bank[i][0],**state.get(i,dict(tries=0,passed=False))) for i in ordered]

    @routes.post('/practice/{qid}')
    def attempt(qid:str, data:Answer, user=Depends(current_user)):
        if qid not in bank or not data.value.strip():
            raise HTTPException(400,'Question ou réponse invalide')
        p,a,n = bank[qid]
        passed = correct(data.value,a,p['options'])
        with store.connect() as db:
            db.execute(SCHEMA)
            db.execute('INSERT INTO adriel_practice VALUES(?,?,1,?) ON CONFLICT(uid,qid) DO UPDATE SET tries=tries+1, passed=excluded.passed',
                       (user['id'],qid,int(passed)))
            tries = db.execute('SELECT tries FROM adriel_practice WHERE uid=? AND qid=?',
                               (user['id'],qid)).fetchone()[0]
        reveal = passed or tries>=2
        return dict(passed=passed,tries=tries,explanation=n if reveal else 'Essaie encore en vérifiant les données.',
                    answer=a if reveal else None,mastery_certified=False)

    @routes.get('/notes/{target}')
    def notes(target:str,user=Depends(current_user)):
        if target not in TARGETS:
            raise HTTPException(404)
        return [dict(title=d.title,body=d.body,source=d.source,revision=d.revision)
                for d in knowledge.latest() if d.domain==target and d.status=='curated_reference'
                and d.id.startswith('note-')][:5]
    return routes
