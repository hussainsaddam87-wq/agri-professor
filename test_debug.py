"""Debug script to find the 500 error in chat_stream."""
import sys, os
sys.path.insert(0, '.')
os.environ['KB_PATH'] = os.path.join('..', 'crop_ai', 'knowledge', 'knowledge_base.json')
os.environ['MODEL_NAME'] = 'cropai-rurtech'
os.environ['GROQ_API_KEY'] = ''

print('1. Testing gdetect...')
try:
    from app.server import gdetect
    d = gdetect('Wheat MSP price 2025')
    print(f'   detected: {d}')
except Exception as e:
    print(f'   FAILED: {e}')

print('2. Testing KB...')
try:
    from app.server import get_kb
    kb = get_kb()
    ctx = kb.retrieve('Wheat MSP price 2025')
    print(f'   context len: {len(ctx)}')
except Exception as e:
    print(f'   FAILED: {e}')

print('3. Testing compute_farming_data...')
try:
    from app.farm_calc import compute_farming_data
    calc = compute_farming_data('Wheat MSP price 2025')
    print(f'   calc len: {len(calc) if calc else 0}')
except Exception as e:
    print(f'   FAILED: {e}')

print('4. Testing build_location_context...')
try:
    from app.server import build_location_context
    loc = build_location_context({})
    print(f'   loc: {repr(loc[:80]) if loc else "empty"}')
except Exception as e:
    print(f'   FAILED: {e}')

print('5. Testing full chat flow...')
try:
    from app.server import app
    with app.test_client() as c:
        r = c.post('/api/chat', json={
            'question': 'Wheat MSP price 2025',
            'lang': 'en',
            'history': [],
            'location': {}
        })
        print(f'   Status: {r.status_code}')
        data = r.get_data(as_text=True)
        print(f'   Response: {data[:500]}')
except Exception as e:
    import traceback
    print(f'   FAILED: {e}')
    traceback.print_exc()
