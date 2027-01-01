"""Bounded startup checks and public-safe repair guidance for local portable entry."""
from pathlib import Path

MAIN_ASSETS=('index.html','app.js','style.css','workspace.js','freshness.js','watch.js','preferences.js','recovery.js','analyst.js','guided.js','navigation.js','coverage.js','occupation.js','occupation-context.js')
MAINTENANCE_ASSETS=('maintenance.html','maintenance.css','maintenance.js')
MESSAGES={
 'state_unavailable':'无法访问本机状态目录。请保留现有文件，检查当前用户的写入权限或指定的状态目录。 / Local state directory unavailable. Preserve existing files; check writable user state directory or configured SKILLSPULSE_STATE_DIR.',
 'ui_incomplete':'应用界面文件缺失或无法读取。请保留旧版及学习记录，从完整已验证压缩包重新解压到新文件夹。 / Application interface files are missing or unreadable. Preserve existing files and extract a complete verified package into a new folder.',
 'data_missing':'主要统计数据库文件缺失。请保留原版，重新解压完整已验证包，或使用已审核备份恢复。 / Main statistical database missing. Preserve the existing installation and extract a complete verified package or restore a reviewed backup.',
 'data_invalid':'主要统计数据库损坏、空白或校验失败。未启动服务；请保留原文件，使用完整已验证包或已审核备份恢复。 / Main statistical database corrupt, empty or unverified. No service started; preserve the original and use a complete verified package or reviewed backup.',
 'instance_busy':'当前实例仍在启动或无法验证。请稍后重试状态或安全停止；不要结束其他进程。 / Instance starting or unverified. Retry status or authenticated Stop; no unrelated process was terminated.',
 'listener_unverified':'无法验证本机服务身份。请稍后重试，勿结束其他进程。 / Local listener identity could not be verified. Retry without terminating unrelated processes.',
 'listener_unavailable':'无法建立本机服务监听。请检查本机资源并重试。 / Local listener unavailable. Check available local resources and retry.',
 'stop_unverified':'无法验证运行中的实例，未结束任何进程。请保留文件并重试状态。 / Running instance could not be verified. No process was killed; preserve files and retry status.',
 'browser_unavailable':'无法打开维护浏览器。维护服务已安全关闭，未更改数据；请启动可用的默认浏览器后重试。 / Maintenance browser could not open. The maintenance service was safely closed without data changes; retry with a working default browser.',
 'operation_failed':'本机操作失败。请保留原文件，检查完整解压和用户权限后重试。 / Local operation failed. Preserve existing files, check complete extraction and user permissions, then retry.',
}
class StartupFailure(RuntimeError):
 def __init__(self,code):
  self.code=code if code in MESSAGES else 'operation_failed'
  super().__init__(MESSAGES[self.code])

def require_assets(directory,names):
 """Read one byte from each fixed required UI asset. No writes and no arbitrary paths."""
 for name in names:
  try:
   p=Path(directory)/name
   if not p.is_file():raise OSError('missing asset')
   with p.open('rb') as f:
    if not f.read(1):raise OSError('empty asset')
  except OSError as exc:raise StartupFailure('ui_incomplete') from exc
