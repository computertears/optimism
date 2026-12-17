"""Run from a private scheduled job. The output contains confidential data."""
import os,sqlite3,sys,subprocess
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlparse,unquote,parse_qs
def backup(folder):
    folder=Path(folder)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    label=datetime.now(timezone.utc).strftime('study-%Y%m%d-%H%M%S-%f')
    url=os.getenv('DATABASE_URL')
    if not url and os.getenv('STUDY_MODE')=='live':raise RuntimeError('DATABASE_URL')
    suffix='.dump' if url else '.sqlite'
    out=folder/(label+suffix)
    temp=folder/(label+'.part')
    if url:
        u=urlparse(url)
        e=os.environ.copy()
        e.update(PGHOST=u.hostname or '',PGPORT=str(u.port or 5432),PGDATABASE=unquote(u.path[1:]),PGUSER=unquote(u.username or ''),PGPASSWORD=unquote(u.password or ''),PGSSLMODE=parse_qs(u.query).get('sslmode',[e.get('PGSSLMODE','require')])[0])
        subprocess.run(['pg_dump','--no-password','-Fc','-f',str(temp)],env=e,check=True)
        subprocess.run(['pg_restore','-l',str(temp)],stdout=subprocess.DEVNULL,check=True)
    else:
        db=Path(os.environ.get('STUDY_DB',Path(__file__).with_name('demo.sqlite'))).resolve()
        src=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
        dst=sqlite3.connect(temp)
        src.backup(dst)
        if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('integrity')
        src.close()
        dst.close()
    temp.chmod(0o600)
    temp.rename(out)
    print(out)
if __name__=='__main__':backup(sys.argv[1])
