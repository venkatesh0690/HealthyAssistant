"""Local household diary API. All actions run under the server's household lock."""
import calendar
import json
from pathlib import Path
import re
from collections import Counter, defaultdict
from datetime import date,timedelta
from .catalog import BASE,REC,UNITS
from .engine import *

def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS food_profile(id TEXT PRIMARY KEY,source TEXT NOT NULL,confidence TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS food_nutrient(food TEXT REFERENCES food_profile(id),nutrient TEXT,value REAL CHECK(value>=0),PRIMARY KEY(food,nutrient));
    CREATE TABLE IF NOT EXISTS diary_meal(id TEXT PRIMARY KEY,person TEXT,day TEXT,body TEXT);
    CREATE INDEX IF NOT EXISTS diary_person_day ON diary_meal(person,day);
    CREATE TABLE IF NOT EXISTS diary_complete(person TEXT,day TEXT,PRIMARY KEY(person,day));
    CREATE TABLE IF NOT EXISTS diary_saved(person TEXT,name TEXT,items TEXT,PRIMARY KEY(person,name));
    CREATE TABLE IF NOT EXISTS diary_recipe(food TEXT PRIMARY KEY,yield_g REAL,parts TEXT);
    CREATE TABLE IF NOT EXISTS diary_measure(food TEXT,unit TEXT,grams REAL,PRIMARY KEY(food,unit));
    CREATE TABLE IF NOT EXISTS diary_alert(person TEXT,day TEXT,body TEXT,PRIMARY KEY(person,day));
    """)
    db.execute('CREATE TABLE IF NOT EXISTS food_alias(alias TEXT PRIMARY KEY,food TEXT REFERENCES food_profile(id))')
    existing = {r[0] for r in db.execute('SELECT id FROM food_profile').fetchall()}
    profiles_to_add = []
    nutrients_to_add = []
    for row in json.loads(Path(__file__).with_name('sr.json').read_text()):
        if row['id'] not in existing:
            profiles_to_add.append((row['id'],'USDA SR NDB '+row['id'][3:]+' · '+row['name'],'Rounded source record'))
            for k,n in row['values'].items():
                if k in UNITS and n is not None:
                    nutrients_to_add.append((row['id'],k,number(n)))
    for f,v in BASE.items():
        if f not in existing:
            profiles_to_add.append((f,'Kitchen development estimate','Estimated'))
            for k,n in v.items():
                if k in UNITS and n is not None:
                    nutrients_to_add.append((f,k,number(n)))
    if profiles_to_add:
        db.executemany('INSERT OR REPLACE INTO food_profile VALUES(?,?,?)',profiles_to_add)
    if nutrients_to_add:
        db.executemany('INSERT INTO food_nutrient VALUES(?,?,?)',nutrients_to_add)

def store_food(db,f,v,source,confidence):
    db.execute('INSERT OR REPLACE INTO food_profile VALUES(?,?,?)',(f,source,confidence))
    db.execute('DELETE FROM food_nutrient WHERE food=?',(f,))
    db.executemany('INSERT INTO food_nutrient VALUES(?,?,?)',[(f,k,number(n)) for k,n in v.items() if k in UNITS and n is not None])

def catalog(db):
    sources={f:(s,c) for f,s,c in db.execute('SELECT * FROM food_profile')}
    values={f:{} for f in sources}
    for f,k,n in db.execute('SELECT * FROM food_nutrient'): values[f][k]=n
    for f,(_,y,_,parts) in REC.items():
        values[f]=cook(parts,values,y)
        sources[f]=('Regional kitchen recipe estimate','Estimated')
    return values,sources

def meal(items,values,sources):
    if not items or len(items)>100: raise ValueError('Select 1–100 meal items')
    rows=[]; raw=Counter()
    for item in items:
        f=item['food']; g=number(item['grams'],.001,10000)
        rows.append(dict(food=f,grams=g,values=scale(values[f],g),source=sources[f][0],confidence=sources[f][1]))
        if f in REC:
            for base,qty in REC[f][3].items(): raw[base]+=qty*g/REC[f][1]
        else: raw[f]+=g
    return dict(items=rows,values=combine([r['values'] for r in rows]),raw=dict(raw))

def bounds(day,days): return (date.fromisoformat(day)-timedelta(days=days-1)).isoformat()
def records(db,person,day,days):
    return [(d,json.loads(b)) for d,b in db.execute('SELECT day,body FROM diary_meal WHERE person=? AND day BETWEEN ? AND ? ORDER BY day,id',(person,bounds(day,days),day))]
def analytics(db,person,day,goals):
    logs=records(db,person,day,30)
    complete={d for d, in db.execute('SELECT day FROM diary_complete WHERE person=? AND day BETWEEN ? AND ?',(person,bounds(day,30),day))}
    grouped=defaultdict(list)
    for d,m in logs: grouped[d].append(m)
    daily={d:combine([m['values'] for m in meals]) for d,meals in grouped.items()}
    for d,meals in grouped.items(): daily[d]['water_ml']=sum(m.get('water_ml',0) for m in meals)
    recent=grouped.get(day,[])
    known=daily.get(day,{})
    metrics={}
    for k,t in goals.items():
        v=known.get(k)
        contrib=[{'food':i['food'],'grams':i['grams'],'value':i['values'][k]} for m in recent for i in m['items'] if k in i['values']]
        metrics[k]=dict(consumed=v,target=t,remaining=None if v is None else max(0,t-v),percent=None if v is None else 100*v/t,contributors=sorted(contrib,key=lambda x:-x['value']),unit=UNITS[k])
    windows={}; alerts=[]
    for length in [7,14,30]:
        days=[d for d in daily if d>=bounds(day,length) and d in complete]
        stats={}
        for k in dict.fromkeys([*goals,'saturated','omega3','water_ml']):
            t=goals.get(k)
            vals=[daily[d][k] for d in days if k in daily[d]]
            stats[k]=dict(days=len(vals),mean=sum(vals)/len(vals) if vals else None)
            if length==14 and t is not None:
                high=k in ('sodium','added_sugar')
                count=sum(v>1.2*t if high else v<.7*t for v in vals)
                if count>=5: alerts.append(dict(nutrient=k,days=count,kind='above planning limit' if high else 'below planning target'))
        if length==14:
            for k,limit in [('vitamin_d',100),('iron',45)]:
                count=sum(daily[d].get(k,0)>limit for d in days)
                if count>=5: alerts.append(dict(nutrient=k,days=count,kind='Above adult upper level. Review fortified foods and discuss with a clinician.'))
        for a,b in [('calcium','magnesium'),('sodium','potassium')]:
            paired=[daily[d] for d in days if a in daily[d] and b in daily[d]]
            den=sum(x[b] for x in paired)
            stats[a+'_to_'+b]=dict(days=len(paired),mean=sum(x[a] for x in paired)/den if den else None)
        windows[length]=stats
    return dict(metrics=metrics,windows=windows,patterns=alerts,meals=recent,complete=day in complete,unlogged=not recent)

def grocery(db):
    rows={k:json.loads(v) for k,v in db.execute('SELECT k,v FROM records')}
    stock=Counter()
    for k,v in rows.items():
        if k.startswith('stock/'): stock[k[6:]]+=v.get('offset',0)
        elif k.startswith('trip/'):
            parts=k.split('/')
            if len(parts)==3:
                _,month,f=parts
                stock[f]+=PACK.get(f,0)*v.get('count',0)
        elif k.startswith('diary-stock/'): stock[k[12:]]+=v
        elif k.startswith('diary-use/'): stock.subtract(v)
    return stock,rows
PACK=dict(rice=1000,atta=1000,dal=500,chana=500,oats=500,spinach=250,oil=500,curd=500,eggs=6,carrot=500)
def pantry_units(raw):
    result={}
    for f,g in raw.items():
        key='eggs' if f=='egg' else f
        result[key]=g/(.92 if f=='oil' else 50 if f=='egg' else 1)
    return result

def menu_candidates(values,stock,gaps,allowed,minutes=15):
    quick={'ragi malt','egg bhurji','paneer bhurji','raita','chai','filter coffee','buttermilk','roasted makhana','peanut chutney'}
    out=[]
    for f,(_,yield_g,piece,parts) in REC.items():
        if f not in quick or not set(parts)<=allowed: continue
        required={i:g*piece/yield_g for i,g in parts.items()}
        if any(stock.get(i,0)<g for i,g in required.items()): continue
        benefit=sum(min(1,values[f].get(k,0)*piece/100/g) for k,g in gaps.items() if g>0)
        if benefit: out.append(dict(food=f,grams=piece,required=required,score=benefit))
    for f in sorted(allowed & {'curd','almond','guava','peanut','roasted chana','milk'}):
        portion=min(stock.get(f,0),100 if f in ('curd','guava','milk') else 25)
        if portion>0:
            score=sum(min(1,values[f].get(k,0)*portion/100/v) for k,v in gaps.items() if v>0)
            if score: out.append(dict(food=f,grams=portion,required={f:portion},score=score))
    return sorted(out,key=lambda r:-r['score'])

def action(db,op,p):
    values,sources=catalog(db)
    person=str(p.get('person','household')).strip()[:80]
    day=date.fromisoformat(p.get('day',date.today().isoformat())).isoformat()
    if op=='calibrate':
        f=p['food']; unit=p['unit']
        if f not in values or not unit.strip(): raise ValueError('Choose food and unit')
        grams=number(p['grams'],.01,5000)
        db.execute('INSERT OR REPLACE INTO diary_measure VALUES(?,?,?)',(f,unit,grams))
        return dict(grams=grams)
    if op=='catalog': return dict(foods=sorted(values),units=UNITS,sources=sources)
    if op=='parse':
        aliases=dict(db.execute('SELECT alias,food FROM food_alias'))
        return parse(p['text'],values,aliases,{(f,u):g for f,u,g in db.execute('SELECT * FROM diary_measure')})
    if op=='portion':
        row=db.execute('SELECT grams FROM diary_measure WHERE food=? AND unit=?',(p['food'],p['unit'])).fetchone()
        return dict(grams=row[0] if row else measure(p['food'],p['unit']),calibrated=bool(row))
    if op=='preview': return meal(p['items'],values,sources)
    if op=='targets': return targets(p['profile'])
    if op=='share':
        pot=action(db,'pot',p)
        portions=[number(r['grams'],.001) for r in p['members']]
        split_pot(pot['per100'],p['yield_g'],portions)
        parts=dict(p['parts'])
        if 'oil_added_g' in p: parts['oil']=parts.get('oil',0)+number(p['oil_added_g'])-number(p.get('oil_left_g',0))
        result=[]
        for i,r in enumerate(p['members']):
            # Save raw ingredients as weighed plus the cooked nutrient snapshot.
            mid=p['id']+'-'+str(i)
            if not re.fullmatch(r'[a-zA-Z0-9_-]{8,80}',mid): raise ValueError('Invalid pot ID')
            portion=number(r['grams'],.001); nutrients=scale(pot['per100'],portion)
            raw={f:g*portion/p['yield_g'] for f,g in parts.items()}
            m=dict(id=mid,home=True,time=p.get('time',''),water_ml=0,raw=raw,values=nutrients,shared=True,items=[dict(food=p['name'],grams=portion,source='Measured shared pot',confidence='Recipe estimate',values=nutrients)])
            old=db.execute('SELECT person,day,body FROM diary_meal WHERE id=?',(mid,)).fetchone()
            payload=(r['person'],day,json.dumps(m))
            if old and old!=payload: raise ValueError('Pot serving ID already used')
            if not old:
                db.execute('INSERT INTO diary_meal VALUES(?,?,?,?)',(mid,*payload))
                db.execute('INSERT INTO records VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v, revision=records.revision+1',('diary-use/'+mid,json.dumps(pantry_units(raw))))
            result.append(m)
        return result
    if op=='pot':
        parts=dict(p['parts'])
        if 'oil_added_g' in p:
            added=number(p['oil_added_g'])
            parts['oil']=parts.get('oil',0)+added-number(p.get('oil_left_g',0),0,added)
        rates=dict(p.get('retention',{}))
        from .engine import RETENTION
        for f,method in p.get('methods',{}).items(): rates[f]=RETENTION[method]
        cooked=cook(parts,values,p['yield_g'],rates)
        return dict(per100=cooked,total=scale(cooked,p['yield_g']),per_serving=scale(cooked,p['yield_g']/number(p.get('servings',1),1)),shares=split_pot(cooked,p['yield_g'],p.get('portions',[])))
    if op=='label':
        v=label(p['text'],p['basis_g'])
        enriched,est=impute(v,values[p['generic']]) if p.get('generic') else (v,[])
        return dict(per100=enriched,consumed=scale(enriched,p['grams']),estimated=est,ingredients=[w for w in ('palm oil','palmolein','maida','refined wheat flour','liquid glucose','sugar','jaggery') if w in p.get('ingredients','').lower()],sodium_limit_share=scale(enriched,p['grams']).get('sodium',0)/2000 if 'sodium' in enriched else None)
    if op=='custom_recipe':
        name='custom '+p['name'].strip()
        if len(name)<=7 or name in sources: raise ValueError('Choose a new recipe name')
        recipe=action(db,'pot',p)
        raw=dict(p['parts'])
        if any(f in REC or f.startswith('custom ') for f in raw): raise ValueError('Use raw base ingredients for pantry mapping')
        if 'oil_added_g' in p: raw['oil']=raw.get('oil',0)+number(p['oil_added_g'])-number(p.get('oil_left_g',0))
        store_food(db,name,recipe['per100'],'Saved weighed recipe','Recipe estimate')
        db.execute('INSERT INTO diary_recipe VALUES(?,?,?)',(name,number(p['yield_g'],.001),json.dumps(raw)))
        return dict(food=name,**recipe)
    if op=='custom':
        if not p.get('per100') or any(k not in UNITS for k in p['per100']): raise ValueError('Supply recognized nutrients per 100 g')
        f='custom '+p['name'].strip()
        if len(f)<=7 or len(f)>100 or f in sources: raise ValueError('Choose a new food name')
        store_food(db,f,p['per100'],p.get('source','User entry'),'User supplied')
        return dict(food=f)
    if op=='saved': return {k:json.loads(v) for k,v in db.execute('SELECT name,items FROM diary_saved WHERE person=?',(person,))}
    if op=='save':
        snapshot=meal(p['items'],values,sources)
        db.execute('INSERT OR REPLACE INTO diary_saved VALUES(?,?,?)',(person,p['name'],json.dumps(snapshot)))
        return snapshot
    if op=='remove':
        mid=p['id']; old=db.execute('SELECT person,day,body FROM diary_meal WHERE id=?',(mid,)).fetchone()
        if old and (old[0]!=person or old[1]!=day): raise ValueError('Member or date mismatch')
        if old:
            db.execute('DELETE FROM diary_meal WHERE id=?',(mid,))
            db.execute("UPDATE records SET v='{}',revision=revision+1 WHERE k=?",('diary-use/'+mid,))
        return {}
    if op=='log':
        mid=p['id']
        if not re.fullmatch(r'[a-zA-Z0-9_-]{8,80}',mid): raise ValueError('Invalid meal ID')
        m=meal(p['items'],values,sources)
        for f,g in list(m['raw'].items()):
            recipe=db.execute('SELECT yield_g,parts FROM diary_recipe WHERE food=?',(f,)).fetchone()
            if recipe:
                del m['raw'][f]
                for raw,qty in json.loads(recipe[1]).items(): m['raw'][raw]=m['raw'].get(raw,0)+qty*g/recipe[0]
        m.update(id=mid,home=p.get('home') is True,time=p.get('time',''),water_ml=number(p.get('water_ml',0),0,10000))
        row=db.execute('SELECT person,day,body FROM diary_meal WHERE id=?',(mid,)).fetchone()
        if row and (row[0]!=person or row[1]!=day): raise ValueError('Meal ID belongs to another person or date')
        if row and json.loads(row[2])!=m and not p.get('edit'): raise ValueError('Meal ID already used')
        db.execute('INSERT OR REPLACE INTO diary_meal VALUES(?,?,?,?)',(mid,person,day,json.dumps(m)))
        ledger=json.dumps(pantry_units(m['raw']) if m['home'] else {})
        db.execute('INSERT INTO records VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v, revision=records.revision+1 WHERE records.v<>excluded.v',('diary-use/'+mid,ledger))
        return m
    if op=='complete':
        db.execute('INSERT OR IGNORE INTO diary_complete VALUES(?,?)' if p.get('complete') else 'DELETE FROM diary_complete WHERE person=? AND day=?',(person,day))
        return {}
    if op in ('grocery_gaps','labs'):
        goals=targets(p['profile'])['goals']
        result=analytics(db,person,day,goals)
        if op=='labs':
            from .planning import plan_action
            return plan_action('compare_lab',dict(markers=p['markers'],means=result['windows'][30]),values)
        gaps={k:max(0,goals[k]-s['mean']) for k,s in result['windows'][30].items() if k in ('fiber','protein','calcium','magnesium','potassium') and s['days']>=5 and s['mean'] is not None}
        from .planning import plan_action
        return dict(daily_gap=gaps,choices=plan_action('topup',dict(p,daily_gap=gaps),values)[:5] if any(gaps.values()) else [])
    if op=='summary':
        goals=targets(p['profile'])['goals']
        return analytics(db,person,day,goals)
    if op=='carbs':
        if 'items' in p:
            rows=[breakdown(scale(values[i['food']],i['grams']),i.get('gi')) for i in p['items']]
            return dict(items=rows,estimated_gl=sum(x['estimated_gl'] for x in rows) if rows and all(x['estimated_gl'] is not None for x in rows) else None)
        return breakdown(p['values'],p.get('gi'))
    if op=='stock':
        stock,_=grocery(db)
        if 'food' in p:
            f=p['food']
            if f not in values or f in PACK or f=='egg': raise ValueError('Use the grocery Pantry for this staple, or select a catalog ingredient')
            key='diary-stock/'+f
            row=db.execute('SELECT v FROM records WHERE k=?',(key,)).fetchone()
            offset=(json.loads(row[0]) if row else 0)+number(p['grams'])-stock.get(f,0)
            db.execute('INSERT INTO records VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v,revision=records.revision+1',(key,json.dumps(offset)))
            stock,_=grocery(db)
        return dict(stock)
    if op=='recommend':
        stock,rows=grocery(db)
        stock['egg']=stock.pop('eggs',0)*50; stock['oil']*=.92
        stock.update({k:number(v) for k,v in p.get('extra_stock_g',{}).items() if k not in PACK and k!='egg'})
        allowed=set(p.get('allowed',stock))
        household=rows.get('profile') or {}
        allergies=household.get('allergies') if isinstance(household.get('allergies'),list) else []
        if household.get('diet','Vegetarian')!='Omnivore' or 'egg' in allergies: allowed-= {'egg','fish'}
        if 'nut' in allergies or 'peanut' in allergies: allowed-= {'peanut','almond','walnut'}
        if household.get('diet')=='Vegan' or 'milk' in allergies: allowed-= {'curd','paneer','milk','ghee'}
        if 'wheat' in allergies: allowed-= {'atta','maida','semolina'}
        return menu_candidates(values,stock,p['gaps'],allowed)
    if op=='reconcile':
        month=day[:7]; _,rows=grocery(db); bought=Counter()
        for f,pack in PACK.items():
            count=rows.get('trip/'+month+'/'+f,{}).get('count',0)
            if count: bought['egg' if f=='eggs' else f]+=count*pack*(50 if f=='eggs' else .92 if f=='oil' else 1)
        home=[];away=[]
        for b, in db.execute('SELECT body FROM diary_meal WHERE day LIKE ?',(month+'-%',)):
            m=json.loads(b); (home if m['home'] else away).append(m['values'])
        purchased=combine([scale(values.get(f,{}),g) for f,g in bought.items()])
        return dict(purchased=purchased,home=combine(home),away=combine(away),difference={k:v-combine(home)[k] for k,v in purchased.items() if k in combine(home)},scope='Household. Opening stock, leftovers, guests and missing logs can explain differences.')
    from .planning import plan_action
    return plan_action(op,p,values)
