"""Real recovery credentials/sessions/stores. Only discovery AI is mocked."""
import hashlib
import pytest
from sgpal import accounts, server
from session_client import SessionClient
from test_accounts import clients, adopt
from test_gameplay import discover


def save(c):
    r=c.post('/api/auth/recovery/save');assert r.status_code==200,r.text
    return r.json()['code']

def restore(c,code):return c.post('/api/auth/recovery/restore',json={'code':code})


def test_recovery_progress_isolation_and_friend_visit(clients):
    a,b,path=clients;adopt(a);found=discover(a);before=a.get('/api/state').json();code=save(a)
    assert len(code)==9 and code[4]=='-'
    assert all(ch in accounts.RECOVERY_ALPHABET for ch in code.replace('-',''))
    assert a.get('/api/state').json()==before
    assert a.get('/api/auth/session').json()['recovery_enabled']
    with accounts.Sessions(path).db() as db:
        assert db.execute('SELECT hash FROM recovery').fetchone()[0]==hashlib.sha256(code.encode()).hexdigest()
    assert code.encode() not in (path/'accounts.sqlite3').read_bytes()
    b.get('/api/auth/session')
    old=b.cookies.get(accounts.COOKIE)
    assert restore(b,code).status_code==200
    assert b.cookies.get(accounts.COOKIE)!=old
    assert b.get('/api/state').json()==before
    revoked=SessionClient(server.app);revoked.cookies.set(accounts.COOKIE,old)
    assert not revoked.get('/api/state').json()['adopted']
    c=SessionClient(server.app);adopt(c,'Friend');save(c)
    assert c.get(found['state']['log']['kopi']['photo_url']).status_code==404
    assert c.get('/api/operations/'+found['operation_id']).status_code==404
    ac=a.get('/api/friends').json()['code'];cc=c.get('/api/friends').json()['code']
    assert restore(c,ac).status_code==401
    assert c.get('/api/friends/'+ac+'/room').status_code==403
    from test_friends import seed_existing
    seed_existing(a,c,path,'accepted')
    room=c.get('/api/friends/'+ac+'/room').json()
    assert room['name']=='Kaya' and 'email' not in room and 'coins' not in room
    assert b.get('/api/friends').json()['friends'][0]['code']==cc
    assert b.post('/api/auth/logout').status_code==200
    assert not b.get('/api/state').json()['adopted']
    assert a.get('/api/state').json()==before


def test_unsaved_guest_cancel_and_failure_limit(clients):
    a,b,path=clients;adopt(a);code=save(a);adopt(b,'Other');before=b.get('/api/state').json()
    assert restore(b,code).status_code==409
    assert b.post('/api/auth/logout').status_code==409
    assert b.get('/api/state').json()==before
    other=save(b);assert restore(b,code).status_code==200
    assert restore(b,other).status_code==200
    assert b.get('/api/state').json()==before
    assert b.post('/api/auth/recovery/save').status_code==409
    c=SessionClient(server.app)
    for _ in range(5):assert restore(c,'invalid').status_code==401
    # Fresh Sessions objects read the same durable limit, no in-memory bypass.
    assert restore(c,code).status_code==429
    with accounts.Sessions(path).db() as db:
        assert db.execute('SELECT max(failures) FROM recovery_limits').fetchone()[0]>=5


def test_https_origin_cookie_and_csrf(clients,monkeypatch):
    _,_,path=clients;monkeypatch.setenv('SGPAL_PUBLIC_URL','https://sgpal.example')
    c=SessionClient(server.app,base_url='https://sgpal.example')
    response=c.get('/api/auth/session')
    assert 'Secure' in response.headers['set-cookie'] and 'HttpOnly' in response.headers['set-cookie']
    assert c.post('/api/auth/recovery/save',headers={'Origin':'https://evil.test'}).status_code==403
    assert c.post('/api/auth/recovery/save',headers={'X-SGPal-CSRF':'wrong'}).status_code==403
    assert c.post('/api/auth/recovery/save',headers={'Origin':'https://sgpal.example'}).status_code==200
    assert c.get('/api/state',headers={'Host':'evil.test'}).status_code==400
    assert c.get('/healthz').status_code==200


def test_replace_key_preserves_progress_and_invalidates_only_old_key(clients):
    a,b,path=clients
    adopt(a);discover(a)
    old=save(a)
    before=a.get('/api/state').json()
    assert a.post('/api/auth/recovery/replace',json={'confirmed':False}).status_code==422
    assert a.post('/api/auth/recovery/replace',json={'confirmed':'true'}).status_code==422
    assert a.post('/api/auth/recovery/replace',json={'confirmed':True},headers={'X-SGPal-CSRF':'wrong'}).status_code==403
    result=a.post('/api/auth/recovery/replace',json={'confirmed':True})
    assert result.status_code==200
    new=result.json()['code'];assert new!=old
    assert a.get('/api/state').json()==before
    assert restore(b,old).status_code==401
    assert restore(b,new).status_code==200
    assert b.get('/api/state').json()==before
    # Another active device remains signed in; keys are not stored in plaintext.
    assert a.get('/api/auth/session').json()['signed_in']
    assert new.encode() not in (path/'accounts.sqlite3').read_bytes()


def test_guest_cannot_replace_key_or_choose_another_owner(clients):
    a,b,path=clients;adopt(a);save(a)
    assert b.post('/api/auth/recovery/replace',json={'confirmed':True}).status_code==409
    owner=a.get('/api/auth/session').json()['owner_id']
    assert b.post('/api/auth/recovery/replace',json={'confirmed':True,'owner':owner}).status_code==422
    assert b.post('/api/auth/recovery/replace',json={'confirmed':True},headers={'X-SGPal-Owner':owner}).status_code==409


@pytest.mark.parametrize('style', ['lowercase', 'spaces', 'compact', 'with_prefix'])
def test_short_key_tolerates_typing_formats(clients, style):
    a,b,_=clients;adopt(a);code=save(a)
    typed={'lowercase':code.lower(),'spaces':code.replace('-',' '),'compact':code.replace('-',''),'with_prefix':'SGP-'+code}[style]
    assert restore(b,typed).status_code==200
    assert b.get('/api/state').json()==a.get('/api/state').json()


@pytest.mark.parametrize('legacy', ['SGP-'+('a1b2c3d4'*8), 'SGP-ABCD-1234-EFGH-5678'])
def test_existing_long_key_still_restores(clients, legacy):
    a,b,path=clients;adopt(a);save(a)
    owner=a.get('/api/auth/session').json()['owner_id']
    with accounts.Sessions(path).db() as db:
        db.execute('UPDATE recovery SET hash=? WHERE owner=?',(accounts.digest(legacy),owner))
    assert restore(b,legacy).status_code==200
    assert b.get('/api/state').json()==a.get('/api/state').json()


def test_typo_aliases_normalize_only_short_keys():
    assert accounts.normalize_recovery_code('sgp oiii llll oooo 1111')=='SGP-0111-1111-0000-1111'


def test_short_body_can_start_with_prefix_letters():
    assert accounts.normalize_recovery_code('SGP00123456789AB')=='SGP-SGP0-0123-4567-89AB'


def test_short_key_collision_retries_without_overwriting(clients, monkeypatch):
    a,b,path=clients;adopt(a);adopt(b,'Other')
    codes=iter(['ABCD-1234','ABCD-1234','EFGH-5678'])
    monkeypatch.setattr(accounts,'new_recovery_code',lambda:next(codes))
    assert save(a)=='ABCD-1234'
    assert save(b)=='EFGH-5678'
    with accounts.Sessions(path).db() as db:
        assert db.execute('SELECT count(*) FROM recovery').fetchone()[0]==2
