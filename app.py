import csv
import json
from collections import defaultdict
from pathlib import Path

import requests
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)

# Your API Gateway Invoke URL (from the API Gateway console)
API_URL = "https://ejmvfk0hoe.execute-api.us-east-1.amazonaws.com/prod/"

DISTRICTS = [
    "Heliopolis - Masr El Gedida",
    "El Haram",
    "Faisal",
    "New Administrative Capital",
    "New Cairo - 5th Settlement",
]


def load_location_options():
    locations = defaultdict(set)
    dataset_path = Path(__file__).with_name("aqarmap_cleaned.csv")

    try:
        with dataset_path.open(newline="", encoding="utf-8-sig") as dataset:
            for row in csv.DictReader(dataset):
                district = (row.get("Main Location") or "").strip()
                street = (row.get("Sub Location / Street") or "").strip()
                if district and street:
                    locations[district].add(street)
    except OSError:
        pass

    return {district: sorted(streets) for district, streets in locations.items()}


LOCATION_OPTIONS = load_location_options()

PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0c1422">
  <title>Property Price Estimator</title>
  <style>
    :root {
      color-scheme: dark;
      --ink: #edf4f5;
      --muted: #91a1b3;
      --panel: #111b2c;
      --field: #0c1525;
      --line: #263449;
      --teal: #24b8a7;
      --teal-deep: #124e55;
      --coral: #ff9778;
    }
    * { box-sizing: border-box; }
    body {
      min-height: 100vh;
      margin: 0;
      color: var(--ink);
      background: radial-gradient(ellipse at 18% 0%, #174e54 0, transparent 38%), #0c1422;
      font-family: "Trebuchet MS", "Segoe UI", sans-serif;
    }
    .page { width: min(100% - 32px, 1000px); margin: 0 auto; padding: 42px 0 56px; }
    .masthead { display: flex; align-items: center; gap: 16px; padding: 0 12px 26px; }
    .brand-mark {
      display: grid; width: 48px; height: 48px; place-items: center; flex: 0 0 auto;
      border: 1px solid #ffffff24; border-radius: 14px; background: #ffffff10; color: #ffad87;
      font-size: 25px;
    }
    h1 { margin: 0; font-size: 25px; line-height: 1.2; font-weight: 700; }
    .tagline { margin: 7px 0 0; color: #c2d0d5; font-size: 14px; }
    .form-shell {
      padding: clamp(20px, 4vw, 36px); border: 1px solid #ffffff0d; border-radius: 18px;
      background: linear-gradient(145deg, #121d30, #101827 78%); box-shadow: 0 24px 70px #0005;
    }
    .section-heading { display: flex; align-items: center; gap: 12px; margin: 0 0 23px; }
    .pin {
      display: grid; width: 40px; height: 40px; place-items: center; flex: 0 0 auto;
      border: 1px solid #ffffff0b; border-radius: 12px; background: #0c1525; color: #ff6f91; font-size: 20px;
    }
    h2 { margin: 0; font-size: 17px; }
    .section-note { margin: 5px 0 0; color: var(--muted); font-size: 12px; }
    .grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 18px 14px; }
    .field { min-width: 0; }
    .span-3 { grid-column: span 3; }
    .span-2 { grid-column: span 2; }
    .span-6 { grid-column: 1 / -1; }
    label { display: block; margin: 0 0 8px; color: #aab9c8; font-size: 12px; font-weight: 600; }
    input, select {
      display: block; width: 100%; min-height: 52px; padding: 0 14px;
      border: 1px solid var(--line); border-radius: 10px; outline: none;
      background: var(--field); color: var(--ink); font: inherit; font-size: 14px;
      transition: border-color 140ms ease, box-shadow 140ms ease;
    }
    select:disabled { color: #6f7d8f; cursor: not-allowed; }
    input:focus, select:focus { border-color: var(--teal); box-shadow: 0 0 0 3px #24b8a71c; }
    .divider { grid-column: 1 / -1; height: 1px; margin: 8px 0 3px; background: var(--line); }
    .details-heading { grid-column: 1 / -1; margin: 0 0 -3px; color: #dce5eb; font-size: 14px; }
    .actions { display: flex; align-items: center; gap: 16px; margin-top: 24px; }
    button {
      min-height: 50px; padding: 0 23px; border: 0; border-radius: 10px;
      background: var(--teal); color: #062a2b; font: inherit; font-weight: 700; cursor: pointer;
      transition: background 140ms ease, transform 140ms ease;
    }
    button:hover { background: #43d0bd; transform: translateY(-1px); }
    button:disabled { opacity: .65; cursor: wait; transform: none; }
    .fine-print { margin: 0; color: var(--muted); font-size: 12px; }
    .notice { display: none; margin-top: 20px; padding: 17px 19px; border-radius: 10px; }
    #result { border: 1px solid #24b8a74a; background: #123631; }
    #error { border: 1px solid #ff97784a; background: #3a2428; color: #ffc0ad; }
    .result-label { color: #a9c8c0; font-size: 12px; }
    .result-price { margin-top: 4px; color: #b9f4dc; font-size: 27px; font-weight: 700; }
    @media (max-width: 640px) {
      .page { width: min(100% - 22px, 1000px); padding-top: 24px; }
      .masthead { padding: 0 5px 19px; }
      h1 { font-size: 21px; }
      .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 11px; }
      .span-3, .span-2 { grid-column: span 1; }
      .span-6, .divider, .details-heading { grid-column: 1 / -1; }
      .actions { align-items: stretch; flex-direction: column; }
      button { width: 100%; }
    }
    @media (max-width: 380px) {
      .grid { grid-template-columns: 1fr; }
      .span-3, .span-2, .span-6, .divider, .details-heading { grid-column: 1; }
    }
  </style>
</head>
<body>
  <main class="page">
    <header class="masthead">
      <div class="brand-mark" aria-hidden="true">⌂</div>
      <div>
        <h1>Property Price Estimator</h1>
        <p class="tagline">Instant price estimate for properties in Egypt</p>
      </div>
    </header>

    <section class="form-shell" aria-labelledby="location-title">
      <div class="section-heading">
        <div class="pin" aria-hidden="true">●</div>
        <div>
          <h2 id="location-title">Location</h2>
          <p class="section-note">Choose the area and property details</p>
        </div>
      </div>
      <form id="form">
        <div class="grid">
          <div class="field span-3">
            <label for="district">District</label>
            <select id="district" name="Main Location" required>
              <option value="" disabled>Choose a district</option>
              {% for district in districts %}
              <option value="{{ district }}" {% if district == 'El Haram' %}selected{% endif %}>{{ district }}</option>
              {% endfor %}
            </select>
          </div>
          <div class="field span-3">
            <label for="street">Compound / Street</label>
            <select id="street" name="Sub Location / Street" required>
              <option value="" selected disabled>Choose a district first</option>
            </select>
          </div>

          <div class="divider"></div>
          <h3 class="details-heading">Apartment details</h3>

          <div class="field span-2">
            <label for="size">Size (sqm)</label>
            <input id="size" type="number" min="1" step="any" name="Size" value="150" placeholder="e.g. 150" required>
          </div>
          <div class="field span-2">
            <label for="bedrooms">Bedrooms</label>
            <input id="bedrooms" type="number" min="0" step="1" name="Bedrooms" value="3" required>
          </div>
          <div class="field span-2">
            <label for="bathrooms">Bathrooms</label>
            <input id="bathrooms" type="number" min="0" step="1" name="Bathrooms" value="2" required>
          </div>
        </div>
        <div class="actions">
          <button id="submit-button" type="submit">Estimate property price</button>
          <p class="fine-print">An estimate based on the property details provided.</p>
        </div>
      </form>
      <div id="result" class="notice" role="status" aria-live="polite">
        <div class="result-label">Estimated property price</div>
        <div id="result-price" class="result-price"></div>
      </div>
      <div id="error" class="notice" role="alert"></div>
    </section>
  </main>

  <script>
    const locationOptions = {{ location_options|tojson }};
    const districtSelect = document.getElementById('district');
    const streetSelect = document.getElementById('street');
    const defaultStreets = Object.values(locationOptions).flat().sort();

    function updateStreets() {
      const selectedDistrict = districtSelect.value;
      const streets = locationOptions[selectedDistrict] || defaultStreets;
      streetSelect.replaceChildren(new Option('Choose a compound or street', '', true, true));
      streetSelect.options[0].disabled = true;
      streets.forEach((street) => streetSelect.add(new Option(street, street)));
      streetSelect.disabled = streets.length === 0;
      if (selectedDistrict === 'El Haram' && streets.includes('El Lebeny')) {
        streetSelect.value = 'El Lebeny';
      }
    }

    districtSelect.addEventListener('change', updateStreets);
    updateStreets();

    document.getElementById('form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const formData = new FormData(e.target);
      const data = Object.fromEntries(formData.entries());
      data.Size = Number(data.Size);
      data.Bedrooms = Number(data.Bedrooms);
      data.Bathrooms = Number(data.Bathrooms);
      const resultBox = document.getElementById('result');
      const errorBox  = document.getElementById('error');
      const submitButton = document.getElementById('submit-button');
      resultBox.style.display = 'none';
      errorBox.style.display  = 'none';
      submitButton.disabled = true;
      submitButton.textContent = 'Estimating...';

      try {
        const resp = await fetch('/predict', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        });
        const json = await resp.json();
        if (!resp.ok) throw new Error(json.error || 'Request failed');
        document.getElementById('result-price').textContent = new Intl.NumberFormat('en-EG', {
          style: 'currency', currency: 'EGP', maximumFractionDigits: 0
        }).format(json.price);
        resultBox.style.display = 'block';
      } catch (err) {
        errorBox.textContent = 'Error: ' + err.message;
        errorBox.style.display = 'block';
      } finally {
        submitButton.disabled = false;
        submitButton.textContent = 'Estimate property price';
      }
    });
  </script>
</body>
</html>
"""

@app.route("/")
def index():
  return render_template_string(PAGE, districts=DISTRICTS, location_options=LOCATION_OPTIONS)

@app.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()
        # Wrap exactly as your Lambda expects: {"body": "<json string>"}
        payload = {"body": json.dumps(data)}
        resp = requests.post(API_URL, json=payload, timeout=30)
        resp.raise_for_status()
        result = resp.json()
        # API Gateway -> Lambda returns [{"price": ...}]
        price = result[0]["price"] if isinstance(result, list) else result["price"]
        return jsonify({"price": price})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
