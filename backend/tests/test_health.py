from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from backend.app import main


def test_health_and_database_readiness():
    with TestClient(main.app) as client:
        assert client.get('/health').json() == {'status': 'ok'}
        response = client.get('/ready')
        assert response.status_code == 200
        assert response.json() == {'status': 'ready'}
        assert response.headers['cache-control'] == 'no-store'


def test_readiness_failure_does_not_expose_database_details(monkeypatch):
    def fail():
        raise OperationalError('private query', {}, Exception('private database address'))
    monkeypatch.setattr(main.engine, 'connect', fail)
    with TestClient(main.app) as client:
        response = client.get('/ready')
        assert response.status_code == 503
        assert response.json() == {'status': 'unavailable'}
        assert 'private' not in response.text
        assert client.get('/health').status_code == 200
