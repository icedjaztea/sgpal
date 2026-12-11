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


def test_legacy_care_energy_sleep_and_gentle_absence(game, monkeypatch):
    from core import atomic_json
    client, path=game
    initial=client.get('/api/care').json()
    old={k:v for k,v in initial.items() if k not in ('energy','sleeping','needs_updated')}
    atomic_json(path/'care.json',old)
    assert client.get('/api/care').json()['energy']==75
    assert action(client,'play').json()['energy']==67
    sleeping=action(client,'sleep').json()
    assert sleeping['sleeping']
    monkeypatch.setattr(care.time,'time',lambda:sleeping['needs_updated']+600)
    after=action(client,'tick').json()
    assert after['energy']==87 and after['sleeping']
    assert not action(client,'sleep').json()['sleeping']
    monkeypatch.setattr(care.time,'time',lambda:initial['updated']+86400*7)
    away=action(client,'tick').json()
    assert away['energy']>=20 and away['fullness']>=15
    assert client.get('/api/state').json()['xp']==0


def test_sleep_retry_and_fractional_energy(game, monkeypatch):
    client,_=game
    start=client.get('/api/care').json()['needs_updated']
    request={'operation_id':str(uuid.uuid4()),'action':'sleep'}
    assert client.post('/api/care',json=request).json()['sleeping']
    assert client.post('/api/care',json=request).json()['sleeping']
    monkeypatch.setattr(care.time,'time',lambda:start+30)
    assert action(client,'tick').json()['energy']==75
    monkeypatch.setattr(care.time,'time',lambda:start+61)
    assert action(client,'tick').json()['energy']==77


def test_rename_preserves_pal_and_progress(game):
    client,_=game
    before=client.get('/api/state').json()
    response=client.post('/api/name',json={'name':'Pebble'},headers={'If-Match':before['revision']})
    assert response.status_code==200
    after=response.json()
    assert after['name']=='Pebble' and after['species']==before['species']
    assert after['inventory']==before['inventory'] and after['coins']==before['coins']
    assert client.post('/api/name',json={'name':'   '},headers={'If-Match':after['revision']}).status_code==422


def test_care_objects_move_persist_and_preserve_progress(game):
    client, _ = game
    before = client.get('/api/state').json()
    needs = action(client, 'tick').json()
    for action_name, x, y in [('feed', 70, 180), ('sleep', 180, 200), ('play', 260, 170)]:
        body = {'action': action_name, 'x': x, 'y': y}
        result = client.post('/api/care/place', json=body)
        assert result.status_code == 200, result.text
        assert result.json()['care_positions'][action_name] == {'x': x, 'y': y}
        assert client.post('/api/care/place', json=body).json()['care_positions'] == result.json()['care_positions']
    after = client.get('/api/state').json()
    assert len(after['care_positions']) == 3
    for field in ('coins','xp','inventory','room','name','species'):
        assert after[field] == before[field]
    assert client.get('/api/care').json() == needs
    for body in [{'action':'pet','x':60,'y':180},{'action':'feed','x':True,'y':180},{'action':'feed','x':60,'y':900},{'action':'feed','x':60,'y':180,'owner':'other'}]:
        assert client.post('/api/care/place', json=body).status_code == 422
    assert client.post('/api/care/place', json={'action':'feed','x':60,'y':180},headers={'X-SGPal-CSRF':'bad'}).status_code == 403
