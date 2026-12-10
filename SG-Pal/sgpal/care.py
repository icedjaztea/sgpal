"""Small persistent, server-owned companion care state."""
import json
import time
import random
from uuid import uuid4
from core import atomic_json


def read(directory):
    path = directory / 'care.json'
    if path.exists():
        return json.loads(path.read_text())
    return {'affection': 40, 'fullness': 40, 'updated': time.time(),
            'digest_at': None, 'messes': [], 'operations': []}


def act(directory, action, operation_id, mess_id=None):
    care = read(directory)
    if operation_id in care['operations']:
        return care
    now = time.time()
    care['fullness'] = max(0, care['fullness'] - int((now-care['updated']) / 60))
    if care['digest_at'] and now >= care['digest_at']:
        if len(care['messes']) < 5:
            care['messes'].append({'id': str(uuid4()), 'x': random.randint(118, 200), 'y': random.randint(148, 158)})
        care['digest_at'] = None
    if action == 'pet':
        care['affection'] = min(100, care['affection'] + 10)
    elif action == 'feed' and care['fullness'] <= 75:
        care['fullness'] = min(100, care['fullness'] + 25)
        care['digest_at'] = care['digest_at'] or now + 30
    elif action == 'clean':
        care['messes'] = [m for m in care['messes'] if m['id'] != mess_id] if mess_id else []
    # Preserve fractional minutes across frequent pets/polls.
    care['updated'] += int((now-care['updated']) / 60) * 60
    care['operations'] = (care['operations'] + [operation_id])[-128:]
    atomic_json(directory / 'care.json', care)
    return care
