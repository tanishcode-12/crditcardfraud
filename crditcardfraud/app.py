from flask import Flask, render_template, request, redirect, url_for, session
import numpy as np
import joblib
import csv
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "supersecretkey"

# Load ML model
model = joblib.load("fraud_model.pkl")
scaler = joblib.load("scaler.pkl")

USERS_FILE = "users.csv"
TRANSACTION_FILE = "transactions.csv"

# Create users file if not exists
if not os.path.exists(USERS_FILE):
    with open(USERS_FILE, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(["Username", "Password"])

# Create transaction file if not exists
if not os.path.exists(TRANSACTION_FILE):
    with open(TRANSACTION_FILE, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(["Timestamp", "V14", "V12", "V10", "V17", "V4",
                         "Amount", "Risk Score", "Risk Level", "Decision"])


# -------------------- AUTH --------------------

@app.route('/')
def login():
    return render_template("login.html")


@app.route('/register_page')
def register_page():
    return render_template("register.html")


@app.route('/register', methods=['POST'])
def register():
    username = request.form['username']
    password = request.form['password']

    with open(USERS_FILE, newline='', encoding='utf-8') as file:
        reader = csv.reader(file)
        next(reader)
        for row in reader:
            if row[0] == username:
                return render_template("register.html",
                                       error="Username already exists")

    hashed_password = generate_password_hash(password)

    with open(USERS_FILE, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow([username, hashed_password])

    return render_template("login.html",
                           success="Account created successfully! Please login.")


@app.route('/login', methods=['POST'])
def do_login():
    username = request.form['username']
    password = request.form['password']

    with open(USERS_FILE, newline='', encoding='utf-8') as file:
        reader = csv.reader(file)
        next(reader)
        for row in reader:
            if row[0] == username and check_password_hash(row[1], password):
                session['logged_in'] = True
                session['username'] = username
                return redirect(url_for('home'))

    return render_template("login.html", error="Invalid Credentials")


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# -------------------- FRAUD SYSTEM --------------------

@app.route('/home')
def home():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    transactions = []
    if os.path.exists(TRANSACTION_FILE):
        with open(TRANSACTION_FILE, newline='', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader)
            transactions = list(reader)

    return render_template("index.html",
                           transactions=transactions,
                           username=session.get('username'))


@app.route('/predict', methods=['POST'])
def predict():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    try:
        v14 = float(request.form['V14'])
        v12 = float(request.form['V12'])
        v10 = float(request.form['V10'])
        v17 = float(request.form['V17'])
        v4  = float(request.form['V4'])
        amount = float(request.form['Amount'])

        features = np.array([[v14, v12, v10, v17, v4, amount]])
        features_scaled = scaler.transform(features)

        probability = model.predict_proba(features_scaled)[0][1]
        risk_score = round(probability * 100, 2)

        if risk_score < 30:
            risk_level = "LOW RISK"
            decision = "APPROVE"
            alert = ""
        elif risk_score < 70:
            risk_level = "MEDIUM RISK"
            decision = "REVIEW"
            alert = "Manual Review Required"
        else:
            risk_level = "HIGH RISK"
            decision = "DECLINE"
            alert = "FRAUD ALERT - Immediate Action Required!"

        prediction_text = "Fraudulent Transaction" if probability > 0.5 else "Legitimate Transaction"

        with open(TRANSACTION_FILE, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                             v14, v12, v10, v17, v4,
                             amount, risk_score, risk_level, decision])

        transactions = []
        with open(TRANSACTION_FILE, newline='', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader)
            transactions = list(reader)

        return render_template("index.html",
                               prediction_text=prediction_text,
                               probability=risk_score,
                               risk_level=risk_level,
                               decision=decision,
                               alert=alert,
                               transactions=transactions,
                               username=session.get('username'))

    except Exception as e:
        return f"Error: {str(e)}"


if __name__ == "__main__":
    app.run(debug=True)
