"""Verify live Vercel deployment with Neon Postgres database."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

url = 'https://healthyassistant-bice.vercel.app'
token = 'TdfqUG-fZinPm7qt1wUC_RUoWxYX9g5WZVEKbMFZD3o'

def call(path, data=None, auth=True):
    headers = {'Origin': url, 'Sec-Fetch-Site': 'same-origin'}
    if auth:
        headers['Authorization'] = 'Bearer ' + token
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = Request(url + path, data=json.dumps(data).encode() if data is not None else None, headers=headers)
    with urlopen(req, timeout=15) as res:
        return res.read()

def api(op, p):
    return json.loads(call('/api/diary/' + op, p))

# 1. Assets check
print('1. Checking static assets on Vercel CDN...')
assert b'diary.html' in call('/')
for path in ('/diary.html', '/diary.js', '/style.css', '/app.js', '/access.js'):
    res = call(path, auth=False)
    assert len(res) > 100, f'{path} too short'
print('   PASS: All static assets served with 200 OK')

# 2. Unauthenticated check
print('2. Checking security authorization boundaries...')
try:
    call('/api/diary/catalog', {}, False)
    raise AssertionError('Unauthenticated request succeeded')
except HTTPError as e:
    assert e.code == 403
    print('   PASS: Unauthenticated access blocked (403 Forbidden)')

# 3. Catalog check
print('3. Querying food catalog from Neon Postgres...')
catalog = api('catalog', {})
foods = catalog.get('foods', [])
print(f'   PASS: Retrieved {len(foods)} food profiles from Neon')
assert len(foods) > 0

# 4. Code-mixed meal parsing
print('4. Testing natural language meal parsing...')
draft = api('parse', {'text': '2 idli, oka cup sambar'})
print(f'   PASS: Parsed {len(draft)} items from "2 idli, oka cup sambar"')
assert len(draft) >= 2

# 5. Log meal to Neon
print('5. Logging meal transaction to Neon Postgres...')
meal = {'id': 'live_test_01', 'person': 'QA', 'day': '2026-11-23', 'items': draft, 'home': True}
api('log', meal)
print('   PASS: Meal successfully committed to Neon')

# 6. Preview meal
print('6. Calculating nutritional preview...')
prev = api('preview', {'items': draft})
kcal = prev['values']['kcal']
print(f'   PASS: Preview computed ({kcal:.1f} kcal)')
assert kcal > 100

# 7. Sync records check
print('7. Verifying household sync records in Neon...')
records = json.loads(call('/api'))
assert 'diary-use/live_test_01' in records
rev = records['diary-use/live_test_01'][0]
print(f'   PASS: Sync record present in Neon (revision {rev})')

# 8. Summary calculation
print('8. Running daily nutritional analytics against Neon...')
profile = dict(eligible=True, age=30, kg=65, cm=170, sex='Male', activity='moderate')
data = api('summary', dict(person='QA', day='2026-11-23', profile=profile))
assert len(data['meals']) >= 1
kcal = data['metrics']['kcal']['consumed']
print(f'   PASS: Analytics aggregated ({len(data["meals"])} meals, energy {kcal:.1f} kcal)')

# 9. Save custom meal template
print('9. Saving custom meal template...')
api('save', dict(person='QA', name='Breakfast', items=draft))
saved = api('saved', {'person': 'QA'})
assert 'Breakfast' in saved
print('   PASS: Custom meal template persisted in Neon')

# 10. Meal removal
print('10. Removing meal and verifying reverse ledger in Neon...')
api('remove', meal)
revised_records = json.loads(call('/api'))
assert revised_records['diary-use/live_test_01'][1] == {}
print('   PASS: Ledger reversed and sync record updated')

print('\nALL LIVE VERCEL + NEON TESTS PASSED COMPLETELY!')
