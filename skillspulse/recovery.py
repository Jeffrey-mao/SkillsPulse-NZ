"""Reviewed local-only combined recovery; never merges or replaces existing state."""
from __future__ import annotations
import hashlib,html,hmac,os,secrets,tempfile
from contextlib import contextmanager
from pathlib import Path
from .evidence import canonical
from .insights import strict_json
from .leases import FileLease,LeaseBusy
from .query_cache import snapshot_signature,SnapshotChanged
from .workspace import sha,HASH,WorkspaceConflict,WorkspaceUnavailable
from .workspace_catalog import MAX_CATALOG,validate_catalog,CATALOG_FORMAT,CATALOG_VERSION
from .watch import MAX_BYTES,document,evaluate,FORMAT as WATCH_FORMAT,VERSION as WATCH_VERSION

FORMAT='skillspulse-combined-local-backup';VERSION=1
MAX_RECOVERY=MAX_CATALOG+MAX_BYTES+8192

def hash_bytes(body):return hashlib.sha256(body).hexdigest()
def target_id(path):
    # Bind transaction identity to the lexical destination, even if a conflicting
    # symlink appears after a crash. The actual target is checked separately.
    return hash_bytes(os.path.normcase(os.path.abspath(path)).encode('utf-8'))[:32]
def exists(path):return path.exists() or path.is_symlink()
def digest_ok(v):return isinstance(v,str) and bool(HASH.fullmatch(v))
def sync_dir(path):
    if os.name!='nt':
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
        try:os.fsync(fd)
        finally:os.close(fd)

def durable_write(path,body):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if path.is_symlink():raise WorkspaceUnavailable('unsafe recovery path')
    fd,tmp=tempfile.mkstemp(prefix='.skillspulse-recovery-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:out.write(body);out.flush();os.fsync(out.fileno())
        os.replace(tmp,path);sync_dir(path.parent)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def payload(boards,rules):
    return {'format':FORMAT,'version':VERSION,'workspaces':{'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'active_id':boards['active_id'],'boards':boards['boards']},'watches':rules['rules']}
def envelope(body):return {'payload':body,'backup_digest':sha(body)}

def validate_backup(obj):
    if not isinstance(obj,dict) or set(obj)!={'payload','backup_digest'} or not digest_ok(obj['backup_digest']):raise ValueError('invalid combined backup')
    p=obj['payload']
    if not isinstance(p,dict) or set(p)!={'format','version','workspaces','watches'} or p['format']!=FORMAT or type(p['version']) is not int or p['version']!=VERSION:raise ValueError('invalid backup format')
    if not hmac.compare_digest(sha(p),obj['backup_digest']):raise WorkspaceConflict('backup checksum mismatch')
    validate_catalog(p['workspaces'],True);document({'format':WATCH_FORMAT,'version':WATCH_VERSION,'revision':0,'rules':p['watches']})
    return p

class Recovery:
    def __init__(self,workspace,watches,changed=lambda:False):
        self.workspace=workspace;self.watches=watches;self.db=workspace.db;self.changed=changed
        self.csrf=secrets.token_urlsafe(32);self._pending=None
        self.targets=(workspace.path,watches.path)
        if len({p.resolve() for p in (*self.targets,workspace.legacy_path)})!=3:raise ValueError('recovery paths must be independent')
        self.journal=workspace.path.parent/('.skillspulse-recovery-'+target_id(workspace.path)+'-'+target_id(watches.path)+'.json')
        self.workspace.recovery_guard=self.guard;self.watches.recovery_guard=self.guard
    def guard(self):
        if exists(self.journal):raise WorkspaceUnavailable('interrupted recovery pending; restart to roll back safely')
    @contextmanager
    def locked(self):
        # Watch create already acquires watch before board. Same order prevents lock inversion.
        try:
            with self.watches.lock,self.workspace._lock,FileLease(self.watches.path.with_suffix('.lock')),FileLease(self.workspace.path.with_suffix('.lock')),FileLease(self.workspace.legacy_path.with_suffix('.lock')):
                yield
        except (OSError,LeaseBusy) as e:raise WorkspaceUnavailable('recovery files busy or unavailable') from e
    def _journal_body(self,values):
        return {'format':'skillspulse-empty-target-rollback','version':1,'targets':[{'id':target_id(p),'sha256':hash_bytes(v)} for p,v in zip(self.targets,values)]}
    def rollback_pending(self):
        """Roll back only exact transaction-created bytes, never delete unrelated user files."""
        if not exists(self.journal):return
        try:
            if self.journal.is_symlink() or not self.journal.is_file() or self.journal.stat().st_size>4096:raise ValueError('journal unavailable')
            record=strict_json(self.journal.read_bytes())
            if not isinstance(record,dict) or set(record)!={'format','version','targets'} or record['format']!='skillspulse-empty-target-rollback' or type(record['version']) is not int or record['version']!=1 or not isinstance(record['targets'],list) or len(record['targets'])!=2:raise ValueError('invalid recovery journal')
            for path,entry in zip(self.targets,record['targets']):
                if not isinstance(entry,dict) or set(entry)!={'id','sha256'} or entry['id']!=target_id(path) or not digest_ok(entry['sha256']):raise ValueError('invalid recovery target')
                if exists(path) and (path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_RECOVERY or not hmac.compare_digest(hash_bytes(path.read_bytes()),entry['sha256'])):raise ValueError('unexpected target bytes')
            for path in self.targets:
                if exists(path):path.unlink();sync_dir(path.parent)
            self.journal.unlink();sync_dir(self.journal.parent)
        except (OSError,ValueError,UnicodeError) as e:raise WorkspaceUnavailable('interrupted recovery could not be safely rolled back; preserve files') from e
    def startup(self):
        # No actual restore at startup: only remove a provably incomplete empty-target transaction.
        if exists(self.journal):
            with self.locked():self.rollback_pending()
    def _snapshot(self):
        self.guard()
        if self.changed():raise SnapshotChanged('source changed')
        boards,legacy=self.workspace._load();rules=self.watches._load()
        p=payload(boards,rules)
        status={'workspace_revision':boards['revision'],'watch_revision':rules['revision'],'workspace_count':len(boards['boards']),'item_count':sum(len(b['items']) for b in boards['boards']),'watch_count':len(rules['rules']),'empty_target':not any(exists(x) for x in (*self.targets,self.workspace.legacy_path)),'migration_required':legacy is not None}
        epoch=snapshot_signature(self.db)
        if self.changed():raise SnapshotChanged('source changed')
        receipt=sha({'status':status,'backup_digest':sha(p),'source_epoch':list(epoch)})
        return status|{'display_digest':receipt,'csrf':self.csrf},p,boards,rules
    def view(self):
        with self.locked():return self._snapshot()[0]
    def _exact(self,status,receipt):
        if not digest_ok(receipt) or not hmac.compare_digest(receipt,status['display_digest']):raise WorkspaceConflict('combined local state changed; review again')
    def _verify(self,p):
        verified={}
        for b in p['workspaces']['boards']:
            for item in b['items']:
                if not self.workspace._verify(item)['verified']:raise WorkspaceConflict('backup workspace evidence cannot be reverified')
                verified[item['id']]=item['digest']
        orphan=0
        for rule in p['watches']:
            e=evaluate(self.db,rule)
            point=e['baseline']
            if point is None or point['value'] is None or not hmac.compare_digest(point['evidence_sha256'],rule['baseline_digest']):raise WorkspaceConflict('backup watch baseline cannot be reverified')
            # A watch survives deletion of its originating board/item by existing design; make that explicit.
            key=sha(rule['ref'])[:32]
            if key in verified and verified[key]!=rule['baseline_digest']:raise WorkspaceConflict('watch and workspace evidence disagree')
            if key not in verified:orphan+=1
        if self.changed():raise SnapshotChanged('source changed during recovery review')
        return {'workspace_count':len(p['workspaces']['boards']),'item_count':sum(len(b['items']) for b in p['workspaces']['boards']),'watch_count':len(p['watches']),'orphan_watch_count':orphan}
    def _review(self,body,status):
        self._exact(status,body['display_digest'])
        if not status['empty_target']:raise WorkspaceConflict('restore requires a pristine destination; existing files preserved')
        raw=body['backup_text']
        if not isinstance(raw,str) or len(raw.encode('utf-8'))>MAX_RECOVERY:raise ValueError('combined backup size invalid')
        obj=strict_json(raw);p=validate_backup(obj);counts=self._verify(p)
        return p,counts|{'backup_digest':obj['backup_digest'],'display_digest':status['display_digest'],'empty_target':True}
    def mutate(self,body):
        if not isinstance(body,dict) or body.get('action') not in ('preview','commit','cancel'):raise ValueError('invalid recovery action')
        action=body['action'];required={'action','display_digest','preview_digest'} if action=='cancel' else {'action','backup_text','display_digest'}|({'preview_digest'} if action=='commit' else set())
        if set(body)!=required:raise ValueError('invalid recovery fields')
        with self.locked():
            status,_,_,_=self._snapshot()
            if action=='cancel':
                self._exact(status,body['display_digest'])
                if self._pending is None or not digest_ok(body['preview_digest']) or not hmac.compare_digest(self._pending['preview_digest'],body['preview_digest']):raise WorkspaceConflict('review is no longer pending')
                self._pending=None
                return {'cancelled':True}
            p,review=self._review(body,status)
            if action=='preview':
                self._pending=review|{'preview_digest':secrets.token_hex(32)}
                return dict(self._pending)
            pending=self._pending
            if pending is None or not digest_ok(body['preview_digest']) or not hmac.compare_digest(body['preview_digest'],pending['preview_digest']) or any(pending[k]!=review[k] for k in ('backup_digest','display_digest')):raise WorkspaceConflict('missing exact reviewed preview')
            self._pending=None
            catalog=p['workspaces']|{'revision':1,'migration':None};rules={'format':WATCH_FORMAT,'version':WATCH_VERSION,'revision':1,'rules':p['watches']}
            values=(canonical(validate_catalog(catalog)),canonical(document(rules)))
            if len(values[0])>MAX_CATALOG or len(values[1])>MAX_BYTES:raise WorkspaceConflict('restored data exceeds capacity')
            # Journal is durable before first write. The only valid rollback is to absent files.
            # Existing legacy state and even previously emptied named state are never overwritten.
            if any(exists(x) for x in (*self.targets,self.workspace.legacy_path,self.journal)):raise WorkspaceConflict('destination changed')
            durable_write(self.journal,canonical(self._journal_body(values)))
            try:
                for path,value in zip(self.targets,values):
                    if self.changed():raise SnapshotChanged('source changed before recovery commit')
                    if exists(path):raise WorkspaceConflict('destination changed')
                    durable_write(path,value)
                if self.changed():raise SnapshotChanged('source changed during recovery commit')
                self.journal.unlink();sync_dir(self.journal.parent)
            except BaseException:
                # Also runs for normal injected or OS failure. Abrupt power/process failure is handled at next startup.
                self.rollback_pending();raise
            return self._snapshot()[0]|{'restored':True,'backup_digest':review['backup_digest']}
    def export(self,fmt,receipt):
        with self.locked():
            status,p,boards,rules=self._snapshot();self._exact(status,receipt)
            if fmt=='json':return canonical(envelope(p))
            if fmt!='html':raise ValueError('unknown combined export')
            return self._html(status,boards,rules)
    def _html(self,status,boards,rules):
        h=lambda v:html.escape(str(v),quote=True)
        parts=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>SkillsPulse NZ combined decision brief</title><style>body{font:15px/1.5 system-ui,sans-serif;color:#15372d;max-width:900px;margin:24px auto;padding:20px}h1,h2{color:#104f3e}article{border-top:1px solid #a4cabb;padding:12px 0;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:7px;border-bottom:1px solid #d4e1db}h2{break-after:avoid}tr{break-inside:avoid}@page{size:A4;margin:15mm}@media print{body{margin:0;padding:0;font-size:11pt}thead{display:table-header-group}}</style></head><body><h1>Combined decision brief · 综合决策报告</h1><p>All saved workspaces and local threshold watches. No forecast, live feed or background notification. Missing is not zero. Historical source revisions remain pinned.</p>',f'<p>Workspace revision {status["workspace_revision"]} · Watch revision {status["watch_revision"]}</p><p>Display SHA-256: {h(status["display_digest"])}</p>']
        for b in boards['boards']:
            rows=[self.workspace._verify(i) for i in b['items']]
            # Reuse existing hardened local report, preserving provenance and unresolved labels.
            report=self.workspace._html(b,rows,boards['revision']).decode()
            section=report.split('<main>',1)[1].split('</main>',1)[0]
            parts.extend([f'<section><h2>Workspace: {h(b["name"])}</h2>',f'<p>{len(rows)} saved evidence items</p>',section,'</section>'])
        parts.append('<section><h2>Threshold watches · 阈值关注</h2>')
        if not rules['rules']:parts.append('<p>No saved watches.</p>')
        for rule in rules['rules']:
            e=evaluate(self.db,rule)
            parts.append(f'<article><h3>{h(rule["id"])}</h3><p>{h(rule["operator"])} {h(rule["threshold"])} · {h(e["state"])}</p><p>Baseline reference SHA-256: {h(rule["baseline_digest"])}</p>')
            for key in ('baseline','latest'):
                point=e[key]
                if not point:parts.append(f'<p>{h(key)}: unavailable</p>');continue
                parts.append(f'<h4>{h(key)}: {h(point["label"])} · {h(point["period"])} · {h(point["value"] if point["value"] is not None else "Unavailable")} {h(point["unit"])} · {h(point["status"])}</h4>')
                for label,field in [('Metric','metric'),('Adjustment','adjustment'),('Release','release'),('Published','published'),('Official source','source_title'),('Source URL','source_url'),('Licence','licence_url'),('Attribution','attribution'),('Source SHA-256','source_sha256'),('Evidence SHA-256','evidence_sha256'),('Warning','warning_en'),('注意','warning_zh')]:parts.append(f'<p>{h(label)}: {h(point[field])}</p>')
            parts.append('</article>')
        parts.append('</section><footer>Use browser Print to save a PDF. Threshold crossing compares only baseline and latest reviewed observations, not intervening periods or a forecast.</footer></body></html>')
        if self.changed():raise SnapshotChanged('source changed during combined report')
        return ''.join(parts).encode('utf-8')
