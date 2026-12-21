// ACR Daily PLAY: one app for a game-streaming host (Sunshine + Moonlight). It opens ACR Daily (if it isn't open
// yet), then starts Assetto Corsa Rally through Steam, the way PLAY does in ACR Daily's window, and stays running
// while the game runs. Sunshine ends the stream when this program ends, so the stream lasts as long as the game.
//
// ACR Daily is started outside Sunshine's job when Windows allows it: "Quit" on the phone then ends the stream and
// this program, never ACR Daily (it keeps sending results). The game is Steam's child, never ours.
//
// Build: build.ps1 (the C# compiler that comes with Windows; no install). Options:
//   --app "<path to ACR-Daily.exe>"   when ACR Daily isn't in %LOCALAPPDATA%\Programs\ACR Daily
//   --no-wait                         start both and quit at once (Sunshine: the stream doesn't follow the game)
// What it did goes to %LOCALAPPDATA%\ACR Daily PLAY\play.log.
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

static class AcrDailyPlay
{
    const string GameProcess = "acr";             // acr\Binaries\Win64\acr.exe
    const string AppProcess = "ACR-Daily";
    const int SteamApp = 3917090;
    static string logPath;

    static int Main(string[] args)
    {
        string appExe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                     "Programs", "ACR Daily", "ACR-Daily.exe");
        bool wait = true;
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--app" && i + 1 < args.Length) appExe = args[++i];
            else if (args[i] == "--no-wait") wait = false;
        }
        try
        {
            string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                      "ACR Daily PLAY");
            Directory.CreateDirectory(dir);
            logPath = Path.Combine(dir, "play.log");
            if (File.Exists(logPath) && new FileInfo(logPath).Length > 256 * 1024) File.Delete(logPath);
        }
        catch { logPath = null; }
        Log("---- started");

        // 1. ACR Daily
        if (Running(AppProcess)) Log("ACR Daily is open already");
        else if (!File.Exists(appExe))
        {
            Log("ACR Daily not found at " + appExe + " (give --app \"<path>\"); the game starts without it");
        }
        else
        {
            StartOutsideJob(appExe);
            // its window up = it is ready to see the game start (it starts hidden, then shows its launcher)
            WaitFor(delegate { return WindowOf(AppProcess) != IntPtr.Zero; }, 30000);
            Thread.Sleep(2000);
            Log(Running(AppProcess) ? "ACR Daily is open" : "ACR Daily didn't start");
        }

        // 2. the game
        if (Running(GameProcess))
        {
            Log("the game is running already: to the front");
            Front(GameProcess);
        }
        else
        {
            Log("starting the game through Steam");
            try { Process.Start(new ProcessStartInfo("steam://rungameid/" + SteamApp) { UseShellExecute = true }); }
            catch (Exception e) { Log("Steam didn't start the game: " + e.Message); return 1; }
            if (!WaitFor(delegate { return Running(GameProcess); }, 180000))
            {
                Log("the game didn't start within 3 minutes");
                return 1;
            }
            Log("the game is running");
        }
        if (!wait) return 0;

        // 3. stay while the game runs. ACR Daily may start it again itself (a set-up, a restart): a gap of up to
        //    30 s isn't the end.
        while (true)
        {
            while (Running(GameProcess)) Thread.Sleep(2000);
            Log("the game ended; waiting 30 s in case it starts again");
            if (!WaitFor(delegate { return Running(GameProcess); }, 30000)) break;
            Log("the game is running again");
        }
        Log("done");
        return 0;
    }

    // ---- processes
    static bool Running(string name)
    {
        Process[] ps = Process.GetProcessesByName(name);
        foreach (Process p in ps) p.Dispose();
        return ps.Length > 0;
    }

    static bool WaitFor(Func<bool> done, int ms)
    {
        Stopwatch t = Stopwatch.StartNew();
        while (t.ElapsedMilliseconds < ms)
        {
            if (done()) return true;
            Thread.Sleep(500);
        }
        return done();
    }

    static IntPtr WindowOf(string name)
    {
        foreach (Process p in Process.GetProcessesByName(name))
        {
            try { if (p.MainWindowHandle != IntPtr.Zero) return p.MainWindowHandle; }
            catch { }
            finally { p.Dispose(); }
        }
        return IntPtr.Zero;
    }

    static void Front(string name)
    {
        IntPtr h = WindowOf(name);
        if (h == IntPtr.Zero) return;
        ShowWindow(h, 9);                  // SW_RESTORE
        SetForegroundWindow(h);
    }

    // ---- ACR Daily started apart from Sunshine's job (its "Quit" closes the job's processes)
    const uint CREATE_BREAKAWAY_FROM_JOB = 0x01000000;

    static void StartOutsideJob(string exe)
    {
        string dir = Path.GetDirectoryName(exe);
        STARTUPINFO si = new STARTUPINFO();
        si.cb = Marshal.SizeOf(si);
        PROCESS_INFORMATION pi;
        string cmd = "\"" + exe + "\"";
        if (CreateProcess(null, cmd, IntPtr.Zero, IntPtr.Zero, false, CREATE_BREAKAWAY_FROM_JOB, IntPtr.Zero, dir,
                          ref si, out pi))
        {
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
            Log("ACR Daily started (outside the stream's job)");
            return;
        }
        Log("breakaway refused (" + Marshal.GetLastWin32Error() + "): ACR Daily started inside the stream's job");
        Process.Start(new ProcessStartInfo(exe) { UseShellExecute = false, WorkingDirectory = dir });
    }

    static void Log(string line)
    {
        if (logPath == null) return;
        try { File.AppendAllText(logPath, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + line + "\r\n"); }
        catch { }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO
    {
        public int cb;
        public string lpReserved, lpDesktop, lpTitle;
        public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
        public short wShowWindow, cbReserved2;
        public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION
    {
        public IntPtr hProcess, hThread;
        public int dwProcessId, dwThreadId;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool CreateProcess(string app, string cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags,
                                     IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);

    [DllImport("kernel32.dll")]
    static extern bool CloseHandle(IntPtr h);

    [DllImport("user32.dll")]
    static extern bool ShowWindow(IntPtr h, int cmd);

    [DllImport("user32.dll")]
    static extern bool SetForegroundWindow(IntPtr h);
}
