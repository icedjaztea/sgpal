"""Small persistent, server-owned companion care state."""
import json
import time
import random
from uuid import uuid4
from core import atomic_json


def read(directory):
    path = directory / 'care.json'
    if path.exists():
        value = json.loads(path.read_text())
        value.setdefault('energy', 75)
        value.setdefault('sleeping', False)
        value.setdefault('needs_updated', value['updated'])
        return value
    return {'affection': 40, 'fullness': 40, 'updated': time.time(),
            'digest_at': None, 'messes': [], 'operations': [],
            'energy': 75, 'sleeping': False, 'needs_updated': time.time()}


def act(directory, action, operation_id, mess_id=None):
    care = read(directory)
    if operation_id in care['operations']:
        return care
    now = time.time()
    # Gentle offline care: no death, lost inventory or progress penalties.
    elapsed = max(0, now-care['updated'])
    care['fullness'] = max(15, care['fullness'] - min(30, int(elapsed / 1800)))
    care['updated'] += int(elapsed / 1800) * 1800
    minutes = max(0, int((now-care['needs_updated']) / 60))
    was_sleeping = care['sleeping']
    if was_sleeping:
        care['energy'] = min(100, care['energy'] + minutes * 2)
        if care['energy'] == 100:
            care['sleeping'] = False
    else:
        care['energy'] = max(20, care['energy'] - min(25, minutes // 30))
    # Carry fractional awake intervals forward, rather than losing them on polls.
    step = 60 if was_sleeping else 1800
    care['needs_updated'] += int(max(0, now-care['needs_updated']) / step) * step
    if care['digest_at'] and now >= care['digest_at']:
        if len(care['messes']) < 5:
            care['messes'].append({'id': str(uuid4()), 'x': random.randint(118, 200), 'y': random.randint(148, 158)})
        care['digest_at'] = None
    if action == 'pet':
        care['affection'] = min(100, care['affection'] + 10)
    elif action == 'feed' and care['fullness'] <= 75:
        care['fullness'] = min(100, care['fullness'] + 25)
        care['digest_at'] = care['digest_at'] or now + 30
    elif action == 'play':
        care['sleeping'] = False
        care['affection'] = min(100, care['affection'] + 8)
        care['energy'] = max(20, care['energy'] - 8)
    elif action == 'sleep':
        care['sleeping'] = not care['sleeping']
        care['needs_updated'] = now
    elif action == 'clean':
        care['messes'] = [m for m in care['messes'] if m['id'] != mess_id] if mess_id else []
    care['operations'] = (care['operations'] + [operation_id])[-128:]
    atomic_json(directory / 'care.json', care)
    return care
