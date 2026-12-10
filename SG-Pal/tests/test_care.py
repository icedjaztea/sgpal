"""Care persists independently of rewards and tolerates retries."""
import uuid
from concurrent.futures import ThreadPoolExecutor
from test_gameplay import game
from sgpal import care


def action(client, name, **extra):
    return client.post('/api/care', json={'operation_id': str(uuid.uuid4()), 'action': name, **extra})


def test_pet_feed_digest_clean_reload(game, monkeypatch):
    client, _ = game
    before = client.get('/api/state').json()
    initial = client.get('/api/care').json()
    assert action(client, 'pet').json()['affection'] == 50
    fed = action(client, 'feed').json()
    assert fed['fullness'] == 65
    monkeypatch.setattr(care.time, 'time', lambda: initial['updated'] + 45)
    mess = action(client, 'tick').json()['messes'][0]
    assert 100 <= mess['x'] <= 218
    assert client.get('/api/care').json()['messes'] == [mess]
    assert action(client, 'clean', mess_id=mess['id']).json()['messes'] == []
    assert client.get('/api/state').json() == before


def test_concurrent_retry_and_limits(game):
    client, _ = game
    request = {'operation_id': str(uuid.uuid4()), 'action': 'feed'}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: client.post('/api/care', json=request), range(4)))
    assert all(r.status_code == 200 and r.json()['fullness'] == 65 for r in results)
    for _ in range(12):
        action(client, 'pet')
        action(client, 'feed')
    state = client.get('/api/care').json()
    assert state['affection'] == 100 and state['fullness'] == 90
    assert action(client, 'unknown').status_code == 422


def test_private_care_and_adoption_required(tmp_path, monkeypatch):
    from sgpal import server
    from session_client import SessionClient
    monkeypatch.setattr(server, 'DATA', tmp_path)
    first, second = SessionClient(server.app), SessionClient(server.app)
    assert action(first, 'feed').status_code == 409
    first.post('/api/adopt', json={'species': 'otter', 'name': 'Kaya'})
    second.post('/api/adopt', json={'species': 'mynah', 'name': 'Pip'})
    action(first, 'pet')
    assert first.get('/api/care').json()['affection'] == 50
    assert second.get('/api/care').json()['affection'] == 40
