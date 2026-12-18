"""Railway ticket booking demo.Run: pip install flask requests && python app.py"""
import os, hmac, hashlib, secrets
from datetime import date
import requests
from flask import Flask, request, redirect, session, abort, render_template_string

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", secrets.token_hex(16))
KEY = os.getenv("RAZORPAY_KEY_ID", "")
SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")

    # Sample data: edit or move to a database
STATIONS = ["Chennai Central", "Katpadi Jn", "Bengaluru City", "Coimbatore Jn"]
TRAINS = [("12607", "Lalbagh Express", "15:30", 1.0),
            ("12639", "Brindavan Express", "07:40", 1.1),
            ("12243", "Shatabdi Express", "07:15", 1.8)]
CLASSES = {"Second Sitting": 120, "Sleeper": 250, "AC 3 Tier": 650, "AC 2 Tier": 950}
BOOKINGS, ORDERS = {}, {}

LAYOUT = """<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>RailYatra</title>
    <link href="https://fonts.googleapis.com/css2?family=Fraunces:wght@700&family=Outfit:wght@400;600&display=swap" rel="stylesheet">
    <style>
    *{box-sizing:border-box}
    body{margin:0;min-height:100vh;font-family:Outfit,sans-serif;color:#14213d;
    background:linear-gradient(#1b1f4b,#6b3f7d 45%,#f08a5d 75%,#ffd27f) fixed}
    header{color:#fff;text-align:center;padding:32px 16px 8px}
    h1{font:700 clamp(2rem,6vw,3.5rem) Fraunces,serif;margin:0}
    main{max-width:640px;margin:16px auto 140px;padding:0 16px}
    .card{background:#fffdf8;border-radius:18px;padding:22px;margin-bottom:16px;box-shadow:0 12px 30px #0004}
    label{display:block;font-weight:600;margin-top:12px}
    input,select{width:100%;padding:11px;margin-top:4px;border:1px solid #bbb;border-radius:8px;font:inherit}
    button{width:100%;margin-top:18px;padding:13px;border:0;border-radius:10px;background:#c8102e;color:#fff;font:600 1.05rem Outfit;cursor:pointer}
    button:hover{background:#9d0c24}
    input[type=radio]{width:auto;margin-right:8px}
    .track{position:fixed;bottom:0;left:0;right:0;height:70px;overflow:hidden;background:#1a1430}
    .train{position:absolute;bottom:8px;white-space:nowrap;font-size:40px;animation:run 14s linear infinite}
    @keyframes run{from{left:100%}to{left:-400px}}
    @media(prefers-reduced-motion:reduce){.train{animation:none;left:20px}}
    </style></head><body><header><h1>RailYatra</h1><p>Book your train ticket in minutes</p></header>
    <main>{% block body %}{% endblock %}</main>
    <div class="track" aria-hidden="true"><div class="train">🚆🚃🚃🚃🚃</div></div></body></html>"""


def page(body, **ctx):
        html = LAYOUT.replace("{% block body %}{% endblock %}", body)
        return render_template_string(html, csrf=session.setdefault("csrf", secrets.token_hex(16)), **ctx)


@app.before_request
def check_csrf():
        if request.method == "POST":
            if request.form.get("csrf") != session.get("csrf") or not session.get("csrf"):
                abort(400)


@app.get("/")
def home():
        return page("""<form class="card" method="post" action="/book">
    <input type="hidden" name="csrf" value="{{csrf}}">
    <label>Passenger name<input name="name" required maxlength="50"></label>
    <label>Age<input name="age" type="number" min="1" max="120" required></label>
    <label>From<select name="src">{% for s in stations %}<option>{{s}}</option>{% endfor %}</select></label>
    <label>To<select name="dst">{% for s in stations|reverse %}<option>{{s}}</option>{% endfor %}</select></label>
    <label>Journey date<input name="day" type="date" min="{{today}}" required></label>
    <label>Train<select name="train">{% for t in trains %}<option value="{{t[0]}}">{{t[0]}} {{t[1]}}, {{t[2]}}</option>{% endfor %}</select></label>
    <label>Class<select name="cls">{% for c,f in classes.items() %}<option value="{{c}}">{{c}} (from ₹{{f}})</option>{% endfor %}</select></label>
    <button>Continue to payment</button></form>""",
                    stations=STATIONS, trains=TRAINS, classes=CLASSES, today=date.today())


@app.post("/book")
def book():
        f = request.form
        train = next((t for t in TRAINS if t[0] == f["train"]), None)
        if (not train or f["cls"] not in CLASSES or f["src"] == f["dst"]
                or f["src"] not in STATIONS or f["dst"] not in STATIONS
                or f["day"] < str(date.today())):
            return page('<div class="card">Choose two different stations and a valid date. <a href="/">Go back</a></div>'), 400
        bid = secrets.token_hex(5).upper()
        BOOKINGS[bid] = dict(name=f["name"], age=f["age"], src=f["src"], dst=f["dst"], day=f["day"],
                            train=f"{train[0]} {train[1]}", cls=f["cls"],
                            fare=round(CLASSES[f["cls"]] * train[3]), status="Unpaid")
        return redirect(f"/pay/{bid}")


@app.get("/pay/<bid>")
def pay(bid):
        b = BOOKINGS.get(bid) or abort(404)
        if b["status"] != "Unpaid":
            return redirect(f"/ticket/{bid}")
        if KEY and SECRET:  # Razorpay Checkout offers UPI, credit and debit cards
            if bid not in ORDERS:
                r = requests.post("https://api.razorpay.com/v1/orders", auth=(KEY, SECRET), timeout=15,
                                json={"amount": b["fare"] * 100, "currency": "INR", "receipt": bid})
                r.raise_for_status()
                ORDERS[bid] = r.json()["id"]
            return page("""<div class="card"><h2>Pay ₹{{b.fare}}</h2>
    <button id="go">Pay with UPI or card</button></div>
    <form id="f" method="post" action="/verify/{{bid}}"><input type="hidden" name="csrf" value="{{csrf}}">
    <input type="hidden" name="razorpay_payment_id"><input type="hidden" name="razorpay_signature"></form>
    <script src="https://checkout.razorpay.com/v1/checkout.js"></script>
    <script>
    document.getElementById('go').onclick=()=>new Razorpay({key:{{key|tojson}},order_id:{{order|tojson}},name:'RailYatra',
    handler:r=>{const f=document.getElementById('f');
    f.razorpay_payment_id.value=r.razorpay_payment_id;f.razorpay_signature.value=r.razorpay_signature;f.submit()}}).open();
    </script>""", b=b, bid=bid, key=KEY, order=ORDERS[bid])
        # Demo mode. Payment fields have no "name", so they are never sent to the server.
        return page("""<form class="card" method="post" action="/demo/{{bid}}">
    <input type="hidden" name="csrf" value="{{csrf}}">
    <h2>Pay ₹{{b.fare}}</h2><p><b>Demo mode.</b> No money is charged. Do not enter real payment details.</p>
    <label><input type="radio" name="method" value="UPI" checked>UPI</label>
    <label><input type="radio" name="method" value="Credit card">Credit card</label>
    <label><input type="radio" name="method" value="Debit card">Debit card</label>
    <div id="upi"><label>UPI ID<input value="test@upi"></label></div>
    <div id="card" hidden><label>Card number<input value="4111 1111 1111 1111" readonly></label>
    <label>Expiry<input value="12/30" readonly></label><label>CVV<input value="123" readonly></label></div>
    <button>Pay ₹{{b.fare}}</button></form>
    <script>document.querySelectorAll('[name=method]').forEach(x=>x.onchange=()=>{
    upi.hidden=x.value!=='UPI';card.hidden=x.value==='UPI'})</script>""", b=b, bid=bid)


@app.post("/demo/<bid>")
def demo(bid):
        b = BOOKINGS.get(bid) or abort(404)
        method = request.form.get("method")
        if (KEY and SECRET) or method not in ("UPI", "Credit card", "Debit card"):
            abort(403)
        b["status"] = f"Demo payment ({method})"
        return redirect(f"/ticket/{bid}")


@app.post("/verify/<bid>")
def verify(bid):
        b = BOOKINGS.get(bid) or abort(404)
        order = ORDERS.get(bid) or abort(400)
        msg = f"{order}|{request.form.get('razorpay_payment_id', '')}".encode()
        good = hmac.new(SECRET.encode(), msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, request.form.get("razorpay_signature", "")):
            abort(400)
        b["status"] = "Paid"
        return redirect(f"/ticket/{bid}")


@app.get("/ticket/<bid>")
def ticket(bid):
        b = BOOKINGS.get(bid) or abort(404)
        if b["status"] == "Unpaid":
            return redirect(f"/pay/{bid}")
        return page("""<div class="card"><h2>Booking confirmed</h2><p>Reference: <b>{{bid}}</b></p>
    <p>{{b.name}}, age {{b.age}}</p><p>{{b.src}} to {{b.dst}} on {{b.day}}</p>
    <p>{{b.train}}, {{b.cls}}</p><p>₹{{b.fare}}: {{b.status}}</p><a href="/">Book another ticket</a></div>""", b=b, bid=bid)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)