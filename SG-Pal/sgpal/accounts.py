"""Opaque browser sessions, private recovery codes and legacy email authentication.

No provider tokens or credentials are returned to browsers. Per-player stores
remain authoritative on one persistent FastAPI host; there is no client balance sync.
"""
import hashlib
import os
import re
import secrets
import shutil
import sqlite3
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

CURRENT = ContextVar('sgpal_identity', default=None)
COOKIE = 'sgpal_session'
TTL = 7 * 86400

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


RECOVERY_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'


def new_recovery_code():
    # Eight uniform base32 symbols = 40 random bits; restore attempts are rate-limited.
    raw = ''.join(secrets.choice(RECOVERY_ALPHABET) for _ in range(8))
    return raw[:4] + '-' + raw[4:]


def normalize_recovery_code(code):
    raw = ''.join(ch for ch in code.upper() if not ch.isspace() and ch != '-')
    if len(raw) in (11,19,67) and raw.startswith('SGP'):
        raw = raw[3:]
    # Preserve the exact canonical form used by existing hashed long keys.
    if len(raw) == 64 and all(ch in '0123456789ABCDEF' for ch in raw):
        return 'SGP-' + raw.lower()
    if len(raw) in (8,16):
        raw = raw.translate(str.maketrans({'O':'0', 'I':'1', 'L':'1'}))
        if all(ch in RECOVERY_ALPHABET for ch in raw):
            return ('SGP-' if len(raw)==16 else '') + '-'.join(raw[i:i+4] for i in range(0,len(raw),4))
    return code.strip()


def unique_recovery_code(db):
    # Called inside BEGIN IMMEDIATE, so two owners cannot claim the same code.
    for _ in range(20):
        code = new_recovery_code()
        if not db.execute('SELECT 1 FROM recovery WHERE hash=?', (digest(code),)).fetchone():
            return code
    raise HTTPException(503, 'Could not create a unique key. Please retry.')


class Provider:
    @property
    def ready(self):
        return bool(os.getenv('SUPABASE_URL') and os.getenv('SUPABASE_PUBLISHABLE_KEY') and os.getenv('SGPAL_PUBLIC_URL'))

    def call(self, path, body):
        if not self.ready:
            raise HTTPException(503, 'Email sign-in is not configured. Guest play is available; see ACCOUNTS.md for setup.')
        base=os.environ['SUPABASE_URL'].rstrip('/')
        public=os.environ['SGPAL_PUBLIC_URL'].rstrip('/')
        parsed=urlparse(public)
        if not base.startswith('https://') or not (parsed.scheme=='https' or parsed.scheme=='http' and parsed.hostname in ('localhost','127.0.0.1')):
            raise HTTPException(503, 'Authentication requires a configured HTTPS origin (localhost is allowed for development).')
        try:
            r=httpx.post(base+'/auth/v1/'+path, json=body, headers={'apikey':os.environ['SUPABASE_PUBLISHABLE_KEY']}, timeout=15, follow_redirects=False)
            if r.status_code==429: raise HTTPException(429, 'Too many email requests. Wait a minute and try again.')
            if r.status_code>=400: raise HTTPException(400, 'Email sign-in could not finish. Request a fresh link and try again.')
            return r.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, 'Authentication service unavailable. Your progress is unchanged; try again later.') from None

    def send(self,email):
        self.call('otp', {'email':email,'create_user':True})

    def verify(self,token):
        result=self.call('verify',{'token_hash':token,'type':'email'})
        try:
            if not isinstance(result,dict): raise ValueError('Invalid provider response')
            user=result.get('user') or {}
            if not isinstance(user,dict) or not isinstance(user.get('email'),str): raise ValueError('Invalid user')
            subject=str(uuid.UUID(user['id']))
            email=user['email'].strip().lower()
            assert user.get('email_confirmed_at')
        except (ValueError,KeyError,TypeError,AssertionError):
            raise HTTPException(401,'The email link could not be verified.') from None
        return subject,email


provider=Provider()


class Sessions:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.path=self.root/'accounts.sqlite3'
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, owner TEXT NOT NULL, subject TEXT, email TEXT, csrf TEXT NOT NULL, expires REAL NOT NULL, pending_email TEXT, deadline REAL, verified_subject TEXT, verified_email TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS accounts (subject TEXT PRIMARY KEY, owner TEXT NOT NULL UNIQUE, email TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS limits (key TEXT PRIMARY KEY, next REAL NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS recovery (hash TEXT PRIMARY KEY, owner TEXT NOT NULL UNIQUE, subject TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS recovery_limits (key TEXT PRIMARY KEY, failures INTEGER NOT NULL, reset REAL NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS pin_accounts (username TEXT PRIMARY KEY, owner TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, pin_hash TEXT NOT NULL, failures INTEGER NOT NULL DEFAULT 0)')
            db.execute('CREATE TABLE IF NOT EXISTS claims (hash TEXT PRIMARY KEY, owner TEXT NOT NULL)')

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=15);db.row_factory=sqlite3.Row
        self.path.chmod(0o600)
        try:
            db.execute('BEGIN IMMEDIATE');yield db;db.commit()
        except BaseException:
            db.rollback();raise
        finally: db.close()

    def issue(self,db,owner=None,subject=None,email=None):
        token=secrets.token_urlsafe(32)
        db.execute('INSERT INTO sessions(hash,owner,subject,email,csrf,expires) VALUES(?,?,?,?,?,?)',
                   (digest(token),owner or str(uuid.uuid4()),subject,email,secrets.token_urlsafe(32),time.time()+TTL))
        return token

    def resolve(self,token):
        with self.db() as db:
            row=db.execute('SELECT * FROM sessions WHERE hash=? AND expires>?',(digest(token or ''),time.time())).fetchone()
            if row:return dict(row),None
            fresh=self.issue(db)
            return dict(db.execute('SELECT * FROM sessions WHERE hash=?',(digest(fresh),)).fetchone()),fresh

    def row(self,db):
        row=db.execute('SELECT * FROM sessions WHERE hash=? AND expires>?',(CURRENT.get()['hash'],time.time())).fetchone()
        if not row: raise HTTPException(401,'Session changed. Reload before continuing.')
        return row

    def request_email(self,email,ip):
        with self.db() as db:
            row=self.row(db)
            if row['subject']: raise HTTPException(409,'Sign out before switching accounts.')
            for key,delay in [('email:'+digest(email),60),('ip:'+digest(ip),10)]:
                prior=db.execute('SELECT next FROM limits WHERE key=?',(key,)).fetchone()
                if prior and prior['next']>time.time():raise HTTPException(429,'Please wait before requesting another link.')
                db.execute('INSERT OR REPLACE INTO limits VALUES(?,?)',(key,time.time()+delay))
            db.execute('UPDATE sessions SET pending_email=?,deadline=?,verified_subject=NULL,verified_email=NULL WHERE hash=?',(email,time.time()+900,row['hash']))
        provider.send(email)

    def complete(self,token):
        with self.db() as db:
            row=self.row(db)
            if not row['pending_email'] or (row['deadline'] or 0)<time.time():raise HTTPException(409,'Request a new email link in this browser first.')
            email=row['pending_email']
        subject,verified_email=provider.verify(token)
        if verified_email!=email:raise HTTPException(401,'This link belongs to another email request. Request a new link in this browser.')
        with self.db() as db:
            row=self.row(db)
            if row['pending_email']!=email or (row['deadline'] or 0)<time.time():raise HTTPException(409,'Email request changed. Request a new link.')
            account=db.execute('SELECT * FROM accounts WHERE subject=?',(subject,)).fetchone()
            if account:
                db.execute('UPDATE sessions SET verified_subject=?,verified_email=? WHERE hash=?',(subject,email,row['hash']))
                return None # Explicit conflict decision, even for an empty guest.
            db.execute('INSERT INTO accounts VALUES(?,?,?)',(subject,row['owner'],email))
            db.execute('DELETE FROM sessions WHERE owner=? AND subject IS NULL',(row['owner'],))
            return self.issue(db,row['owner'],subject,email)

    def decide(self,choice):
        with self.db() as db:
            row=self.row(db)
            if not row['verified_subject'] or (row['deadline'] or 0)<time.time():raise HTTPException(409,'Sign-in confirmation expired. Request a new link.')
            if choice=='guest':
                db.execute('UPDATE sessions SET pending_email=NULL,deadline=NULL,verified_subject=NULL,verified_email=NULL WHERE hash=?',(row['hash'],))
                return None
            account=db.execute('SELECT * FROM accounts WHERE subject=?',(row['verified_subject'],)).fetchone()
            # Keep the guest files untouched. Never merge balances or replace a save.
            db.execute('DELETE FROM sessions WHERE hash=?',(row['hash'],))
            return self.issue(db,account['owner'],account['subject'],account['email'])

    def unsaved_progress(self, row):
        folder=self.root/'players'/row['owner']
        return not row['subject'] and any((folder/name).exists() for name in ('profile.json','gameplay.sqlite3','progress.json'))

    def save_recovery(self):
        # A random bearer credential needs no password stretching. Only
        # its SHA-256 digest is persisted; it never appears in URLs or logs.
        with self.db() as db:
            row=self.row(db)
            if db.execute('SELECT 1 FROM recovery WHERE owner=?',(row['owner'],)).fetchone():
                raise HTTPException(409,'Recovery access already exists. The private code cannot be shown again. Keep this browser signed in if you lost it.')
            code = unique_recovery_code(db)
            subject=row['subject'] or 'recovery:'+row['owner']
            if not row['subject']:
                db.execute('INSERT INTO accounts VALUES(?,?,?)',(subject,row['owner'],''))
            db.execute('INSERT INTO recovery VALUES(?,?,?)',(digest(code),row['owner'],subject))
            db.execute('UPDATE sessions SET subject=? WHERE hash=?',(subject,row['hash']))
        return code

    def replace_recovery(self):
        # Only an authenticated owner may replace their own recovery credential.
        with self.db() as db:
            row = self.row(db)
            if not row['subject']:
                raise HTTPException(409, 'Create a recovery key first.')
            code = unique_recovery_code(db)
            changed = db.execute('UPDATE recovery SET hash=? WHERE owner=?', (digest(code), row['owner']))
            if changed.rowcount != 1:
                raise HTTPException(409, 'Create a recovery key first.')
        return code

    def restore(self, code, ip):
        now=time.time()
        error=None;token=None
        with self.db() as db:
            row=self.row(db)
            keys=[('restore-session:'+row['hash'],5),('restore-ip:'+digest(ip),60)]
            for key,maximum in keys:
                limit=db.execute('SELECT * FROM recovery_limits WHERE key=?',(key,)).fetchone()
                if limit and limit['reset']>now and limit['failures']>=maximum:
                    raise HTTPException(429,'Too many failed attempts. Wait 15 minutes before trying again.')
            found=db.execute('SELECT * FROM recovery WHERE hash=?',(digest(normalize_recovery_code(code)),)).fetchone()
            if not found:
                for key,_ in keys:
                    db.execute('INSERT INTO recovery_limits VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN reset>? THEN failures+1 ELSE 1 END, reset=CASE WHEN reset>? THEN reset ELSE excluded.reset END',(key,now+900,now,now))
                error=HTTPException(401,'Recovery code not recognised. Check your private code; public friend codes cannot restore a Pal.')
            elif self.unsaved_progress(row):
                error=HTTPException(409,'Save my Pal first to keep this guest progress, or cancel and keep playing. Saves and coins are never combined.')
            else:
                account=db.execute('SELECT * FROM accounts WHERE owner=?',(found['owner'],)).fetchone()
                db.execute('DELETE FROM sessions WHERE hash=?',(row['hash'],))
                token=self.issue(db,found['owner'],found['subject'],account['email'])
        # Raise after commit so failed guesses remain rate-limited across restarts.
        if error:raise error
        return token

    def save_pin(self, username, pin):
        username = username.strip().lower()
        if not re.fullmatch(r'[a-z0-9_]{3,12}', username) or not re.fullmatch(r'[0-9]{4}', pin):
            raise HTTPException(422, 'Use a 3–12 character username and a 4-digit PIN.')
        salt = secrets.token_hex(16)
        hashed = hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
        with self.db() as db:
            row = self.row(db)
            existing = db.execute('SELECT owner FROM pin_accounts WHERE username=?', (username,)).fetchone()
            if existing and existing['owner'] != row['owner']:
                raise HTTPException(409, 'That username is taken. Try another.')
            subject = row['subject'] or 'recovery:' + row['owner']
            if not row['subject']:
                db.execute('INSERT INTO accounts VALUES(?,?,?)', (subject, row['owner'], ''))
            db.execute('UPDATE sessions SET subject=? WHERE hash=?', (subject, row['hash']))
            for prefix in ('pin-name:', 'pin-day:'):
                db.execute('DELETE FROM recovery_limits WHERE key=?', (prefix + digest(username),))
            db.execute('DELETE FROM pin_accounts WHERE owner=?', (row['owner'],))
            db.execute('INSERT INTO pin_accounts(username,owner,salt,pin_hash) VALUES(?,?,?,?)', (username,row['owner'],salt,hashed))
        return username

    def restore_pin(self, username, pin, ip):
        username = username.strip().lower()
        now = time.time(); error = None; token = None
        with self.db() as db:
            row = self.row(db)
            keys = [('pin-name:' + digest(username),5,900), ('pin-day:' + digest(username),20,86400), ('pin-ip:' + digest(ip),20,900)]
            for key, maximum, window in keys:
                limit = db.execute('SELECT * FROM recovery_limits WHERE key=?',(key,)).fetchone()
                if limit and limit['reset'] > now and limit['failures'] >= maximum:
                    raise HTTPException(429, 'Too many attempts. Try again in ' + ('24 hours.' if window == 86400 else '15 minutes.'))
            found = db.execute('SELECT * FROM pin_accounts WHERE username=?',(username,)).fetchone()
            # Equal-cost checking for unknown usernames; no plaintext PINs are stored.
            salt = bytes.fromhex(found['salt']) if found else bytes(16)
            hashed = hashlib.scrypt(pin.encode(),salt=salt,n=16384,r=8,p=1).hex()
            valid = found and secrets.compare_digest(hashed,found['pin_hash'])
            if not valid:
                for key,_,window in keys:
                    db.execute('INSERT INTO recovery_limits VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN reset>? THEN failures+1 ELSE 1 END, reset=CASE WHEN reset>? THEN reset ELSE excluded.reset END',(key,now+window,now,now))
                if found:
                    db.execute('UPDATE pin_accounts SET failures=MIN(failures+1,20) WHERE username=?',(username,))
                error = HTTPException(401, 'Username or PIN not recognised. Try again.')
            elif self.unsaved_progress(row):
                error = HTTPException(409, 'Save this Pal first before switching. Your progress is unchanged.')
            else:
                account = db.execute('SELECT * FROM accounts WHERE owner=?',(found['owner'],)).fetchone()
                db.execute('UPDATE pin_accounts SET failures=0 WHERE username=?',(username,))
                for key,_,_ in keys[:2]:
                    db.execute('DELETE FROM recovery_limits WHERE key=?',(key,))
                db.execute('DELETE FROM sessions WHERE hash=?',(row['hash'],))
                token = self.issue(db,found['owner'],account['subject'],account['email'])
        if error: raise error
        return token

    def logout(self):
        with self.db() as db:
            row=self.row(db)
            if self.unsaved_progress(row):raise HTTPException(409,'Save my Pal before leaving this guest, or cancel.')
            db.execute('DELETE FROM sessions WHERE hash=?',(row['hash'],))
            return self.issue(db)

    def claim(self,token):
        with self.db() as db:
            row=self.row(db)
            claim=db.execute('SELECT owner FROM claims WHERE hash=?',(digest(token),)).fetchone()
            if not claim:raise HTTPException(404,'Import key is invalid or already used.')
            if row['subject']:raise HTTPException(409,'Import into a fresh guest, then sign in. Your account is unchanged.')
            folder=self.root/'players'/row['owner']
            if any((folder/name).exists() for name in ('profile.json','gameplay.sqlite3','progress.json')):
                raise HTTPException(409,'This guest already has progress. Use a fresh browser session to import; no saves were changed.')
            db.execute('DELETE FROM claims WHERE hash=?',(digest(token),));db.execute('DELETE FROM sessions WHERE hash=?',(row['hash'],))
            return self.issue(db,claim['owner'])


def cookie(response,token,request):
    secure=request.url.scheme=='https' or os.getenv('SGPAL_PUBLIC_URL','').startswith('https://')
    response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,secure=secure,samesite='lax',path='/')


def router(root):
    api=APIRouter(prefix='/api/auth')
    class EmailBody(BaseModel):
        model_config=ConfigDict(extra='forbid')
        email:str=Field(min_length=3,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    class TokenBody(BaseModel):
        model_config=ConfigDict(extra='forbid')
        token_hash:str=Field(min_length=20,max_length=256,pattern=r'^[A-Za-z0-9_-]+$')
    class Decision(BaseModel):
        model_config=ConfigDict(extra='forbid')
        choice:str=Field(pattern=r'^(account|guest)$')
    class Claim(BaseModel):
        model_config=ConfigDict(extra='forbid')
        key:str=Field(min_length=32,max_length=128)

    class RecoveryBody(BaseModel):
        model_config=ConfigDict(extra='forbid')
        code:str=Field(min_length=1,max_length=200)

    @api.post('/recovery/save')
    def save_recovery():
        return {'code':Sessions(root()).save_recovery()}

    class ReplaceRecoveryBody(BaseModel):
        model_config=ConfigDict(extra='forbid', strict=True)
        confirmed: bool

    @api.post('/recovery/replace')
    def replace_recovery(body: ReplaceRecoveryBody):
        if not body.confirmed:
            raise HTTPException(422, 'Confirm replacing your old recovery key.')
        return {'code': Sessions(root()).replace_recovery()}

    @api.post('/recovery/restore')
    def restore(body:RecoveryBody,request:Request,response:Response):
        token=Sessions(root()).restore(body.code,request.client.host if request.client else 'unknown')
        cookie(response,token,request)
        return {'restored':True}

    class PinBody(BaseModel):
        model_config=ConfigDict(extra='forbid', strict=True)
        username: str=Field(min_length=3,max_length=12,pattern=r'^[A-Za-z0-9_]+$')
        pin: str=Field(pattern=r'^[0-9]{4}$')

    @api.post('/pin/save')
    def save_pin(body:PinBody):
        return {'username':Sessions(root()).save_pin(body.username,body.pin)}

    @api.post('/pin/restore')
    def restore_pin(body:PinBody,request:Request,response:Response):
        token=Sessions(root()).restore_pin(body.username,body.pin,request.client.host if request.client else 'unknown')
        cookie(response,token,request)
        return {'restored':True}

    @api.get('/session')
    def session():
        row=CURRENT.get()
        store=Sessions(root())
        with store.db() as db:
            login=db.execute('SELECT username FROM pin_accounts WHERE owner=?',(row['owner'],)).fetchone()
            recovery=bool(db.execute('SELECT 1 FROM recovery WHERE owner=?',(row['owner'],)).fetchone())
        return {'owner_id':row['owner'],'csrf':row['csrf'],'signed_in':bool(row['subject']),'email':row['email'],
                'username':login['username'] if login else None,'recovery_enabled':recovery,'unsaved_progress':store.unsaved_progress(row),'configured':provider.ready,'conflict':bool(row['verified_subject']),'pending_email':row['pending_email']}

    @api.post('/email')
    def email(body:EmailBody,request:Request):
        Sessions(root()).request_email(body.email.strip().lower(),request.client.host if request.client else 'unknown')
        return {'message':'Request accepted. Check your email and open the link in this browser within 15 minutes. No sign-in is confirmed yet.'}

    @api.post('/complete')
    def complete(body:TokenBody,request:Request,response:Response):
        token=Sessions(root()).complete(body.token_hash)
        if token:cookie(response,token,request)
        return {'signed_in':bool(token),'conflict':not bool(token)}

    @api.post('/decision')
    def decide(body:Decision,request:Request,response:Response):
        token=Sessions(root()).decide(body.choice)
        if token:cookie(response,token,request)
        return {'signed_in':bool(token),'conflict':False}

    @api.post('/logout')
    def logout(request:Request,response:Response):
        cookie(response,Sessions(root()).logout(),request)
        response.headers['Clear-Site-Data']='"cache"'
        return {'signed_in':False}

    @api.post('/import')
    def claim(body:Claim,request:Request,response:Response):
        cookie(response,Sessions(root()).claim(body.key.strip()),request)
        return {'imported':True}
    return api


def prepare_legacy(root,output):
    """Operator-only copy. Source is never reset and no secret is printed."""
    store=Sessions(root);owner=str(uuid.uuid4());target=store.root/'players'/owner
    if not any((store.root/n).exists() for n in ('profile.json','progress.json','gameplay.sqlite3')):
        raise RuntimeError('No legacy save found.')
    target.mkdir(parents=True,mode=0o700)
    for name in ('profile.json','progress.json'):
        if (store.root/name).exists():shutil.copy2(store.root/name,target/name);(target/name).chmod(0o600)
    if (store.root/'gameplay.sqlite3').exists():
        with sqlite3.connect(store.root/'gameplay.sqlite3') as src,sqlite3.connect(target/'gameplay.sqlite3') as dst:src.backup(dst)
        (target/'gameplay.sqlite3').chmod(0o600)
    key=secrets.token_urlsafe(32)
    path=Path(output)
    with open(path,'x',opener=lambda p,flags:os.open(p,flags,0o600)) as handle:handle.write(key)
    with store.db() as db:db.execute('INSERT INTO claims VALUES(?,?)',(digest(key),owner))
    print('Legacy save copied; source preserved. Import key file:',path)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Prepare a private one-time legacy save import. Stop the server first.')
    parser.add_argument('--data',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();prepare_legacy(args.data,args.output)
