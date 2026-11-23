"""Exercise the same household link, diary API, and pantry record read as the browser."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    proc=subprocess.Popen([sys.executable,str(root/'server.py')],stdout=subprocess.PIPE,text=True,env=dict(os.environ,PORT='0',GROCERY_DB=tmp+'/db'))
    try:
        url,token=proc.stdout.readline().split()[1].split('/#')
        def call(path,data=None,auth=True):
            req=Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers={'Authorization':'Bearer '+token} if auth else {})
            with urlopen(req,timeout=5) as res:return res.read()
        def api(op,p): return json.loads(call('/api/diary/'+op,p))
        assert b'diary.html' in call('/')
        for path in ('/diary.html','/diary.js','/style.css'): assert len(call(path))>100
        try: call('/api/diary/catalog',{},False);raise AssertionError('Unauthenticated request succeeded')
        except HTTPError as e: assert e.code==403
        draft=api('parse',{'text':'2 idli, oka cup sambar'})
        meal={'id':'integration01','person':'QA','day':'2026-11-23','items':draft,'home':True}
        for i in range(2): api('log',meal)
        assert api('preview',{'items':draft})['values']['kcal']>100
        records=json.loads(call('/api')); assert records['diary-use/integration01'][0]==1
        profile=dict(eligible=True,age=30,kg=65,cm=170,sex='Male',activity='moderate')
        data=api('summary',dict(person='QA',day='2026-11-23',profile=profile))
        assert len(data['meals'])==1 and data['metrics']['calcium']['consumed']>0
        api('save',dict(person='QA',name='Breakfast',items=draft))
        assert 'Breakfast' in api('saved',{'person':'QA'})
        api('remove',meal)
        assert json.loads(call('/api'))['diary-use/integration01'][1]=={}
        print('Household link, assets, auth, code-mixed meal, pantry retry/reversal, dashboard and saved meal passed')
    finally: proc.terminate();proc.wait()
