"""Package only the tested EXE and public documentation."""
from pathlib import Path
from importlib import metadata
from hashlib import sha256
import sys, zipfile

def package(root):
    dest=root/'dist'/'MADHaptics_Arbiter_2.5.zip'
    exe=dest.with_name('Arbiter.exe')
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.write(exe,exe.name)
        for name in ('videos.txt','ASI.md','ASI-schema.json','LICENSE','RELEASE_NOTES.md','README.md','START_HERE.txt','THIRD_PARTY_NOTICES.md','EXPERIMENTAL_HARDWARE.md'):
            z.write(root/name,name)
        versions=['Python '+sys.version.split()[0]]
        for dist in metadata.distributions():
            name=dist.metadata['Name']
            if not name or not all(c.isalnum() or c in '._-' for c in name):continue
            versions.append(name+' '+dist.version)
            for i,f in enumerate(dist.files or []):
                if f.name.lower().startswith(('license','copying','notice','licence')) and f.locate().is_file():
                    z.write(f.locate(),f'licenses/{name}/{i}-{f.name}')
        z.writestr('licenses/build-versions.txt','\n'.join(sorted(versions)))
        for p in (Path(sys.base_prefix)/'LICENSE.txt',*Path(sys.base_prefix).glob('tcl/*/license.terms')):
            if p.is_file():z.write(p,'licenses/python/'+p.relative_to(sys.base_prefix).as_posix())
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() or z.read(exe.name)!=exe.read_bytes():raise RuntimeError('Release ZIP verification failed')
    tmp.replace(dest)
    dest.with_suffix('.zip.sha256').write_text(sha256(dest.read_bytes()).hexdigest()+'  '+dest.name+'\n')
    print('Verified release archive',dest)
