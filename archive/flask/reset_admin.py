from getpass import getpass
from pathlib import Path
from werkzeug.security import generate_password_hash

if __name__=='__main__':
    password=getpass('New password (minimum 16 characters): ')
    if len(password)<16 or password!=getpass('Repeat: '):
        raise SystemExit('Too short or not identical.')
    path=Path(__file__).parent/'instance'/'admin.hash'
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(generate_password_hash(password),encoding='ascii')
    tmp.chmod(0o600)
    tmp.replace(path)
    print('Local password updated.')
