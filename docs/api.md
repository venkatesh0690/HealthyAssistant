# Using the local nutrition services

Use JSON POST to /api/diary/{action} on the running local server with the same household bearer token as the original /api. In the diary page’s developer console, the local api function uses the same-origin HttpOnly session cookie and supplies the member and selected calendar date. Examples below are read-only unless the action explicitly saves or logs. The normal interface handles day-to-day logging. Service-only examples cover the other workflows.

~~~js
await api('parse',{text:'2 phulka, ek katori toor dal, thoda dahi'})
await api('preview',{items:[{food:'phulka',grams:80},{food:'pappu',grams:150}]})
await api('calibrate',{food:'pappu',unit:'katori',grams:132})
await api('pot',{parts:{dal:150,spinach:100},oil_added_g:14,oil_left_g:2,
  yield_g:700,servings:4,portions:[150,225],methods:{spinach:'greens broth eaten'}})
await api('carbs',{values:{carbs:35,fiber:5,added_sugar:2,kcal:210},gi:52})
await api('swap',{old:'steamed rice',new:'red rice bowl',grams:150})
await api('snacks',{food:'samosa',grams:85,alternatives:{sundal:100,'roasted makhana':25}})
await api('sodium',{food:'mango pickle',grams:5})
await api('density',{rupees_kg:{dal:170,ragi:65,curd:80},allowed:['dal','ragi','curd'],
  gaps:{protein:15,fiber:8,calcium:150,magnesium:80}})
await api('oils',{person_days:90,bottles:[{opening_g:900,bought_g:920,closing_g:420,
  eaten_fraction:0.9,per100:{fat:100,saturated:17,mufa:46,pufa:32}}]})
await api('festival',{week:Array.from({length:7},()=>({'steamed rice':150,pappu:150,curd:100})),
  index:4,festival_menu:{'kuttu roti':120,curd:150,payasam:70}})
await api('label',{text:'Energy 90 kcal\nProtein 3 g\nSodium 80 mg',
  basis_g:30,grams:45,ingredients:'refined wheat flour, palm oil',generic:'atta'})
~~~

**Inputs and interpretation**

- Prices are per kilogram of the specified raw or cooked item. For density and swap comparisons, compare foods as bought or as eaten consistently. The kirana allocator is a bounded, greedy estimate. It does not guarantee an optimal diet or nutritionally complete basket. Use allowed foods, realistic monthly caps and member-specific exclusions.
- Shelf or storage reconciliation covers the ten original pack-tracked purchased foods. The extended pantry separately supports weighed stock counts. Enter untracked purchases in the main shopping catalog only after defining a pack size. A purchased-versus-logged difference can be explained by opening or closing stock, guests, personal meals outside the house or incomplete logs.
- Browser report comparison uses only confirmed entries and is calculated locally after retrieving food averages. The optional labs API accepts deliberately supplied markers and does not persist those marker values.
- The household link gives access to all member diaries. This prototype uses loopback HTTP, a shared credential and local SQLite. Run it as a local household application. Production deployments require independent account access, permissions and a separate data handling design.
- The age-specific legacy Nutrition planner remains available. The diary uses simplified adult reference rows. Safeguards and validation limits in this app are product boundaries, not a determination that an intake is suitable for an individual.

**Loading identified foods**

Run from the HealthyAssistant directory:

~~~sh
python3 import_foods.py fdc FoundationFoods.json
python3 import_foods.py off selected-products.jsonl
python3 import_foods.py ifct authorized-foods.csv --mapping column-map.json
python3 label_ocr.py cropped-label.png
~~~

The IFCT importer expects a lawfully obtained export. Column names are supplied by its owner. Example mapping (the identifier below is an example, not an IFCT code):

~~~json
{"id":"food_code","name":"food_name","basis_g":100,"columns":{"kcal":["energy_kcal","kcal"],"available_carbs":["available_carbohydrate","g"],"fiber":["dietary_fibre","g"],"magnesium":["magnesium","mg"]},"aliases":{"EXAMPLE-REPLACE-WITH-VERIFIED-ID":["my local food name"]}}
~~~

The importer deduplicates repeated source IDs, keeps separate preparations, and does not overwrite a locally estimated food based solely on its name. Add reviewed aliases to select imported records. For FDC, identifiers are nutrient IDs and output is per 100 g. OFF uses normalized nutrient quantities in grams except energy. The OFF adapter supports compatible per-100-g panels, not unidentified per-100-ml beverages or every country's carbohydrate definition. For scanned multi-column labels, crop the relevant panel, run local OCR, then review row names, units and the actual basis before saving. An unlisted nutrient remains unknown. For something like curd with granola, selecting a plain-curd fallback is inappropriate unless the user explicitly accepts that composition assumption.

For the recurring check, profiles.json is a map from member name to the same eligible profile fields used by targets. Run python3 -m diary.jobs YYYY-MM-DD profiles.json once per desired local calendar date. Re-running replaces the day’s alert record. Member profile files contain personal data; keep them local. The dashboard calculates the same patterns on demand.
