import cloudscraper
import requests
import time
import re
import os
from datetime import datetime, timedelta, timezone
from deep_translator import GoogleTranslator
import threading
import telebot
import feedparser
from bs4 import BeautifulSoup
from flask import Flask
from gtts import gTTS  # 🎯 వాయిస్ నోట్ కోసం కొత్త లైబ్రరీ

# --- CONFIG ---
TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID") 
VIP_CHAT_ID = os.getenv("VIP_CHAT_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

bot = telebot.TeleBot(TOKEN)
MODEL_NAME = "gemini-2.5-flash" # 💡 requests ద్వారా వాడటానికి స్టేబుల్ మోడల్

# ఇండియా టైమ్‌జోన్ (IST) సెటప్
IST = timezone(timedelta(hours=5, minutes=30))

app = Flask('')

@app.route('/')
def home():
    return "Bot is running!"

def run_server():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

# --- LOG ---
def log(msg, level="INFO"):
    print(f"[{datetime.now(IST).strftime('%H:%M:%S')}] [{level}] {msg}")

# --- DATA ---
rss_news_store = []
sent_links = set()
pinned_messages_store = []  
MAX_NEWS = 5000
CLEAR_COUNT = 1000

## 🔴 చంటి గారి 100% పక్కా మాస్టర్ వాచ్‌లిస్ట్
MY_WATCHLIST = [
    # 1. A - B Stocks
    "ANANTRAJ", "ANANT RAJ", "APOLLO", "APOLLO HOSPITALS", "BBOX", "BLACK BOX", 
    "BEL", "BHARAT ELECTRONICS", "BHARTIARTL", "BHARTI AIRTEL", "AIRTEL", 
    "BLS", "BLS INTERNATIONAL", "BLUECLOUD", "BLUE CLOUD", "BSE", "BSE LTD",

    # 2. C - G Stocks
    "CDSL", "CGPOWER", "CG POWER", "CHOLAFIN", "CHOLAMANDALAM", "CLEANMAX", "CLEAN MAX",
    "COFORGE", "DIXON", "DIXON TECH", "E2E", "E2E NETWORKS", "EIEL", "Enviro Infra Engineers Ltd", 
    "ETERNAL", "FRACTAL", "GMDCLTD", "GMDC", "GOKEX", "GOKALDAS EXPORTS", 
    "GROWW", "GRSE", "EMMVEE", "EMMVEE SOLAR", "EMMVEE PHOTOVOLTAIC", 

    # 3. H - K Stocks
    "HAL", "HINDUSTAN AERONAUTICS", "HDFCBANK", "HDFC BANK", "HINDCOPPER", "HINDUSTAN COPPER",
    "IDEA", "VODAFONE IDEA", "IDFCFIRSTB", "IDFC FIRST", "INDIGO", "INTERGLOBE AVIATION",
    "INFY", "INFOSYS", "INTERARCH", "ITC", "ITCHOTELS", "ITC HOTELS", "JKTYRE", "JK TYRE",
    "JSWSTEEL", "JSW STEEL", "KALAMANDIR", "SAI SILKS", "KALYANKJIL", "KALYAN JEWELLERS", 
    "KAYNES", "KAYNES TECH", "KEC", "KEC INTERNATIONAL",

    # 4. L - R Stocks
    "LEMONTREE", "LEMON TREE", "LENSKART", "LGEINDIA", "LG ELECTRONICS", "LT", "L&T", 
    "LARSEN", "M&M", "MAHINDRA", "MAZDOCK", "MAZAGON DOCK", "MCX", "MEESHO", 
    "NESTLEIND", "NESTLE", "NESTLE INDIA", "NH", "NARAYANA HRUDAYALAYA", 
    "NTPC", "NYKAA", "FSN E-COMMERCE","OLAELEC", "OLA ELECTRIC", "POLYCAB", "PROTEAN", 
    "RELIANCE", "RIL", "PROTEAN eGOV TECHNOLOGIES", "PROTEAN eGOV", "RELIANCE INDUSTRIES", "RELIANCE JIO", "RELIANCE RETAIL", 

    # 5. S - Z Stocks
    "SAILIFE", "SAI LIFE", "SBIN", "SBI", "STATE BANK", "SEPC", "SHAKTIPUMP", "SHakTI PUMPS",
    "SHRIRAMFIN", "SHRIRAM FINANCE", "SJS", "SJS ENTERPRISES", "SKIPPER", "SONACOMS", "SONA BLW",
    "SUZLON", "SUZLON ENERGY", "TATASTEEL", "TATA STEEL", "TCS", "TIPSMUSIC", "TIPS MUSIC",
    "TITAN", "TITAN COMPANY", "TVSMOTOR", "TVS MOTOR", "URBANCO", "URBAN COMPANY",
    "WABAG", "VA TECH WABAG", "WAAREEENER", "WAAREE ENERGIES", "YATHARTH", "YATHARTH HOSPITAL", 
    "YATRA", "YATRA ONLINE", "ZAGGLE", "ZAGGLE PREPAID"
]

# 🔴 2. మార్కెట్ దిశను మార్చే అత్యంత కీలకమైన గ్లోబల్ & డొమెస్టిక్ కీవర్డ్స్ (ఇంగ్లీష్ & తెలుగు పక్కాగా కలిపినవి)
MARKET_KEYWORDS = [
    # వడ్డీ రేట్లు, రెపో రేట్లు & పాలసీలు
    "rbi rate", "repo rate", "rate cut", "rate hike", "fed decision", "fomc", "interest rate", "rate",
    "warsh", "kevin warsh", "malhotra", "sanjay malhotra", "shaktikanta", "shaktikanta das", "monetary policy", 
    "వడ్డీ రేటు", "రెపో రేటు",
    
    # బడ్జెట్, ద్రవ్యోల్బణం & ప్రభుత్వ నిర్ణయాలు
    "budget 2026", "union budget", "budget", "gst rate change", "government policy", "corporate tax",
    "cabinet decision", "import duty", "export ban", "government decision", "govt decision", "gdp growth", 
    "us gdp", "cpi inflation", "india gdp", "inflation", "gdp", "cabinet meeting",
    "ప్రభుత్వ నిర్ణయం", "బడ్జెట్", "ద్రవ్యోల్బణం",
    
    # యుద్ధం, చమురు & గ్లోబల్ టెన్షన్స్
    "war", "strike", "strikes", "attack", "attacks", "military", "sanctions", "iran", "us-iran",
    "crude", "oil", "brent", "opec", "omc", "dollar", "crude spike", "above $", "surge",
    "యుద్ధం", "దాడి", "దాడులు", "సైనిక", "ఆंక్షలు", "ఇరాన్", "చమురు", "క్రూడ్", "డాలర్", "crude oil",
    
    # మార్కెట్ క్రాష్, స్కామ్స్ & అత్యవసర వార్తలు
    "market crash", "circuit breaker", "scam", "sebi ban", "emergency", "urgent", "breaking",
    "అత్యవసర"
]

# 🔴 3. రెండింటినీ కలిపి ఒకే మాస్టర్ లిస్ట్‌గా మార్చడం
IMPORTANT_KEYWORDS = MARKET_KEYWORDS + [stock.lower() for stock in MY_WATCHLIST]

# --- API REQUESTS METHODS FOR AI ---
def ask_gemini_raw(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent?key={GEMINI_API_KEY}"
    headers = {'Content-Type': 'application/json'}
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            return response.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        log(f"Gemini API Exception: {e}", "ERROR")
    return None

def ask_groq_raw(prompt):
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        print(f"[DEBUG GROQ] Status Code: {response.status_code}")
        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
        else:
            print(f"[DEBUG GROQ] Error Response: {response.text}")
    except Exception as e:
        print(f"[DEBUG GROQ] Exception Occurred: {str(e)}")
    return None

def translate(text):
    try:
        return GoogleTranslator(source='auto', target='te').translate(text)
    except:
        return text

def safe_html_text(text):
    if not text: return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def safe_html_url(url):
    if not url: return ""
    return str(url).replace("&", "&amp;").replace('"', '&quot;').replace("'", "&#39;")

def clean_html_tags(text):
    if not text: return ""
    return re.sub('<[^>]+>', '', text).strip()

def check_if_important(text_to_check):
    if not text_to_check: return False
    lowercase_text = text_to_check.lower()
    for keyword in IMPORTANT_KEYWORDS:
        if re.search(r'\b' + re.escape(keyword) + r'\b', lowercase_text):
            return True
    return False

# 🔄 గతంలో వచ్చిన వార్తలతో పోల్చి డూప్లికేట్లను కనిపెట్టే స్మార్ట్ లాజిక్
def is_duplicate_news(new_title):
    if not new_title: return False
    
    # వార్తలోని కేవలం అక్షరాలు, నంబర్లను మాత్రమే తీసుకుని చిన్న అక్షరాలుగా మారుస్తాం
    def clean_for_compare(t):
        return set(re.findall(r'\w+', t.lower()))
    
    new_words = clean_for_compare(new_title)
    if not new_words: return False
    
    now = datetime.now(IST)
    # గత 15 నిమిషాల్లో వచ్చిన వార్తలను మాత్రమే చెక్ చేస్తుంది (టైమ్ సేవ్ అవ్వడానికి)
    cutoff = now - timedelta(minutes=15)
    
    for n in reversed(rss_news_store):
        if isinstance(n, dict) and n.get('time') >= cutoff:
            existing_words = clean_for_compare(n.get('title', ''))
            if not existing_words: continue
            
            # రెండు వార్తల మధ్య ఎన్ని పదాలు మ్యాచ్ అయ్యాయో చూస్తుంది
            intersection = new_words.intersection(existing_words)
            smaller_len = min(len(new_words), len(existing_words))
            
            if smaller_len > 0:
                match_percentage = (len(intersection) / smaller_len) * 100
                # 80% కంటే ఎక్కువ పదాలు మ్యాచ్ అయితే అది డూప్లికేట్ వార్త కింద లెక్క
                if match_percentage >= 80:
                    return True
    return False

def send_long_message(chat_id, text, parse_mode='HTML'):
    if len(text) <= 3800:
        try:
            bot.send_message(chat_id, text, parse_mode=parse_mode, disable_web_page_preview=True)
        except Exception as e:
            log(f"⚠️ HTML Parse Error, sending plain text: {e}", "WARNING")
            clean_text = clean_html_tags(text)
            bot.send_message(chat_id, clean_text)
        return

    log("⚠️ Message too long, splitting...", "WARNING")
    lines = text.split('\n\n')
    current_chunk = ""
    for line in lines:
        if len(current_chunk) + len(line) + 2 > 3800:
            try:
                bot.send_message(chat_id, current_chunk, parse_mode=parse_mode, disable_web_page_preview=True)
            except Exception as e:
                log(f"⚠️ Chunk HTML Error, sending plain: {e}", "WARNING")
                bot.send_message(chat_id, clean_html_tags(current_chunk)) # 🎯 ఇక్కడ కరెక్ట్ చేసాను సార్!
            current_chunk = line + '\n\n'
        else:
            current_chunk += line + '\n\n'
    
    if current_chunk:
        try:
            bot.send_message(chat_id, current_chunk, parse_mode=parse_mode, disable_web_page_preview=True)
        except Exception as e:
            log(f"⚠️ Final Chunk HTML Error, sending plain: {e}", "WARNING")
            bot.send_message(chat_id, clean_html_tags(current_chunk)) # 🎯 ఇక్కడ కూడా కరెక్ట్ చేసాను సార్!
            
# 🎙️🖼️ [ఫిక్స్] ఇమేజ్ ఆర్గ్యుమెంట్ యాడ్ చేసిన సరికొత్త మాస్టర్ వాయిస్ ఫంక్షన్!
def send_vip_voice_alert(text, image_url=None, source_type="NORMAL"):
    if not VIP_CHAT_ID: return
    try:
        # 1. వార్త లోపల ఉన్న పాత చిరాగ్గా ఉన్న హెడర్లను క్లీన్ చేస్తాం
        cleaned_msg_body = text
        bad_headers = [
            "🚨🚨 <b>IMPORTANT MARKET ALERT</b> 🚨🚨\n\n",
            "🚀 <b>IMPORTANT X UPDATE</b> 🚨\n\n",
            "👑 <b>[VIP PREMIUM ALERT]</b> 👑\n\n"
        ]
        for header in bad_headers:
            cleaned_msg_body = cleaned_msg_body.replace(header, "")
            
        if cleaned_msg_body.startswith("📌 "):
            cleaned_msg_body = cleaned_msg_body.replace("📌 ", "", 1)

        # 2. HTML ట్యాగ్స్ అన్నింటినీ క్లీన్ చేస్తాం
        clean_text = clean_html_tags(cleaned_msg_body)
        
        # 3. 🎯 [ఫిక్స్] వెబ్‌సైట్ లింకులు (http/https) మరియు 'Read More' లాంటి లింక్ లైన్లను పూర్తిగా తీసేస్తాం
        # కానీ వార్తలో ఉన్న 'Nifty', 'Bank Nifty', 'Profit' లాంటి సాధారణ ఇంగ్లీష్ పదాలను అలాగే ఉంచుతాం!
        clean_text = re.sub(r'https?://\S+', '', clean_text) # లింకులు డిలీట్
        clean_text = re.sub(r'Read More in Telugu\s*\|\s*English Original', '', clean_text, flags=re.IGNORECASE) # లింక్ టెక్స్ట్ డిలీట్
        
        # తెలుగు, ఇంగ్లీష్ అక్షరాలు, నంబర్లు మరియు స్పేస్‌లను మాత్రమే ఉంచుతాం
        pure_speech_text = " ".join(re.findall(r'[\u0c00-\u0c7fa-zA-Z0-9\s\.\,\-\%]+', clean_text))
        pure_speech_text = re.sub(r'\s+', ' ', pure_speech_text).strip()
        
        if not pure_speech_text: return
            
        unique_id = datetime.now(IST).strftime('%H%M%S_%f')
        audio_file = f"vip_alert_{unique_id}.ogg"
        
        # 🎙️ తెలుగు భాషలోనే ఇంగ్లీష్ పదాలను కూడా చక్కగా చదువుతుంది
        tts = gTTS(text=pure_speech_text, lang='te', slow=False)
        tts.save(audio_file)
        
        if source_type == "NORMAL":
            vip_header = "<b>🌍 NRSS</b>\n\n"
        else:
            vip_header = "<b>🐦 XRSS</b>\n\n"
            
        final_vip_msg = f"{vip_header}{cleaned_msg_body}"
        
        # VIP ఛానెల్‌కు పంపే లాజిక్
        if image_url:
            try:
                bot.send_photo(VIP_CHAT_ID, image_url, caption=final_vip_msg[:1024], parse_mode='HTML')
            except Exception as img_err:
                log(f"⚠️ VIP Photo send failed, sending text: {img_err}", "WARNING")
                bot.send_message(VIP_CHAT_ID, final_vip_msg, parse_mode='HTML', disable_web_page_preview=False)
        else:
            bot.send_message(VIP_CHAT_ID, final_vip_msg, parse_mode='HTML', disable_web_page_preview=False)
            
        # వాయిస్ ఫైల్ పంపడం
        if os.path.exists(audio_file):
            with open(audio_file, 'rb') as voice:
                bot.send_voice(VIP_CHAT_ID, voice, caption="🎙️ <b>[VIP VOICE ALERT]</b>", parse_mode='HTML')
            os.remove(audio_file)
            
        log(f"🚀 VIP {source_type} Alert Sent with perfect English/Telugu Mix Voice.")
    except Exception as e:
        log(f"❌ VIP Alert Process Error: {e}", "ERROR")
        
def manage_memory():
    global rss_news_store
    if len(rss_news_store) > MAX_NEWS:
        rss_news_store = rss_news_store[CLEAR_COUNT:]
        log(f"✅ Memory cleaned.")

def auto_unpin_old_messages():
    global pinned_messages_store
    now = datetime.now(IST)
    cutoff_time = now - timedelta(days=2)

    remaining_pins = []
    for item in pinned_messages_store:
        if item["time"] < cutoff_time:
            try:
                bot.unpin_chat_message(CHAT_ID, item["message_id"])
                log(f"🗑️ 2 రోజుల పాత మెసేజ్ అన్‌పిన్ చేయబడింది: ID {item['message_id']}")
            except Exception as e:
                log(f"⚠️ Unpin Error: {e}", "WARNING")
        else:
            remaining_pins.append(item)
    pinned_messages_store = remaining_pins

# =========================
# 🟢 NORMAL RSS
# =========================
RSS_FEEDS = {
    "CNBC": "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/latest.xml",
    "Economic Times": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
}

def fetch_normal_rss():
    log("🌍 NORMAL RSS STARTED...")
    while True:
        for name, url in RSS_FEEDS.items():
            try:
                res = requests.get(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                        "Accept": "application/rss+xml, application/xml;q=0.9,*/*;q=0.8"
                    },
                    timeout=15
                )
                feed = feedparser.parse(res.content)
                if not feed.entries:
                    log(f"⚠️ No entries from {name}")
                    continue

                for entry in feed.entries[:10]:
                    link = entry.get("link", "").strip()
                    title = clean_html_tags(entry.get("title", ""))
                    tel_title = translate(title)

                    # 🎯 [స్మార్ట్ డూప్లికేట్ ఫిల్టర్]
                    if not link or link in sent_links or is_duplicate_news(tel_title) or is_duplicate_news(title):
                        continue
                    
                    # కొత్త వార్త అయితేనే లింక్ స్టోర్ అవుతుంది
                    sent_links.add(link)

                    summary_raw = entry.get("summary") or entry.get("description") or ""
                    clean_desc = clean_html_tags(summary_raw).replace("\n", " ")

                    tel_desc = translate(clean_desc[:800])

                    is_important = check_if_important(title) or check_if_important(tel_title)
                    g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={link}"

                    s_name = safe_html_text(name)
                    s_title = safe_html_text(title)
                    s_tel_title = safe_html_text(tel_title)
                    s_tel_desc = safe_html_text(tel_desc)
                    s_link = safe_html_url(link)
                    s_g_trans = safe_html_url(g_trans_url)

                    header = "🚨🚨 <b>IMPORTANT MARKET ALERT</b> 🚨🚨\n\n" if is_important else "📌 "

                    msg = (
                        f'{header}<b>{s_tel_title}</b>\n\n'
                        f'🇬🇧 <b>English Title:</b>\n{s_title}\n\n'
                        f'🇮🇳 <b>తెలుగు సమ్మరీ:</b>\n{s_tel_desc}\n\n'
                        f'🌐 <b>{s_name}</b>\n'
                        f'🔗 <a href="{s_g_trans}">Read More in Telugu</a> | <a href="{s_link}">English Original</a>'
                    )
                    
                    ist_now = datetime.now(IST)

                    news_entry = {
                        "time": ist_now,
                        "type": "NORMAL",
                        "source": name,
                        "title": tel_title,
                        "desc": tel_desc,
                        "link": link,
                        "full_text": title + " " + clean_desc
                    }
                    rss_news_store.append(news_entry)
                    manage_memory()

                    # 🎯 [🎯 నార్మల్ RSS లో కూడా ఇమేజ్ లింక్‌ను వెతికే లాజిక్ ఇక్కడ యాడ్ చేసాను సార్]
                    normal_image_url = get_image_url(entry)

                    try:
                        # 1. సాధారణ ఛానెల్‌కు మెసేజ్ పంపడం
                        sent_msg = bot.send_message(CHAT_ID, msg, parse_mode='HTML', disable_web_page_preview=False)
                        
                        # 2. ఇంపార్టెంట్ న్యూస్ అయితే సాధారణ ఛానెల్‌లో పిన్ చేయడం
                        if is_important:
                            bot.pin_chat_message(CHAT_ID, sent_msg.message_id, disable_notification=False)
                            log(f"📌 Normal RSS Important News Pinned: {title}")
                            pinned_messages_store.append({"message_id": sent_msg.message_id, "time": ist_now})
                            auto_unpin_old_messages()
                            
                            # 👑 [🎯 VIP CHANNEL LOGIC - అప్‌డేట్ చేయబడింది సార్] 
                            if VIP_CHAT_ID:
                                # పాత కోడ్ అంతా తీసేసి కేవలం ఈ కొత్త ఫంక్షన్‌ని మాత్రమే పిలుస్తాం
                                send_vip_voice_alert(msg, image_url=normal_image_url, source_type="NORMAL")
                                log(f"🚀 Normal RSS Important News sent to VIP Channel: {title}")

                    except Exception as e:
                        log(f"❌ Telegram send/pin/vip error: {e}", "ERROR")

                    time.sleep(1)
            except Exception as e:
                log(f"❌ RSS Error {name}: {e}", "ERROR")
        time.sleep(120)
        
# =========================
# 🔵 X RSS
# =========================
X_RSS_FEEDS = {
    "NDTV Profit (X)": "https://nitter.net/NDTVProfitIndia/rss",
    "ET NOW (X)": "https://nitter.net/ETNOWlive/rss",
    "Redbox X": "https://nitter.net/REDBOXINDIA/rss" 
}

def get_image_url(entry):
    try:
        if hasattr(entry, 'media_content') and entry.media_content:
            return entry.media_content[0]['url']
        soup = BeautifulSoup(str(entry.get('summary', '')), 'html.parser')
        img = soup.find('img')
        return img['src'] if img and img.get('src') else None
    except: return None

def clean_x_text(text):
    junk = [r'http\S+', r'www\.\S+', r'@\w+', r'#\w+', r'⤵️', r'\|']
    for p in junk:
        text = re.sub(p, '', text, flags=re.IGNORECASE)
    return clean_html_tags(re.sub(r'\s+', ' ', text).strip())

def fetch_x_rss():
    log("🐦 X RSS STARTED...")
    scraper = cloudscraper.create_scraper()
    while True:
        for name, url in X_RSS_FEEDS.items():
            try:
                res = scraper.get(url, timeout=20)
                if res.status_code != 200: continue
                feed = feedparser.parse(res.content)

                for entry in feed.entries[:5]:
                    link = entry.get("link", "").strip()
                    title = clean_x_text(entry.get("title", ""))
                    tel_title = translate(title)

                    # 🎯 [స్మార్ట్ డూప్లికేట్ ఫిల్టర్ యాడ్ చేయబడింది 🚀]
                    # లింక్ ఆల్రెడీ పాతదైనా లేదా ఎక్స్ (ట్విట్టర్) లో ఒకే బ్రేకింగ్ వార్త వేర్వేరు హ్యాండిల్స్ నుండి వచ్చినా ఇక్కడే ఆగిపోతుంది.
                    if not link or link in sent_links or is_duplicate_news(tel_title) or is_duplicate_news(title):
                        continue
                    
                    # కొత్త వార్త అయితేనే ముందుకు వెళ్లి లింక్ సేవ్ అవుతుంది
                    sent_links.add(link)

                    is_important = check_if_important(title) or check_if_important(tel_title)
                    g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={link}"

                    s_name = safe_html_text(name)
                    s_title = safe_html_text(title)
                    s_tel_title = safe_html_text(tel_title)
                    s_link = safe_html_url(link)
                    s_g_trans = safe_html_url(g_trans_url) 

                    header = "🚀 <b>IMPORTANT X UPDATE</b> 🚨\n\n" if is_important else f"🚀 <b>{s_name} Update</b>\n\n"

                    msg = (
                        f"{header}"
                        f"📌 <b>{s_tel_title}</b>\n\n"
                        f"🇬🇧 {s_title}\n\n"
                        f'🔗 <a href="{s_g_trans}">Read More in Telugu</a> | <a href="{s_link}">English Original</a>'
                    )
                    ist_now = datetime.now(IST)

                    news_entry = {
                        "time": ist_now,
                        "type": "X",
                        "source": name,
                        "title": tel_title,
                        "link": link
                    }
                    rss_news_store.append(news_entry)
                    manage_memory()

                    image_url = get_image_url(entry)
                    try:
                        # 1. సాధారణ ఛానెల్‌కు ఫోటో లేదా టెక్స్ట్ మెసేజ్ పంపడం
                        if image_url:
                            try:
                                sent_msg = bot.send_photo(CHAT_ID, image_url, caption=msg[:1024], parse_mode='HTML')
                            except Exception as html_err:
                                log(f"⚠️ X Caption HTML error, sending plain text: {html_err}", "WARNING")
                                clean_caption = clean_html_tags(msg)[:1024]
                                sent_msg = bot.send_photo(CHAT_ID, image_url, caption=clean_caption)
                        else:
                            sent_msg = bot.send_message(CHAT_ID, msg, parse_mode='HTML', disable_web_page_preview=False)
                        
                        # 2. ఇంపార్టెంట్ అయితే సాధారణ ఛానెల్‌లో పిన్ చేయడం మరియు VIP ఛానెల్‌కు పంపడం
                        if is_important:
                            bot.pin_chat_message(CHAT_ID, sent_msg.message_id, disable_notification=False)
                            log(f"📌 X RSS Important News Pinned: {title}")
                            pinned_messages_store.append({"message_id": sent_msg.message_id, "time": ist_now})
                            auto_unpin_old_messages()
                            
                            # 👑 [🎯 VIP CHANNEL LOGIC - అప్‌డేట్ చేయబడింది సార్]
                            if VIP_CHAT_ID:
                                # పాత కోడ్ అంతా తీసేసి కేవలం ఈ కొత్త ఫంక్షన్‌ని మాత్రమే పిలుస్తాం
                                send_vip_voice_alert(msg, image_url=image_url, source_type="X")
                                log(f"🚀 X RSS Important News sent to VIP Channel: {title}")
                                
                    except Exception as e:
                        log(f"❌ X Telegram Send/Pin/VIP Error: {e}", "ERROR")
                    time.sleep(2)
            except Exception as e:
                log(f"❌ X RSS Error {name}: {e}", "ERROR")
        time.sleep(120)
        
# ==================================
# 📜 COMMANDS LIST TEXT DESCRIPTION
# ==================================
def get_commands_list_text():
    return (
        "╔════════════════════════╗\n"
        "    🤖  <b>MARKET BOT COMMANDS</b>  📊\n"
        "╚════════════════════════╝\n\n"
        
        "🧠 <b>AI SMART SUMMARIES</b>\n"
        "▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔\n"
        "🔹 <code>/summary [page]</code>\n"
        "┗ <i>Normal RSS (50-50 వార్తల విశ్లేషణ)</i>\n"
        "    💡 <u>उदा:</u> <code>/summary 2</code>\n\n"
        
        "🔹 <code>/summarytime [hour]</code>\n"
        "┗ <i>X RSS (NDTV & ET NOW) సమ్మరీ</i>\n\n"
        
        "🔹 <code>/summaryred [hour]</code>\n"
        "┗ <i>Redbox India ఫ్లాష్ న్యూస్ సమ్మరీ</i>\n\n"
        
        "⏱ <b>FETCH NEWS BY HOUR</b>\n"
        "▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔\n"
        "🔸 <code>/get [hour]</code>   ━ Normal RSS వార్తలు\n"
        "🔸 <code>/getx [hour]</code>  ━ X RSS వార్తలు\n"
        "🔸 <code>/getred [hour]</code> ━ Redbox వార్తలు\n"
        "    💡 <u>उदा:</u> <code>/get 9</code> (9 గంటల నుండి)\n\n"
        
        "📋 <b>UTILITY COMMANDS</b>\n"
        "▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔\n"
        "🔹 <code>/list [page]</code>  ━ స్టోర్ అయిన మొత్తం వార్తలు\n\n"
        
        "──────────────────────\n"
        "📌 <i>చంటి గారు, కమాండ్స్ కాపీ చేయడానికి వాటిపై ఒక్కసారి క్లిక్ (Tap) చేయండి చాలు!</i>"
    )

def hourly_command_alerts_loop():
    log("⏰ HOURLY COMMAND LIST ALERTS THREAD STARTED...")
    while True:
        now = datetime.now(IST)
        next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        sleep_seconds = (next_hour - now).total_seconds()
        time.sleep(sleep_seconds)
        
        msg_text = get_commands_list_text()
        send_long_message(CHAT_ID, msg_text, parse_mode='HTML')

# ==================================
# ⏱️ 👑 30 MINUTES AUTONOMOUS AI FILTER LOOP (100% టెలిగ్రామ్ ఎర్రర్ అలర్ట్ లాజిక్)
# ==================================
def half_hourly_market_pulse_loop():
    log("⏱️ 30 MINUTE AI MARKET PULSE THREAD STARTED...")
    while True:
        now = datetime.now(IST)
        minutes_to_add = 30 - (now.minute % 30)
        next_run = (now + timedelta(minutes=minutes_to_add)).replace(second=0, microsecond=0)
        sleep_seconds = (next_run - now).total_seconds()
        time.sleep(sleep_seconds)
        
        # ఉదయం 6:00 AM నుండి రాత్రి 10:00 PM వరకు ఖచ్చితంగా రన్ అవుతుంది
        if 6 <= next_run.hour <= 22:
            if next_run.hour == 22 and next_run.minute > 0:
                log("🌙 రాత్రి 10:00 PM దాటింది. 30 నిమిషాల ఆటోమేటిక్ లూప్ రన్ అవ్వదు.")
                continue
                
            time_str = next_run.strftime('%I:%M %p')
            log(f"🔍 Running {time_str} AI Market Pulse Filtering...")
            
            # రాత్రి 10:00 PM పల్స్ కి కింద యాడ్ అవ్వాల్సిన స్పెషల్ నైట్ నోటీస్
            night_notice = ""
            if next_run.hour == 22 and next_run.minute == 0:
                night_notice = "\n\n──────────────────────\n🌙 <b>చంటి గారు, ఈరోజుకు ఆటోమేటిక్ ఏఐ పల్స్ రిపోర్ట్స్ పూర్తయ్యాయి. మళ్లీ రేపు ఉదయం 6:00 AM కి తదుపరి పల్స్ రిపోర్ట్ వస్తుంది సార్.</b>"

            # 🛑 ఇక్కడ మొత్తం ప్రాసెస్‌ని ఒకే పెద్ద Try-Except లో పెట్టాము, దీనివల్ల ఏ తప్పు జరిగినా టెలిగ్రామ్‌కి మెసేజ్ వస్తుంది
            try:
                if next_run.hour == 6 and next_run.minute == 0:
                    cutoff_time = next_run - timedelta(hours=8)
                    intro_text = "(రాత్రి 10:00 PM నుండి ఉదయం 6:00 AM వరకు వచ్చిన కీలకమైన వార్తల విశ్లేషణ)"
                else:
                    cutoff_time = next_run - timedelta(minutes=30)
                    intro_text = "(గత 30 నిమిషాల అత్యంత కీలకమైన వార్తల విశ్లేషణ)"
                
                recent_news = []
                for n in rss_news_store:
                    if isinstance(n, dict) and n.get('time') >= cutoff_time:
                        if n.get('type') == "NORMAL":
                            recent_news.append(f"Source: {n.get('source', 'Unknown')} | Title: {n.get('title', '')}")

                # 💡 కొత్త వార్తలు ఏవీ లేకపోతే పంపే మెసేజ్
                if not recent_news:
                    log(f"⏳ {time_str} కి కొత్త వార్తలు ఏవీ లేవు. ఛానెల్‌కు నోటీస్ పంపుతున్నాము.")
                    no_news_msg = (
                        f"⚡ <b>🎯 30-MINUTES MARKET PULSE ({time_str})</b> ⚡\n"
                        f"──────────────────────\n"
                        f"📌 <b>మార్కెట్ అప్‌డేట్:</b> ఈ సమయానికి ఇండెక్స్ లేదా మన వాచ్‌లిస్ట్ స్టాక్స్‌ను ప్రభావితం చేసే కీలకమైన వార్తలు ఏవీ రాలేదు సార్.\n\n"
                        f"💡 <i>బాట్ పర్‌ఫెక్ట్‌గా రన్ అవుతోంది. లైవ్ బ్రేకింగ్ న్యూస్ వస్తే ఛానెల్‌లో ఎప్పటికప్పుడు వస్తూనే ఉంటుంది.</i>"
                        f"{night_notice}"
                    )
                    bot.send_message(CHAT_ID, no_news_msg, parse_mode='HTML')
                    continue

                news_payload = "\n".join(recent_news)
                
                prompt = f"""
You are a highly premium institutional financial analyst.
Your job is to read all stock market news from the last specified duration and filter out the noise.
Do NOT include generic updates, regular market movements, or morning greetings.
ONLY select top news that directly impacts indices (Nifty, Bank Nifty) or specific stocks in a major way (Results, Deals, Regulatory orders, Policy decisions).

Format the output strictly in Telugu as specified below:

⚡ <b>🎯 30-MINUTES MARKET PULSE ({time_str})</b> ⚡
{intro_text}
──────────────────────

• <b>[కంపెనీ/వ్యవస్థ పేరు - ఇంగ్లీష్ లో]</b>
  <b>వార్త:</b> [వార్తను సింపుల్ తెలుగులో వివరించండి]
  <b>ఇంపాక్ట్:</b> Bullish / Bearish / Neutral

• <b>[కంపెనీ/వ్యవస్థ పేరు - ఇంగ్లీష్ లో]</b>
  <b>వార్త:</b> [వార్తను సింపుల్ తెలుగులో వివరించండి]
  <b>ఇంపాక్ట్:</b> Bullish / Bearish / Neutral

[Provide maximum 8-9 highly critical items only. If fewer critical news exists, only output those.]

Rules:
- Strictly output in Telugu prose (except entity names/impact status).
- No markdown stars (*) or HTML tags except <b> and <code>.
- Completely ignore low-impact updates.

DATA:
{news_payload}
"""
                log(f"📤 Sending {len(recent_news)} Normal RSS news items to Groq API...")
                
                final_report = ask_groq_raw(prompt)
                
                if final_report and final_report.strip():
                    full_report_msg = final_report.strip() + night_notice
                    send_long_message(CHAT_ID, full_report_msg, parse_mode='HTML')
                    log(f"✅ 30-Minute AI Market Pulse Report Sent ({time_str}).")
                else:
                    # ఒకవేళ ఏఐ ఏమీ రిటర్న్ చేయకపోతే ఎర్రర్ కింద లెక్కేస్తుంది
                    raise Exception("Groq AI Server returned an empty response or timed out.")
                    
            except Exception as e:
                # 💥 100% టెలిగ్రామ్ అలర్ట్: పైన కోడ్‌లో ఏ చిన్న తప్పు జరిగినా లేదా ఏఐ ఆగిపోయినా ఈ మెసేజ్ టెలిగ్రామ్‌కి వచ్చేస్తుంది!
                log(f"❌ 30-Min AI Filter Loop Massive Error: {e}", "ERROR")
                
                error_msg = (
                    f"⚠️ <b>🎯 30-MINUTES MARKET PULSE ALERT ({time_str})</b> ⚠️\n"
                    "──────────────────────\n"
                    f"📌 చంటి గారు, ఈ అరగంట స్మార్ట్ సమ్మరీ రిపోర్ట్ జనరేట్ అవ్వడంలో సమస్య వచ్చింది సార్.\n\n"
                    f"🔧 <b>ఎందుకు రాలేదంటే (కారణం):</b>\n<code>{str(e)}</code>\n\n"
                    f"💡 <i>లైవ్ నార్మల్ వార్తలు ఛానెల్‌లో వస్తూనే ఉంటాయి. తదుపరి అరగంట రిపోర్ట్ కోసం బాట్ మళ్లీ ఆటోమేటిక్‌గా ప్రయత్నిస్తుంది.</i>"
                    f"{night_notice}"
                )
                try:
                    bot.send_message(CHAT_ID, error_msg, parse_mode='HTML')
                except Exception as tel_err:
                    log(f"❌ Totally failed to send error notice to Telegram: {tel_err}", "ERROR")
        else:
            log("🌙 రాత్రి 10 PM దాటింది లేదా ఉదయం 6 AM కాలేదు. 30 నిమిషాల ఆటోమేటిక్ లూప్ రన్ అవ్వదు.")

# =========================
# 📊 1. NORMAL RSS SUMMARY (Gemini)
# =========================
@bot.message_handler(commands=['summary'])
def summary(message):
    normal_news = [n['full_text'] for n in rss_news_store if isinstance(n, dict) and n.get('type') == "NORMAL"]
    if not normal_news:
        bot.reply_to(message, "⚠️ విశ్లేషించడానికి Normal RSS వార్తలు లేవు.")
        return

    args = message.text.split()
    page = 1
    try:
        if len(args) > 1 and args[1].isdigit():
            page = int(args[1])
            if page < 1: page = 1
    except: page = 1

    per_page = 50
    total_news = len(normal_news)
    total_pages = (total_news + per_page - 1) // per_page

    if page > total_pages:
        bot.reply_to(message, f"❌ అంత సమాచారం లేదు సార్! ప్రస్తుతం మొత్తం {total_pages} పేజీల వార్తలు మాత్రమే ఉన్నాయి.")
        return

    reversed_news = list(reversed(normal_news))
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    sliced_news = reversed_news[start_index:end_index]

    bot.send_message(CHAT_ID, f"🔍 AI విశ్లేషణ జరుగుతోంది (Normal RSS) - పేజీ: {page}/{total_pages}...")
    rss_data = "\n".join(sliced_news)
    
    prompt = f"""
You are a financial and stock market analyst.
Analyze each news item separately and organize them into these exact 4 sections only:
1. 🚀 Stock Market & Corporate Analysis
2. 🇮🇳 National Business & Policy News
3. 🌍 International Market & Global Trends
4. 📊 Indian Market Outlook

Rules: Output fully in Telugu. No markdown stars (*) or HTML tags.
NEWS DATA:
{rss_data}
"""
    try:
        response_text = ask_gemini_raw(prompt)
        if response_text:
            report_header = f"📊 <b>AI విశ్లేషణ (Normal RSS) - పేజీ: {page}/{total_pages}</b>\n(మొత్తం {total_news} వార్తలలో {start_index + 1} నుండి {min(end_index, total_news)} వరకు)\n--------------------------------------\n\n"
            send_long_message(CHAT_ID, report_header + safe_html_text(response_text), parse_mode='HTML')
    except Exception as e: 
        log(f"❌ AI Error: {e}", "ERROR")
        
# =========================
# 📊 2. X RSS SUMMARY (Gemini)
# =========================
@bot.message_handler(commands=['summarytime'])
def smart_summary(message):
    args = message.text.split()
    hour = 6
    try:
        if len(args) > 1: hour = int(args[1])
    except: pass

    now = datetime.now(IST)
    target_time = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if hour > now.hour: target_time = target_time - timedelta(days=1)

    filtered_news = [
        f"Source: {n['source']} | Title: {n['title']}" 
        for n in rss_news_store 
        if isinstance(n, dict) and n.get('type') == "X" and n.get('source') != "Redbox X" and n.get('time') >= target_time
    ]

    if not filtered_news:
        bot.reply_to(message, f"⚠️ {hour}:00 నుండి విశ్లేషించడానికి ఎటువంటి X RSS (NDTV/ET) వార్తలు లేవు.")
        return

    bot.send_message(message.chat.id, f"🔍 {hour}:00 నుండి వచ్చిన X RSS (NDTV/ET) వార్తలను AI విశ్లేషిస్తోంది...")
    rss_data = "\n".join(filtered_news[-100:])
    prompt = f"""
You are a financial and stock market analyst.
Analyze each news item separately and organize them into these exact 4 sections only:
1. 🚀 Stock Market & Corporate Analysis
2. 🇮🇳 National Business & Policy News
3. 🌍 International Market & Global Trends
4. 📊 Indian Market Outlook

Rules: Output fully in Telugu. No markdown stars (*) or HTML tags.
NEWS DATA:
{rss_data}
"""
    try:
        response_text = ask_gemini_raw(prompt)
        if response_text:
            report_header = f"📊 <b>Smart AI Analysis (Only X RSS - NDTV & ET NOW)</b>\n⏰ సమయం: {target_time.strftime('%d %b, %H:%M')} నుండి\n--------------------------------------\n\n"
            send_long_message(message.chat.id, report_header + safe_html_text(response_text), parse_mode='HTML')
    except Exception as e: log(f"❌ AI Error: {e}", "ERROR")

# ====================================================================
# 📊 3. REDBOX ONLY SUMMARY (గ్యాప్స్ + ప్రతి వార్తకు పక్కా ఇన్సైట్స్ 🚀)
# ====================================================================
@bot.message_handler(commands=['summaryred'])
def redbox_summary(message):
    args = message.text.split()
    hour = 6
    try:
        if len(args) > 1: hour = int(args[1])
    except: pass

    now = datetime.now(IST)
    target_time = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if hour > now.hour: target_time = target_time - timedelta(days=1)

    # 1. మనం ఇచ్చిన టైమ్ నుండి వచ్చిన Redbox వార్తలను మాత్రమే ఫిల్టర్ చేస్తుంది
    filtered_news = [
        f"Title: {n['title']}" 
        for n in rss_news_store 
        if isinstance(n, dict) and n.get('source') == "Redbox X" and n.get('time') >= target_time
    ]

    if not filtered_news:
        bot.reply_to(message, f"⚠️ {hour}:00 నుండి విశ్లేషించడానికి ఎటువంటి Redbox గ్లోబల్ వార్తలు లేవు సార్.")
        return

    bot.send_message(message.chat.id, f"🚩 {hour}:00 నుండి వచ్చిన Redbox గ్లోబల్ వార్తలను ఇన్సైట్స్‌తో సహా ఏఐ విశ్లేషిస్తోంది...")
    rss_data = "\n".join(filtered_news[-100:])
    
    # 💡 [🎯 చంటి గారి పక్కా ఇన్సైట్స్ & గ్యాప్స్ ప్రాంప్ట్ లాజిక్]
    prompt = f"""
You are a premium institutional financial analyst and macro trader.
Your job is to clean, merge, and group the provided raw Redbox flash news into a structured report with actionable insights.

Follow these strict rules for processing:
1. MERGE COMPANY FLASHES: Combine all separate flashes belonging to the SAME company into ONE detailed block.
2. INSIGHTS FOR EVERY ITEM: For every single corporate company, national news, and international news item, you MUST provide a separate "Insights" section explaining the trading impact (Bullish/Bearish/Neutral) and how it affects the stock/market.
3. VISUAL GAP: Ensure there is a clean line break (empty gap) between every single news item so it is easy to read.

Format the output strictly in Telugu as specified below:

🚩 <b>REDBOX GLOBAL SMART SUMMARY</b> 🚩
──────────────────────

📊 <b>1. CORPORATE & SECTOR-WISE ANALYSIS</b>
(సెక్టార్ల వారీగా విభజన - ప్రతి వార్తకు విడివిడిగా ఇన్సైట్స్ & గ్యాప్స్)

• <b>[సెక్టార్ పేరు - ఉదా: AUTO SECTOR / HEALTHCARE / DEFENSE]</b>

  - <b>[కంపెనీ పేరు - ఇంగ్లీష్ లో]</b>
    <b>వార్త:</b> [ఆ కంపెనీకి సంబంధించిన అన్ని ముక్కల వార్తలను (Results, Revenue, Profit, Margins, Dividend) ఇక్కడ కలిపి ఒకే దగ్గర సింపుల్ తెలుగులో క్లియర్ గా వివరించండి.]
    <b>Insights:</b> [ఈ వార్త వల్ల ఆ స్టాక్ పై ఎలాంటి ఇంపాక్ట్ ఉంటుంది? పెరిగే అవకాశం ఉందా లేక తగ్గుతుందా? ట్రేడర్ ఏం గమనించాలి అనేది తెలుగులో రాయండి.]

  (Leave an empty line gap here)

  - <b>[కంపెనీ పేరు - ఇంగ్లీష్ లో]</b>
    <b>వార్త:</b> [వివరాలు తెలుగులో...]
    <b>Insights:</b> [మార్కెట్ విశ్లేషణ తెలుగులో...]

──────────────────────

🇮🇳 <b>2. NATIONAL BUSINESS & POLICY NEWS (జాతీయ వార్తలు)</b>

• <b>వార్త:</b> [భారత ప్రభుత్వ నిర్ణయం, జీఎస్‌టీ, ఆర్‌బీアイ లేదా देशీయు స్థూల ఆర్థిక పరిణామం]
  <b>Insights:</b> [దీని వల్ల మన నిఫ్టీ/బ్యాంక్ నిఫ్టీ లేదా ఏయే సెక్టార్ల స్టాక్స్ ప్రభావితం అవుతాయో వివరణ.]

  (Leave an empty line gap here)

• <b>వార్త:</b> [మరో జాతీయ వార్త...]
  <b>Insights:</b> [వివరణ...]

──────────────────────

🌍 <b>3. INTERNATIONAL MARKET & GLOBAL TRENDS (అంతర్జాతీయ వార్తలు)</b>

• <b>వార్త:</b> [అమెరికా ఫెడ్ నిర్ణయాలు, గ్లోబల్ యుద్ధాలు, క్రూడ్ ఆయిల్ పరిణామాలు]
  <b>Insights:</b> [దీని వల్ల గ్లోబల్ మార్కెట్స్ మరియు మన ఇండియన్ మార్కెట్ ఓపెనింగ్ పై ఎలాంటి प्रभावం ఉంటుందో వివరణ.]

Rules:
- Output fully in simple, clean Telugu prose (except Entity/Sector names).
- Strictly maintain a blank line gap between two consecutive news items.
- No markdown stars (*) or HTML tags except <b> and <code>.

DATA:
{rss_data}
"""
    try:
        response_text = ask_gemini_raw(prompt)
        if response_text:
            # report_header కి మాత్రమే safe_html_text ఉంచాము సార్
            report_header = f"🚩 <b>Smart AI Sector & Insights Analysis (ONLY REDBOX)</b>\n⏰ సమయం: {target_time.strftime('%d %b, %H:%M')} నుండి\n--------------------------------------\n\n"
            
            # 🎯 [ఫిక్స్] response_text కి ఉన్న safe_html_text ని పూర్తిగా తీసేసాను సార్!
            # దీనివల్ల ఏఐ ఇచ్చే <b> ట్యాగ్‌లు పర్‌ఫెక్ట్‌గా బోల్డ్ అవుతాయి.
            send_long_message(message.chat.id, report_header + response_text, parse_mode='HTML')
            
    except Exception as e: 
        log(f"❌ Redbox AI Summary Error: {e}", "ERROR")
        
# --- OTHER COMMANDS (/list, /get, /getred, /getx) ---
@bot.message_handler(commands=['list'])
def list_news(message):
    only_normal = [n for n in rss_news_store if isinstance(n, dict) and n.get('type') == "NORMAL"]
    if not only_normal:
        bot.reply_to(message, "❌ ప్రస్తుతం ఏ Normal RSS వార్తలు లేవు.")
        return
    args = message.text.split()
    page = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
    per_page = 50
    total_news = len(only_normal)
    total_pages = (total_news + per_page - 1) // per_page
    reversed_store = list(reversed(only_normal))
    start = (page - 1) * per_page
    page_news = reversed_store[start:start + per_page]
    response = f"📋 <b>ఇటీవలి వార్తలు (Normal RSS) - పేజీ {page}/{total_pages}</b>\n📊 <b>మొత్తం వార్తలు:</b> {total_news}\n\n"
    for i, news in enumerate(page_news, start + 1):
        g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={news['link']}"
        response += f'{i}. {safe_html_text(news["title"])} <a href="{safe_html_url(g_trans_url)}">[తెలుగు]</a> | <a href="{safe_html_url(news["link"])}">[Original]</a>\n\n'
    response += f"📌 తదుపరి పేజీ: /list {page + 1}\n"
    send_long_message(CHAT_ID, response, parse_mode='HTML')

@bot.message_handler(commands=['get'])
def get_normal_rss_by_time(message):
    args = message.text.split()
    if len(args) < 2: return
    try:
        hour = int(args[1])
        now = datetime.now(IST)
        target_time = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if hour > now.hour: target_time = target_time - timedelta(days=1)
        filtered_news = [n for n in rss_news_store if isinstance(n, dict) and n.get('type') == "NORMAL" and n.get('time') >= target_time]
        if not filtered_news: return
        
        # 🔗 నార్మల్ RSS కి మాత్రమే మీ పాత రూల్ ప్రకారం తెలుగు, ఒరిజినల్ లింకులు ఉంటాయి సార్
        report = f"🕒 <b>Normal RSS వార్తలు ({target_time.strftime('%d-%m %H:%M')} నుండి):</b>\n📊 <b>మొత్తం:</b> {len(filtered_news)}\n\n"
        for i, n in enumerate(filtered_news, 1):
            g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={n['link']}"
            report += f'{i}. [{n["time"].strftime("%H:%M")}] <b>{safe_html_text(n["title"])}</b>\n🌐 {safe_html_text(n["source"])} | <a href="{safe_html_url(g_trans_url)}">తెలుగు</a> | <a href="{safe_html_url(n["link"])}">Original</a>\n\n'
        send_long_message(CHAT_ID, report, parse_mode='HTML')
    except: pass

@bot.message_handler(commands=['getred'])
def get_redbox_by_time(message):
    args = message.text.split()
    if len(args) < 2: return
    try:
        hour = int(args[1])
        now = datetime.now(IST)
        target_time = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if hour > now.hour: target_time = target_time - timedelta(days=1)
        filtered_news = [n for n in rss_news_store if isinstance(n, dict) and n.get('source') == "Redbox X" and n.get('time') >= target_time]
        if not filtered_news: return
        
        # ❌ లింకులు తీసేశాము - కేవలం టైమ్ మరియు ఫ్లాష్ న్యూస్ మాత్రమే క్లీన్‌గా వస్తుంది
        report = f"🚩 <b>Redbox ఫ్లాష్ వార్తలు ({target_time.strftime('%d-%m %H:%M')} నుండి):</b>\n📊 <b>మొత్తం:</b> {len(filtered_news)}\n\n"
        for i, n in enumerate(filtered_news, 1):
            report += f'{i}. [{n["time"].strftime("%H:%M")}] {safe_html_text(n["title"])}\n\n'
        send_long_message(message.chat.id, report, parse_mode='HTML')
    except: pass

@bot.message_handler(commands=['getx'])
def get_xrss_by_time(message):
    args = message.text.split()
    if len(args) < 2: return
    try:
        hour = int(args[1])
        now = datetime.now(IST)
        target_time = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if hour > now.hour: target_time = target_time - timedelta(days=1)
        filtered_news = [n for n in rss_news_store if isinstance(n, dict) and n.get('type') == "X" and n.get('source') != "Redbox X" and n.get('time') >= target_time]
        if not filtered_news: return
        
        # ❌ లింకులు తీసేశాము - కేవలం టైమ్, సపరేట్ హ్యాండిల్ పేరు మరియు బ్రేకింగ్ న్యూస్ వస్తాయి
        report = f"🐦 <b>X RSS వార్తలు ({target_time.strftime('%d-%m %H:%M')} నుండి):</b>\n📊 <b>మొత్తం:</b> {len(filtered_news)}\n\n"
        for i, n in enumerate(filtered_news, 1):
            report += f'{i}. [{n["time"].strftime("%H:%M")}] <b>{safe_html_text(n["title"])}</b> (🌐 {safe_html_text(n["source"])})\n\n'
        send_long_message(message.chat.id, report, parse_mode='HTML')
    except: pass

if __name__ == "__main__":
    threading.Thread(target=run_server).start()
    threading.Thread(target=fetch_normal_rss, daemon=True).start()
    threading.Thread(target=fetch_x_rss, daemon=True).start()
    threading.Thread(target=hourly_command_alerts_loop, daemon=True).start()
    
    # ఆటోమేటిక్ AI ఫిల్టర్ లూప్
    threading.Thread(target=half_hourly_market_pulse_loop, daemon=True).start()
    
    log("🚀 BOT RUNNING! LIVE ALERTS & 30-MIN AI PULSE ARE NOW ACTIVE!")
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60)
        except Exception as e:
            log(f"⚠️ Connection Lost: {e}", "WARNING")
            time.sleep(10)