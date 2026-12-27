"""Run with x64 CPython 3.12 (venv). Assembles an offline one-folder build."""
import os, shutil, subprocess, sys, json, zipfile, hashlib
from pathlib import Path
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parent
os.chdir(root)
dist=root/'dist'/'LinkDesk-1.5'
rt=dist/'runtime'
base=Path(sys.base_prefix)
site=Path(sys.prefix)/'Lib'/'site-packages'
tools=dist/'tools'
assert base!=Path(sys.prefix) and sys.version_info[:2]==(3,12)
tools.mkdir(parents=True,exist_ok=True)
def paint():
    im=Image.new('RGBA',(256,256),'#00000000')
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((4,4,251,251),60,'#3658e8')
    for x,y,w,h in [(68,30,120,112),(68,114,120,112)]:
        d.rounded_rectangle((x,y,x+w,y+h),54,outline='#ffffff' if y==30 else '#94f5d4',width=24)
    d.rectangle((110,86,145,170),fill='#3658e8')
    d.rounded_rectangle((116,81,140,175),12,'#ffffff')
    im.save('app/mark.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
def mirror(src,dest,*ignore):
    shutil.copytree(src,dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo',*ignore))
if '--fast' not in sys.argv:
    paint()
    mirror(base/'Lib',rt/'Lib','site-packages','test','tests','idlelib','tkinter','ensurepip','turtledemo')
    mirror(base/'DLLs',rt/'DLLs','_test*','tcl*','tk*','_tk*','*.pdb')
    for name in ['python.exe','pythonw.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:
        shutil.copy2(base/name,rt/name)
    (rt/'python312._pth').write_text('.\nLib\nDLLs\nLib/site-packages\n../app\nimport site\n',encoding='ascii')
    mirror(site,rt/'Lib'/'site-packages','pip','pip-*.dist-info','ffmpeg-win*.exe')
    shutil.copy2(next((site/'imageio_ffmpeg'/'binaries').glob('ffmpeg-win*.exe')),tools/'ffmpeg.exe')
    shutil.copy2('tooling/node_modules/@ffprobe-installer/win32-x64/ffprobe.exe',tools/'ffprobe.exe')
    shutil.copy2('tooling/node_modules/@ffprobe-installer/win32-x64/package.json',tools/'ffprobe.json')
    shutil.copy2(shutil.which('node.exe'),tools/'node.exe')
    shutil.copy2('tooling/node-LICENSE.txt',tools/'node-LICENSE.txt')
    subprocess.run([os.path.expandvars(r'%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe'),'/nologo','/target:winexe','/platform:x64','/codepage:65001','/win32icon:app/mark.ico','/optimize+',f'/out:{dist}/LinkDesk.exe','Launcher.cs'],check=True)
mirror(root/'app',dist/'app')
for name in ['Launcher.cs','build.py','port.py','requirements.in','requirements.lock','使用说明.md','tests.py','speed_test.py','restart_test.py','account_tests.py','bootstrap.ps1']:
    if Path(name).exists():shutil.copy2(name,dist/name)
shutil.copy2('app/LICENSE',dist/'LICENSE')
if '--zip' in sys.argv:
    path=dist.parent/'LinkDesk-1.5-Windows-x64.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for f in dist.rglob('*'):
            if f.is_file():z.write(f,f.relative_to(dist.parent))
    with path.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    path.with_suffix('.sha256').write_text(digest+'  '+path.name+'\n',encoding='ascii')
    print('ZIP',path.stat().st_size,digest)
print('Output:',dist)
