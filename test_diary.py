import csv,sqlite3,unittest
from pathlib import Path
from diary.service import *
from import_foods import normalized

P=dict(age=35,kg=65,cm=168,sex='Female',activity='moderate',eligible=True)
class Diary(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.execute('CREATE TABLE records(k TEXT PRIMARY KEY,v TEXT,revision INTEGER)');setup(self.db)
    def tearDown(self): self.db.close()
    def a(self,op,**p): return action(self.db,op,p)
    def log(self,g=100,**extra): return self.a('log',id='testmeal01',items=[dict(food='steamed rice',grams=g)],home=True,**extra)
    def test_01_fraction(self): self.assertEqual(scale({'protein':12},12.5)['protein'],1.5)
    def test_02_zero(self): self.assertEqual(scale({'fat':2},0),{'fat':0})
    def test_03_negative(self): self.assertRaises(ValueError,scale,{},-1)
    def test_04_nan(self): self.assertRaises(ValueError,number,float('nan'))
    def test_05_infinite(self): self.assertRaises(ValueError,number,float('inf'))
    def test_06_ug(self): self.assertAlmostEqual(convert(1,'mg','mcg'),1000)
    def test_07_grams(self): self.assertAlmostEqual(convert(250,'µg','g'),.00025)
    def test_08_energy(self): self.assertAlmostEqual(convert(418.4,'kJ','kcal'),100)
    def test_09_incompatible(self): self.assertRaises(ValueError,convert,1,'g','kcal')
    def test_10_null(self): self.assertEqual(combine([{'fiber':0,'iron':3},{'fiber':1}]),{'fiber':1})
    def test_11_yield(self): self.assertEqual(cook({'a':100},{'a':{'iron':4}},200),{'iron':2})
    def test_12_retention(self): self.assertEqual(cook({'a':100},{'a':{'iron':4}},200,{'a':{'iron':.75}}),{'iron':1.5})
    def test_13_recipe(self): self.assertEqual(cook({'a':100,'b':100},{'a':{'fat':2},'b':{'fat':4}},200),{'fat':3})
    def test_14_zero_yield(self): self.assertRaises(ValueError,cook,{}, {},0)
    def test_15_shared(self): self.assertEqual(split_pot({'protein':8},300,[75,150]),[{'protein':6},{'protein':12}])
    def test_16_overdraw(self): self.assertRaises(ValueError,split_pot,{},200,[101,100])
    def test_17_imputation(self): self.assertEqual(impute({'fiber':0},{'fiber':4,'iron':2}),({'fiber':0,'iron':2},['iron']))
    def test_18_label(self): self.assertEqual(label('protein 3 g\nCalcium 120 mg',30),{'protein':10,'calcium':400})
    def test_19_columns(self): self.assertRaises(ValueError,label,'protein 3 g 9 g',100)
    def test_20_net(self): self.assertEqual(breakdown({'carbs':22,'fiber':4},50)['estimated_gl'],9)
    def test_21_available(self): self.assertEqual(breakdown({'available_carbs':18,'fiber':4})['net_carbs'],18)
    def test_22_unknown_gi(self): self.assertIsNone(breakdown({'carbs':30,'fiber':4})['estimated_gl'])
    def test_23_cup(self): self.assertAlmostEqual(measure('steamed rice','cup'),158.4)
    def test_24_oil(self): self.assertAlmostEqual(measure('oil','tsp'),4.6)
    def test_25_fraction_parse(self): self.assertEqual(self.a('parse',text='1/2 katori sambar')[0]['grams'],75)
    def test_26_vague(self): self.assertIsNone(self.a('parse',text='konchem palli chutney')[0]['grams'])
    def test_27_combo(self): self.assertEqual(len(self.a('parse',text='Gujarati thali')),5)
    def test_28_rda(self): self.assertEqual(targets(P)['goals']['magnesium'],370)
    def test_29_deficit(self): self.assertEqual(targets(dict(P,deficit=250))['goals']['kcal'],targets(P)['tdee']-250)
    def test_30_ineligible(self): self.assertRaises(ValueError,targets,dict(P,age=15))
    def test_31_pantry(self):
        self.log();self.log();self.log(150,edit=True)
        self.assertAlmostEqual(grocery(self.db)[0]['rice'],-50)
    def test_32_eating_out(self):
        self.log();self.a('log',id='testmeal01',items=[dict(food='steamed rice',grams=100)],home=False,edit=True)
        self.assertEqual(grocery(self.db)[0]['rice'],0)
    def test_33_missing_days(self):
        self.log(day='2026-11-01');self.a('complete',day='2026-11-01',complete=True)
        r=self.a('summary',day='2026-11-05',profile=P)
        self.assertEqual(r['windows'][7]['fiber']['days'],1);self.assertIsNone(r['metrics']['fiber']['consumed'])
    def test_34_midnight(self):
        self.log(day='2026-10-31')
        self.assertFalse(self.a('summary',day='2026-11-01',profile=P)['meals'])
    def test_35_budget(self):
        r=self.a('kirana',people=[{'protein':100}],days=30,budget=10,max_grams={'dal':10000},rupees_kg={'dal':100})
        self.assertAlmostEqual(r['buy_grams']['dal'],100);self.assertGreater(r['unfilled']['protein'],0)
    def test_36_shared_retry(self):
        p=dict(name='Home dal',id='sharedpot1',yield_g=200,parts={'dal':80},members=[dict(person='A',grams=50),dict(person='B',grams=100)])
        self.a('share',**p);self.a('share',**p)
        self.assertEqual(grocery(self.db)[0]['dal'],-60)
    def test_37_alert(self):
        for i in range(1,7):
            day=f'2026-11-{i:02d}'
            self.a('log',day=day,id='meal000'+str(i),items=[dict(food='rice',grams=10)])
            self.a('complete',day=day,complete=True)
        alerts=self.a('summary',day=day,profile=P)['patterns']
        self.assertIn({'nutrient':'fiber','days':6,'kind':'below planning target'},alerts)
    def test_38_off(self):
        _,_,v=normalized('off',{'code':'01','nutriments':{'sodium_100g':.2,'carbohydrates_100g':40,'fiber_100g':4}}, {})
        self.assertEqual(v['sodium'],200);self.assertEqual(v['carbs'],44)
    def test_39_fdc(self):
        _,_,v=normalized('fdc',{'fdcId':1,'description':'demo','foodNutrients':[{'nutrient':{'id':1090,'unitName':'MG'},'amount':0}]},{})
        self.assertEqual(v,{'magnesium':0})
    def test_40_ifct(self):
        _,_,v=normalized('ifct',{'id':'fixture','name':'example','Mg':'0.1','Fe':'ND'},{'id':'id','name':'name','columns':{'magnesium':['Mg','g'],'iron':['Fe','mg']}})
        self.assertEqual(v,{'magnesium':100})
    def test_41_clinical_conditions_and_stay(self):
        cp = dict(P, conditions=['bp', 'sugar', 'cholesterol', 'hemoglobin', 'weight_loss'], stay_days=15)
        res = targets(cp)
        self.assertEqual(res['stay_days'], 15)
        self.assertEqual(res['goals']['sodium'], 1500)
        self.assertEqual(res['goals']['potassium'], 4000)
        self.assertEqual(res['goals']['protein'], 1.1 * cp['kg'])
        self.assertGreaterEqual(res['goals']['fiber'], 38)
        self.assertEqual(res['goals']['iron'], 29)
def regional(row):
    def test(self):
        items=[dict(food=f,grams=float(g)) for f,g in (s.split(':') for s in row['portions'].split(','))]
        v=self.a('preview',items=items)['values']
        for k in ['kcal','carbs','protein','fiber','calcium','magnesium','iron','sodium']:
            self.assertTrue(float(row[k+'_min'])<=v[k]<=float(row[k+'_max']),f"{row['meal']} {k}: {v[k]}")
    return test
with (Path(__file__).parent/'qa/regional_golden.csv').open() as f:
    for i,row in enumerate(csv.DictReader(f),1): setattr(Diary,f'test_region_{i:02d}',regional(row))
if __name__=='__main__': unittest.main()
