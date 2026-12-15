using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace DouyinAutopilotInspector
{
    internal static class Program
    {
        private static string ResolvePythonExe(string projectRoot)
        {
            string fromEnv = (Environment.GetEnvironmentVariable("DOUYIN_AUTOPILOT_PYTHON") ?? "").Trim();
            if (!string.IsNullOrEmpty(fromEnv) && File.Exists(fromEnv))
            {
                return fromEnv;
            }
            string userProfile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            string[] candidates = new string[]
            {
                Path.Combine(projectRoot, ".venv", "Scripts", "python.exe"),
                Path.Combine(userProfile, ".gemini", "config", "skills", "computer-use", ".venv", "Scripts", "python.exe"),
            };
            foreach (string cand in candidates)
            {
                if (!string.IsNullOrEmpty(cand) && File.Exists(cand))
                {
                    return cand;
                }
            }
            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
            foreach (string dir in pathEnv.Split(';'))
            {
                string trimmed = (dir ?? "").Trim();
                if (string.IsNullOrEmpty(trimmed)) continue;
                try
                {
                    string py = Path.Combine(trimmed, "python.exe");
                    if (File.Exists(py) && !py.ToLowerInvariant().Contains("\\windowsapps\\"))
                    {
                        return py;
                    }
                }
                catch { }
            }
            return "python.exe";
        }

        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();

            bool verifyLaunch = false;
            bool detach = false;
            string selectRunId = null;
            if (args != null)
            {
                for (int i = 0; i < args.Length; i++)
                {
                    string rawArg = (args[i] ?? "").Trim();
                    string a = rawArg.ToLowerInvariant();
                    if (a == "--verify-launch") verifyLaunch = true;
                    if (a == "--detach") detach = true;
                    if (a == "--select-run" && i + 1 < args.Length)
                    {
                        selectRunId = (args[i + 1] ?? "").Trim();
                        i++;
                    }
                    else if (a.StartsWith("--select-run="))
                    {
                        selectRunId = rawArg.Substring("--select-run=".Length).Trim();
                    }
                }
            }

            string projectRoot = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            string pythonExe = ResolvePythonExe(projectRoot);
            string desktopAppDir = Path.Combine(projectRoot, "desktop_app");
            string serverScript = Path.Combine(desktopAppDir, "server.py");
            string stateFile = Path.Combine(desktopAppDir, verifyLaunch ? ".verify_server.json" : ".server.json");
            string appProfileDir = Path.Combine(desktopAppDir, ".app_profile");

            if (!File.Exists(pythonExe))
            {
                return Fail(verifyLaunch, "未找到可用的 Python 3 运行时，请先创建 .venv 或设置 DOUYIN_AUTOPILOT_PYTHON：\r\n" + pythonExe);
            }
            if (!File.Exists(serverScript))
            {
                return Fail(verifyLaunch, "未找到桌面检查台后端脚本：\r\n" + serverScript);
            }

            string serverUrl = null;
            Process startedServer = null;

            // 普通模式优先复用已在运行的单实例服务
            if (!verifyLaunch)
            {
                string existingUrl = TryReadHealthyUrl(stateFile);
                if (!string.IsNullOrEmpty(existingUrl))
                {
                    serverUrl = existingUrl;
                }
            }

            if (string.IsNullOrEmpty(serverUrl))
            {
                try
                {
                    if (File.Exists(stateFile))
                    {
                        try { File.Delete(stateFile); } catch { }
                    }

                    ProcessStartInfo psi = new ProcessStartInfo();
                    psi.FileName = pythonExe;
                    psi.Arguments = string.Format(
                        "\"{0}\" --host 127.0.0.1 --port 0 --state-file \"{1}\"{2}",
                        serverScript,
                        stateFile,
                        verifyLaunch ? " --no-autoshutdown" : ""
                    );
                    psi.WorkingDirectory = projectRoot;
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                    psi.WindowStyle = ProcessWindowStyle.Hidden;

                    startedServer = Process.Start(psi);
                }
                catch (Exception ex)
                {
                    return Fail(verifyLaunch, "启动本地检查服务失败：\r\n" + ex.Message);
                }

                // 最多等待 10 秒直到本地服务写出状态文件且 /api/health 返回 200
                Stopwatch sw = Stopwatch.StartNew();
                while (sw.ElapsedMilliseconds < 10000)
                {
                    if (startedServer != null && startedServer.HasExited)
                    {
                        return Fail(verifyLaunch, "本地检查服务异常提前退出（exit=" + startedServer.ExitCode + "）。");
                    }
                    string candidate = TryReadHealthyUrl(stateFile);
                    if (!string.IsNullOrEmpty(candidate))
                    {
                        serverUrl = candidate;
                        break;
                    }
                    Thread.Sleep(150);
                }

                if (string.IsNullOrEmpty(serverUrl))
                {
                    StopProcessQuietly(startedServer);
                    return Fail(verifyLaunch, "等待本地检查服务就绪超时（10 秒）。");
                }
            }

            // 自动化验收模式：验证后端健康启动后立即优雅关闭并退出 0
            if (verifyLaunch)
            {
                TryPostShutdown(serverUrl);
                Thread.Sleep(250);
                StopProcessQuietly(startedServer);
                try { if (File.Exists(stateFile)) File.Delete(stateFile); } catch { }
                return 0;
            }

            string browserExe = FindBrowserExe();
            if (string.IsNullOrEmpty(browserExe))
            {
                if (startedServer != null) StopProcessQuietly(startedServer);
                return Fail(false, "未检测到 Microsoft Edge 或 Google Chrome，无法打开独立桌面应用窗口。");
            }

            try
            {
                string launchUrl = serverUrl;
                if (!string.IsNullOrEmpty(selectRunId))
                {
                    launchUrl = serverUrl.TrimEnd('/') + "/?run=" + Uri.EscapeDataString(selectRunId);
                }
                Directory.CreateDirectory(appProfileDir);
                ProcessStartInfo bsi = new ProcessStartInfo();
                bsi.FileName = browserExe;
                bsi.Arguments = string.Format(
                    "--app=\"{0}\" --user-data-dir=\"{1}\" --window-size=1420,920 --no-first-run --no-default-browser-check",
                    launchUrl,
                    appProfileDir
                );
                bsi.WorkingDirectory = projectRoot;
                bsi.UseShellExecute = false;

                Process browserProc = Process.Start(bsi);
                if (detach)
                {
                    return 0;
                }

                if (browserProc != null)
                {
                    browserProc.WaitForExit();
                }

                // 独立桌面窗口关闭后，仅回收由当前启动器拉起的后台服务进程
                if (startedServer != null && !startedServer.HasExited)
                {
                    TryPostShutdown(serverUrl);
                    try
                    {
                        if (!startedServer.WaitForExit(2500))
                        {
                            startedServer.Kill();
                        }
                    }
                    catch { }
                    try { if (File.Exists(stateFile)) File.Delete(stateFile); } catch { }
                }
                return 0;
            }
            catch (Exception ex)
            {
                if (startedServer != null) StopProcessQuietly(startedServer);
                return Fail(false, "打开桌面窗口失败：\r\n" + ex.Message);
            }
        }

        private static string FindBrowserExe()
        {
            string pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
            string pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            string[] candidates = new string[]
            {
                Path.Combine(pf86, @"Microsoft\Edge\Application\msedge.exe"),
                Path.Combine(pf, @"Microsoft\Edge\Application\msedge.exe"),
                Path.Combine(pf, @"Google\Chrome\Application\chrome.exe"),
                Path.Combine(pf86, @"Google\Chrome\Application\chrome.exe")
            };
            for (int i = 0; i < candidates.Length; i++)
            {
                if (!string.IsNullOrEmpty(candidates[i]) && File.Exists(candidates[i]))
                {
                    return candidates[i];
                }
            }
            return null;
        }

        private static string TryReadHealthyUrl(string stateFile)
        {
            if (!File.Exists(stateFile)) return null;
            try
            {
                string raw = File.ReadAllText(stateFile, Encoding.UTF8);
                JavaScriptSerializer js = new JavaScriptSerializer();
                Dictionary<string, object> obj = js.Deserialize<Dictionary<string, object>>(raw);
                if (obj == null || !obj.ContainsKey("url")) return null;
                string url = Convert.ToString(obj["url"]);
                if (string.IsNullOrEmpty(url)) return null;
                string healthUrl = url.TrimEnd('/') + "/api/health";
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(healthUrl);
                req.Method = "GET";
                req.Timeout = 1000;
                req.Proxy = null;
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    if (resp.StatusCode == HttpStatusCode.OK)
                    {
                        return url;
                    }
                }
            }
            catch { }
            return null;
        }

        private static void TryPostShutdown(string serverUrl)
        {
            if (string.IsNullOrEmpty(serverUrl)) return;
            try
            {
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(serverUrl.TrimEnd('/') + "/api/shutdown");
                req.Method = "POST";
                req.ContentType = "application/json";
                req.Timeout = 1200;
                req.Proxy = null;
                byte[] bytes = Encoding.UTF8.GetBytes("{}");
                req.ContentLength = bytes.Length;
                using (Stream st = req.GetRequestStream())
                {
                    st.Write(bytes, 0, bytes.Length);
                }
                using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
                {
                    // ignore body
                }
            }
            catch { }
        }

        private static void StopProcessQuietly(Process proc)
        {
            if (proc == null) return;
            try
            {
                if (!proc.HasExited) proc.Kill();
            }
            catch { }
        }

        private static int Fail(bool silent, string message)
        {
            if (!silent)
            {
                MessageBox.Show(message, "抖音 AI 工作流桌面检查台", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            return 1;
        }
    }
}
