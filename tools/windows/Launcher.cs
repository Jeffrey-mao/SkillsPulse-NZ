using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;
using System.Security.Cryptography;

[assembly: AssemblyTitle("SkillsPulse NZ")]
[assembly: AssemblyDescription("Local evidence-based New Zealand labour market explorer")]
[assembly: AssemblyCompany("SkillsPulse NZ")]
[assembly: AssemblyProduct("SkillsPulse NZ")]
[assembly: AssemblyVersion("0.23.0.0")]
[assembly: AssemblyFileVersion("0.23.0.0")]

internal static class Launcher {
    // Pinned publisher Python 3.14.11 embedded x64 ZIP SHA256:
    // 52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964.
    // The only modified member is python314._pth (isolated relative paths; no site packages).
    private static readonly string[,] RuntimeChecks = new string[,] {
        {"python.exe","fc50e7da042c5afdf66de615ddeb8aeea12bbfe098edd81b82340dbd9d8d0da6"},
        {"pythonw.exe","ded23cc34eed29089e009f385faa0e94eb85d3a46d19a909a48679807cf0b73f"},
        {"python314.dll","b197419fe856549a3615d2040de386aca089b8c4a76905079dd2fed2bad528b4"},
        {"python3.dll","8077ff03aeee45e0c74e27be7444d5daab05912072446cd6a574fc7b95d81243"},
        {"vcruntime140.dll","d1f4225df2cd877dbf130d5668a021dce3f94118455ff5ec952061c30afc9ce7"},
        {"vcruntime140_1.dll","a7146c08f89fe5b04541ab507cdb59ff7b44534d4ba3c668a426c6450a03434e"},
        {"LICENSE.txt","935cf13e19f8c31b497d20b05d73623431a226b230c3599bc30fa3348979bc68"},
        {"pyexpat.pyd","9f8236e40300835922004375e1994400903d706021c67d0630822d02641542a2"},
        {"select.pyd","aa93f8e8ba90cddf92d27e5462794f4ee36e0b30b112167267492c08cb49d9af"},
        {"unicodedata.pyd","c7c354a1543d76580816ecac6b078b282ab3146c7370ea8d58b274098b33a761"},
        {"winsound.pyd","64742b2f1dd0d1fb1451ba291d20efd11a2ea66b86f1685e7d2bc630fdc76066"},
        {"_asyncio.pyd","e0769db6f2f5aa2cdad8d2e92cfa98cbd9b69699f6b523f5073c736c73663be7"},
        {"_bz2.pyd","6a85fcb38e8085ea0d11c43b2507bdbb2b493ce869b6ce0cddb1c027790b8e62"},
        {"_ctypes.pyd","3e934dd40386d47440609a03dc5c6562b237641a3b88ed14ea7fde38148f62e6"},
        {"_decimal.pyd","f1afa71cd986fa8c2fa0baf9c06d9c2aa706c441c0b15bc7916d9be37d3646d3"},
        {"_elementtree.pyd","1de03f0426c753ff3f67ab2ceba79b0c26f5570e3cf9c9c3065b66ff9539552f"},
        {"_hashlib.pyd","d6c1a2850a0c82244213342c4a033428a2ce81c77c295635b6f244d95671e5b3"},
        {"_lzma.pyd","805b2ed6207e859d848aa5e2e5cf555aefdbebef4a4b914738b2d881abbba078"},
        {"_multiprocessing.pyd","fc2e984d22fdd1f988046a539b5b96fb633d007a60b9192e487b472aa6e846bb"},
        {"_overlapped.pyd","e6b106707d0745fa860d29371483ce97122af3fe4d3a88234e640c1c5a3132ab"},
        {"_queue.pyd","e2771e7aaa765480b4be7cff81d96c8ce743c11006b89ade05f2f7036065db5c"},
        {"_remote_debugging.pyd","acaa1edd7c324873735e456bebb05d7933acebb0d3414f5c7546e26e3d58acb5"},
        {"_socket.pyd","6a0c05b2d54cf20ebe5acc0975cd485af88a681f88b83acaa8006b1e12794589"},
        {"_sqlite3.pyd","4d2afe883ed1903443dcf84d2284c101ab43d11f66ffb834e06450035a0585ad"},
        {"_ssl.pyd","0c60e5bed939f140a2e121cbb06fe4ee2e5cd02ae1e0ade26ea644059f9326ce"},
        {"_uuid.pyd","6b9cbe06acffb155224e5f5c0dd02cc1761784ecbe3dcbd2cd1fb9bb95875352"},
        {"_wmi.pyd","6a9bd388eac7bca294c2f4518fd818e1c99977d2969f7a62e564a78b04525b2f"},
        {"_zoneinfo.pyd","c34e122879b42f3b6aa3bce31b2b22241379d746e72372bc874aba3dd5d78353"},
        {"_zstd.pyd","4350b3d141131c0359e431a293f5b313ba7bad0374425d1a53e0bc34b2b22e31"},
        {"libcrypto-3.dll","2e9c9fc7863e9eeb8bc5a75b6e149425fe89e55bd6215928daeedba495baa01a"},
        {"libffi-8.dll","eff52743773eb550fcc6ce3efc37c85724502233b6b002a35496d828bd7b280a"},
        {"libssl-3.dll","bb341d208efc9bd568ee39200c7fe590057a4ffc08f1553978e11cd740e0caa9"},
        {"libtommath.dll","ae752c3ee3c36c5d9c299c45fca44ab1250130d6aa7908f9544a6d735c05270f"},
        {"sqlite3.dll","c39b0d6e555064a36fe84a1584c770fd06aca67b754bf37747a20b2df26f602e"},
        {"python314.zip","d0290f279047beb72b5fa10df41d20c7ea375bf0028bdd19454def713f9a2fd9"},
        {"python314._pth","d0ae2d2a581113a63ce4f442120c592019beeaf3fa4e7bf9b36f1c97d235ee40"},
        {"python.cat","ef1abe6d66712ee12ea47a39758fe0a788cb1ce5219a35efa843f593e6fb1d57"},
    };
    private static readonly string[] AppChecks = new string[] {
        "__init__.py",
        "census_occupation.py",
        "compare.py",
        "db.py",
        "decision_brief.py",
        "desktop.py",
        "discovery.py",
        "evidence.py",
        "freshness.py",
        "import_data.py",
        "insights.py",
        "leases.py",
        "lms.py",
        "local_ai.py",
        "maintenance.py",
        "occupation_context.py",
        "occupation_service.py",
        "overview.py",
        "preferences.py",
        "quality.py",
        "query_cache.py",
        "questions.py",
        "recovery.py",
        "refresh.py",
        "review.py",
        "server.py",
        "startup.py",
        "watch.py",
        "workspace.py",
        "workspace_catalog.py",
    };
    private sealed class LauncherFailure : Exception { public LauncherFailure(string message) : base(message) {} }
    private static void VerifyRuntime(string root) {
        string runtime = Path.Combine(root,"runtime");
        for (int i = 0; i < RuntimeChecks.GetLength(0); i++) {
            string file = Path.Combine(runtime,RuntimeChecks[i,0]);
            if (!File.Exists(file))
                throw new LauncherFailure("[runtime_incomplete] Python 运行库文件缺失。请完整解压已验证安装包到新目录。\r\nRuntime file is missing. Extract the complete verified package into a new folder.");
            string digest;
            try {
                using (SHA256 sha = SHA256.Create())
                using (FileStream stream = File.OpenRead(file))
                    digest = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
            } catch (Exception) {
                throw new LauncherFailure("[runtime_unreadable] 无法读取 Python 运行库。检查文件权限。\r\nCannot read the bundled runtime. Check file permissions.");
            }
            if (digest != RuntimeChecks[i,1])
                throw new LauncherFailure("[runtime_invalid] Python 运行库校验失败。请保留旧版，重新解压完整已验证安装包。\r\nBundled runtime failed verification. Preserve the old installation and extract a complete verified package.");
        }
    }
    // No shell execution or arbitrary input: only the packaged Python executable and known operations.
    [STAThread]
    private static int Main(string[] args) {
        bool silent = Array.IndexOf(args, "--no-browser") >= 0;
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string python = Path.Combine(root, "runtime", "pythonw.exe");
            string app = Path.Combine(root, "app");
#if MAINTENANCE
            string operation = "maintenance";
#elif STOPPER
            string operation = "stop";
#elif AI
            string operation = "start";
#else
            string operation = "start";
#endif
            foreach (string arg in args) {
                if (arg == "--no-browser") silent = true;
#if !STOPPER && !AI && !MAINTENANCE
                else if (arg == "--status") operation = "status";
#endif
                else throw new LauncherFailure("Unsupported launcher argument.");
            }
            VerifyRuntime(root);
            foreach (string name in AppChecks) {
                string path = Path.Combine(app,"skillspulse",name);
                if (!File.Exists(path) || (name != "__init__.py" && new FileInfo(path).Length == 0))
                    throw new LauncherFailure("[app_incomplete] 应用文件缺失，请完整解压。\r\nApplication files missing. Extract the entire verified package.");
            }
            // Stop/status must remain available if the database or UI assets are lost after startup.
            if (operation != "stop" && operation != "status" && !File.Exists(Path.Combine(app,"data","skillspulse.sqlite3")))
                throw new LauncherFailure("[data_missing] 统计数据库缺失，请保留旧版并重新解压完整包。\r\nMain database missing. Preserve the old installation and extract the complete package.");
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
            if (child == null) throw new LauncherFailure("Local runtime could not start.");
            using (child) {
                if (silent && (operation == "stop" || operation == "status"))
                    return child.WaitForExit(35000) ? child.ExitCode : 1;
                // Start stays asynchronous; an early child error can be propagated.
                return child.WaitForExit(250) ? child.ExitCode : 0;
            }
        } catch (LauncherFailure e) {
            string message = e.Message.StartsWith("[") ? e.Message : "[launcher_failed] Unable to start the local application. Extract the complete verified package.";
            if (!silent) MessageBox.Show(message, "SkillsPulse NZ", MessageBoxButtons.OK, MessageBoxIcon.Error);
            else Console.Error.WriteLine(message);
            return 1;
        } catch (Exception) {
            const string message = "[launcher_failed] 本机启动失败，请检查完整安装包和文件权限。 / Local launch failed. Check the complete verified package and file permissions.";
            if (!silent) MessageBox.Show(message, "SkillsPulse NZ", MessageBoxButtons.OK, MessageBoxIcon.Error);
            else Console.Error.WriteLine(message);
            return 1;
        }
    }
    private static string Quote(string path) {
        // A Windows filename cannot contain a quotation mark. Expected paths are full filenames, no trailing slash.
        if (path.IndexOf('"') >= 0) throw new LauncherFailure("Invalid path.");
        return "\"" + path + "\"";
    }
}
