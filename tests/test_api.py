import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"test.sqlite3")))) as c:
        yield c

def test_health(client):
    assert client.get('/health').json()['status'] == 'ok'

def test_lessons(client):
    assert len(client.get('/lessons').json()) == 3

@pytest.mark.parametrize('lesson_id, answer', [('python-variables','5'),('math-equations','4'),('physics-speed','5.0')])
def test_correct(client,lesson_id, answer):
    data = client.post(f'/lessons/{lesson_id}/attempts', json={'response':answer}).json()
    assert data['correct'] is True
    assert data['mastery'] == 'not_yet_verified'

def test_no_answer_leak(client):
    data = client.get('/lessons/python-variables').json()
    assert 'answer' not in data and 'solution' not in data
    wrong = client.post('/lessons/python-variables/attempts', json={'response':'9'}).json()
    assert not wrong['correct'] and '5' not in wrong['feedback']

def test_hint(client):
    assert client.get('/lessons/math-equations/hints/1').status_code == 200
    assert client.get('/lessons/math-equations/hints/0').status_code == 404

def test_missing(client):
    assert client.get('/lessons/unknown').status_code == 404

@pytest.mark.parametrize('value', ['', 'x'*201])
def test_validation(client,value):
    assert client.post('/lessons/python-variables/attempts', json={'response':value}).status_code == 422

@pytest.mark.parametrize('value', ['NaN','Infinity','abc'])
def test_invalid_numbers(client,value):
    assert client.post('/lessons/python-variables/attempts', json={'response':value}).json()['correct'] is False
