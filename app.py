import json
import requests
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)

# Your API Gateway Invoke URL (from the API Gateway console)
API_URL = "https://ejmvfk0hoe.execute-api.us-east-1.amazonaws.com/prod/"

# Simple HTML form + result display
PAGE = """
<!DOCTYPE html>
<html>
<head>
  <title>Real Estate Price Predictor</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 520px; margin: 40px auto; padding: 0 16px; }
    h1 { font-size: 1.4rem; }
    label { display: block; margin-top: 12px; font-weight: 600; }
    input { width: 100%; padding: 8px; margin-top: 4px; box-sizing: border-box; }
    button { margin-top: 18px; padding: 10px 20px; font-size: 1rem; cursor: pointer; }
    #result { margin-top: 20px; padding: 14px; background: #f0f7f0; border-radius: 6px; display: none; }
    #error  { margin-top: 20px; padding: 14px; background: #fdecea; color: #b71c1c; border-radius: 6px; display: none; }
  </style>
</head>
<body>
  <h1>Real Estate Price Predictor</h1>
  <form id="form">
    <label>Size (sqm)</label>
    <input type="number" step="any" name="Size" value="150" required>
    <label>Bedrooms</label>
    <input type="number" step="any" name="Bedrooms" value="3">
    <label>Bathrooms</label>
    <input type="number" step="any" name="Bathrooms" value="2">
    <label>Main Location</label>
    <input type="text" name="Main Location" value="El Haram" required>
    <label>Sub Location / Street</label>
    <input type="text" name="Sub Location / Street" value="El Lebeny">
    <button type="submit">Predict Price</button>
  </form>
  <div id="result"></div>
  <div id="error"></div>

  <script>
    document.getElementById('form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const formData = new FormData(e.target);
      const data = {};
      formData.forEach((v, k) => { data[k] = isNaN(v) || v === '' ? v : Number(v); });

      const resultBox = document.getElementById('result');
      const errorBox  = document.getElementById('error');
      resultBox.style.display = 'none';
      errorBox.style.display  = 'none';

      try {
        const resp = await fetch('/predict', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        });
        const json = await resp.json();
        if (!resp.ok) throw new Error(json.error || 'Request failed');
        resultBox.textContent = 'Predicted price: ' + json.price.toLocaleString();
        resultBox.style.display = 'block';
      } catch (err) {
        errorBox.textContent = 'Error: ' + err.message;
        errorBox.style.display = 'block';
      }
    });
  </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(PAGE)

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
