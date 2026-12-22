import time
import sqlite3
import feedparser
import subprocess
import os
import requests
from datetime import datetime
from threading import Thread
from flask import Flask, jsonify, render_template_string
from dotenv import load_dotenv

# --- CONFIGURAÇÃO ---
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

# --- IA COM FALLBACK (VERSÃO BLINDADA) ---
def summarize_with_ai(title, summary, lang="pt"):
    if not API_KEY:
        return summary[:150] + "..."
    try:
        model_name = "gemini-1.5-flash" 
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
        payload = {"contents": [{"parts": [{"text": f"Resuma em 2 linhas impactantes em {lang}. Título: {title}. Resumo: {summary}"}]}]}
        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            if 'candidates' in data and len(data['candidates']) > 0:
                return data['candidates'][0]['content']['parts'][0]['text']
        return summary[:150] + "..."
    except Exception as e:
        print(f"[-] Erro IA: {e}")
        return summary[:150] + "..."

# --- INFRAESTRUTURA ---
app = Flask(__name__)
DB_NAME = 'notoriuns.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    # Adicionado campo 'link' na criação da tabela caso não exista
    cursor.execute('''CREATE TABLE IF NOT EXISTS news 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT UNIQUE, summary TEXT, 
                       source TEXT, category TEXT, link TEXT, published_at TEXT)''')
    conn.commit()
    conn.close()

RSS_SOURCES = {
    'economia': 'https://www.cnbc.com/id/100003114/device/rss/rss.html',
    'politica': 'https://rss.politico.com/politics-news.xml',
    'mundo': 'https://www.theguardian.com/world/rss'
}

def scraper_loop():
    print("[+] Scraper iniciado.")
    while True:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            for category, url in RSS_SOURCES.items():
                feed = feedparser.parse(url)
                for entry in feed.entries[:4]:
                    title = entry.get('title', 'Sem Título')
                    raw_summary = entry.get('summary', 'Resumo indisponível.')
                    source = entry.get('source', {}).get('title', 'Agência Global')
                    link = entry.get('link', '#')
                    
                    curated_summary = summarize_with_ai(title, raw_summary, "pt")

                    try:
                        cursor.execute('INSERT INTO news (title, summary, source, category, link, published_at) VALUES (?, ?, ?, ?, ?, ?)',
                                       (title, curated_summary, source, category, link, datetime.now().isoformat()))
                    except sqlite3.IntegrityError:
                        continue
            
            conn.commit()
            conn.close()
            print("[+] Base de dados atualizada.")
        except Exception as e:
            print(f"[-] Erro no Scraper: {e}")
        time.sleep(600)

# Inicializa banco e thread
init_db()
Thread(target=scraper_loop, daemon=True).start()

@app.route('/api/news')
def get_news():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM news ORDER BY published_at DESC LIMIT 24')
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(rows)

@app.route('/')
def home():
    html_content = '''<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="UTF-8"><title>NOTORIUNS ／/ GLOBAL INTELLIGENCE</title>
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
        <h1>[NOTORIUNS ／/ WORDEXPRESS]</h1>
        <select id="lang-select">
            <option value="pt">Português (PT)</option>
            <option value="en">English (EN)</option>
        </select>
    </div>
    <div class="grid" id="news-grid"><p>CONECTANDO NODOS...</p></div>
<script>
async function loadNews() { 
    try { 
        const res = await fetch('/api/news'); 
        const data = await res.json(); 
        if(data.length > 0) { 
            document.getElementById('news-grid').innerHTML = data.map(i => `
                <div class="card" onclick="window.open('${i.link}', '_blank')">
                    <div class="badge">[ ${i.category} ]</div>
                    <h3>${i.title}</h3>
                    <p>${i.summary}</p>
                </div>
            `).join(''); 
        } 
    } catch(e) { console.error("Erro ao buscar:", e); } 
} 
loadNews(); 
setInterval(loadNews, 30000);
</script></body></html>'''
    return render_template_string(html_content)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)