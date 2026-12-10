"""Open-ended discovery contracts, with no paid model calls."""
import json
import uuid
import pytest
from test_gameplay import game, body, result
from sgpal import server, discovery
from sgpal.gameplay import GameStore


def card(confidence='high', key='rain-tree', cid='unknown'):
    return {**result(cid, confidence), 'observation':'A broad-canopied tree shades a path.', 'discovery':{
        'subject_key':key, 'title':'A rain tree', 'category':'Nature',
        'summary':'A spreading tropical shade tree.',
        'singapore_context':'Rain trees are planted along roads and in parks in Singapore.',
        'look_closer':'Look at the leaf shape from the path.',
        'uncertainty':'The species needs a closer view of the leaves.' if confidence != 'high' else ''}}


def save(c, payload=None):
    scan=c.post('/api/scan',json=payload or body()).json()
    response=c.post('/api/confirm',json={'operation_id':scan['operation_id']})
    assert response.status_code==200, response.text
    return scan,response.json()


def test_open_discovery_saved_with_photo_reload_and_no_new_quest(game,monkeypatch):
    c,path=game;monkeypatch.setattr(server,'recognise',lambda *a:card())
    scan,saved=save(c)
    assert scan['status']=='candidate'
    assert saved['reward']=={'xp':10,'coins':5}
    state=GameStore(path).state()
    assert state['discovery_cards']['local:rain-tree']['category']=='Nature'
    assert c.get(state['local_finds'][0]['photo_url']).status_code==200
    assert 'rain-tree' not in state['quest_details']
    assert save(c,body('blue'))[1]['status']=='duplicate'
    assert GameStore(path).state()['xp']==10


@pytest.mark.parametrize('confidence',['medium','low'])
def test_uncertain_notes_can_save_without_discovery_bonus(game,monkeypatch,confidence):
    c,path=game;monkeypatch.setattr(server,'recognise',lambda *a:card(confidence))
    scan,saved=save(c)
    assert scan['status']=='insight'
    assert saved['reward']=={'xp':0,'coins':0}
    assert saved['state']['coins']==1  # existing scan participation reward
    assert GameStore(path).state()['discovery_cards']['local:note-rain-tree']['confidence']==confidence
    assert c.get('/api/operations/'+scan['operation_id']).json()['status']=='confirmed'


def test_curated_discovery_gets_richer_card_without_changing_quests(game,monkeypatch):
    c,_=game;monkeypatch.setattr(server,'recognise',lambda *a:card(cid='kopi'))
    _,saved=save(c)
    assert saved['state']['discoveries']==['kopi']
    assert saved['state']['discovery_cards']['kopi']['summary']
    assert saved['state']['active']=='kopi'


def test_hints_corrections_and_retry_use_persisted_context(game,monkeypatch):
    c,_=game;seen=[]
    def recognise(photo,quest,correction):
        seen.append(correction)
        if len(seen)==1:raise RuntimeError('Temporary failure')
        return card()
    monkeypatch.setattr(server,'recognise',recognise)
    request=body(hint='the tree on the left')
    assert c.post('/api/scan',json=request).status_code==502
    assert c.post('/api/retry',json={'operation_id':request['operation_id']}).json()['status']=='candidate'
    assert seen==[{'hint':'the tree on the left'}]*2
    corrected=c.post('/api/correct',json={'operation_id':str(uuid.uuid4()),'source_operation_id':request['operation_id'],'hint':'look at the leaves'}).json()
    assert corrected['status']=='candidate' and seen[-1]=={'hint':'look at the leaves'}
    assert corrected['state']['coins']==1
    assert c.post('/api/confirm',json={'operation_id':request['operation_id']}).status_code==409
    assert c.post('/api/scan',json=body(hint='x'*241)).status_code==422


def test_same_photo_different_label_cannot_earn_twice(game,monkeypatch):
    c,_=game;monkeypatch.setattr(server,'recognise',lambda *a:card())
    save(c)
    monkeypatch.setattr(server,'recognise',lambda *a:card(key='shade-tree'))
    assert save(c)[1]['status']=='duplicate'
    assert c.get('/api/state').json()['xp']==10


@pytest.mark.parametrize('field,value',[('category','Fake'),('summary',''),('title','x'*101),('subject_key','../../bad')])
def test_invalid_model_card_rolls_back_scan_reward(game,monkeypatch,field,value):
    c,_=game;invalid=card();invalid['discovery'][field]=value
    monkeypatch.setattr(server,'recognise',lambda *a:invalid)
    assert c.post('/api/scan',json=body()).status_code==502
    assert c.get('/api/state').json()['coins']==0


def test_existing_database_additive_upgrade_preserves_progress(game,monkeypatch):
    c,path=game;save(c)
    store=GameStore(path)
    with store.connection() as db:db.execute('DROP TABLE discovery_cards')
    before=store.state()
    assert before['xp']==10 and before['discovery_cards']=={}
    monkeypatch.setattr(server,'recognise',lambda *a:card())
    save(c,body('blue'))
    assert store.state()['xp']==20 and 'kopi' in store.state()['log']


def test_provider_contract_and_refusal_handling(monkeypatch):
    captured={}
    def request(payload,parser):
        captured.update(payload)
        return parser({'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(card())}]}]})
    monkeypatch.setattr(discovery,'request_recognition',request)
    assert discovery.recognise(b'photo',correction={'hint':'tree'})['discovery']['title']=='A rain tree'
    assert captured['store'] is False and captured['text']['format']['strict'] is True
    assert captured['max_output_tokens']>=1500
    for response in [{'status':'incomplete'}, {'status':'completed','output':[{'content':[{'type':'refusal','refusal':'No'}]}]}]:
        with pytest.raises(RuntimeError):discovery.parse_discovery(response)
