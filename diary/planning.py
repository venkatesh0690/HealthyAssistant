from collections import Counter
from .catalog import REC
from .engine import breakdown,number,scale
DENSITY=('protein','fiber','calcium','magnesium','potassium')
SEASONS={'winter':['spinach','greens','carrot','peas','amla'],'summer':['gourd','cucumber','melon','curd'],'monsoon':['gourd','okra','greens','ginger']}
def ranking(values,prices,allowed,gaps):
    rows=[]
    for f in sorted(allowed):
        if f not in prices or f not in values: continue
        price=number(prices[f],.001)
        data=values[f]
        ten=scale(data,10000/price) # input rupees/kg, so 10 rupees buys 10000/price g
        kcal=scale(data,10000/data['kcal']) if data.get('kcal') else {}
        score=sum(min(1,ten.get(k,0)/v) for k,v in gaps.items() if v>0)
        rows.append(dict(food=f,per10={k:ten.get(k) for k in DENSITY},per100kcal={k:kcal.get(k) for k in DENSITY},score=score))
    return sorted(rows,key=lambda r:-r['score'])
def plan_action(op,p,values):
    if op=='density': return ranking(values,p['rupees_kg'],p['allowed'],p['gaps'])
    if op=='kirana':
        # Allocate finite increments against aggregate outstanding targets, subject to user-entered caps.
        days=number(p['days'],1,31)
        remaining=Counter()
        for goals in p['people']:
            for k,v in goals.items():
                if k in ('kcal',*DENSITY): remaining[k]+=days*number(v)
        qty=Counter(); cash=number(p['budget']); caps=p['max_grams']; prices=p['rupees_kg']
        for f,g in p.get('use_existing',{}).items():
            remaining.subtract(scale(values[f],g))
        for _ in range(12000):
            choices=[]
            for f,cap in caps.items():
                price=number(prices[f],.001)
                step=min(25,number(cap)-qty[f],cash*1000/price)
                if step<.01: continue
                data=scale(values[f],step)
                score=sum(min(max(0,v),data.get(k,0))/max(1,v) for k,v in remaining.items() if v>0)/(step*price/1000)
                if score>0: choices.append((score,f,step))
            if not choices: break
            _,f,g=max(choices); qty[f]+=g; cash-=g*prices[f]/1000
            remaining.subtract(scale(values[f],g))
        return dict(buy_grams=dict(qty),unfilled={k:v for k,v in remaining.items() if v>0},unspent=max(0,cash))
    if op=='topup':
        rows=ranking(values,p['rupees_kg'],p['allowed'],p['daily_gap'])
        out=[]
        for row in rows:
            if row['score']<=0: continue
            f=row['food']; g=number(p['serving_g'][f],1,500)
            out.append(dict(food=f,serving_g=g,monthly_buy_g=max(0,g*number(p['times_month'],1,31)-number(p.get('stock_g',{}).get(f,0))),nutrients=scale(values[f],g)))
        return out
    if op=='season':
        names=SEASONS[p['season']]
        return [dict(food=f,weekly_g=number(p.get('daily_g',75))*7/len(names),per100=values[f],rupees_kg=p.get('rupees_kg',{}).get(f)) for f in names]
    if op=='snacks':
        original=scale(values[p['food']],p['grams'])
        return [dict(food=f,grams=g,values=scale(values[f],g),change={k:scale(values[f],g)[k]-v for k,v in original.items() if k in values[f]}) for f,g in p['alternatives'].items()]
    if op=='sodium':
        n=scale(values[p['food']],p['grams'])
        return dict(sodium_mg=n.get('sodium'),daily_limit_pct=n['sodium']/20 if 'sodium' in n else None)
    if op=='festival':
        # Replace one scheduled meal. Keep the rest of the week at its usual portions.
        week=[dict(x) for x in p['week']]
        if len(week)!=7: raise ValueError('Provide seven daily menus')
        week[int(number(p['index'],0,6))]=p['festival_menu']
        basket=Counter(); daily=[]
        from .engine import combine
        for menu in week:
            daily.append(combine([scale(values[f],g) for f,g in menu.items()]))
            for f,g in menu.items():
                if f in REC:
                    for raw,amount in REC[f][3].items(): basket[raw]+=amount*g/REC[f][1]
                else: basket[f]+=g
        return dict(week=week,daily=daily,raw_g=dict(basket))
    if op=='swap':
        a,b=[scale(values[p[k]],number(p['grams'])) for k in ('old','new')]
        gl=[breakdown(v,gi)['estimated_gl'] for v,gi in zip([a,b],[p.get('old_gi'),p.get('new_gi')])]
        return dict(fiber_change=b['fiber']-a['fiber'],gl_change=gl[1]-gl[0] if None not in gl else None)
    if op=='oils':
        total=Counter(); missing=set()
        for row in p['bottles']:
            grams=(number(row['opening_g'])+number(row['bought_g'])-number(row['closing_g']))*number(row.get('eaten_fraction',1),0,1)
            number(grams)
            for k in ('fat','saturated','mufa','pufa'):
                if k in row['per100']: total[k]+=number(row['per100'][k],0,100)*grams/100
                else: missing.add(k)
        return {k:None if k in missing else total[k]/number(p['person_days'],1) for k in ('fat','saturated','mufa','pufa')}
    if op=='beverage':
        cups=number(p['cups'],0,50)
        parts={p['brew']:number(p['brew_g']),p['milk_food']:number(p['milk_g']),p.get('sweetener','sugar'):number(p['sweetener_g'])}
        from .engine import combine
        ingredients=[scale(values[f],v*cups) for f,v in parts.items() if v]
        n=combine(ingredients)
        n.update(added_sugar=cups*number(p['sweetener_g'])*values[p.get('sweetener','sugar')]['added_sugar']/100,caffeine=values[p['brew']].get('caffeine',0)*parts[p['brew']]*cups/100)
        return n
    if op=='compare_lab':
        links={'HbA1c':['fiber','carbs'],'LDL':['fiber','saturated'],'HDL':['fat'],'triglycerides':['added_sugar'],'hemoglobin':['iron','folate','b12'],'vitamin D':['vitamin_d'],'calcium':['calcium','magnesium']}
        return [dict(marker=r,food_averages={k:p['means'].get(k) for k in links.get(r['name'],[])},note='Food logs and lab measurements describe different things. Review your result with your clinician.') for r in p['markers']]
    if op=='insights':
        meals=p['meals']; goals=p['goals']; totals=p['totals']; tips=[]
        grains={'rice','atta','jowar','ragi','bajra','millet','brown_rice'}; pulses={'moong','dal','urad','chana','rajma','besan','soya'}
        by_meal=[]
        for meal in meals:
            parts=set(meal['raw']); n=meal['values']
            by_meal.append(dict(time=meal.get('time'),protein=n.get('protein'),grain_pulse=bool(parts&grains and parts&pulses)))
            if n.get('iron',0)>=2 and parts&{'guava','lemon','tomato','amla','capsicum'}: tips.append('Your meal pairs an iron source with a vitamin C food.')
            if n.get('iron',0)>=2 and parts&{'coffee','tea'}: tips.append('If convenient, enjoy chai or coffee about an hour after this meal.')
            names={i['food'] for i in meal['items']}
            if names&{'idli','dosa','curd','buttermilk','sprout chaat'}: tips.append('Fermentation or sprouting can change mineral availability. Your log counts the food amount.')
            if parts&{'almond','millet','moong','chana'}: tips.append('If you weighed these foods after soaking, use a soaked-food record or divide the dry batch by its measured yield.')
            if parts&{'rice','atta','maida','semolina'} and not parts&(pulses|{'curd','paneer','egg','fish','milk'}) and (n.get('protein') or 0)<10: tips.append('To add protein to a grain-based meal, consider dal, sprouts or a suitable curd or egg side.')
        if p.get('high_activity'): tips.append('Keep drinking water accessible during activity.')
        def ratio(a,b): return totals[a]/totals[b] if a in totals and totals.get(b) else None
        if all(k in totals and k in goals for k in ('calcium','magnesium')):
            scores=[totals[k]/goals[k] for k in ('calcium','magnesium')]
            if min(scores)<.7 and max(scores)>1: tips.append('One mineral is below your planning reference. Compare curd, ragi, greens and seeds for your next meal.')
        return dict(tips=list(dict.fromkeys(tips)),protein_by_meal=by_meal,calcium_magnesium_mass_ratio=ratio('calcium','magnesium'),sodium_potassium_mass_ratio=ratio('sodium','potassium'),water_ml=sum(m.get('water_ml',0) for m in meals),sources={k:[i['food'] for m in meals for i in m['items'] if i['values'].get(k,0)>0] for k in ('b12','vitamin_d','omega3')})
    raise ValueError('Unknown action')
