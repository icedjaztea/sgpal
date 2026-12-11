import pytest
from sgpal import accounts, server
from test_accounts import clients, adopt
from session_client import SessionClient


def save(c, username='kaya', pin='0123'):
    return c.post('/api/auth/pin/save', json={'username':username,'pin':pin})


def login(c, username='KAYA', pin='0123'):
    return c.post('/api/auth/pin/restore', json={'username':username,'pin':pin})


def test_login_preserves_save_rotates_session_and_keeps_backup(clients):
    a,b,path=clients;adopt(a)
    key=a.post('/api/auth/recovery/save').json()['code']
    before=a.get('/api/state').json()
    assert save(a).status_code==200
    assert a.get('/api/auth/session').json()['username']=='kaya'
    b.get('/api/auth/session');old=b.cookies.get(accounts.COOKIE)
    assert login(b).status_code==200
    assert b.cookies.get(accounts.COOKIE)!=old
    assert b.get('/api/state').json()==before
    with accounts.Sessions(path).db() as db:
        row=db.execute('SELECT * FROM pin_accounts').fetchone()
        assert row['pin_hash']!='0123' and len(row['salt'])==32
    c=SessionClient(server.app)
    assert c.post('/api/auth/recovery/restore',json={'code':key}).status_code==200
    assert c.get('/api/state').json()==before


def test_unique_names_change_pin_and_protect_guest(clients):
    a,b,_=clients;adopt(a);adopt(b,'Other')
    assert save(a).status_code==200
    assert save(b,'KAYA').status_code==409
    assert login(b).status_code==409
    assert b.get('/api/state').json()['name']=='Other'
    assert save(a,'kaya','4567').status_code==200
    c=SessionClient(server.app)
    assert login(c).status_code==401
    assert login(c,pin='4567').status_code==200


@pytest.mark.parametrize('body',[{'username':'ab','pin':'1234'},{'username':'hello world','pin':'1234'},{'username':'kaya','pin':'12345'},{'username':'kaya','pin':1234},{'username':'kaya','pin':'abcd'},{'username':'kaya','pin':'1234','owner':'other'}])
def test_invalid_login_input(clients,body):
    a,_,_=clients
    assert a.post('/api/auth/pin/save',json=body).status_code==422


def test_csrf_and_account_limit_cannot_be_reset_with_new_session(clients):
    a,b,path=clients;adopt(a)
    assert a.post('/api/auth/pin/save',json={'username':'kaya','pin':'0123'},headers={'X-SGPal-CSRF':'wrong'}).status_code==403
    assert save(a).status_code==200
    for _ in range(5):
        assert login(SessionClient(server.app),pin='9999').status_code==401
    assert login(b).status_code==429
    assert save(a).status_code==200  # owner can reset locked access
    assert login(b).status_code==200


def test_daily_guess_cap_survives_short_cooldowns(clients, monkeypatch):
    a,b,path=clients;adopt(a);assert save(a).status_code==200
    now=accounts.time.time()
    for batch in range(4):
        monkeypatch.setattr(accounts.time, 'time', lambda: now+batch*901)
        for _ in range(5): assert login(b,pin='9999').status_code==401
    monkeypatch.setattr(accounts.time, 'time', lambda: now+3604)
    assert login(b).status_code==429
    monkeypatch.setattr(accounts.time, 'time', lambda: now+86401)
    assert login(b).status_code==200
