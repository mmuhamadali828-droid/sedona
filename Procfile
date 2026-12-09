web: gunicorn mat:app

from flask import Flask, render_template_string
from urllib.parse import quote

app = Flask(__name__)

WHATSAPP = "992104143449"

products = [
    {"name": "BMW M5 F90", "price": 15, "cat": "cars", "img": "https://loremflickr.com/800/600/bmw,m5?lock=11", "tag": "Хит"},
    {"name": "BMW M4", "price": 15, "cat": "cars", "img": "https://loremflickr.com/800/600/bmw,m4?lock=12", "tag": "Хит"},
    {"name": "BMW M2", "price": 15, "cat": "cars", "img": "https://loremflickr.com/800/600/bmw,m2?lock=13", "tag": ""},
    {"name": "BMW X7", "price": 10, "cat": "cars", "img": "https://loremflickr.com/800/600/bmw,x7?lock=14", "tag": ""},
    {"name": "Mercedes Banan", "price": 15, "cat": "cars", "img": "https://loremflickr.com/800/600/mercedes,sedan?lock=15", "tag": ""},
    {"name": "Mercedes 124", "price": 15, "cat": "cars", "img": "https://loremflickr.com/800/600/mercedes,w124?lock=16", "tag": ""},
    {"name": "BMW M5", "price": 50, "cat": "accounts", "img": "https://loremflickr.com/800/600/sports,car?lock=17", "tag": "Аккаунт"},
    {"name": "Аккаунт 100 сомонӣ", "price": 100, "cat": "accounts", "img": "https://loremflickr.com/800/600/gaming,computer?lock=18", "tag": ""},
    {"name": "Аккаунт 150 сомонӣ", "price": 150, "cat": "accounts", "img": "https://loremflickr.com/800/600/gaming,setup?lock=19", "tag": ""},
    {"name": "Аккаунт 200 сомонӣ", "price": 200, "cat": "accounts", "img": "https://loremflickr.com/800/600/gaming,desk?lock=20", "tag": ""},
    {"name": "500K танга", "price": 25, "cat": "coins", "img": "https://loremflickr.com/800/600/gold,coins?lock=21", "tag": "Танга"},
    {"name": "50M танга", "price": 10, "cat": "coins", "img": "https://loremflickr.com/800/600/gold,money?lock=22", "tag": ""},
    {"name": "King Account", "price": 10, "cat": "coins", "img": "https://loremflickr.com/800/600/crown,gold?lock=23", "tag": "VIP"},
]

HTML = """
<!DOCTYPE html>
<html lang="tg">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#d10b20">
<title>CPM-MARKET</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f5f5f7;color:#171717;
font-family:Arial,sans-serif}
header{background:white;padding:17px 5%;
display:flex;align-items:center;justify-content:space-between;
position:sticky;top:0;z-index:5;box-shadow:0 2px 10px #ddd}
.logo{font-size:25px;font-weight:900;color:#d10b20}
.logo span{color:#171717}
header a{color:#171717;text-decoration:none;font-size:23px}
main{max-width:1100px;margin:auto;padding:15px}
.banner{background:linear-gradient(90deg,#10151d,#343a44);
color:white;padding:30px 22px;border-radius:18px;
min-height:210px;position:relative;overflow:hidden}
.banner h1{font-size:29px;max-width:270px;margin:0 0 10px}
.banner p{color:#ddd;max-width:280px}
.red{background:#d10b20;color:white;border:0;
padding:13px 20px;border-radius:10px;font-weight:bold;
text-decoration:none;display:inline-block}
.search{width:100%;padding:15px;border:1px solid #ddd;
border-radius:12px;margin:18px 0;font-size:16px}
.categories{display:grid;grid-template-columns:repeat(4,1fr);
gap:9px;margin:12px 0 25px}
.categories a{background:white;border-radius:12px;
padding:15px 5px;text-align:center;text-decoration:none;
color:#171717;font-size:13px;font-weight:bold}
.categories a span{display:block;font-size:23px;margin-bottom:7px}
h2{font-size:21px;margin:25px 0 14px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.card{background:white;border-radius:15px;overflow:hidden;
box-shadow:0 2px 9px #0000000c}
.card img{width:100%;height:145px;object-fit:cover;background:#eee}
.info{padding:11px}
.name{font-weight:bold;font-size:15px;min-height:35px}
.price{font-size:20px;color:#c81024;font-weight:900;margin:9px 0}
.order{display:block;text-align:center;background:#d10b20;
color:white;text-decoration:none;padding:12px 5px;
border-radius:9px;font-weight:bold}
.tag{background:#d10b20;color:white;padding:4px 8px;
border-radius:7px;font-size:11px}
footer{background:white;margin-top:35px;padding:25px;
text-align:center;color:#555}
footer a{color:#d10b20;text-decoration:none}
.notice{background:#fff3e0;padding:12px;border-radius:10px;
font-size:12px;color:#6d4b18;margin-top:15px}
@media(min-width:700px){
.grid{grid-template-columns:repeat(3,1fr)}
.card img{height:190px}
.banner{padding:45px}
}
@media(min-width:950px){.grid{grid-template-columns:repeat(4,1fr)}}
</style>
</head>
<body>

<header>
<div class="logo">🚘 CPM<span>-MARKET</span></div>
<a href="https://wa.me/{{phone}}" target="_blank">☏</a>
</header>

<main>
<section class="banner">
<h1>Мағозаи расмии CPM-MARKET</h1>
<p>Мошинҳо, аккаунтҳо ва тангаҳои Car Parking Multiplayer</p>
<a class="red" href="#cars">Харид кардан →</a>
</section>

<input class="search" id="search" placeholder="🔍 Ҷустуҷӯи мошин ё маҳсулот...">

<div class="categories">
<a href="#cars"><span>🚘</span>Мошинҳо</a>
<a href="#accounts"><span>👤</span>Аккаунт</a>
<a href="#coins"><span>🪙</span>Пули бозӣ</a>
<a href="#vip"><span>👑</span>VIP</a>
</div>

<h2 id="cars">🔥 Мошинҳои маъмул</h2>
<div class="grid">
{% for p in products if p.cat == 'cars' %}
<div class="card" data-name="{{p.name|lower}}">
<img src="{{p.img}}" loading="lazy" alt="{{p.name}}">
<div class="info">
<div class="name">{{p.name}}</div>
<div class="price">{{p.price}} сомонӣ</div>
<a class="order" href="https://wa.me/{{phone}}?text={{('Салом! Ба ман '+p.name+' лозим. Нархи '+p.price|string+' сомонӣ.')|urlencode}}" target="_blank">🛒 Заказ</a>
</div>
</div>
{% endfor %}
</div>

<h2 id="accounts">👤 Аккаунтҳои бозӣ</h2>
<div class="grid">
{% for p in products if p.cat == 'accounts' %}
<div class="card" data-name="{{p.name|lower}}">
<img src="{{p.img}}" loading="lazy" alt="{{p.name}}">
<div class="info">
<div class="name">{{p.name}}</div>
<div class="price">{{p.price}} сомонӣ</div>
<a class="order" href="https://wa.me/{{phone}}?text={{('Салом! Ба ман '+p.name+' лозим. Нархи '+p.price|string+' сомонӣ.')|urlencode}}" target="_blank">🛒 Заказ</a>
</div>
</div>
{% endfor %}
</div>

<h2 id="coins">🪙 Танга ва пул</h2>
<div class="grid">
{% for p in products if p.cat == 'coins' %}
<div class="card" data-name="{{p.name|lower}}">
<img src="{{p.img}}" loading="lazy" alt="{{p.name}}">
<div class="info">
<div class="name">{{p.name}}</div>
<div class="price">{{p.price}} сомонӣ</div>
<a class="order" href="https://wa.me/{{phone}}?text={{('Салом! Ба ман '+p.name+' лозим. Нархи '+p.price|string+' сомонӣ.')|urlencode}}" target="_blank">🛒 Заказ</a>
</div>
</div>
{% endfor %}
</div>

<div class="notice">
⚠️ Суратҳо барои намуна мебошанд. Пеш аз харид мувофиқати маҳсулот ва имконияти интиқоли онро тасдиқ кунед.
</div>
</main>

<footer>
<div class="logo">CPM-MARKET</div>
<p>Мағозаи Car Parking Multiplayer</p>
<a href="https://wa.me/{{phone}}" target="_blank">📱 WhatsApp: 104143449</a>
<p>© 2026 CPM-MARKET</p>
</footer>

<script>
document.getElementById('search').addEventListener('input',function(){
let q=this.value.toLowerCase();
document.querySelectorAll('.card').forEach(c=>{
c.style.display=c.dataset.name.includes(q)?'':'none';
});
});
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(
        HTML,
        products=products,
        phone=WHATSAPP
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
