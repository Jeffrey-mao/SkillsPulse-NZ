"""Per-user OS-backed process leases. Never kill a PID or trust stale lock-file contents."""
from __future__ import annotations
import hashlib,os
from pathlib import Path

class LeaseBusy(RuntimeError):pass

def normalized_path(path):return os.path.normcase(str(Path(path).resolve()))
def fingerprint(path):return hashlib.sha256(normalized_path(path).encode('utf-8')).hexdigest()[:32]
def state_base():
    override=os.environ.get('SKILLSPULSE_STATE_DIR')
    if override:base=Path(override)
    elif os.name=='nt':base=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'AppData/Local')))/'SkillsPulseNZ'
    else:base=Path(os.environ.get('XDG_STATE_HOME',str(Path.home()/'.local/state')))/'skillspulse-nz'
    base.mkdir(parents=True,exist_ok=True,mode=0o700)
    return base

def db_lease_path(db):return state_base()/('db-'+fingerprint(db)+'.lock')

class FileLease:
    def __init__(self,path):self.path=Path(path);self.fd=None
    def acquire(self):
        if self.fd is not None:raise RuntimeError('lease already acquired')
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.path.is_symlink():raise ValueError('lease path must not be a symlink')
        fd=os.open(self.path,os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
        try:
            if os.fstat(fd).st_size==0:os.write(fd,b'0')
            os.lseek(fd,0,os.SEEK_SET)
            if os.name=='nt':
                import msvcrt
                try:msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
                except OSError as e:raise LeaseBusy('another SkillsPulse process owns the lease') from e
            else:
                import fcntl
                try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError as e:raise LeaseBusy('another SkillsPulse process owns the lease') from e
            self.fd=fd;return self
        except Exception:os.close(fd);raise
    def release(self):
        if self.fd is None:return
        fd=self.fd;self.fd=None
        try:
            if os.name=='nt':
                import msvcrt
                os.lseek(fd,0,os.SEEK_SET);msvcrt.locking(fd,msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(fd,fcntl.LOCK_UN)
        finally:os.close(fd)
    def __enter__(self):return self.acquire()
    def __exit__(self,*args):self.release()
