"""Poll only the Fabrika design branches. Use the installed builder and pinned evidence.
A branch contributes text under fabrika/src, never build hooks or server programs.
"""
import datetime as dt
import hashlib, io, json, os, re, shutil, subprocess as sp, sys, tarfile, tempfile
from pathlib import Path
ROOT=Path.home()/'.local/share/fabrika-publisher'
os.chdir(ROOT)
os.environ['GIT_TERMINAL_PROMPT']='0'
REMOTE='/srv/apps/fabrika/www'
def run(*args,**kw):
    return sp.run(args,**kw,check=True,stdout=sp.PIPE,timeout=55).stdout
def git(*args):
    return run('git','--git-dir=mirror.git',*args)
def channel(branch):
    if branch=='fabrika-run8':return 'ata'
    if branch=='fabrika-irem':return 'irem'
    if re.fullmatch('fabrika-lab-[a-z0-9][a-z0-9-]{0,27}',branch):return branch[8:]
    return None
def build(sha):
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        tmp=Path(td)/'source'
        shutil.copytree(ROOT/'seed',tmp)
        src=tmp/'fabrika/src'
        src.mkdir()
        size=0
        for record in git('ls-tree','-z','-l',sha+':fabrika/src').split(b'\0'):
            if not record:continue
            desc,name=record.decode().split('\t',1)
            if not re.fullmatch(r'(?:page\.html|style\.css|[a-zA-Z0-9_-]+\.js)',name):continue
            mode,kind,blob,length=desc.split()
            size+=int(length)
            if mode not in ('100644','100755') or kind!='blob' or size>3_500_000:raise ValueError('invalid source')
            source=git('cat-file','blob',blob)
            source.decode('utf-8')
            (src/name).write_bytes(source)
        page=(src/'page.html').read_text()
        for token in ['%FONT%','%STYLE%','%BUILD%','%DATA%','%JS%','id="app"','id="modes"']:
            if token not in page:raise ValueError('missing '+token)
        run(sys.executable,'-I',str(tmp/'fabrika/build.py'))
        html=(tmp/'fabrika/out/index.html').read_bytes()
        scripts=re.findall(rb'<script>(.*?)</script>',html,re.S)
        if len(scripts)!=1 or not all(k in scripts[0] for k in (b'function start(',b'function drawFloor(',b'function refresh(',b'function showVersions(')):
            raise ValueError('incomplete application')
        # Syntax check only. Never execute a fetched program on the publisher.
        run('node','--check','-',input=scripts[0],stderr=sp.DEVNULL)
        ver=re.search(br'name="build" content="([a-f0-9]{10})"',html)[1].decode()
        return ver,html
def entry(sha,key,version):
    msg=git('show','-s','--format=%B',sha).decode('utf-8','replace').strip().splitlines()
    title='Updated '+key+' view'
    body=[]
    if msg and msg[0].lower().startswith('fabrika: '):
        title=msg[0][9:].strip()[:130] or title
        body=[s[2:].strip()[:170] for s in msg[1:] if s.startswith('- ')][:4]
    return dict(sha=sha,build=version,at=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),title=title,changes=body)
def send(key,head,meta,html):
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as tar:
        for name,body in [('page',html),('info',meta)]:
            item=tarfile.TarInfo(name)
            item.size=len(body);item.mode=0o600
            tar.addfile(item,io.BytesIO(body))
    digest=hashlib.sha256(html).hexdigest()
    # Assets are immutable. Switch the per-view manifest only after a complete upload.
    target=f'''set -eu
cd {REMOTE}
dir=$(mktemp -d ./stage.XXXXXXXX)
trap 'rm -f "$dir/page" "$dir/info"; rmdir "$dir"' EXIT
tar -xf - -C "$dir"
echo "{digest}  $dir/page" | sha256sum -c - >/dev/null
mv "$dir/page" builds/{head}.html
mv "$dir/info" channels/{key}.json
'''
    run('ssh','-oBatchMode=yes','-oConnectTimeout=8','services-1',target,input=stream.getvalue())
def main():
    refs={}
    for line in git('ls-remote','--heads','origin','refs/heads/fabrika-*').decode().splitlines():
        sha,ref=line.split();branch=ref.split('/',2)[-1]
        key=channel(branch)
        if key and re.fullmatch('[a-f0-9]{40}',sha):refs[key]=(sha,branch)
    dirty=[]
    for key,(sha,branch) in refs.items():
        cache=ROOT/'state'/(key+'.json')
        prev=json.loads(cache.read_text()) if cache.exists() else []
        if not prev or prev[0]['sha']!=sha:dirty.append((key,sha,branch,cache,prev))
    if not dirty:return
    git('fetch','-q','--depth=2','--no-tags','origin','+refs/heads/fabrika-*:refs/remotes/origin/fabrika-*')
    errors=0
    for key,sha,branch,cache,prev in dirty:
        try:
            actual=git('rev-parse','refs/remotes/origin/'+branch).decode().strip()
            if actual!=sha:continue
            ver,html=build(sha)
            entries=([entry(sha,key,ver)]+[e for e in prev if e['sha']!=sha])[:12]
            meta=json.dumps(entries,ensure_ascii=False).encode()
            send(key,sha,meta,html)
            tmp=cache.with_suffix('.new')
            tmp.write_bytes(meta);tmp.replace(cache)
            print('Published',key,sha[:9],ver,flush=True)
        except Exception as err:
            print('Kept previous build for',key,sha[:9],type(err).__name__,str(err)[:160],file=sys.stderr);errors+=1
    if errors:sys.exit(1)
if __name__=='__main__':main()
