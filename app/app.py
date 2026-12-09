from flask import Flask, request, render_template_string, Response
import sqlite3
import os
from prometheus_client import Counter, generate_latest, REGISTRY

app = Flask(__name__)

# --- MÉTRIQUES DE SÉCURITÉ ---
ATTACK_COUNTER = Counter('app_attacks_total', 'Nombre d attaques detectees', ['attack_type'])

def detect_attacks(data):
    data = data.lower()
    if "' or " in data or "select " in data:
        ATTACK_COUNTER.labels(attack_type='sqli').inc()
    if "<script>" in data:
        ATTACK_COUNTER.labels(attack_type='xss').inc()

@app.route('/metrics')
def metrics():
    return Response(generate_latest(REGISTRY), mimetype="text/plain")
# -----------------------------

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, password TEXT)''')
    c.execute('''INSERT OR IGNORE INTO users (id, username, password) VALUES (1, 'admin', 'admin123')''')
    c.execute('''CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY, content TEXT)''')
    conn.commit()
    conn.close()

init_db()

BASE_TEMPLATE = """
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <title>SecureMail - Portail</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body { background-color: #f8f9fa; }
        .navbar { background-color: #212529; }
        .navbar-brand { color: #fff !important; font-weight: bold; }
        .card { border: none; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg">
        <div class="container">
            <a class="navbar-brand" href="/app/">🛡️ SecureMail</a>
            <div class="d-flex w-50">
                <form class="d-flex w-100" action="/app/search" method="GET">
                    <input class="form-control me-2" type="search" name="q" placeholder="Rechercher..." required>
                    <button class="btn btn-outline-light" type="submit">Chercher</button>
                </form>
            </div>
        </div>
    </nav>
    <div class="container mt-5">{{ content | safe }}</div>
</body>
</html>
"""

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Détection d'attaque
        detect_attacks(username + password)
        
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"
        try:
            c.execute(query)
            user = c.fetchone()
            if user:
                content = f"<div class='alert alert-success'>Connexion réussie ! Bienvenue <b>{username}</b></div>"
            else:
                content = "<div class='alert alert-danger'>Identifiants incorrects.</div>"
        except Exception as e:
            content = f"<div class='alert alert-warning'>Erreur SQL : {e}</div>"
        conn.close()
    else:
        content = """
        <div class="row justify-content-center"><div class="col-md-5"><div class="card"><div class="card-body">
            <h3 class="card-title text-center mb-4">Connexion</h3>
            <form method="POST" action="/app/">
                <div class="mb-3"><label>Nom d'utilisateur</label><input type="text" class="form-control" name="username" required></div>
                <div class="mb-3"><label>Mot de passe</label><input type="password" class="form-control" name="password" required></div>
                <button type="submit" class="btn btn-primary w-100">Se connecter</button>
            </form>
            <hr><div class="text-center"><a href="/app/guestbook">📖 Aller au Livre d'Or</a></div>
        </div></div></div></div>
        """
    return render_template_string(BASE_TEMPLATE, content=content)

@app.route('/search')
def search():
    q = request.args.get('q', '')
    
    # Détection d'attaque
    detect_attacks(q)
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    query = f"SELECT username FROM users WHERE username LIKE '%{q}%'"
    try:
        c.execute(query)
        results = c.fetchall()
        if results:
            content = f"<h4>Résultats pour '{q}' :</h4><ul class='list-group'>"
            for r in results: content += f"<li class='list-group-item'>{r[0]}</li>"
            content += "</ul><br><a href='/app/' class='btn btn-secondary'>Retour</a>"
        else:
            content = f"<div class='alert alert-info'>Aucun résultat pour '{q}'.</div><a href='/app/' class='btn btn-secondary'>Retour</a>"
    except Exception as e:
        content = f"<div class='alert alert-danger'>Erreur : {e}</div><a href='/app/' class='btn btn-secondary'>Retour</a>"
    conn.close()
    return render_template_string(BASE_TEMPLATE, content=content)

@app.route('/guestbook', methods=['GET', 'POST'])
def guestbook():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    if request.method == 'POST':
        content_val = request.form['content']
        # Détection d'attaque
        detect_attacks(content_val)
        
        c.execute(f"INSERT INTO comments (content) VALUES ('{content_val}')")
        conn.commit()

    c.execute("SELECT content FROM comments")
    comments = c.fetchall()
    conn.close()

    html = """
    <div class="row justify-content-center"><div class="col-md-8">
        <div class="card mb-4"><div class="card-body">
            <h3 class="card-title">📖 Livre d'Or</h3>
            <form method="POST" action="/app/guestbook">
                <div class="input-group mb-3">
                    <input type="text" class="form-control" name="content" placeholder="Message..." required>
                    <button class="btn btn-primary" type="submit">Publier</button>
                </div>
            </form>
        </div></div><h4>Messages :</h4><div class="list-group">
    """
    for comment in comments:
        html += f"<div class='list-group-item'>💬 {comment[0]}</div>"
    html += "</div><br><a href='/app/' class='btn btn-secondary'>Retour</a></div></div>"
    return render_template_string(BASE_TEMPLATE, content=html)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
