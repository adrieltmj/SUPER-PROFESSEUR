"""Local-only, stateless foundation API. No personal data or credentials stored."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from . import __version__
from .pedagogy import LESSONS, evaluate

app = FastAPI(title="SUPER PROFESSEUR", version=__version__)

class Attempt(BaseModel):
    response: str = Field(min_length=1, max_length=200)


def get_lesson(lesson_id: str):
    lesson = LESSONS.get(lesson_id)
    if lesson is None:
        raise HTTPException(404, "Leçon introuvable")
    return lesson

@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "mode": "deterministic-prototype"}

@app.get("/lessons")
def lessons():
    return [{"id": k, "title": v.title} for k, v in LESSONS.items()]

@app.get("/lessons/{lesson_id}")
def lesson_detail(lesson_id: str):
    lesson = get_lesson(lesson_id)
    return {"title": lesson.title, "explanation": lesson.explanation, "question": lesson.question, "hints_available": len(lesson.hints)}

@app.get("/lessons/{lesson_id}/hints/{index}")
def hint(lesson_id: str, index: int):
    lesson = get_lesson(lesson_id)
    if not 1 <= index <= len(lesson.hints):
        raise HTTPException(404, "Indice introuvable")
    return {"hint": lesson.hints[index - 1]}

@app.post("/lessons/{lesson_id}/attempts")
def attempt(lesson_id: str, attempt: Attempt):
    lesson = get_lesson(lesson_id)
    if evaluate(lesson, attempt.response):
        return {"correct": True, "feedback": lesson.solution, "mastery": "not_yet_verified"}
    return {"correct": False, "feedback": "Essaie de nouveau. Utilise un indice si nécessaire.", "mastery": "not_yet_verified"}
