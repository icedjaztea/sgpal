import pytest
from test_accounts import clients
from test_pin_login import save, login
from sgpal.server import SavedProfile

@pytest.mark.parametrize('home', ['terracotta', 'sage', 'lavender'])
def test_home_is_saved_and_restored_with_pin(clients, home):
    a, b, path = clients
    assert save(a).status_code == 200
    response = a.post('/api/adopt', json={'species': 'otter', 'name': 'Kaya', 'bto': home})
    assert response.status_code == 200
    assert response.json()['bto'] == home
    assert a.get('/api/state').json()['bto'] == home
    assert login(b).status_code == 200
    assert b.get('/api/state').json()['bto'] == home
    assert b.get('/api/state').json()['adopted']

@pytest.mark.parametrize('home', ['unknown', '../room', None, 123])
def test_invalid_home_does_not_adopt(clients, home):
    a, _, _ = clients
    assert a.post('/api/adopt', json={'species': 'otter', 'name': 'Kaya', 'bto': home}).status_code == 422
    assert not a.get('/api/state').json()['adopted']

def test_existing_profiles_keep_classic_home():
    legacy = {'species': 'otter', 'name': 'Kaya', 'adopted': True}
    assert SavedProfile.model_validate(legacy).bto == 'classic'
