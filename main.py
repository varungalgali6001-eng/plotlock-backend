"""PlotLock backend — SRS R1–R10. SQLite persistence; FastAPI HTTP API."""
from __future__ import annotations
import os, re, secrets, sqlite3, hashlib, hmac
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB_PATH = os.getenv('DATABASE_PATH', str(Path(__file__).with_name('plotlock.db')))
app = FastAPI(title='PlotLock API', version='1.0.0')
origins = [x.strip() for x in os.getenv('ALLOWED_ORIGINS','http://localhost:5500,http://127.0.0.1:5500,http://localhost:3000').split(',') if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"]
)
def now(): return datetime.now(timezone.utc).isoformat()
@contextmanager
def db():
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try:
        yield con
        con.commit()
    finally: con.close()

CURATED_CATALOG = [('Inception', 'movie', 1, 1, 'A skilled extractor enters layered dreams to attempt an impossible idea.', 2010, 'Sci-Fi', '8.8', 'The dream is real.', 'violet', 1), ('Interstellar', 'movie', 1, 1, 'Explorers travel beyond Earth to search for a future among the stars.', 2014, 'Sci-Fi', '8.7', 'Beyond the horizon.', 'cosmos', 1), ('The Dark Knight', 'movie', 1, 1, 'A masked vigilante faces a criminal who turns chaos into a weapon.', 2008, 'Action', '9.0', 'A city on the edge.', 'noir', 1), ('Dune: Part One', 'movie', 1, 1, 'A young heir arrives on a desert planet where power and survival collide.', 2021, 'Sci-Fi', '8.0', 'Fear is the mind-killer.', 'sand', 1), ('Dune: Part Two', 'movie', 1, 1, 'Paul Atreides navigates the shifting allegiances of Arrakis.', 2024, 'Sci-Fi', '8.5', 'Destiny is written in sand.', 'sand', 1), ('Oppenheimer', 'movie', 1, 1, 'The story of a physicist navigating science, power and consequence.', 2023, 'Drama', '8.3', 'The world changes forever.', 'ember', 0), ('The Matrix', 'movie', 1, 1, 'A programmer questions the nature of the reality surrounding him.', 1999, 'Sci-Fi', '8.7', 'Question everything.', 'matrix', 0), ('Blade Runner 2049', 'movie', 1, 1, 'A futuristic detective uncovers a mystery that could reshape society.', 2017, 'Sci-Fi', '8.0', 'More human than human.', 'neon', 0), ('Arrival', 'movie', 1, 1, 'A linguist attempts to understand the language of mysterious visitors.', 2016, 'Sci-Fi', '7.9', 'Language changes everything.', 'mist', 0), ('Everything Everywhere All at Once', 'movie', 1, 1, 'An ordinary woman discovers strange connections across many realities.', 2022, 'Adventure', '7.8', 'Infinite possibilities.', 'prism', 0), ('Spider-Man: Into the Spider-Verse', 'movie', 1, 1, 'A new hero discovers a multiverse filled with extraordinary allies.', 2018, 'Animation', '8.4', 'A new kind of hero.', 'comic', 0), ('Spider-Man: Across the Spider-Verse', 'movie', 1, 1, 'Miles travels between worlds and faces difficult choices.', 2023, 'Animation', '8.6', 'Across every universe.', 'comic', 0), ('Parasite', 'movie', 1, 1, 'Two families from contrasting worlds become unexpectedly intertwined.', 2019, 'Thriller', '8.5', 'Nothing is what it seems.', 'forest', 0), ('Knives Out', 'movie', 1, 1, 'An eccentric detective investigates a family mystery.', 2019, 'Mystery', '7.9', 'Everyone has a secret.', 'wine', 0), ('The Batman', 'movie', 1, 1, 'A young detective follows clues across a rain-soaked Gotham.', 2022, 'Action', '7.8', 'The city has secrets.', 'noir', 0), ('Whiplash', 'movie', 1, 1, 'A driven music student pushes himself against a demanding mentor.', 2014, 'Drama', '8.5', 'The pursuit of perfect.', 'ember', 0), ('La La Land', 'movie', 1, 1, 'Two artists pursue their ambitions while falling in love in Los Angeles.', 2016, 'Romance', '8.0', 'Here’s to the dreamers.', 'sunset', 0), ('The Grand Budapest Hotel', 'movie', 1, 1, 'A legendary concierge and his protégé embark on a quirky adventure.', 2014, 'Comedy', '8.1', 'A storybook escape.', 'rose', 0), ('Stranger Things', 'series', 4, 9, 'A group of friends confront extraordinary mysteries in a small town.', 2016, 'Mystery', '8.6', 'Some doors stay closed.', 'neon', 1), ('Dark', 'series', 3, 8, 'A disappearance exposes deep connections between generations.', 2017, 'Mystery', '8.7', 'Everything is connected.', 'forest', 1), ('Breaking Bad', 'series', 5, 16, 'A teacher’s choices lead him into a dangerous new life.', 2008, 'Crime', '9.5', 'Choices have consequences.', 'desert', 1), ('Better Call Saul', 'series', 6, 13, 'A resourceful lawyer navigates a shifting moral landscape.', 2015, 'Crime', '9.0', 'Every choice has a cost.', 'gold', 0), ('The Last of Us', 'series', 2, 9, 'Two survivors journey through a world transformed by catastrophe.', 2023, 'Drama', '8.5', 'Endure and survive.', 'forest', 1), ('Severance', 'series', 2, 10, 'Workers discover questions hidden inside a mysterious corporate routine.', 2022, 'Thriller', '8.7', 'Work is a mystery.', 'ice', 1), ('The Bear', 'series', 4, 10, 'A talented chef attempts to transform a chaotic kitchen.', 2022, 'Drama', '8.5', 'Every second counts.', 'ember', 0), ('Wednesday', 'series', 2, 8, 'A sharp-witted student uncovers odd secrets at a peculiar school.', 2022, 'Mystery', '8.0', 'A darker kind of school.', 'noir', 0), ('The Boys', 'series', 4, 8, 'A group challenges powerful figures in a world of questionable heroes.', 2019, 'Action', '8.6', 'Power has a price.', 'crimson', 0), ('Arcane', 'series', 2, 9, 'Two sisters find themselves on opposite sides of a changing city.', 2021, 'Animation', '9.0', 'Two cities. One story.', 'prism', 1), ('Squid Game', 'series', 3, 9, 'Contestants face an unsettling contest with escalating stakes.', 2021, 'Thriller', '8.0', 'The game is on.', 'rose', 0), ('Money Heist', 'series', 5, 13, 'A carefully assembled team plans an audacious heist.', 2017, 'Crime', '8.2', 'Plan the impossible.', 'crimson', 0), ('Peaky Blinders', 'series', 6, 6, 'A family builds influence in post-war Birmingham.', 2013, 'Crime', '8.7', 'By order of the family.', 'noir', 0), ('House of the Dragon', 'series', 2, 10, 'Rival branches of a royal family compete for the throne.', 2022, 'Fantasy', '8.3', 'Fire will reign.', 'ember', 0), ('The Mandalorian', 'series', 3, 8, 'A wandering bounty hunter travels through the outer galaxy.', 2019, 'Sci-Fi', '8.6', 'This is the way.', 'cosmos', 0), ("The Queen's Gambit", 'series', 1, 7, 'A gifted chess player rises through a challenging competitive world.', 2020, 'Drama', '8.5', 'Every move matters.', 'wine', 0), ('Succession', 'series', 4, 10, 'A powerful family wrestles with rivalry and control.', 2018, 'Drama', '8.8', 'Power runs in the family.', 'gold', 0)]

DEMO_POSTS = [('Interstellar', 'What makes a great sci-fi ending?', 'DEMO DISCUSSION: Share your favourite storytelling choices without revealing important scenes.', 1, 1), ('Severance', 'A theory about the workplace', 'DEMO DISCUSSION: The visual storytelling gives the office a mysterious atmosphere. What details did you notice?', 1, 2), ('Stranger Things', 'Which friendship is your favourite?', 'DEMO DISCUSSION: The friendships give this story its emotional stakes. What makes the group so memorable?', 1, 1), ('Dark', 'Connections I noticed', 'DEMO DISCUSSION: Recurring symbols are an interesting part of this show. Which motifs stand out?', 1, 2), ('Dune: Part Two', 'The world of Arrakis', 'DEMO DISCUSSION: The scale, music, and production design make Arrakis feel enormous.', 1, 1), ('Arcane', 'Animation as storytelling', 'DEMO DISCUSSION: How does the visual style communicate emotion?', 1, 2), ('Breaking Bad', 'Character choices', 'DEMO DISCUSSION: I enjoy how every decision adds new tension to the story.', 1, 3), ('Inception', 'Dream logic and film design', 'DEMO DISCUSSION: Layered storytelling can make viewers question what they know.', 1, 1)]

def initialize():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'member');
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS titles(id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('movie','series')), seasons INTEGER NOT NULL DEFAULT 1, episodes INTEGER NOT NULL DEFAULT 1, synopsis TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS progress(user_id INTEGER REFERENCES users(id), title_id INTEGER REFERENCES titles(id), season INTEGER NOT NULL, episode INTEGER NOT NULL, PRIMARY KEY(user_id,title_id));
        CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, title_id INTEGER NOT NULL REFERENCES titles(id), user_id INTEGER NOT NULL REFERENCES users(id), heading TEXT NOT NULL, body TEXT NOT NULL, season INTEGER NOT NULL, episode INTEGER NOT NULL, removed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reveals(user_id INTEGER REFERENCES users(id), post_id INTEGER REFERENCES posts(id), PRIMARY KEY(user_id,post_id));
        CREATE TABLE IF NOT EXISTS replies(id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id), user_id INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id), user_id INTEGER NOT NULL REFERENCES users(id), reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', action TEXT, created_at TEXT NOT NULL);
        ''')
        if con.execute('SELECT COUNT(*) AS n FROM titles').fetchone()['n']==0:
            con.executemany('INSERT INTO titles(name,kind,seasons,episodes,synopsis) VALUES(?,?,?,?,?)',[
                ('The Midnight Signal','series',2,6,'A coastal town begins receiving mysterious radio transmissions.'),
                ('Orbit Nine','series',1,8,'A research team searches for answers beyond the known stars.'),
                ('Echoes of Tomorrow','movie',1,1,'A science-fiction mystery about memory and time.'),
                ('The Last Lantern','movie',1,1,'Two strangers follow a trail of forgotten letters.'),
                ('Harbor Files','series',3,5,'An investigative drama set in a busy harbour.'),
            ])
        # Safe additive schema migration for existing PlotLock databases.
        columns={c['name'] for c in con.execute('PRAGMA table_info(titles)')}
        for col,sqltype,default in [('year','INTEGER','2024'),('genre','TEXT',"'Adventure'"),('rating','TEXT',"'7.8'"),('tagline','TEXT',"''"),('palette','TEXT',"'violet'"),('featured','INTEGER','0')]:
            if col not in columns:
                con.execute(f'ALTER TABLE titles ADD COLUMN {col} {sqltype} NOT NULL DEFAULT {default}')
        con.execute('CREATE TABLE IF NOT EXISTS watchlist(user_id INTEGER NOT NULL REFERENCES users(id),title_id INTEGER NOT NULL REFERENCES titles(id),PRIMARY KEY(user_id,title_id))')
        for name,kind,seasons,episodes,synopsis,year,genre,rating,tagline,palette,featured in CURATED_CATALOG:
            existing=con.execute('SELECT id FROM titles WHERE name=?',(name,)).fetchone()
            if existing:
                con.execute('UPDATE titles SET year=?,genre=?,rating=?,tagline=?,palette=?,featured=? WHERE id=?',(year,genre,rating,tagline,palette,featured,existing['id']))
            else:
                con.execute('INSERT INTO titles(name,kind,seasons,episodes,synopsis,year,genre,rating,tagline,palette,featured) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(name,kind,seasons,episodes,synopsis,year,genre,rating,tagline,palette,featured))
        con.execute("UPDATE titles SET genre='Mystery',palette='violet',tagline='A story worth discovering.' WHERE name IN ('The Midnight Signal','Harbor Files')")
        # Seed clearly marked demonstration threads only when no discussions exist.
        if con.execute('SELECT COUNT(*) AS n FROM posts').fetchone()['n']==0:
            demo=con.execute('SELECT id FROM users WHERE email=?',('community@plotlock.example',)).fetchone()
            if not demo:
                con.execute('INSERT INTO users(email,name,password,role) VALUES(?,?,?,?)',('community@plotlock.example','PlotLock Demo Community',hash_password(secrets.token_urlsafe(24)),'member'))
                demo=con.execute('SELECT id FROM users WHERE email=?',('community@plotlock.example',)).fetchone()
            for name,heading,body,season,episode in DEMO_POSTS:
                t=con.execute('SELECT id FROM titles WHERE name=?',(name,)).fetchone()
                if t:
                    con.execute('INSERT INTO posts(title_id,user_id,heading,body,season,episode,created_at) VALUES(?,?,?,?,?,?,?)',(t['id'],demo['id'],heading,body,season,episode,now()))
        admin_email=os.getenv('MODERATOR_EMAIL','').strip().lower()
        admin_pass=os.getenv('MODERATOR_PASSWORD','')
        if admin_email and admin_pass and not con.execute('SELECT 1 FROM users WHERE email=?',(admin_email,)).fetchone():
            con.execute('INSERT INTO users(email,name,password,role) VALUES(?,?,?,?)',(admin_email,'PlotLock Moderator',hash_password(admin_pass),'moderator'))

def hash_password(password):
    salt=secrets.token_bytes(16)
    key=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1)
    return salt.hex()+':'+key.hex()
def password_matches(password, stored):
    try:
        salt_hex,stored_hex=stored.split(':')
        calc=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt_hex),n=2**14,r=8,p=1)
        return hmac.compare_digest(calc,bytes.fromhex(stored_hex))
    except (ValueError,TypeError): return False

initialize()
class Credentials(BaseModel):
    email:str
    password:str
class Registration(Credentials):
    name:str=Field(min_length=2,max_length=80)
class Progress(BaseModel):
    season:int=Field(ge=0,le=99)
    episode:int=Field(ge=0,le=999)
class NewPost(BaseModel):
    title_id:int
    heading:str=Field(min_length=3,max_length=180)
    body:str=Field(min_length=3,max_length=5000)
    season:int=Field(ge=1)
    episode:int=Field(ge=1)
class NewReply(BaseModel):
    body:str=Field(min_length=1,max_length=3000)
class NewReport(BaseModel):
    reason:str=Field(min_length=5,max_length=500)
class Moderate(BaseModel):
    action:str
    season:Optional[int]=None
    episode:Optional[int]=None

def user(authorization: Optional[str]=Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401,'Please sign in first')
    with db() as con:
        row=con.execute('SELECT u.id,u.name,u.email,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?',(authorization[7:],)).fetchone()
        if not row: raise HTTPException(401,'Session expired. Sign in again')
        return dict(row)
def optional_user(authorization:Optional[str]=Header(default=None)):
    if not authorization: return None
    return user(authorization)
def title_or_404(con,title_id):
    title=con.execute('SELECT * FROM titles WHERE id=?',(title_id,)).fetchone()
    if not title: raise HTTPException(404,'Title not found')
    return title
def boundary_valid(t,season,episode):
    return (season,episode)==(1,1) if t['kind']=='movie' else 1<=season<=t['seasons'] and 1<=episode<=t['episodes']
def can_view(con,member,post):
    if not member: return False
    if con.execute('SELECT 1 FROM reveals WHERE user_id=? AND post_id=?',(member['id'],post['id'])).fetchone(): return True
    pr=con.execute('SELECT season,episode FROM progress WHERE user_id=? AND title_id=?',(member['id'],post['title_id'])).fetchone()
    return bool(pr and (pr['season'],pr['episode']) >= (post['season'],post['episode']))
def view_post(con,p,member):
    unlocked=can_view(con,member,p)
    return {'id':p['id'],'title_id':p['title_id'],'media_title':p['media_title'],'author':p['author'] if unlocked else None,
            'heading':p['heading'] if unlocked else 'Spoiler hidden','body':p['body'] if unlocked else None,
            'season':p['season'],'episode':p['episode'],'locked':not unlocked,'created_at':p['created_at']}

@app.get('/health')
def health(): return {'status':'ok','service':'PlotLock API'}
@app.post('/auth/register',status_code=201)
def register(data:Registration):
    email=data.email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise HTTPException(422,'Enter a valid email')
    if len(data.password)<8: raise HTTPException(422,'Use at least 8 password characters')
    with db() as con:
        if con.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone(): raise HTTPException(409,'Email already registered')
        con.execute('INSERT INTO users(email,name,password) VALUES(?,?,?)',(email,data.name.strip(),hash_password(data.password)))
    return {'message':'Account created'}
@app.post('/auth/login')
def login(data:Credentials):
    with db() as con:
        rec=con.execute('SELECT * FROM users WHERE email=?',(data.email.strip().lower(),)).fetchone()
        if not rec or not password_matches(data.password,rec['password']): raise HTTPException(401,'Invalid email or password')
        token=secrets.token_urlsafe(32)
        con.execute('INSERT INTO sessions(token,user_id,created_at) VALUES(?,?,?)',(token,rec['id'],now()))
        return {'token':token,'user':{'id':rec['id'],'name':rec['name'],'email':rec['email'],'role':rec['role']}}
@app.post('/auth/logout')
def logout(member=Depends(user),authorization:Optional[str]=Header(default=None)):
    with db() as con: con.execute('DELETE FROM sessions WHERE token=?',(authorization[7:],))
    return {'message':'Signed out'}
@app.get('/me')
def me(member=Depends(user)): return member
@app.get('/titles')
def titles(q:str=''):
    with db() as con:
        return [dict(x) for x in con.execute('SELECT * FROM titles WHERE lower(name) LIKE ? ORDER BY name',('%'+q.strip().lower()+'%',)).fetchall()]
@app.get('/progress')
def get_progress(member=Depends(user)):
    with db() as con:
        return {str(x['title_id']):{'season':x['season'],'episode':x['episode']} for x in con.execute('SELECT * FROM progress WHERE user_id=?',(member['id'],))}
@app.put('/progress/{title_id}')
def update_progress(title_id:int,data:Progress,member=Depends(user)):
    with db() as con:
        t=title_or_404(con,title_id)
        if not ((data.season,data.episode)==(0,0) or boundary_valid(t,data.season,data.episode)):
            raise HTTPException(422,'Invalid season or episode')
        con.execute('INSERT INTO progress(user_id,title_id,season,episode) VALUES(?,?,?,?) ON CONFLICT(user_id,title_id) DO UPDATE SET season=excluded.season,episode=excluded.episode',(member['id'],title_id,data.season,data.episode))
    return {'message':'Progress saved','season':data.season,'episode':data.episode}
@app.get('/watchlist')
def my_watchlist(member=Depends(user)):
    with db() as con:
        return [r['title_id'] for r in con.execute('SELECT title_id FROM watchlist WHERE user_id=?',(member['id'],))]

@app.post('/watchlist/{title_id}')
def add_watchlist(title_id:int, member=Depends(user)):
    with db() as con:
        title_or_404(con,title_id)
        con.execute('INSERT OR IGNORE INTO watchlist(user_id,title_id) VALUES(?,?)',(member['id'],title_id))
    return {'saved':True}

@app.delete('/watchlist/{title_id}')
def remove_watchlist(title_id:int, member=Depends(user)):
    with db() as con:
        con.execute('DELETE FROM watchlist WHERE user_id=? AND title_id=?',(member['id'],title_id))
    return {'saved':False}

@app.get('/posts')
def posts(title_id:Optional[int]=None,member=Depends(optional_user)):
    with db() as con:
        sql='''SELECT p.*,t.name media_title,u.name author FROM posts p JOIN titles t ON t.id=p.title_id JOIN users u ON u.id=p.user_id WHERE p.removed=0'''
        args=[]
        if title_id: sql+=' AND p.title_id=?'; args=[title_id]
        sql+=' ORDER BY p.id DESC'
        return [view_post(con,p,member) for p in con.execute(sql,args)]
@app.post('/posts',status_code=201)
def add_post(data:NewPost,member=Depends(user)):
    with db() as con:
        t=title_or_404(con,data.title_id)
        if not boundary_valid(t,data.season,data.episode): raise HTTPException(422,'Spoiler boundary exceeds title length')
        cur=con.execute('INSERT INTO posts(title_id,user_id,heading,body,season,episode,created_at) VALUES(?,?,?,?,?,?,?)',(data.title_id,member['id'],data.heading.strip(),data.body.strip(),data.season,data.episode,now()))
        return {'id':cur.lastrowid,'message':'Discussion published'}
@app.post('/posts/{post_id}/reveal')
def reveal(post_id:int,member=Depends(user)):
    with db() as con:
        p=con.execute('SELECT * FROM posts WHERE id=? AND removed=0',(post_id,)).fetchone()
        if not p: raise HTTPException(404,'Post not found')
        con.execute('INSERT OR IGNORE INTO reveals(user_id,post_id) VALUES(?,?)',(member['id'],post_id))
    return {'message':'Spoiler explicitly revealed'}
@app.get('/posts/{post_id}/replies')
def list_replies(post_id:int,member=Depends(user)):
    with db() as con:
        p=con.execute('SELECT * FROM posts WHERE id=? AND removed=0',(post_id,)).fetchone()
        if not p: raise HTTPException(404,'Post not found')
        if not can_view(con,member,p): raise HTTPException(403,'Reveal the spoiler before reading replies')
        return [dict(r) for r in con.execute('SELECT r.id,r.body,r.created_at,u.name author FROM replies r JOIN users u ON u.id=r.user_id WHERE r.post_id=? ORDER BY r.id',(post_id,))]
@app.post('/posts/{post_id}/replies',status_code=201)
def reply(post_id:int,data:NewReply,member=Depends(user)):
    with db() as con:
        p=con.execute('SELECT * FROM posts WHERE id=? AND removed=0',(post_id,)).fetchone()
        if not p: raise HTTPException(404,'Post not found')
        if not can_view(con,member,p): raise HTTPException(403,'Reveal the spoiler before replying')
        cur=con.execute('INSERT INTO replies(post_id,user_id,body,created_at) VALUES(?,?,?,?)',(post_id,member['id'],data.body.strip(),now()))
        return {'id':cur.lastrowid,'message':'Reply published'}
@app.post('/posts/{post_id}/reports',status_code=201)
def report(post_id:int,data:NewReport,member=Depends(user)):
    with db() as con:
        if not con.execute('SELECT 1 FROM posts WHERE id=? AND removed=0',(post_id,)).fetchone(): raise HTTPException(404,'Post not found')
        cur=con.execute('INSERT INTO reports(post_id,user_id,reason,created_at) VALUES(?,?,?,?)',(post_id,member['id'],data.reason.strip(),now()))
        return {'id':cur.lastrowid,'message':'Report submitted'}
def require_moderator(member):
    if member['role'] not in ('moderator','administrator'): raise HTTPException(403,'Moderator permission required')
@app.get('/moderation/reports')
def moderation_reports(member=Depends(user)):
    require_moderator(member)
    with db() as con:
        return [dict(r) for r in con.execute('SELECT r.*,t.name media_title FROM reports r JOIN posts p ON r.post_id=p.id JOIN titles t ON t.id=p.title_id ORDER BY r.id DESC')]
@app.post('/moderation/reports/{report_id}')
def moderate(report_id:int,data:Moderate,member=Depends(user)):
    require_moderator(member)
    if data.action not in ('dismiss','remove','relabel'): raise HTTPException(422,'Invalid moderation action')
    with db() as con:
        r=con.execute('SELECT * FROM reports WHERE id=? AND status=?',(report_id,'pending')).fetchone()
        if not r: raise HTTPException(404,'Pending report not found')
        if data.action=='relabel':
            p=con.execute('SELECT * FROM posts WHERE id=?',(r['post_id'],)).fetchone()
            t=title_or_404(con,p['title_id'])
            if data.season is None or data.episode is None or not boundary_valid(t,data.season,data.episode): raise HTTPException(422,'Supply a valid season and episode')
            con.execute('UPDATE posts SET season=?,episode=? WHERE id=?',(data.season,data.episode,p['id']))
            con.execute('DELETE FROM reveals WHERE post_id=?',(p['id'],))
        if data.action=='remove': con.execute('UPDATE posts SET removed=1 WHERE id=?',(r['post_id'],))
        con.execute('UPDATE reports SET status=?,action=? WHERE id=?',('resolved',data.action,report_id))
    return {'message':'Moderation action recorded'}
