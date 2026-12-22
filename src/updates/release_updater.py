"""GitHub release checks, verified downloads and guarded installed-app updates."""
import base64,hashlib,json,os,re,subprocess,tempfile,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlsplit, quote
from src.updates import update_signature

class UpdateError(RuntimeError): pass

def version(value):
    if not isinstance(value,str) or not re.fullmatch(r'v?\d+(?:\.\d+){1,3}',value):
        raise UpdateError('Geçersiz sürüm.')
    parts=tuple(map(int,value.removeprefix('v').split('.')))
    return parts+(0,)*(4-len(parts))

def allowed_url(url):
    p=urlsplit(url)
    if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or p.hostname not in {'api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}:
        raise UpdateError('Güncelleme adresi doğrulanamadı.')
    return url

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        allowed_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def open_url(url):
    req=urllib.request.Request(allowed_url(url),headers={'User-Agent':'Windows-App-Updater','Accept':'application/vnd.github+json'})
    return urllib.request.build_opener(Redirects()).open(req,timeout=30)

def safe_executable_name(name):
    """Accept one basename only, never a path/URL or ambiguous Windows name."""
    if (not isinstance(name, str) or not 1 <= len(name) <= 180
            or name in {'.', '..'} or '..' in name
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._ -]*\.exe', name, re.IGNORECASE)
            or name[-4:].lower() != '.exe'
            or name[:-4].endswith(('.', ' '))
            or any(c in name for c in '/\\:%?#')
            or Path(name).name != name):
        raise UpdateError('İmzalı kayıttaki kurulum dosyası adı güvenli değil.')
    if name.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1,10)), *(f'LPT{i}' for i in range(1,10))}:
        raise UpdateError('Windows için ayrılmış dosya adı kullanılamaz.')
    return name

def _asset_url(config, full_tag, asset, expected_name):
    url = asset.get('browser_download_url', '')
    allowed_url(url)
    prefix = f"https://github.com/{config['repository']}/releases/download/{full_tag}/"
    if not url.startswith(prefix) or url[len(prefix):] != quote(expected_name, safe=''):
        raise UpdateError('Kurulum kaynağı eşleşmiyor.')
    return url

def candidate(config, release):
    if release.get('draft') or release.get('prerelease'): return None
    full_tag = release.get('tag_name', '')
    if not isinstance(full_tag, str) or not full_tag.startswith(config['tag_prefix']): return None
    tag = full_tag[len(config['tag_prefix']):]
    if version(tag) <= version(config['version']): return None
    normalized_version = tag.removeprefix('v')
    if tag != normalized_version: raise UpdateError('Sürüm etiketi geçersiz.')
    assets = release.get('assets', [])
    if not isinstance(assets, list): raise UpdateError('Yayın dosyaları geçersiz.')
    links = {}
    # Preserve the existing manifest filename convention.
    for kind, suffix in (('manifest', '-manifest.json'), ('signature', '-manifest.json.sig')):
        wanted = f"{config['asset_prefix']}-{normalized_version}{suffix}"
        found = [a for a in assets if isinstance(a, dict) and a.get('name') == wanted and a.get('state') == 'uploaded']
        if len(found) != 1: raise UpdateError('Bu sürümün imzalı kaydı bulunamadı.')
        links[kind + '_url'] = _asset_url(config, full_tag, found[0], wanted)
    return dict(version=normalized_version, tag=full_tag, assets=assets, **links)

def _read_small(url,limit=16*1024):
    with open_url(url) as response: data=response.read(limit+1)
    if len(data)>limit: raise UpdateError('İmzalı sürüm kaydı geçersiz.')
    try: return data.decode('ascii')
    except UnicodeDecodeError: raise UpdateError('İmzalı sürüm kaydı geçersiz.') from None

def _manifest_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError('Duplicate signed field')
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique)

def authenticate(config, item):
    """Verify Ed25519 first, then bind every executable property to signed data."""
    try:
        key = bytes.fromhex(config['signing_public_key'])
        signature = bytes.fromhex(item['signature'].strip())
        manifest = item['manifest'].encode('ascii')
    except (KeyError, ValueError, AttributeError, TypeError, UnicodeError):
        raise UpdateError('İmzalı sürüm kaydı okunamadı.') from None
    if not update_signature.verify(key, manifest, signature):
        raise UpdateError('Sürüm kaydının imzası doğrulanamadı.')
    try:
        signed = _manifest_json(manifest)
        if not isinstance(signed, dict): raise ValueError('not an object')
        name = safe_executable_name(signed.get('name'))
        expected = dict(schema=1, app=config['asset_prefix'], version=item['version'],
                        tag=config['tag_prefix'] + item['version'], name=name,
                        size=signed['size'], sha256=signed['sha256'])
        if (signed != expected or type(signed['schema']) is not int
                or type(signed['size']) is not int
                or not 0 < signed['size'] <= 2 * 1024**3
                or not isinstance(signed['sha256'], str)
                or not re.fullmatch(r'[0-9a-f]{64}', signed['sha256'])):
            raise ValueError('bad signed metadata')
        # On repeated checks (download/install), item fields must still match signed data.
        for field in ('name', 'size', 'sha256'):
            if field in item and (type(item[field]) is not type(signed[field]) or item[field] != signed[field]):
                raise ValueError('changed signed property')
        if item.get('tag', expected['tag']) != expected['tag']:
            raise ValueError('changed tag')
    except (KeyError, ValueError, TypeError):
        raise UpdateError('İmzalı kayıt kurulum bilgileriyle eşleşmiyor.') from None
    return signed

def signed_item(config, item):
    item = dict(item, manifest=_read_small(item['manifest_url']),
                signature=_read_small(item['signature_url']))
    signed = authenticate(config, item)
    assets = item.pop('assets')
    # Case-folding also rejects ambiguous duplicates on case-insensitive Windows.
    matches = [a for a in assets if isinstance(a, dict)
               and isinstance(a.get('name'), str)
               and a['name'].casefold() == signed['name'].casefold()
               ]
    if len(matches) != 1 or matches[0]['name'] != signed['name'] or matches[0].get('state') != 'uploaded':
        raise UpdateError('İmzalı kurulum dosyası tekil olarak bulunamadı.')
    asset = matches[0]
    if (asset.get('digest') != 'sha256:' + signed['sha256']
            or type(asset.get('size')) is not int or asset['size'] != signed['size']):
        raise UpdateError('Yayın dosyasının boyutu veya SHA-256 özeti eşleşmiyor.')
    item.update(name=signed['name'], size=signed['size'], sha256=signed['sha256'],
                url=_asset_url(config, item['tag'], asset, signed['name']))
    authenticate(config, item)
    return item

def check(config):
    repo=config.get('repository','')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):
        raise UpdateError('Güncelleme deposu henüz etkinleştirilmedi.')
    candidates=[]
    try:
        for page in range(1,11):
            with open_url(f'https://api.github.com/repos/{repo}/releases?per_page=100&page={page}') as response:
                body=response.read(4*1024**2+1)
            if len(body)>4*1024**2: raise UpdateError('Sürüm yanıtı çok büyük.')
            releases=json.loads(body)
            if not isinstance(releases,list): raise UpdateError('Geçersiz sürüm yanıtı.')
            for release in releases:
                item=candidate(config,release)
                if item: candidates.append(item)
            if len(releases)<100: break
        else: raise UpdateError('Sürüm listesi sınırı aşıldı; elle denetleyin.')
        best=max(candidates,key=lambda x:version(x['version'])) if candidates else None
        return signed_item(config,best) if best else None
    except urllib.error.HTTPError as exc:
        if exc.code==404: raise UpdateError('Güncelleme deposuna erişilemiyor.') from None
        raise UpdateError('Güncelleme servisine erişilemiyor.') from None

def download(config,item):
    authenticate(config,item)
    # Unique per-download directory; never overwrite application or user files.
    directory=Path(tempfile.mkdtemp(prefix='verified-app-update-'))
    part=directory/'installer.partial';target=directory/item['name']
    digest=hashlib.sha256();size=0
    try:
        with open_url(item['url']) as response,part.open('xb') as output:
            while block:=response.read(1024*1024):
                size+=len(block)
                if size>item['size']: raise UpdateError('İndirme boyutu beklenenden büyük.')
                digest.update(block);output.write(block)
        if size!=item['size'] or digest.hexdigest()!=item['sha256']: raise UpdateError('Kurulum dosyası bütünlük kontrolünden geçmedi.')
        part.rename(target);return target
    except BaseException:
        part.unlink(missing_ok=True)
        directory.rmdir()
        raise

"""Verified in-place update handoff; no forced close and no silent data loss."""
def installation_command(path,config,item):
    import sys
    path=Path(path).resolve()
    if os.name!='nt' or not getattr(sys,'frozen',False):
        raise UpdateError('Bu işlem kurulu Windows uygulamasında kullanılabilir. İlk kurulum için Setup dosyasını kullanın.')
    executable=Path(sys.executable).resolve();directory=executable.parent
    if executable.name.casefold()!=(config['asset_prefix']+'.exe').casefold() or not any(directory.glob('unins*.exe')):
        raise UpdateError('Önce uygulamayı Setup ile kurun. Taşınabilir kopya otomatik olarak değiştirilmez.')
    if path.name!=item['name'] or version(item['version'])<=version(config['version']):
        raise UpdateError('Güncelleme sürümü veya kurulum adı eşleşmiyor.')
    if path.stat().st_size!=item['size'] or hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
        raise UpdateError('Kurulum dosyası değişmiş; güncelleme durduruldu.')
    authenticate(config,item)
    def literal(value):return "'"+str(value).replace("'","''")+"'"
    log=path.parent/'update-install.log'
    arguments=subprocess.list2cmdline(['/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NOCLOSEAPPLICATIONS','/DIR='+str(directory),'/LOG='+str(log)])
    script=f"""$ErrorActionPreference='Stop'
try {{
  $old=Get-Process -Id {os.getpid()} -ErrorAction SilentlyContinue
  if ($old) {{ Wait-Process -InputObject $old -Timeout 300 -ErrorAction Stop }}
  $stream=[IO.File]::Open({literal(path)},[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
  $sha=[Security.Cryptography.SHA256]::Create()
  try {{
    $actual=([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-','').ToLowerInvariant()
    if ($stream.Length -ne {item['size']} -or $actual -ne {literal(item['sha256'])}) {{ throw 'Kurulum dosyası değişmiş.' }}
    $setup=Start-Process -FilePath {literal(path)} -ArgumentList {literal(arguments)} -Verb RunAs -PassThru -Wait
  }} finally {{ $sha.Dispose(); $stream.Dispose() }}
  if ($setup.ExitCode -eq 0) {{ Start-Process -FilePath {literal(executable)} -WorkingDirectory {literal(directory)} }}
  elseif ($setup.ExitCode -eq 3010) {{
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show('Güncellemeyi tamamlamak için Windows yeniden başlatılmalı.','Güncelleme') | Out-Null
  }} else {{ throw ('Kurulum tamamlanamadı. Kod: '+$setup.ExitCode) }}
}} catch {{
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show(('Güncelleme tamamlanamadı. '+$_.Exception.Message+' Kurulum kaydı: '+{literal(log)}),'Güncelleme') | Out-Null
}}
"""
    executable_ps=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    return [str(executable_ps),'-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16-le')).decode('ascii')]

def launch_prepared(command):
    return subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True,creationflags=0x08000200)

def download_for_install(config,item):
    path=download(config,item)
    return installation_command(path,config,item)

