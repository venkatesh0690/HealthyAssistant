"""Editable, approximate kitchen fixtures. Units per 100 g edible ingredient.
All recipe weights below are raw edible inputs unless an ingredient says cooked.
Water gained or lost is included only in the final measured yield.
"""
UNITS = dict(kcal='kcal',carbs='g',protein='g',fat='g',fiber='g',calcium='mg',magnesium='mg',iron='mg',sodium='mg',potassium='mg',sugar='g',added_sugar='g',saturated='g',unsaturated='g',mufa='g',pufa='g',zinc='mg',folate='mcg',vitamin_a='mcg',vitamin_c='mg',vitamin_d='mcg',b12='mcg',omega3='g',caffeine='mg',available_carbs='g')
# Kitchen development estimates, not IFCT measurements. Replace with identified records using import_foods.py.
ROWS = """
rice|365 80 7.1 .7 1.3 28 25 .8 5 115
atta|340 72 13 2.5 10.7 34 137 3.6 2 363
dal|343 63 22 1.5 15 130 183 5.2 17 1392
moong|347 63 24 1.2 16 132 189 6.7 15 1246
urad|341 59 25 1.6 18 138 267 7.6 38 983
chana|364 61 19 6 17 105 115 6.2 24 875
rajma|333 60 24 .8 25 143 140 8.2 24 1406
besan|387 58 22 6.7 11 45 166 4.9 64 846
ragi|336 72 7 1.5 11 344 137 3.9 11 408
bajra|361 67 12 5 11 42 137 8 10 307
jowar|329 72 11 3.5 6.7 13 165 3.4 2 363
maize|361 77 7 4 7.3 7 93 2.4 5 315
millet|378 73 11 4.2 8.5 8 114 3 5 195
oats|379 68 13 6.5 10 52 138 4.3 6 362
brown_rice|370 77 8 3 3.5 23 143 1.5 7 223
semolina|360 73 13 1 3.9 17 47 1.2 1 186
maida|364 76 10 1 2.7 15 22 1.2 2 107
poha_flakes|350 77 7 1 2 20 35 2 8 110
curd|61 4.7 3.5 3.3 0 121 12 .05 46 155
milk|60 4.8 3.2 3.3 0 113 10 .03 43 132
paneer|265 3 18 21 0 208 8 .2 18 104
egg|143 .7 12.6 9.5 0 56 12 1.8 142 138
fish|100 0 18 3 0 40 25 1 55 300
spinach|23 3.6 2.9 .4 2.2 99 79 2.7 79 558
greens|32 5 3 .5 3 210 58 2.3 22 450
potato|77 17 2 .1 2.2 12 23 .8 6 425
veg|32 6.5 1.5 .2 2.4 30 18 .6 20 220
tomato|18 3.9 .9 .2 1.2 10 11 .3 5 237
coconut|354 15 3.3 33 9 14 32 2.4 20 356
peanut|567 16 26 49 8.5 92 168 4.6 18 705
sesame|573 23 18 50 12 975 351 14.6 11 468
almond|579 22 21 50 12.5 269 270 3.7 1 733
flax|534 29 18 42 27 255 392 5.7 30 813
pumpkin|559 11 30 49 6 46 592 8.8 7 809
soya|345 33 52 .5 13 350 240 9 15 1400
guava|68 14 2.6 1 5.4 18 22 .3 2 417
lemon|29 9 1 .3 2.8 26 8 .6 2 138
oil|884 0 0 100 0 0 0 0 0 0
ghee|900 0 0 100 0 4 0 0 0 0
sugar|400 100 0 0 0 0 0 0 0 0
salt|0 0 0 0 0 0 0 0 39300 0
tea|1 .3 0 0 0 0 0 0 1 10
coffee|1 0 .1 0 0 2 3 0 2 49
sabudana|358 89 .2 0 .9 20 1 1.6 1 11
makhana|347 77 10 .1 7 60 67 1.4 5 500
"""
BASE={}
for row in ROWS.strip().splitlines():
    name,values=row.split('|')
    BASE[name]=dict(zip(UNITS,map(float,values.split())))
for food,values in {'milk':{'b12':.45,'saturated':2.0},'curd':{'b12':.37},'egg':{'vitamin_d':2,'b12':.9},'fish':{'b12':2},'guava':{'vitamin_c':228},'lemon':{'vitamin_c':53},'spinach':{'folate':194,'vitamin_c':28},'flax':{'omega3':22.8},'tea':{'caffeine':20},'coffee':{'caffeine':40},'sugar':{'sugar':100,'added_sugar':100}}.items():
    BASE[food].update(values)
# name | region | cooked batch grams | grams per typical unit | ingredient grams per batch
RECIPES="""
idli|South|200|50|rice70 urad25
dosa|South|120|120|rice45 urad15 oil4
pesarattu|South|120|120|moong55 veg15 oil4
uttapam|South|150|150|rice45 urad15 veg35 oil4
upma|South|180|150|semolina50 veg35 oil5
pongal|South|200|150|rice40 moong20 ghee5
sambar|South|300|150|dal30 veg80 tomato25 oil4 salt1
rasam|South|250|150|tomato45 dal7 oil2 salt1
pappu|South|250|150|dal52 spinach50 oil4 salt1
avial|South|200|150|veg150 coconut20 curd35 oil3
coconut chutney|South|80|15|coconut40 chana8 oil2 salt0.4
peanut chutney|South|90|15|peanut40 tomato20 oil2 salt0.5
curd rice|South|250|150|rice45 curd110 oil2
ragi mudde|South|160|100|ragi50
ragi ambali|South|250|200|ragi28 curd45
phulka|North|40|40|atta30
thick roti|North|60|60|atta45
bajra roti|North|60|60|bajra45
jowar roti|North|60|60|jowar45
makki roti|North|60|60|maize45
aloo paratha|North|115|115|atta45 potato50 ghee6
dal tadka|North|250|150|dal50 tomato35 oil6 salt1
dal makhani|North|250|150|urad40 rajma15 milk35 ghee9 salt1
rajma curry|North|220|150|rajma55 tomato55 oil5 salt1
chole|North|220|150|chana55 tomato55 oil5 salt1
paneer bhurji|North|150|100|paneer95 tomato40 veg20 oil3 salt0.6
palak paneer|North|200|150|spinach110 paneer70 tomato30 oil5 salt0.8
kadhi|North|250|150|curd100 besan20 oil4 salt1
khichdi|North|250|150|rice40 moong25 veg35 ghee4
raita|North|150|100|curd115 veg35 salt0.4
poha|West|180|150|poha_flakes50 peanut8 veg40 oil5
dhokla|West|200|45|besan70 curd20 oil4 salt1
khandvi|West|180|30|besan40 curd65 oil4 salt0.6
thepla|West|55|55|atta30 greens10 curd8 oil4
khakhra|West|20|20|atta18 oil2 salt0.2
bhakri|West|70|70|jowar50
zunka|West|150|100|besan40 veg50 oil5 salt0.6
usal|West|200|150|moong50 veg50 oil4 salt0.8
misal|West|240|150|moong45 besan15 veg60 oil10 salt1.4
varan bhaat|West|280|180|dal30 rice45 ghee3
dal dhokli|West|250|150|dal32 atta32 tomato25 oil5
handvo|West|180|60|rice38 chana24 veg50 curd25 oil6
buttermilk|West|200|200|curd65 salt0.4
steamed rice|East|300|150|rice100
pakhala|East|300|180|rice50 curd20
red rice bowl|Northeast|240|150|brown_rice80
dalma|East|250|150|dal45 veg90 oil4 salt0.8
machher jhol|East|240|150|fish90 potato45 tomato35 oil6 salt1
litti chokha|East|180|90|atta55 besan25 potato50 tomato35 ghee5
sattu drink|East|220|200|besan30 lemon8 salt0.4
mustard stir fry|East|150|100|veg160 oil6 salt0.5
bamboo shoot stew|Northeast|200|150|veg90 tomato25 salt0.6
boiled greens|Northeast|100|75|greens120
egg bhurji|North|150|100|egg100 tomato35 oil4 salt0.5
moong chilla|North|150|75|moong55 veg35 oil4
ragi malt|South|220|200|ragi22 milk150
chai|India|150|150|tea90 milk60 sugar4
filter coffee|South|150|150|coffee80 milk70 sugar4
samosa|North|85|85|maida28 potato45 oil10 salt0.6
pakoda|India|75|25|besan30 veg40 oil9 salt0.5
vada|South|60|60|urad27 oil8 salt0.4
murukku|South|50|25|rice28 urad8 oil10 salt0.5
chivda|West|50|25|poha_flakes32 peanut8 oil6 salt0.5
biscuit|India|30|10|maida17 sugar7 oil6
sundal|South|150|100|chana45 coconut8 oil2 salt0.4
sprout chaat|India|160|100|moong38 tomato45 lemon8 salt0.4
roasted chana|India|90|30|chana100
roasted makhana|India|35|25|makhana30 ghee2
boiled peanuts|India|150|40|peanut70
mango pickle|India|100|5|veg58 oil23 salt10
papad|India|12|12|urad10 salt0.7
fried papad|India|15|15|urad10 salt0.7 oil3
karampodi|South|50|5|dal15 chana15 sesame10 salt2
sabudana khichdi|West|200|150|sabudana40 peanut12 potato40 ghee4
laddoo|India|40|40|besan18 sugar12 ghee10
halwa|India|120|60|semolina25 sugar20 ghee10
payasam|South|200|100|rice18 milk140 sugar15 ghee2
barfi|India|50|25|coconut24 sugar17 milk15
""".strip()
import re
REC={}
for row in RECIPES.splitlines():
    name,region,yield_g,piece,parts=row.split('|')
    REC[name]=(region,float(yield_g),float(piece),{k:float(v) for k,v in re.findall(r'([a-z_]+)([.\d]+)',parts)})
ALIASES={'roti':'phulka','rotis':'phulka','whole wheat rotis':'phulka','whole-wheat rotis':'phulka','palak dal':'pappu','toor dal':'dal tadka','kandi pappu':'pappu','palli chutney':'peanut chutney','dahi':'curd','perugu':'curd','soaked almonds':'almond','almonds':'almond','rice bowl':'steamed rice','cooked rice':'steamed rice','chawal':'steamed rice','palak':'spinach','nachni':'ragi','finger millet':'ragi','kelvaragu':'ragi','ragulu':'ragi','muthari':'ragi','nagli':'ragi','marua':'ragi','kezhvaragu':'ragi','రాగులు':'ragi','रागी':'ragi','ராகி':'ragi','ರಾಗಿ':'ragi','മുത്താറി':'ragi','नाचणी':'ragi','નાગલી':'ragi','মাড়ুয়া':'ragi','arhar':'dal','thotakura':'greens','munagaku':'greens','chaas':'buttermilk','bhakri jowar':'bhakri','varan-bhaat':'varan bhaat'}
COMBOS={'andhra vegetarian lunch plate':[('steamed rice',150),('pappu',150),('mustard stir fry',80),('curd',75),('mango pickle',5)],'gujarati thali':[('phulka',80),('dal dhokli',120),('mustard stir fry',80),('buttermilk',150),('papad',12)]}
# Additional estimated ingredients. Fish species, dairy fat and oils are selectable;
# template provenance remains visible until local records are substituted.
def add_food(name,line,**extra):
    BASE[name]=dict(zip(UNITS,map(float,line.split())),**extra)
add_food('carrot','41 9.6 .9 .24 2.8 33 12 .3 69 320',vitamin_a=835)
add_food('bamboo','27 5.2 2.6 .3 2.2 13 3 .5 4 533')
add_food('rohu','97 0 17 3 0 45 28 1 55 300')
add_food('hilsa','273 0 21 21 0 180 35 1.7 65 350',omega3=2)
add_food('sardine','185 0 21 10 0 40 35 1.4 65 380',omega3=1.4,b12=8,vitamin_d=5)
add_food('mackerel','205 0 19 14 0 12 76 1.6 90 314',omega3=2,b12=8,vitamin_d=10)
add_food('walnut','654 14 15 65 6.7 98 158 2.9 2 441',omega3=9)
add_food('chia','486 42 17 31 34 631 335 7.7 16 407',omega3=18)
add_food('amla','44 10 .9 .6 4.3 25 10 .3 1 198',vitamin_c=250)
add_food('peas','81 14 5.4 .4 5.7 25 33 1.5 5 244')
add_food('cucumber','15 3.6 .7 .1 .5 16 13 .3 2 147')
add_food('gourd','14 3.4 .6 .02 .5 26 11 .2 2 150')
add_food('melon','34 8.2 .8 .2 .9 9 12 .2 16 267')
add_food('okra','33 7.5 1.9 .2 3.2 82 57 .6 7 299')
add_food('ginger','80 18 1.8 .8 2 16 43 .6 13 415')
add_food('toned milk','58 4.8 3.1 3 0 120 11 .05 45 145',b12=.4)
add_food('full cream milk','88 5 3.2 6 0 120 11 .05 45 145',b12=.4)
add_food('jaggery','383 98 .4 .1 0 80 60 3 25 130',added_sugar=95,sugar=95)
add_food('sattu','387 58 22 6.7 11 45 166 4.9 64 846')
add_food('kuttu','343 72 13 3.4 10 18 231 2.2 1 460')
add_food('singhara flour','350 77 5 1 6 30 55 1.5 5 300')
for name,sat,mufa,pufa in [('mustard oil',12,59,21),('groundnut oil',17,46,32),('sesame oil',14,40,42),('coconut oil',83,6,2),('rice bran oil',20,39,35),('sunflower oil',10,20,66),('cow ghee',62,29,4),('buffalo ghee',65,26,3)]:
    BASE[name]=dict(BASE['oil'],saturated=sat,mufa=mufa,pufa=pufa,unsaturated=mufa+pufa)
REC['bamboo shoot stew'][3].update(bamboo=REC['bamboo shoot stew'][3].pop('veg'))
REC['sattu drink'][3].update(sattu=REC['sattu drink'][3].pop('besan'))
for species in ('rohu','hilsa','mackerel','sardine'):
    r,y,g,parts=REC['machher jhol']
    REC[species+' jhol']=(r,y,g,{(species if k=='fish' else k):v for k,v in parts.items()})
for name,base in [('lemon pickle','lemon'),('gongura pickle','greens')]:
    REC[name]=('South',100,5,{base:55,'salt':9,'oil':22})
REC['samak rice']=('North',180,150,{'millet':60})
REC['kuttu roti']=('North',60,60,{'kuttu':44})
REC['singhara roti']=('North',60,60,{'singhara flour':44})
# Added sugars and caffeine in unadulterated raw ingredients.
for f,v in BASE.items():
    v.setdefault('added_sugar',0)
    if f not in ('tea','coffee'): v.setdefault('caffeine',0)
ALIASES.update({'alu paratha':'aloo paratha','toor dal raw':'dal','arhar dal raw':'dal','palakura':'spinach','బియ్యం':'rice','పెరుగు':'curd','दही':'curd','भात':'steamed rice','til':'sesame','alsi':'flax','phulkas':'phulka','idlis':'idli','dosas':'dosa','samak':'samak rice','jolada rotti':'jowar roti','bhakri bajra':'bajra roti','bajra bhakri':'bajra roti','jowar bhakri':'bhakri','boiled leafy greens':'boiled greens','gunpowder':'karampodi'})
# Food-specific density and unit calibrations are supplied by the household at review.
# Aliases that identify distinct regional varieties retain distinct food IDs.
for name,line in {
    'foxtail millet':'351 64 12 4 8 31 81 2.8 9 250',
    'little millet':'341 67 8 5 8 17 91 3 8 200',
    'barnyard millet':'342 66 10 4 10 22 82 5 8 240',
    'kodo millet':'353 66 8 4 9 27 100 2 7 220',
    'dalia':'342 76 12 1.3 12.5 35 164 2.5 17 410',
    'tofu':'76 1.9 8 4.8 .3 350 35 5.4 7 121',
    'moringa leaves':'64 8.3 9.4 1.4 2 185 42 4 9 337',
    'amaranth leaves':'23 4 2.5 .3 2.2 215 55 2.3 20 611',
    'methi':'49 6 4.4 .9 1.1 395 51 1.9 76 770',
    'halim':'454 33 25 24 8 377 300 17 15 1200',
    'capsicum':'20 4.6 .9 .2 1.7 10 10 .3 3 175',
    'banana':'89 23 1.1 .3 2.6 5 27 .3 1 358',
    'black chana':'364 61 19 6 17 105 115 6.2 24 875'
}.items(): add_food(name,line,added_sugar=0,caffeine=0)
ALIASES.update({'munagaku':'moringa leaves','sahjan':'moringa leaves','thotakura':'amaranth leaves','chaulai':'amaranth leaves'})
