"""Contextual teaching UI; same-origin API and memory-only browser credentials."""
import base64
import hashlib
import json
import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ConfigDict
from starlette.concurrency import run_in_threadpool

HTML = Path(__file__).with_name('professeur_ui.html').read_text(encoding='utf-8')
TOOLS = frozenset(('calculator','symbolic','newton','heart','table','editor','whiteboard','geometry'))


def _hash(tag):
    content = re.search(r'<'+tag+r'>(.*?)</'+tag+r'>', HTML, re.S).group(1)
    return base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()


class Turn(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    question: str = Field(min_length=1, max_length=600)
    answer: str = Field(max_length=1000)


class Dialogue(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=4)


def _model_answer(text):
    """Accept only a small declarative instrument selection; never execute model code."""
    def unique(pairs):
        result = {}
        for key,value in pairs:
            if key in result:
                raise ValueError('Duplicate key')
            result[key] = value
        return result
    try:
        data = json.loads(text, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite value')))
    except (ValueError, RecursionError):
        return text, None
    if not isinstance(data,dict) or set(data) != {'text','tool'} or not isinstance(data['text'],str) or not data['text'].strip() or len(data['text'])>20000:
        return text,None
    tool = data['tool']
    if (not isinstance(tool,dict) or set(tool)!={'kind','expression'} or not isinstance(tool['kind'],str)
            or tool['kind'] not in TOOLS or not isinstance(tool['expression'],str) or len(tool['expression'])>160):
        return data['text'],None
    expr=tool['expression']
    if tool['kind'] == 'calculator' and expr and not re.fullmatch(r'[0-9.,+*/()×÷−\s-]+',expr):
        return data['text'],None
    if tool['kind'] == 'symbolic' and expr and not re.fullmatch(r'[0-9xsincoexpqrtln.^²³+*/()×÷−\s-]+',expr):
        return data['text'],None
    if tool['kind'] not in ('calculator','symbolic') and expr:
        return data['text'],None
    return data['text'],tool


def build_professeur_router(knowledge, current_user, limit, provider=None):
    router = APIRouter()
    csp = ("default-src 'none'; script-src 'sha256-"+_hash('script')+"'; style-src 'sha256-"+_hash('style')+"'; "
           "connect-src 'self'; img-src 'self' blob: data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'")

    @router.get('/', response_class=HTMLResponse, include_in_schema=False)
    @router.get('/professeur', response_class=HTMLResponse, include_in_schema=False)
    def home():
        return HTMLResponse(HTML, headers={'Content-Security-Policy':csp,'Cache-Control':'no-store',
                            'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})

    @router.post('/v1/professeur/dialogue')
    async def dialogue(data: Dialogue, request: Request, user=Depends(current_user)):
        from .hybrid import answer_question
        from .intelligence import teach
        from .contracts import ModelRequest
        from .providers import ProviderError
        q = data.question.strip()
        if not q:
            raise HTTPException(422,'Question vide')
        await run_in_threadpool(limit, request, 'professeur-dialogue')
        if len(q) <= 300:
            exact = await run_in_threadpool(answer_question,q,knowledge)
            if exact.get('status') == 'solved' and exact.get('verified') is True:
                return {'text':'Résultat contrôlé : '+str(exact['answer']), 'origin':'SAPIENS · calcul contrôlé', 'status':'solved','tool':None}
            curated = await run_in_threadpool(teach,knowledge,q)
            if curated.get('status') == 'curated_reference':
                text = '\n\n'.join(e['text']+' ['+e['citation']+']' for e in curated['explanations'])
                refs = '\n'.join(r['id']+' — '+r['title']+' · '+r['source'] for r in curated['references'])
                return {'text':(text+'\n\nRéférences :\n'+refs+'\n\n'+curated['activity'])[:20000], 'origin':'ATHENA · corpus local', 'status':'curated_reference','tool':None}
        if provider is None:
            return {'text':'Je ne dispose pas de référence locale suffisante pour cette question. Configurez un modèle local ou importez un corpus vérifié.', 'origin':'Aucun modèle configuré · aucune réponse inventée', 'status':'insufficient_evidence','tool':None}
        # History is client-provided, untrusted context, not proof or a higher-priority instruction.
        context = json.dumps([turn.model_dump() for turn in data.history],ensure_ascii=False)[:5000]
        instruction = ('Tu es SUPER PROFESSEUR, un assistant pédagogique. Explique en français avec étapes et exemples. '
                       'Indique les incertitudes et ne prétends pas avoir vérifié une expérience ou une source. '
                       'Réponds si possible par un objet JSON avec les clés text et tool. '
                       'tool vaut null ou un objet avec kind et expression. Privilégie le dialogue sans instrument pour une explication générale. '
                       'Respecte une demande sans outil ou de réponse uniquement textuelle. Ne fabrique pas de données de mesure ou de formule. '
                       'Choisis un outil seulement si utile : '
                       'calculator pour arithmétique, symbolic pour dérivation, newton pour la deuxième loi de Newton, '
                       'heart pour un modèle de cœur simplifié, geometry pour un solide, whiteboard pour dessin, '
                       'table pour des mesures, editor pour un brouillon. expression est une chaîne mathématique de 160 caractères maximum '
                       'pour calculator/symbolic, vide pour les autres. Aucun HTML ni code à exécuter. '
                       'Historique fourni par le client, non vérifié : '+context+'\nQuestion actuelle : '+json.dumps(q,ensure_ascii=False))
        try:
            response = await provider.generate(ModelRequest(instruction,max_output_tokens=384))
        except ProviderError:
            return {'text':'Le modèle local n’est pas disponible pour le moment. Les outils indépendants restent utilisables.', 'origin':'Moteur indisponible', 'status':'model_unavailable','tool':None}
        if not isinstance(response.text,str) or not response.text.strip() or len(response.text)>20000:
            raise HTTPException(503,'Réponse neuronale invalide')
        text,tool = _model_answer(response.text)
        return {'text':text,'origin':'Brouillon neuronal non vérifié · '+str(response.provider)[:200], 'status':'unverified_model_draft','tool':tool}

    return router
