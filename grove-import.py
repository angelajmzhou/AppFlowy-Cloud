import json, pathlib, sqlite3, urllib.request as http, os
os.umask(0o077)
root=pathlib.Path(__file__).resolve().parent
d=dict(l.split('=',1) for l in (root/'.env').read_text().splitlines() if '=' in l and not l.startswith('#'))
base='http://127.0.0.1:18480'
def request(path,body=None,token=''):
    headers={'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    req=http.Request(base+path,None if body is None else json.dumps(body).encode(),headers)
    res=json.load(http.urlopen(req,timeout=20))
    if res.get('code',0): raise ValueError((res['code'],res['message'][:120]))
    return res.get('data',res)
token=request('/gotrue/token?grant_type=password',dict(email=d['GOTRUE_ADMIN_EMAIL'],password=d['GOTRUE_ADMIN_PASSWORD']))['access_token']
owner=root/'.grove-owner'
if not owner.exists():
    import secrets
    account=dict(email="grove@localhost.local",password=secrets.token_hex(24))
    owner.write_text(json.dumps(account))
    request('/gotrue/admin/users',dict(**account,email_confirm=True),token)
token=request('/gotrue/token?grant_type=password',json.loads(owner.read_text()))['access_token']
request('/api/user/verify/'+token,token=token)
info=request('/api/user/workspace',token=token)
workspace=info['visiting_workspace']['workspace_id']
def api(path,body=None):
    return request('/api/workspace/'+workspace+'/'+path,body,token)
db=sqlite3.connect('file:'+str(root.parent/'second-brain/data/workspace.sqlite')+'?mode=ro',uri=True)
docs={v['id']:v for v in (json.loads(r[0]) for r in db.execute('select json from docs'))}
manifest=root/'.grove-map.json'
def record():
    tmp=manifest.with_suffix('.tmp')
    tmp.write_text(json.dumps(ids))
    tmp.replace(manifest)
if manifest.exists():
    ids=json.loads(manifest.read_text())
    assert ids['workspace']==workspace
else:
    ids={'workspace':workspace,'root':api('space',dict(space_permission=1,name='Grove',space_icon='🌱',space_icon_color='0xFF38694A'))['view_id']}
    record()
def migrate(key):
    if key in ids: return ids[key]
    doc=docs[key]
    parent=migrate(doc['parent']) if doc.get('parent') in docs else ids['root']
    lines=(doc.get('text') or '').splitlines() or ['']
    blocks=[dict(type='paragraph',data={'delta':[{'insert':line}]}) for line in lines]
    result=api('page-view',dict(parent_view_id=parent,layout=0,name=doc.get('title') or 'Untitled',page_data=dict(type='page',children=blocks)))
    ids[key]=result['view_id']
    record()
    return ids[key]
for key in docs: migrate(key)
print('Mapped pages:',len(docs))
