from datetime import datetime, timezone
import uuid

from sgpal import commerce
from test_gameplay import game


def test_daily_selection_free_prices_and_singapore_midnight():
    before = commerce.daily_shop(datetime(2026, 12, 10, 15, 59, tzinfo=timezone.utc))
    same = commerce.daily_shop(datetime(2026, 12, 10, 5, tzinfo=timezone.utc))
    after = commerce.daily_shop(datetime(2026, 12, 10, 16, tzinfo=timezone.utc))
    assert before == same
    assert before['day'] == '2026-12-10' and after['day'] == '2026-12-11'
    assert before['refreshes_at'] == '2026-12-11T00:00:00+08:00'
    for category in {i['category'] for i in commerce.ITEMS}:
        old = [i for i in before['items'] if i['category'] == category]
        new = [i for i in after['items'] if i['category'] == category]
        assert len(old) == len({i['id'] for i in old}) == 10
        assert sum(i['price'] == 0 for i in old) == 2
        assert all(i['price'] == 0 or 3 <= i['price'] <= 24 for i in old)
        assert {i['id'] for i in old} != {i['id'] for i in new}
        assert {(i['id'], i['price']) for i in old} != {(i['id'], i['price']) for i in new}


def test_free_claim_rotation_inventory_and_replay(game, monkeypatch):
    c, _ = game
    real_daily = commerce.daily_shop
    today = real_daily(datetime(2026, 12, 10, tzinfo=timezone.utc))
    tomorrow = real_daily(datetime(2026, 12, 11, tzinfo=timezone.utc))
    monkeypatch.setattr(commerce, 'daily_shop', lambda: today)
    shop = c.get('/api/shop').json()
    assert len(shop['items']) == 30 and len(shop['catalogue']) == 64
    item = next(i for i in shop['items'] if i['price'] == 0)
    req = {'operation_id': str(uuid.uuid4()), 'item_id': item['id'], 'shop_day': shop['day']}
    result = c.post('/api/shop/purchase', json=req).json()
    assert result['status'] == 'purchased' and result['charged'] == 0
    assert result['state']['coins'] == 0 and result['state']['inventory'] == [item['id']]
    monkeypatch.setattr(commerce, 'daily_shop', lambda: tomorrow)
    replay = c.post('/api/shop/purchase', json=req).json()
    assert replay['status'] == 'purchased' and replay['charged'] == 0
    placement = c.post('/api/room/place', json={'operation_id': str(uuid.uuid4()), 'item_id':item['id'], 'slot_id':item['slots'][0]})
    assert placement.json()['status'] == 'placed'
    assert item['id'] in {i['id'] for i in c.get('/api/shop').json()['catalogue']}
    stale = next(i for i in today['items'] if i['id'] != item['id'])
    assert c.post('/api/shop/purchase', json={**req,'operation_id':str(uuid.uuid4()), 'item_id':stale['id']}).status_code == 409
    absent = next(i for i in commerce.ITEMS if i['id'] not in {v['id'] for v in tomorrow['items']} and i['id'] != item['id'])
    assert c.post('/api/shop/purchase',json={**req,'operation_id':str(uuid.uuid4()),'item_id':absent['id'],'shop_day':tomorrow['day']}).status_code == 409
    assert c.get('/api/state').json()['coins'] == 0


def test_server_charges_daily_offer_price(game):
    c, _ = game
    from test_gameplay import answer
    for cid in ('kopi','kaya','chope'):
        c.post('/api/quests/answer',json=answer(cid))
    shop=c.get('/api/shop').json()
    item=next(i for i in shop['items'] if i['price']>0)
    req={'operation_id':str(uuid.uuid4()),'item_id':item['id'],'shop_day':shop['day']}
    result=c.post('/api/shop/purchase',json=req).json()
    assert result['charged']==item['price']
    assert result['state']['coins']==30-item['price']
    assert c.post('/api/shop/purchase',json={**req,'operation_id':str(uuid.uuid4()),'price':0}).status_code==422
