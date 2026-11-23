"""Freeze recipe arithmetic with an independent Decimal oracle.
Run only after reviewing an intentional kitchen fixture change, then inspect the CSV diff.
"""
import csv,sys
from decimal import Decimal as D
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from diary.catalog import REC,BASE
CASES="""
South|2 idli and sambar|idli:100,sambar:150
South|Dosa and coconut chutney|dosa:120,coconut chutney:15
South|Pesarattu and peanut chutney|pesarattu:120,peanut chutney:15
South|Uttapam with curd|uttapam:150,curd:50
South|Upma and curd|upma:180,curd:75
South|Pongal with sambar|pongal:200,sambar:100
South|Rice rasam and pappu|steamed rice:150,rasam:100,pappu:120
South|Avial with rice|avial:150,steamed rice:150
South|Curd rice and pickle|curd rice:220,mango pickle:5
South|Ragi mudde with pappu|ragi mudde:120,pappu:150
South|Ambali and sundal|ragi ambali:200,sundal:80
South|Dosa with egg bhurji|dosa:120,egg bhurji:90
North|Phulka and dal tadka|phulka:80,dal tadka:150
North|Bajra roti and chole|bajra roti:60,chole:150
North|Jowar roti and rajma|jowar roti:60,rajma curry:150
North|Makki roti and greens|makki roti:60,boiled greens:100
North|Aloo paratha and curd|aloo paratha:115,curd:100
North|Dal makhani and roti|dal makhani:150,phulka:80
North|Palak paneer and rice|palak paneer:150,steamed rice:125
North|Kadhi and rice|kadhi:150,steamed rice:150
North|Khichdi and raita|khichdi:200,raita:75
North|Moong chilla and curd|moong chilla:150,curd:60
North|Paneer bhurji and phulka|paneer bhurji:100,phulka:80
North|Egg bhurji and thick roti|egg bhurji:150,thick roti:60
West|Poha and chai|poha:180,chai:150
West|Dhokla and chaas|dhokla:90,buttermilk:200
West|Khandvi with tea|khandvi:90,chai:100
West|Thepla and pickle|thepla:110,lemon pickle:5
West|Khakhra and curd|khakhra:40,curd:100
West|Bhakri and zunka|bhakri:70,zunka:100
West|Usal with bhakri|usal:150,bhakri:70
West|Misal and chaas|misal:200,buttermilk:150
West|Varan bhaat with greens|varan bhaat:200,boiled greens:75
West|Dal dhokli and curd|dal dhokli:200,curd:60
West|Handvo and chutney|handvo:120,peanut chutney:15
West|Sabudana and peanuts|sabudana khichdi:180,boiled peanuts:40
East|Pakhala and dalma|pakhala:180,dalma:150
East|Rohu jhol and steamed rice|rohu jhol:150,steamed rice:180
East|Hilsa jhol with rice|hilsa jhol:150,steamed rice:150
East|Litti chokha and dahi|litti chokha:180,curd:60
East|Sattu drink and roasted chana|sattu drink:200,roasted chana:30
East|Mustard stir fry with dalma|mustard stir fry:100,dalma:150
East|Fish curry with greens|machher jhol:160,boiled greens:75
East|Rice and egg bhurji|steamed rice:150,egg bhurji:120
Northeast|Red rice and leafy greens|red rice bowl:180,boiled greens:100
Northeast|Bamboo stew with red rice|bamboo shoot stew:150,red rice bowl:150
Northeast|Rice fish and greens|steamed rice:150,machher jhol:150,boiled greens:60
Northeast|Egg and bamboo stew|egg:50,bamboo shoot stew:150,red rice bowl:120
South|Festival lunch with payasam|steamed rice:130,pappu:125,payasam:70
North|Fasting kuttu roti and curd|kuttu roti:120,curd:100
""".strip().splitlines()
fields=['kcal','carbs','protein','fiber','calcium','magnesium','iron','sodium']
def oracle(food,g,k):
    if food in BASE: return D(str(BASE[food][k]))*g/100
    _,y,_,raw=REC[food]
    return sum(oracle(f,D(str(q)),k) for f,q in raw.items())*g/D(str(y))
if __name__=='__main__':
    with Path(__file__).with_name('regional_golden.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['region','meal','portions',*[k+s for k in fields for s in ('_min','_max')]])
        for line in CASES:
            region,name,parts=line.split('|');row=[region,name,parts]
            for k in fields:
                v=sum(oracle(food,D(g),k) for food,g in (x.split(':') for x in parts.split(',')))
                row.extend([max(D(0),v-D('.01')).quantize(D('.0001')), (v+D('.01')).quantize(D('.0001'))])
            w.writerow(row)
