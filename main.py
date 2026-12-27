import os, json, hmac, hashlib, time
from urllib.parse import parse_qsl
from typing import Optional
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN', '')
BOT_USERNAME = os.getenv('BOT_USERNAME', 'P_soulvpnsupportbot').lstrip('@')
PUBLIC_BASE_URL = os.getenv('PUBLIC_BASE_URL', '').rstrip('/')
WEBAPP_URL = os.getenv('WEBAPP_URL', '')
SUPABASE_URL = os.getenv('SUPABASE_URL', '').rstrip('/')
SUPABASE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', '')
WEBHOOK_SECRET = os.getenv('WEBHOOK_SECRET', '')

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / 'static'

app = FastAPI(title='Soul VPN Support API', version='1.0.0')
if STATIC_DIR.is_dir():
    app.mount('/static', StaticFiles(directory=str(STATIC_DIR)), name='static')


def read_page(filename: str) -> str:
    # Supports both layouts: files in /static or directly beside main.py.
    candidates = [STATIC_DIR / filename, BASE_DIR / filename]
    for page in candidates:
        if page.is_file():
            return page.read_text(encoding='utf-8')
    raise HTTPException(500, f'فایل {filename} در سرور پیدا نشد')


def configured():
    return bool(SUPABASE_URL and SUPABASE_KEY)


def sb_headers():
    if not configured():
        raise HTTPException(503, 'Database is not configured yet')
    return {'apikey': SUPABASE_KEY, 'Authorization': f'Bearer {SUPABASE_KEY}', 'Content-Type': 'application/json', 'Prefer': 'return=representation'}


async def db(method: str, table: str, *, params=None, payload=None):
    url = f'{SUPABASE_URL}/rest/v1/{table}'
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.request(method, url, headers=sb_headers(), params=params, json=payload)
    if r.status_code >= 400:
        raise HTTPException(502, f'Database error: {r.text[:500]}')
    if not r.text:
        return []
    try: return r.json()
    except Exception: return []


async def telegram(method: str, payload: dict):
    if not BOT_TOKEN:
        raise HTTPException(503, 'Telegram bot token is not configured')
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f'https://api.telegram.org/bot{BOT_TOKEN}/{method}', json=payload)
    data = r.json()
    if not data.get('ok'):
        raise HTTPException(502, f'Telegram API error: {data.get("description", "unknown error")}')
    return data.get('result')


def verify_init_data(init_data: str) -> dict:
    if not BOT_TOKEN or not init_data:
        raise HTTPException(401, 'Open this Mini App from the Telegram support bot')
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop('hash', None)
    if not received_hash:
        raise HTTPException(401, 'Invalid Telegram authentication data')
    auth_date = int(pairs.get('auth_date', '0') or 0)
    if abs(time.time() - auth_date) > 86400:
        raise HTTPException(401, 'Telegram session expired. Reopen the Mini App.')
    data_check = '\n'.join(f'{k}={v}' for k, v in sorted(pairs.items()))
    secret = hmac.new(b'WebAppData', BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise HTTPException(401, 'Telegram authentication failed')
    try: return json.loads(pairs['user'])
    except Exception: raise HTTPException(401, 'Telegram user data is missing')


def customer_from_request(request: Request):
    init_data = request.headers.get('X-Telegram-Init-Data', '')
    return verify_init_data(init_data)


def require_admin(key: str):
    if not ADMIN_PASSWORD or not hmac.compare_digest(key or '', ADMIN_PASSWORD):
        raise HTTPException(401, 'رمز پنل اشتباه است')


@app.get('/', response_class=HTMLResponse)
async def home():
    return '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Soul VPN Support</title><p style="font:16px sans-serif;text-align:center;margin:15vh auto">Soul VPN Support API is running.</p><p style="text-align:center"><a href="/app">Customer Mini App</a> · <a href="/admin">Operator Panel</a></p>'

@app.get('/health')
async def health():
    return {'ok': True, 'database_configured': configured(), 'bot_configured': bool(BOT_TOKEN)}

@app.get('/app', response_class=HTMLResponse)
async def customer_app():
    return read_page('app.html')

@app.get('/admin', response_class=HTMLResponse)
async def admin_app():
    return read_page('admin.html')

@app.post('/telegram/webhook')
async def webhook(request: Request):
    if WEBHOOK_SECRET and request.headers.get('X-Telegram-Bot-Api-Secret-Token') != WEBHOOK_SECRET:
        raise HTTPException(403, 'Invalid webhook secret')
    update = await request.json()
    msg = update.get('message') or update.get('edited_message')
    if not msg: return {'ok': True}
    chat_id = msg.get('chat', {}).get('id')
    text = (msg.get('text') or '').strip()
    if text.startswith('/start'):
        name = msg.get('from', {}).get('first_name', 'کاربر')
        keyboard = {'keyboard': [[{'text': 'ورود به پنل پشتیبانی', 'web_app': {'url': WEBAPP_URL}}]], 'resize_keyboard': True}
        await telegram('sendMessage', {'chat_id': chat_id, 'text': f'سلام {name}، به پشتیبانی Soul VPN خوش آمدی.\nبرای مشاهده سفارش‌ها یا ارتباط با پشتیبانی، دکمه زیر را بزن.', 'reply_markup': keyboard})
    else:
        await telegram('sendMessage', {'chat_id': chat_id, 'text': 'برای ثبت و پیگیری پیام پشتیبانی، از دکمه «ورود به پنل پشتیبانی» استفاده کن.'})
    return {'ok': True}

@app.post('/api/customer/me')
async def customer_me(request: Request):
    u = customer_from_request(request)
    uid = str(u['id'])
    rows = await db('GET', 'customers', params={'telegram_id': f'eq.{uid}', 'select': '*', 'limit': '1'})
    if not rows:
        rows = await db('POST', 'customers', payload=[{'telegram_id': uid, 'first_name': u.get('first_name',''), 'last_name': u.get('last_name',''), 'username': u.get('username','')}])
    return {'user': u, 'customer': rows[0], 'orders': await db('GET','orders',params={'telegram_id':f'eq.{uid}','select':'*','order':'created_at.desc'}), 'tickets': await db('GET','tickets',params={'telegram_id':f'eq.{uid}','select':'*','order':'updated_at.desc'})}

@app.post('/api/customer/tickets')
async def create_ticket(request: Request):
    u = customer_from_request(request); body = await request.json(); subject = (body.get('subject') or '').strip(); message = (body.get('message') or '').strip()
    if not message: raise HTTPException(400, 'متن پیام خالی است')
    if len(message) > 3000: raise HTTPException(400, 'پیام بیش از حد طولانی است')
    t = await db('POST','tickets',payload=[{'telegram_id':str(u['id']),'subject':subject[:120] or 'درخواست پشتیبانی','status':'open'}])
    await db('POST','messages',payload=[{'ticket_id':t[0]['id'],'sender':'customer','sender_telegram_id':str(u['id']),'body':message}])
    return {'ticket':t[0]}

@app.post('/api/customer/messages')
async def customer_messages(request: Request):
    u = customer_from_request(request); body = await request.json(); ticket_id = str(body.get('ticket_id','')); message = (body.get('message') or '').strip()
    if not ticket_id or not message: raise HTTPException(400,'اطلاعات پیام ناقص است')
    owned = await db('GET','tickets',params={'id':f'eq.{ticket_id}','telegram_id':f'eq.{u["id"]}','select':'id','limit':'1'})
    if not owned: raise HTTPException(404,'گفت‌وگو پیدا نشد')
    await db('POST','messages',payload=[{'ticket_id':ticket_id,'sender':'customer','sender_telegram_id':str(u['id']),'body':message[:3000]}])
    await db('PATCH','tickets',params={'id':f'eq.{ticket_id}'},payload={'status':'open'})
    return {'ok':True}

@app.post('/api/customer/messages/list')
async def list_customer_messages(request: Request):
    u = customer_from_request(request); body = await request.json(); ticket_id = str(body.get('ticket_id',''))
    owned = await db('GET','tickets',params={'id':f'eq.{ticket_id}','telegram_id':f'eq.{u["id"]}','select':'id','limit':'1'})
    if not owned: raise HTTPException(404,'گفت‌وگو پیدا نشد')
    return {'messages': await db('GET','messages',params={'ticket_id':f'eq.{ticket_id}','select':'*','order':'created_at.asc'})}

@app.post('/api/admin/login')
async def admin_login(request: Request):
    body=await request.json(); require_admin(body.get('password','')); return {'ok':True}

@app.post('/api/admin/data')
async def admin_data(request: Request, x_admin_key: Optional[str] = Header(default='')):
    require_admin(x_admin_key)
    return {'customers':await db('GET','customers',params={'select':'*','order':'created_at.desc','limit':'500'}),'orders':await db('GET','orders',params={'select':'*','order':'created_at.desc','limit':'500'}),'tickets':await db('GET','tickets',params={'select':'*','order':'updated_at.desc','limit':'500'})}

@app.post('/api/admin/tickets/messages')
async def admin_ticket_messages(request: Request, x_admin_key: Optional[str] = Header(default='')):
    require_admin(x_admin_key); body=await request.json(); tid=str(body.get('ticket_id',''))
    return {'messages':await db('GET','messages',params={'ticket_id':f'eq.{tid}','select':'*','order':'created_at.asc'})}

@app.post('/api/admin/reply')
async def admin_reply(request: Request, x_admin_key: Optional[str] = Header(default='')):
    require_admin(x_admin_key); body=await request.json(); tid=str(body.get('ticket_id','')); message=(body.get('message') or '').strip()
    if not tid or not message: raise HTTPException(400,'پیام ناقص است')
    ticket=await db('GET','tickets',params={'id':f'eq.{tid}','select':'*','limit':'1'})
    if not ticket: raise HTTPException(404,'گفت‌وگو پیدا نشد')
    await db('POST','messages',payload=[{'ticket_id':tid,'sender':'operator','sender_telegram_id':'','body':message[:3000]}])
    await db('PATCH','tickets',params={'id':f'eq.{tid}'},payload={'status':'in_progress'})
    try: await telegram('sendMessage',{'chat_id':ticket[0]['telegram_id'],'text':'پاسخ جدیدی از پشتیبانی Soul VPN داری. برای مشاهده وارد پنل پشتیبانی شو.'})
    except Exception: pass
    return {'ok':True}

@app.post('/api/admin/order-status')
async def admin_order_status(request: Request, x_admin_key: Optional[str] = Header(default='')):
    require_admin(x_admin_key); body=await request.json(); oid=str(body.get('order_id','')); status=str(body.get('status',''))
    allowed={'pending','paid','processing','delivered','cancelled','expired'}
    if status not in allowed: raise HTTPException(400,'وضعیت نامعتبر است')
    rows=await db('PATCH','orders',params={'id':f'eq.{oid}'},payload={'status':status})
    return {'order':rows[0] if rows else None}

@app.post('/api/admin/ticket-status')
async def admin_ticket_status(request: Request, x_admin_key: Optional[str] = Header(default='')):
    require_admin(x_admin_key); body=await request.json(); tid=str(body.get('ticket_id','')); status=str(body.get('status',''))
    if status not in {'open','in_progress','closed'}: raise HTTPException(400,'وضعیت نامعتبر است')
    rows=await db('PATCH','tickets',params={'id':f'eq.{tid}'},payload={'status':status})
    return {'ticket':rows[0] if rows else None}

@app.post('/api/setup/webhook')
async def setup_webhook(request: Request):
    # Protected by ADMIN_PASSWORD; call once after deployment.
    body=await request.json(); require_admin(body.get('password',''))
    if not PUBLIC_BASE_URL: raise HTTPException(400,'PUBLIC_BASE_URL missing')
    payload={'url':PUBLIC_BASE_URL+'/telegram/webhook','allowed_updates':['message']}
    if WEBHOOK_SECRET: payload['secret_token']=WEBHOOK_SECRET
    result=await telegram('setWebhook',payload)
    return {'ok':True,'result':result}
