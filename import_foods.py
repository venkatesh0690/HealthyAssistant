"""python import_foods.py {fdc,off,ifct} INPUT [--mapping mapping.json]
IFCT: CSV with operator-specified column mapping. OFF: product JSON/JSONL.
FDC: standard branded/foundation/SR foods JSON. Idempotent source-scoped IDs.
"""
import argparse,csv,json
from pathlib import Path
from server import database,initialize
from diary.engine import convert
from diary.catalog import UNITS
from diary.service import store_food
FDC={1008:'kcal',1003:'protein',1004:'fat',1005:'carbs',1079:'fiber',2000:'sugar',1235:'added_sugar',1258:'saturated',1292:'mufa',1293:'pufa',1087:'calcium',1090:'magnesium',1089:'iron',1092:'potassium',1093:'sodium',1095:'zinc',1190:'folate',1106:'vitamin_a',1162:'vitamin_c',1114:'vitamin_d',1178:'b12',1057:'caffeine'}
OFF={'energy-kcal':'kcal','carbohydrates':'available_carbs','proteins':'protein','fat':'fat','fiber':'fiber','sugars':'sugar','added-sugars':'added_sugar','saturated-fat':'saturated','monounsaturated-fat':'mufa','polyunsaturated-fat':'pufa','vitamin-a':'vitamin_a','vitamin-b12':'b12','vitamin-d':'vitamin_d','vitamin-c':'vitamin_c',**{k:k for k in ('calcium','magnesium','iron','potassium','sodium','zinc')}}
def normalized(source,row,mapping):
    if source=='fdc':
        key=str(row['fdcId']); name=row['description']; v={}
        for entry in row['foodNutrients']:
            spec=entry.get('nutrient',{})
            k=FDC.get(spec.get('id'))
            if k and entry.get('amount') is not None: v[k]=convert(entry['amount'],spec['unitName'],UNITS[k])
    elif source=='off':
        key=str(row['code']); name=row.get('product_name',key); v={}; panel=row['nutriments']
        if row.get('nutrition_data_per')=='100ml': raise ValueError('Convert volume using a confirmed density first')
        for field,k in OFF.items():
            val=panel.get(field+'_100g')
            if val is not None and val!='': v[k]=convert(val,'kcal' if k=='kcal' else 'g',UNITS[k])
        if 'available_carbs' in v and 'fiber' in v: v['carbs']=v['available_carbs']+v['fiber']
    else:
        key=row[mapping['id']]; name=row[mapping['name']]; v={}
        for k,(column,unit) in mapping['columns'].items():
            val=row[column].strip()
            if val and val.lower() not in ('na','nd','-','trace'): v[k]=convert(val,unit,UNITS[k])*100/float(mapping.get('basis_g',100))
        if 'carbs' not in v and 'available_carbs' in v and 'fiber' in v: v['carbs']=v['available_carbs']+v['fiber']
    if 'mufa' in v and 'pufa' in v: v['unsaturated']=v['mufa']+v['pufa']
    return key,name,v
def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',choices=['fdc','off','ifct']);parser.add_argument('input',type=Path);parser.add_argument('--mapping',type=Path)
    args=parser.parse_args()
    if not args.input.is_file():
        raise FileNotFoundError(f"Input file '{args.input}' not found.")
    mapping={}
    if args.mapping:
        if not args.mapping.is_file():
            raise FileNotFoundError(f"Mapping file '{args.mapping}' not found.")
        mapping=json.loads(args.mapping.read_text(encoding='utf-8'))
    initialize()
    with args.input.open(encoding='utf-8-sig') as file,database() as db:
        if args.source=='ifct': rows=csv.DictReader(file)
        elif args.input.suffix=='.jsonl': rows=(json.loads(line) for line in file if line.strip())
        else:
            data=json.load(file)
            rows=data if isinstance(data,list) else next((data[k] for k in ('FoundationFoods','SRLegacyFoods','BrandedFoods','products') if k in data),[data])
        count=0
        for row in rows:
            key,name,v=normalized(args.source,row,mapping)
            if not v: continue
            store_food(db,args.source+'/'+key,v,f'{args.source.upper()} {key} · {name}','Source record')
            source_id=args.source+'/'+key
            for alias in mapping.get('aliases',{}).get(key,[]):
                db.execute('INSERT OR REPLACE INTO food_alias VALUES(?,?)',(alias.strip().lower(),source_id))
            count+=1
    print(f'Imported {count} source records')
if __name__=='__main__': run()
