"""
Test fixtures: what the nutrition-label photographs say, in the same shape that
analyze_with_groq() returns (product_name / serving_size / rows / recognized_text).

THESE ARE MOCKS transcribed by hand from the 8 label photographs, used only so the
tests can run offline without a GROQ_API_KEY.  The real app reads the photographs.
The different row styles are deliberate - Groq does not always format columns the same way.
"""


def R(label, value):
    return {"label": label, "value": value}


MOCK = {
    # two columns printed as separate tagged rows
    "bread": {
        "serving_size": "2 slices (approx. 53 g)",
        "recognized_text": "NUTRITIONAL INFORMATION Per 100 g Per serve (g) % RDA per serve",
        "rows": [
            R("Energy (kcal) per 100 g", "235.50"), R("Energy (kcal) per serve", "124.81"),
            R("Protein (g) per 100 g", "7.08"), R("Protein (g) per serve", "3.75"),
            R("Carbohydrate (g) per 100 g", "45.90"), R("Carbohydrate (g) per serve", "24.33"),
            R("Total Sugars (g) per 100 g", "5.28"), R("Total Sugars (g) per serve", "2.80"),
            R("Added Sugars (g) per 100 g", "4.16"), R("Added Sugars (g) per serve", "2.20"),
            R("Total Fat (g) per 100 g", "1.73"), R("Total Fat (g) per serve", "0.92"),
            R("Saturated Fat (g) per 100 g", "0.77"), R("Saturated Fat (g) per serve", "0.41"),
            R("Trans Fat (g)", "0.00"), R("Cholesterol (mg)", "0.06"),
            R("Sodium (mg) per 100 g", "299.60"), R("Sodium (mg) per serve", "158.79"),
            R("Dietary Fibre (g) per 100 g", "3.58"), R("Dietary Fibre (g) per serve", "1.90"),
        ],
    },
    # one column, header in the recognised text
    "daburhoney": {
        "serving_size": "1 Tablespoon (21 g)",
        "recognized_text": "Nutritional Information (Approximate values) Serve Size: 1 Tablespoon (21 g) "
                           "Servings per pack: 23.8 Per 100 g Per Serve % contribution to RDA",
        "rows": [
            R("Energy", "320 kcal"), R("Protein", "0 g"), R("Carbohydrate", "80 g"),
            R("Total Sugars", "80 g"), R("Added Sugars", "0 g"), R("Total Fat", "0 g"),
            R("Sodium", "17 mg"), R("Potassium", "26 mg"), R("Calcium", "13 mg"),
        ],
    },
    # "Per 10 g" column - neither per 100 g nor per serving
    "datepowder": {
        "serving_size": "2 tsp (approx 10 g)",
        "recognized_text": "Nutritional Information* Serving Size: 2 tsp (approx 10 g). Servings Per Pack: 30 "
                           "Per 10 g % RDA Per Serve**",
        "rows": [
            R("Energy", "37.4 kcal"), R("Protein", "0.2 g"), R("Carbohydrate", "9.0 g"),
            R("Total Sugar (Natural)", "0.6 g"), R("Added Sugar", "0.0 g"), R("Dietary Fibre", "0.1 g"),
            R("Sodium", "2.4 mg"), R("Total Fat", "0.0 g"), R("Saturated Fat", "0.0 g"),
            R("Trans Fat", "0.0 g"), R("Cholesterol", "0.0 mg"),
        ],
    },
    # values and the %RDA given in one string; sodium in grams
    "ghee": {
        "serving_size": "14 g approx (1 table spoon)",
        "recognized_text": "NUTRITIONAL INFORMATION Per 100 gm of the product (Approx) % Daily Values #Per serving 14 g",
        "rows": [
            R("Energy", "897.3 Kcal | 6.3%"), R("Energy From Fat", "897.3 Kcal"),
            R("Protein", "0 g | 0%"), R("Carbohydrate", "0 g | 0%"), R("Sugar, Added Sugar", "0 g | 0%"),
            R("Total Fat", "99.7 g | 20.8%"), R("Saturated Fat (Not More Than)", "69.4 g | 44.0%"),
            R("Mono Unsaturated Fat", "27.8 g"), R("Poly Unsaturated Fat", "2.5 g"),
            R("Trans Fat (Not More Than)", "2.0 g | 14.0%"), R("Cholesterol", "210 mg"), R("Sodium", "0 g | 0%"),
        ],
    },
    # two columns printed as "per100 | serve | %RDA" in one value string
    "jaggerypowder": {
        "serving_size": "20 g (1 table spoon)",
        "recognized_text": "NUTRITIONAL INFORMATION 100 g Per serve (20 g) % Contribution for RDA per serve",
        "rows": [
            R("Energy (kcal)", "386 | 77.20 | 3.86"), R("Protein (g)", "1.6 | 0.32 | -"),
            R("Carbohydrate (g)", "94.9 | 18.98 | -"), R("Total Sugars (g)", "93.6 | 18.72 | -"),
            R("Added Sugars (g)", "0 | 0.00 | 0.00"), R("Total Fat (g)", "0 | 0.00 | 0.00"),
            R("Saturated Fat (g) Not more than", "0 | 0.00 | 0.00"), R("Trans Fat (g) Not more than", "0 | 0.00 | 0.00"),
            R("Cholesterol (mg)", "0 | 0.00 | -"), R("Sodium (mg)", "15.6 | 3.12 | 0.16"),
            R("Calcium (mg)", "340 | 68.00 | -"), R("Iron (mg)", "8.2 | 1.64 | -"),
        ],
    },
    "milkymistcurd": {
        "serving_size": "100 g",
        "recognized_text": "NUTRITIONAL INFORMATION (Approx.) 10 Servings per pack Serving size 100g AMOUNT PER 100g* % RDA",
        "rows": [
            R("Energy (kcal)", "61.8"), R("Protein (g)", "3.5"), R("Carbohydrate (g)", "5.2"),
            R("Total Sugars (g)", "5.2"), R("Added Sugars (g)", "0.0"), R("Total Fat (g)", "3.0"),
            R("Saturated Fat (g)", "< 1.9"), R("Trans Fat (g)", "< 0.05"), R("Cholesterol (mg)", "12.0"),
            R("Sodium (mg)", "45.0"), R("Calcium (mg)", "154.0"),
        ],
    },
    "nutella": {
        "serving_size": "15 g",
        "recognized_text": "NUTRITIONAL INFORMATION Per 100 g Per serve %RDA 15 g portion = 1 teaspoon "
                           "Serving size: 15 g Number of servings per pack: Approx. 23",
        "rows": [
            R("Energy", "539 kcal | 4%"), R("Protein", "6.3 g | 2%"), R("Carbohydrates", "57.5 g"),
            R("Total Sugars", "56.3 g"), R("Added Sugars", "49.8 g | 15%"), R("Total Fat", "30.9 g | 7%"),
            R("Saturated Fat", "10.6 g | 7%"), R("Trans Fat", "0.1 g | 0%"), R("Cholesterol", "4 mg"),
            R("Sodium", "42 mg | 0%"),
        ],
    },
    "peanutbutter": {
        "serving_size": "1 1/2 Tbsp. (Approx. 25 g)",
        "recognized_text": "NUTRITIONAL INFORMATION (Approx. Values) 13 Servings per pack, Serving size: 1 1/2 Tbsp. "
                           "(Approx. 25 g) Nutrients Per 100 g % RDA Per Serve*",
        "rows": [
            R("Energy (kcal)", "638.00 | 7.98%"), R("Protein (g)", "26.00"), R("Carbohydrate (g)", "21.00"),
            R("Total Sugars (g)", "9.00"), R("Added Sugars (g)", "6.00 | 3.00%"), R("Total Fat (g)", "50.00 | 18.66%"),
            R("Trans Fat (g)", "0.00 | 0.00%"), R("Saturated Fat (g)", "10.00 | 11.36%"),
            R("Sodium (mg)", "400.00 | 5.00%"), R("Vitamin A (ug)", "600.00"), R("Vitamin D2 (ug)", "10.00"),
        ],
    },
}

# What the label photographs print per 100 g (hand-read), used to verify the extractor.
EXPECTED_PER100 = {
    "bread": {"energy": 235.5, "protein": 7.08, "carbs": 45.9, "sugar": 5.28, "added_sugar": 4.16,
              "fat": 1.73, "satfat": 0.77, "sodium": 299.6, "fibre": 3.58},
    "daburhoney": {"energy": 320, "protein": 0, "carbs": 80, "sugar": 80, "added_sugar": 0, "fat": 0, "sodium": 17},
    "datepowder": {"energy": 374, "protein": 2, "carbs": 90, "sugar": 6, "added_sugar": 0, "fibre": 1,
                   "sodium": 24, "fat": 0, "satfat": 0},
    "ghee": {"energy": 897.3, "protein": 0, "carbs": 0, "added_sugar": 0, "fat": 99.7, "satfat": 69.4, "sodium": 0},
    "jaggerypowder": {"energy": 386, "protein": 1.6, "carbs": 94.9, "sugar": 93.6, "added_sugar": 0, "fat": 0,
                      "satfat": 0, "sodium": 15.6},
    "milkymistcurd": {"energy": 61.8, "protein": 3.5, "carbs": 5.2, "sugar": 5.2, "added_sugar": 0, "fat": 3.0,
                      "satfat": 1.9, "sodium": 45.0},
    "nutella": {"energy": 539, "protein": 6.3, "carbs": 57.5, "sugar": 56.3, "added_sugar": 49.8, "fat": 30.9,
                "satfat": 10.6, "sodium": 42},
    "peanutbutter": {"energy": 638, "protein": 26, "carbs": 21, "sugar": 9, "added_sugar": 6, "fat": 50,
                     "satfat": 10, "sodium": 400},
}
