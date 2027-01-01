using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("SkillsPulse NZ")]
[assembly: AssemblyDescription("Local evidence-based New Zealand labour market explorer")]
[assembly: AssemblyCompany("SkillsPulse NZ")]
[assembly: AssemblyProduct("SkillsPulse NZ")]
[assembly: AssemblyVersion("0.18.0.0")]
[assembly: AssemblyFileVersion("0.18.0.0")]

internal static class Launcher {
    // No shell execution or arbitrary input: only the packaged Python executable and known operations.
    [STAThread]
    private static int Main(string[] args) {
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string python = Path.Combine(root, "runtime", "pythonw.exe");
            string app = Path.Combine(root, "app");
            if (!File.Exists(python) || !Directory.Exists(Path.Combine(app, "skillspulse")) || !File.Exists(Path.Combine(app,"data","skillspulse.sqlite3")))
                throw new InvalidOperationException("程序文件不完整。请完整解压文件夹。\r\nExtract the entire portable folder, not just the EXE.");
#if MAINTENANCE
            string operation = "maintenance";
#elif STOPPER
            string operation = "stop";
#elif AI
            string operation = "start";
#else
            string operation = "start";
#endif
            bool silent = false;
            foreach (string arg in args) {
                if (arg == "--no-browser") silent = true;
#if !STOPPER && !AI && !MAINTENANCE
                else if (arg == "--status") operation = "status";
#endif
                else throw new InvalidOperationException("Unsupported launcher argument.");
            }
            #if MAINTENANCE
            string command = "-B -m skillspulse.maintenance" + (silent ? " --no-browser" : "");
#else
            string command = "-B -m skillspulse.desktop " + operation + (silent ? " --no-browser" : "");
#endif
#if AI
            command += " --ai --runtime " + Quote(Path.Combine(root,"models","llama","llama-server.exe")) + " --weights " + Quote(Path.Combine(root,"models","qwen2.5-0.5b-instruct-q4_k_m.gguf"));
#endif
            ProcessStartInfo info = new ProcessStartInfo();
            info.FileName = python;
            info.Arguments = command;
            info.WorkingDirectory = app;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            Process child = Process.Start(info);
            if (child == null) throw new InvalidOperationException("Local runtime could not start.");
            child.Dispose();
            return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message, "SkillsPulse NZ", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
    private static string Quote(string path) {
        // A Windows filename cannot contain a quotation mark. Expected paths are full filenames, no trailing slash.
        if (path.IndexOf('"') >= 0) throw new InvalidOperationException("Invalid path.");
        return "\"" + path + "\"";
    }
}
