import os, tempfile
from pathlib import Path
from fastapi.testclient import TestClient

TEMP = tempfile.TemporaryDirectory()
os.environ['DATABASE_PATH'] = str(Path(TEMP.name)/'test.db')
os.environ['MODERATOR_EMAIL']='moderator@example.com'
os.environ['MODERATOR_PASSWORD']='moderator-password-test'
from main import app  # noqa: E402
client=TestClient(app)

def auth(email,password,name='Test User'):
    assert client.post('/auth/register',json={'email':email,'password':password,'name':name}).status_code==201
    login=client.post('/auth/login',json={'email':email,'password':password})
    assert login.status_code==200
    return {'Authorization':'Bearer '+login.json()['token']}

def test_spoiler_permissions_and_moderation():
    a=auth('writer@example.com','password-123','Writer')
    b=auth('reader@example.com','password-123','Reader')
    titles=client.get('/titles').json()
    media=next(t for t in titles if t['kind']=='series')
    tid=media['id']
    assert client.put(f'/progress/{tid}',headers=b,json={'season':1,'episode':1}).status_code==200
    created=client.post('/posts',headers=a,json={'title_id':tid,'heading':'Big reveal','body':'The mysterious signal was a test.','season':1,'episode':2})
    assert created.status_code==201
    pid=created.json()['id']
    feed=client.get('/posts',headers=b).json()
    locked=next(p for p in feed if p['id']==pid)
    assert locked['locked'] is True and locked['body'] is None and locked['heading']=='Spoiler hidden'
    assert client.get(f'/posts/{pid}/replies',headers=b).status_code==403
    assert client.post(f'/posts/{pid}/replies',headers=b,json={'body':'Unwanted access'}).status_code==403
    assert client.post(f'/posts/{pid}/reveal',headers=b).status_code==200
    unlocked=next(p for p in client.get('/posts',headers=b).json() if p['id']==pid)
    assert unlocked['body']=='The mysterious signal was a test.'
    assert client.post(f'/posts/{pid}/replies',headers=b,json={'body':'Interesting theory'}).status_code==201
    report=client.post(f'/posts/{pid}/reports',headers=b,json={'reason':'Incorrect spoiler tag'})
    assert report.status_code==201
    rid=report.json()['id']
    assert client.get('/moderation/reports',headers=b).status_code==403
    mod=client.post('/auth/login',json={'email':'moderator@example.com','password':'moderator-password-test'}).json()
    m={'Authorization':'Bearer '+mod['token']}
    assert any(r['id']==rid for r in client.get('/moderation/reports',headers=m).json())
    assert client.post(f'/moderation/reports/{rid}',headers=m,json={'action':'remove'}).status_code==200
    assert all(p['id']!=pid for p in client.get('/posts',headers=b).json())

def test_login_validations():
    assert client.post('/auth/register',json={'email':'x@x.com','name':'A User','password':'short'}).status_code==422
    assert client.post('/auth/login',json={'email':'nope@none.com','password':'bad'}).status_code==401

def test_invalid_progress_and_post_boundary():
    h=auth('third@example.com','password-123')
    movie=next(t for t in client.get('/titles').json() if t['kind']=='movie')
    assert client.put(f'/progress/{movie["id"]}',headers=h,json={'season':2,'episode':3}).status_code==422
    assert client.post('/posts',headers=h,json={'title_id':movie['id'],'heading':'Test plot','body':'Test discussion','season':2,'episode':1}).status_code==422

def test_catalogue_contains_40_titles():
    titles=client.get('/titles').json()
    assert len(titles)==40
    assert sum(t['kind']=='movie' for t in titles)==20
    assert sum(t['kind']=='series' for t in titles)==20
    assert any(t['name']=='Interstellar' and t['genre']=='Sci-Fi' for t in titles)
    assert all('palette' in t and 'year' in t for t in titles)

def test_watchlist_requires_login_and_is_private():
    titles=client.get('/titles').json()
    title_id=titles[0]['id']
    assert client.get('/watchlist').status_code==401
    a=auth('watchlist-a@example.com','password-123')
    b=auth('watchlist-b@example.com','password-123')
    assert client.post(f'/watchlist/{title_id}',headers=a).status_code==200
    assert client.get('/watchlist',headers=a).json()==[title_id]
    assert client.get('/watchlist',headers=b).json()==[]
    assert client.delete(f'/watchlist/{title_id}',headers=a).status_code==200
    assert client.get('/watchlist',headers=a).json()==[]

def test_demo_posts_are_spoiler_protected():
    titles=client.get('/titles').json()
    demo_title=next(t for t in titles if t['name']=='Severance')
    member=auth('demo-reader@example.com','password-123')
    posts=client.get(f'/posts?title_id={demo_title["id"]}',headers=member).json()
    assert len(posts)>=1
    p=posts[0]
    assert p['locked'] is True and p['body'] is None
    assert client.put(f'/progress/{demo_title["id"]}',headers=member,json={'season':1,'episode':2}).status_code==200
    visible=client.get(f'/posts?title_id={demo_title["id"]}',headers=member).json()[0]
    assert visible['locked'] is False and 'DEMO DISCUSSION' in visible['body']
