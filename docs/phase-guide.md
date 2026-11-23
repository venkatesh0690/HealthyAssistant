# HealthyAssistant implementation guide for prompts 91–150

## Try one complete flow

Start the server using the README instructions. Select **Regional meal diary and nutrient dashboard**. Enter a household nickname and eligible adult settings. Choose Mifflin, the Indian activity-category reference, or a manual calorie baseline. Enter a deficit only if wanted. Profile settings stay on the device. Diary meals, ingredient stock, saved foods and shared portions are stored in the household SQLite database. Anyone with the household link can access that diary.

Enter **2 idli, oka cup sambar, konchem palli chutney**. The starter measures suggest 100 g of idli and 240 g of sambar. Enter the chutney weight. Review individual foods, choose home-cooked when appropriate and confirm. Expand magnesium to see which foods contributed and by how much. Open the meal to edit grams or reverse the entry. Mark a day complete after finishing its logs. After five complete days with a known shortfall, enter local ₹/kg prices and compare grocery additions. Prices, portion sizes, cooking yields and dates can change the results.

The original Nutrition screen stores personal data on-device and has its own history. The new household diary starts empty. Move only entries you have chosen to share. The household grocery planner continues to support offline edits. The regional diary needs its local server running.

## Implementation map

| Prompt | Feature | Entry point and behavior |
|---|---|---|
|91|Food schema|SQLite food_profile and food_nutrient store sparse per-100-g records. catalog.UNITS supplies canonical units.|
|92|Daily baseline|targets returns BMR, TDEE, BMI, optional deficit, goals and ceilings.|
|93|Normalization|import_foods.py accepts FDC JSON, OFF JSON/JSONL, and mapped IFCT CSV. Stable source IDs deduplicate repeated imports. Distinct sources can coexist.|
|94|Cooking|pot takes measured cooked yield and optional per-ingredient retention rates or named method. Raw inputs split by the cooked serving fraction.|
|95|Household measures|portion and calibrate support food-specific densities, piece weights and weighed household overrides.|
|96|Meal parsing|parse drafts items. preview returns calculated values and source for each item. AI prompt and contract in model-prompts.md.|
|97|Recipes|pot, custom_recipe and share calculate batch, per-100-g, per-serving and weighed shares.|
|98|Packaged label|Optional local Tesseract CLI, review text, enter one column and basis grams, scale consumed amount. Convert millilitres only with a measured density.|
|99|Photo calibration|Local photo preview, editable dish/base, measured oil and gram sliders. Optional vision-model contract supplied.|
|100|Missing nutrients|label accepts an explicitly matched generic profile. A measured zero wins over an estimate. The drawer lists imputed nutrient names.|
|101|Mineral balance|insights shows ratios and food vitamin D sources. summary returns paired-day weekly ratios. Flags use each mineral’s own target, without a medical ratio threshold.|
|102|Iron pairing|insights checks known iron, vitamin C food and same-meal tea or coffee. Timing message is optional.|
|103|Carbohydrate breakdown|carbs returns available carbohydrate, added-sugar energy share and GL when an applicable GI is supplied.|
|104|Protein distribution|insights reports protein and grain–pulse pairing per meal.|
|105|Hydration|Water and sodium/potassium mass ratios accompany meal and rolling summaries. Activity changes reminders only.|
|106|Daily remaining|summary includes consumed, target, remaining, percent, source coverage and ranked contributions. Limits have their own display.|
|107|Rolling windows|summary uses member-local dates and complete logged days with known values. Coverage is calculated per nutrient.|
|108|Repeated patterns|python -m diary.jobs YYYY-MM-DD profiles.json scans 14 days and upserts alerts. Schedule locally if desired.|
|109|Upper limits|Repeated iron and vitamin D upper-level exceedances use separate messages from sodium and added-sugar planning limits. No upper-limit alert for magnesium in food.|
|110|Density|density accepts ₹/kg, gives nutrient vectors per ₹10 and per 100 kcal. For another currency supply price/kg in that currency and interpret the result per ten units.|
|111|Pantry deductions|Confirmed home meals atomically update raw-ingredient stock. Retries, edits and deletion preserve net quantities. Away meals skip deductions.|
|112|Grocery top-ups|grocery_gaps evaluates 30-day data, returns alternative portions, grams to buy and contributions. It needs at least five complete days per nutrient.|
|113|Lab comparison|Compare a confirmed on-device report with the same member’s 30-day window ending on the report date. Marker values stay on-device in this interaction.|
|114|Pantry suggestions|recommend checks raw ingredient availability and household restrictions before suggesting quick options.|
|115|Reconciliation|reconcile returns purchased, home-consumed, away-consumed and unaccounted nutrient amounts. Missing data remains unknown.|
|116|Dashboard|Expandable mineral/vitamin grid, five macro cards, nutrient-specific units and limit colors.|
|117|Contributors|Open any nutrient to see foods, grams and ranked contributions.|
|118|Math QA|test_diary.py covers quantity, concentration, units, retention, labels, shared pot, unknowns and retries.|
|119|Saved foods/meals|custom, custom_recipe, save and saved store weighed foods and named meals. One-tap logging creates a fresh dated entry.|
|120|Transparency|Meal drawer shows weights, confidence and source. Edit or remove logged meals.|
|121|Indian references|Adult table-based energy, micronutrient references and protein factor. Aggregate explicitly supplied individual targets in kirana. Other life stages require appropriate reference tables.|
|122|IFCT and languages|Alias dictionary includes native-script terms in nine languages counting English. Imported source IDs can be bound to reviewed aliases.|
|123|Indian portions|100/150/200 ml katori, calibrated densities, tumbler, ladle, phulka, thick roti, paratha, idli, dosa, rice fistful and spoon measures.|
|124|Oil and tadka|pot accepts oil_added_g and oil_left_g. Enter retained oil once per batch. Soup and drained methods differ.|
|125|Preparation|Fermentation/sprouting notes accompany selected dishes. No percentage of absorbed nutrients is inferred.|
|126|South|Editable templates cover idli, dosa, pesarattu, tiffins, ragi and separate chutneys.|
|127|North|Templates distinguish flour, pulses, paneer and added fats. Edit raw recipe for household variants.|
|128|West|Poha, fermented snacks, flatbreads, pulses, varan bhaat, buttermilk and mixed dishes.|
|129|East/Northeast|Rice, dalma, shared fish curry, rohu/hilsa variants, sattu, bamboo and leafy greens. Generic preparations are estimates.|
|130|Thalis|Named Andhra and Gujarati starter templates expand to removable components.|
|131|Indian protein|Grain–pulse pairing, per-meal protein and grocery ranking. Set allowed foods to fit vegetarian or egg choices.|
|132|Calcium/magnesium|Gap scoring supports ragi, sesame, greens, curd, paneer, seeds, black chana and other measured candidates.|
|133|Iron and vitamin C|Use same-meal diagnostics in insights and local food pairing examples in the copy guide.|
|134|Grain swaps|swap compares equal-weight portions, reports fiber change and GL change only for supplied GI values on a comparable preparation basis.|
|135|B12, D and omega-3|insights lists known food contributors and preserves missing source values. Fortified products use their own label.|
|136|Chai and coffee|Quick drink widget takes brew, milk, sweetener and cups, previews intake and fills a draft.|
|137|Snacks|snacks compares explicit consumed portions of street snacks and alternative snacks.|
|138|Accompaniments|sodium returns milligrams and fraction of the daily reference for the weighed portion.|
|139|Vrat/festival|festival substitutes the selected day in a seven-day menu, recomputes daily totals and the basket without automatic food restriction.|
|140|Oil rotation|oils uses opening, purchased and closing grams, eaten fraction, bottle profile and household person-days.|
|141|Kirana|kirana allocates affordable increments against combined targets and item caps. Returns unfilled needs and unused money.|
|142|Seasonal sabzi|season returns editable weekly allocations and entered prices. Seasonal choices are starter lists, not live mandi quotes.|
|143|Nutrients per rupee|density ranks candidates using known nutrients, entered local prices and the member’s gaps.|
|144|FSSAI panel|label reads a reviewed numeric column, flags declared palm oil, refined flour and added sweeteners, and gives sodium share per consumed portion.|
|145|Quick Indian options|recommend returns eligible quick options and their exact pantry quantities under the recipe assumption.|
|146|Code-mixed logging|Hindi/Telugu quantity aliases and food names. Uncertain amounts await confirmation. Custom aliases can target genuine imported IFCT IDs.|
|147|Photo disambiguation|Base choice and measured oil entry accompany photo preview; see structured vision handoff.|
|148|Family pot|share records named members’ weighed portions in one transaction; rejects aggregate servings exceeding the pot.|
|149|Regional QA|50 fixed meal scenarios with 400 expected ranges in qa/regional_golden.csv. Five regions, vegetarian, egg and fish meals.|
|150|Copy|docs/wellness-copy.md includes practical tone rules and 15 sample micro-insights.|

## Calculation conventions and data boundaries

Each gram weight is edible weight. Household volume requires the food's density. A dry-to-cooked ratio changes the concentration of a food. Retention changes total nutrient mass. For a 600 g cooked pot containing 120 g dry dal, a 150 g serving consumes 30 g dry dal from stock, plus the same quarter of its other ingredients. A 5 g addition of oil contributes approximately 44 kcal to the whole pot. Water gained while cooking contributes weight. Minerals and vitamins missing for any component make the full total unknown; the contributor list can still show known contributions.

NIN adult reference energy is distinct from Mifflin × activity. Age, weight and height enter the equation; activity categories select the NIN reference rows. Protein uses the adult 0.83 g/kg reference. The packaged adult micronutrient references come from NIN’s 2020 brief, tables 3–4. The UI’s 50% carbohydrate, 25% fat and 14 g fiber/1000 kcal are planning defaults. Sodium (2000 mg) and potassium (3510 mg) use WHO references. The added-sugar planning ceiling is 10% of energy; the WHO free-sugar category also includes some sugars beyond label-declared added sugar. The alert ratios for recurrent patterns are product heuristics. A low logged intake cannot diagnose a deficiency. The reference profile is simplified for general adults. It does not personalize iron to menstrual status or prescribe diets for clinical conditions.

Kitchen starter data and serving weights are rounded development estimates. Fortification and restaurant oil vary. The included USDA SR records carry their source ID. Cross-source synonyms must preserve food state, fortification, variety and preparation. The OFF adapter assumes available carbohydrate on the supplied label. For US-style total-carbohydrate labels, supply that field directly through reviewed label entry. FDC folate uses DFE and vitamin A uses RAE; ensure equivalent definitions in any imported dataset. An incomplete label cannot establish full micronutrient or micronutrient-ratio adequacy. Relative changes depend on comparable cooked portions and local prices. Sample prices, snack recipes and seasonal lists are illustrative. The 50 reference fixtures freeze arithmetic independently from the runtime using Decimal and known ingredient inputs. They have no independent laboratory or dietitian validation.

## Reference links

- ICMR-NIN adult RDA/EAR brief, adult energy, protein and micronutrient tables. https://www.nin.res.in/rdabook/brief_note.pdf
- Indian Food Composition Tables 2017, food definitions and available carbohydrate. https://www.nin.res.in/ebooks/IFCT2017.pdf
- USDA FoodData Central distributions and source data. https://fdc.nal.usda.gov/download-datasets/
- USDA nutrient retention factors, release 6. https://www.ars.usda.gov/ARSUserFiles/80400525/Data/retn/retn06.pdf
- Mifflin et al., resting energy expenditure equation. https://pubmed.ncbi.nlm.nih.gov/2305711/
- WHO healthy diets, sodium, potassium and free sugars. https://iris.who.int/bitstream/handle/10665/379324/9789240101876-eng.pdf
- FSSAI labelling and display regulations and amendments. https://fssai.gov.in/food-law/regulations/amendments/labelling-display
- NIH ODS iron, vitamin D and magnesium. https://ods.od.nih.gov/factsheets/Iron-HealthProfessional/ · https://ods.od.nih.gov/factsheets/VitaminD-Consumer/ · https://ods.od.nih.gov/factsheets/Magnesium-HealthProfessional/
