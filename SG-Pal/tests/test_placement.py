import uuid
import pytest
from test_gameplay import game


def claim(c):
    shop=c.get('/api/shop').json()
    item=next(i for i in shop['items'] if i['price']==0)
    response=c.post('/api/shop/purchase',json={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'shop_day':shop['day']})
    assert response.json()['status']=='purchased'
    return item


def test_move_save_reload_and_retry(game):
    c,path=game
    from sgpal.gameplay import GameStore
    item=claim(c)
    legacy={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'slot_id':item['slots'][0]}
    assert c.post('/api/room/place',json=legacy).json()['status']=='placed'
    req={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'x':144,'y':120}
    placed=c.post('/api/room/place',json=req).json()
    key=f"position:144:120:{item['id']}"
    assert placed['state']['room']=={key:item['id']}
    assert GameStore(path).state()['room']=={key:item['id']}
    newer={**req,'operation_id':str(uuid.uuid4()),'x':152}
    c.post('/api/room/place',json=newer)
    replay=c.post('/api/room/place',json=req).json()
    assert replay['state']['room']=={f"position:152:120:{item['id']}":item['id']}
    assert c.post('/api/room/place',json={**req,'x':160}).status_code==409


def test_positions_do_not_replace_other_items(game):
    c,_=game
    shop=c.get('/api/shop').json()
    items=[i for i in shop['items'] if i['price']==0][:2]
    for item in items:
        c.post('/api/shop/purchase',json={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'shop_day':shop['day']})
        assert c.post('/api/room/place',json={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'x':144,'y':120}).json()['status']=='placed'
    assert set(c.get('/api/state').json()['room'].values())=={i['id'] for i in items}


@pytest.mark.parametrize('position',[{'x':-1,'y':100},{'x':293,'y':100},{'x':10,'y':161},{'x':10,'y':23},{'x':10},{'x':True,'y':100},{'x':2.5,'y':100},{'x':10,'y':100,'slot_id':'window'}])
def test_invalid_positions_preserve_room(game,position):
    c,_=game;item=claim(c)
    response=c.post('/api/room/place',json={'operation_id':str(uuid.uuid4()),'item_id':item['id'],**position})
    assert response.status_code==422
    assert c.get('/api/state').json()['room']=={}


def test_cannot_place_unowned_item(game):
    c,_=game;item=c.get('/api/shop').json()['items'][0]
    assert c.post('/api/room/place',json={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'x':144,'y':120}).status_code==409
