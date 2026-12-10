"""Small server-owned decoration catalogue; prices are always Kopi Coins."""
SLOTS = [
    {'id': 'window', 'title': 'Window', 'x': 252, 'y': 90},
    {'id': 'door', 'title': 'Door', 'x': 20, 'y': 84},
    {'id': 'shelf', 'title': 'Shelf', 'x': 18, 'y': 106},
    {'id': 'nook', 'title': 'Cosy nook', 'x': 76, 'y': 119},
    {'id': 'coffee_table', 'title': 'Coffee table', 'x': 42, 'y': 124},
    {'id': 'tv_corner', 'title': 'TV corner', 'x': 280, 'y': 116},
    {'id': 'sofa_corner', 'title': 'Sofa corner', 'x': 124, 'y': 100},
    {'id': 'rug_corner', 'title': 'Rug corner', 'x': 226, 'y': 155},
]
ITEMS = [
    {'id': 'window_plant', 'title': 'Window plant', 'price': 8, 'art': 'plant', 'category': 'Greenery',
     'description': 'A little greenery for your BTO.', 'slots': ['window', 'door', 'shelf', 'nook']},
    {'id': 'kopi_cup', 'title': 'Kopi cup', 'price': 5, 'art': 'cup', 'category': 'Keepsakes',
     'description': 'A kopi-break keepsake for home.', 'slots': ['window', 'door', 'shelf', 'nook']},
    {'id': 'tile_display', 'title': 'Tile display', 'price': 12, 'art': 'tile', 'category': 'Keepsakes',
     'description': 'A shophouse-inspired tile on a stand.', 'slots': ['window', 'door', 'shelf', 'nook']},
    {'id': 'orchid_pot', 'title': 'Orchid pot', 'price': 14, 'art': 'orchid', 'category': 'Greenery',
     'description': 'Tiny lilac blooms. A little garden, just for your Pal.', 'slots': ['window', 'door', 'shelf', 'nook']},
    {'id': 'cloud_lamp', 'title': 'Cloud lamp', 'price': 18, 'art': 'cloud', 'category': 'Cosy things',
     'description': 'A sleepy cloud with a soft golden glow.', 'slots': ['window', 'shelf', 'nook']},
    {'id': 'story_books', 'title': 'Story books', 'price': 10, 'art': 'books', 'category': 'Cosy things',
     'description': 'A stack of tiny adventures for a rainy afternoon.', 'slots': ['window', 'door', 'shelf', 'nook']},
    {'id': 'star_cushion', 'title': 'Star cushion', 'price': 16, 'art': 'star', 'category': 'Cosy things',
     'description': 'One very squishy star. Your cosy corner is calling.', 'slots': ['door', 'nook']},
    {'id': 'little_lantern', 'title': 'Little lantern', 'price': 20, 'art': 'lantern', 'category': 'Keepsakes',
     'description': 'A peach-coloured lantern to make evenings feel special.', 'slots': ['window', 'door', 'shelf']},
]
# Keep old slot IDs and placements compatible while expanding the home.
for item in ITEMS:
    item['slots'] += ['coffee_table', 'tv_corner', 'sofa_corner', 'rug_corner'] if item['id'] != 'star_cushion' else ['sofa_corner', 'rug_corner']

# Permanent colour editions keep inventory IDs stable when daily offers rotate.
BASE_ITEMS = list(ITEMS)
for base in BASE_ITEMS:
    for edition in ('rose', 'mint', 'lavender', 'sky', 'peach', 'lemon', 'midnight'):
        ITEMS.append({**base, 'id': base['id']+'_'+edition,
                      'title': edition.title()+' '+base['title'].lower(),
                      'art': base['art']+':'+edition,
                      'description': base['description']+' '+edition.title()+' colour edition.'})

# New silhouettes with real care interactions; original item IDs stay stable.
ITEMS.extend([
    {'id':'rattan_bed','title':'Rattan bed','price':18,'art':'bed','category':'Cosy things','description':'A little nest for naps. Tap to sleep.','slots':list(slot['id'] for slot in SLOTS),'interaction':'sleep'},
    {'id':'snack_bowl','title':'Snack bowl','price':8,'art':'bowl','category':'Keepsakes','description':'Snack time. Tap to feed your pal.','slots':list(slot['id'] for slot in SLOTS),'interaction':'feed'},
    {'id':'play_ball','title':'Striped ball','price':10,'art':'ball','category':'Cosy things','description':'A favourite toy. Tap to play.','slots':list(slot['id'] for slot in SLOTS),'interaction':'play'},
    {'id':'tiny_cactus','title':'Tiny cactus','price':8,'art':'cactus','category':'Greenery','description':'A cheerful little cactus.','slots':list(slot['id'] for slot in SLOTS)},
    {'id':'fern_basket','title':'Fern basket','price':12,'art':'fern','category':'Greenery','description':'Soft leaves in a woven basket.','slots':list(slot['id'] for slot in SLOTS)},
    {'id':'mrt_clock','title':'Station clock','price':15,'art':'clock','category':'Keepsakes','description':'A little station clock for home.','slots':list(slot['id'] for slot in SLOTS)},
])

BY_ITEM = {item['id']: item for item in ITEMS}
BY_SLOT = {slot['id']: slot for slot in SLOTS}


def daily_shop(now=None):
    """Shared, restart-stable daily offers, changing at midnight in Singapore."""
    import hashlib
    import random
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    zone = ZoneInfo('Asia/Singapore')
    now = datetime.now(zone) if now is None else now.astimezone(zone)
    day = now.date().isoformat()
    offers = []
    for category in dict.fromkeys(item['category'] for item in ITEMS):
        seed = hashlib.sha256(('sgpal-shop-v1:'+day+':'+category).encode()).digest()
        rng = random.Random(seed)
        selection = rng.sample([item for item in ITEMS if item['category'] == category], 10)
        for index, item in enumerate(selection):
            offers.append({**item, 'price': 0 if index < 2 else rng.randint(3, 24)})
    tomorrow = datetime.combine(now.date()+timedelta(days=1), datetime.min.time(), zone)
    return {'day': day, 'refreshes_at': tomorrow.isoformat(), 'items': offers}
