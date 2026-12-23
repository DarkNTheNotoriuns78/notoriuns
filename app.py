import os
import time
import feedparser
import requests
import json
from datetime import datetime
from threading import Thread
from flask import Flask, jsonify, render_template_string
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

# --- CONFIGURAÇÃO ---
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

app = Flask(__name__)
# Configuração do banco PostgreSQL com timeout para evitar travamentos
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    "connect_args": {"connect_timeout": 30}
}
db = SQLAlchemy(app)

# --- MODELO DE DADOS ---
class News(db.Model):
    __tablename__ = 'news'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), unique=True, nullable=False)
    summary_pt = db.Column(db.Text)
    summary_en = db.Column(db.Text)
    source = db.Column(db.String(100))
    category = db.Column(db.String(50))
    link = db.Column(db.String(255))
    published_at = db.Column(db.DateTime, default=datetime.utcnow)

# --- IA COM FALLBACK E TRADUÇÃO ---
def summarize_with_ai(title, summary):
    if not API_KEY:
        return summary[:150], summary[:150]
    try:
        model_name = "gemini-1.5-flash" 
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
        # Pedindo ambos os idiomas de uma vez
        prompt = f"Resuma o seguinte título e texto em JSON com dois campos: 'pt' e 'en'. Título: {title}. Texto: {summary}"
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            text = data['candidates'][0]['content']['parts'][0]['text']
            text = text.replace('```json', '').replace('```', '')
            res = json.loads(text)
            return res.get('pt', summary[:150]), res.get('en', summary[:150])
        return summary[:150], summary[:150]
    except Exception as e:
        print(f"[-] Erro IA: {e}")
        return summary[:150], summary[:150]

# --- INFRAESTRUTURA ---
RSS_SOURCES = {
    'economia': 'https://www.cnbc.com/id/100003114/device/rss/rss.html',
    'politica': 'https://rss.politico.com/politics-news.xml',
    'mundo': 'https://www.theguardian.com/world/rss'
}

def scraper_loop():
    print("[+] Scraper iniciado (Supabase/Postgres).")
    while True:
        try:
            with app.app_context():
                for category, url in RSS_SOURCES.items():
                    feed = feedparser.parse(url)
                    for entry in feed.entries[:4]:
                        title = entry.get('title', 'Sem Título')
                        if not News.query.filter_by(title=title).first():
                            raw = entry.get('summary', 'Resumo indisponível.')
                            pt, en = summarize_with_ai(title, raw)
                            new_news = News(
                                title=title, 
                                summary_pt=pt, 
                                summary_en=en, 
                                source=entry.get('source', {}).get('title', 'Agência Global'), 
                                category=category, 
                                link=entry.get('link', '#'), 
                                published_at=datetime.utcnow()
                            )
                            db.session.add(new_news)
                db.session.commit()
            print("[+] Base de dados atualizada.")
        except Exception as e:
            print(f"[-] Erro no Scraper: {e}")
        time.sleep(600)

# Inicializa o banco no contexto da aplicação
with app.app_context():
    db.create_all()
Thread(target=scraper_loop, daemon=True).start()

# --- ROTAS ---
@app.route('/api/news')
def get_news():
    news = News.query.order_by(News.published_at.desc()).limit(24).all()
    return jsonify([{'title': n.title, 'pt': n.summary_pt, 'en': n.summary_en, 'category': n.category, 'link': n.link} for n in news])

@app.route('/')
def home():
    html_content = '''<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="UTF-8"><title>NOTORIUNS // WORDEXPRESS</title>
<style>
    :root { --bg: #050505; --surface-1: #0d0d0d; --accent: #00ffcc; --text-primary: #e0e0e0; --text-muted: #777777; --border: #222222; } 
    body { background: var(--bg); color: var(--text-primary); font-family: 'Consolas', monospace; padding: 2rem; } 
    .header-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; } 
    .card { background: var(--surface-1); padding: 1.25rem; border: 1px solid var(--border); cursor: pointer; transition: 0.3s; } 
    .card:hover { border-color: var(--accent); }
    .badge { color: var(--accent); font-size: 10px; text-transform: uppercase; margin-bottom: 10px; font-weight: bold; } 
    h3 { font-size: 14px; margin: 0 0 10px 0; color: #ffffff; } 
    p { font-size: 12px; color: var(--text-muted); margin: 0 0 1.2rem 0; }
    select { background: var(--surface-1); color: var(--text-primary); border: 1px solid var(--border); padding: 5px; }
</style></head>
<body>
    <div class="header-bar">
        <h1>[NOTORIUNS // WORDEXPRESS]</h1>
        <select id="lang-select">
            <option value="pt">Português (PT)</option>
            <option value="en">English (EN)</option>
        </select>
    </div>
    <div class="grid" id="news-grid"><p>CONECTANDO NODOS...</p></div>
<script>
let newsData = [];
async function loadNews() { 
    try { 
        const res = await fetch('/api/news'); 
        newsData = await res.json(); 
        render();
    } catch(e) { console.error("Erro ao buscar:", e); } 
} 
function render() {
    const lang = document.getElementById('lang-select').value;
    document.getElementById('news-grid').innerHTML = newsData.map(i => `
        <div class="card" onclick="window.open('${i.link}', '_blank')">
            <div class="badge">[ ${i.category} ]</div>
            <h3>${i.title}</h3>
            <p>${i[lang]}</p>
        </div>
    `).join('');
}
document.getElementById('lang-select').onchange = render;
loadNews(); setInterval(loadNews, 30000);
</script></body></html>'''
    return render_template_string(html_content)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)