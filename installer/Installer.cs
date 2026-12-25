// Single-exe installer for the Maid Kyouiku English patch.
// Built by tools/make_dist.py with the .NET Framework csc (C# 5, .NET 4.x - present on every Win10/11).
// Embedded resource "payload": raw-deflate stream of records
//   [int32 nameLen][utf8 name][int32 dataLen][data]   name "version.dll" -> game root, else -> tl_patch\<name>
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

static class Info {
    public const string Title = "Maid Kyouiku - English Patch";
    public const string ExeSha256 = "__EXE_SHA256__";
    public const string Build = "__BUILD__";
}

class MainForm : Form {
    TextBox pathBox; Button browseBtn, installBtn, uninstallBtn; Label status;

    public MainForm(string initialDir) {
        Text = Info.Title; FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen; ClientSize = new Size(560, 210);
        Font = new Font("Segoe UI", 9f);
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

        var head = new Label { Text = "English translation patch for\nMaid Kyouiku  (DMM ver1.00)",
            Location = new Point(14, 10), Size = new Size(530, 36) };
        var lbl = new Label { Text = "Game folder (contains maid01.exe):", Location = new Point(14, 54), AutoSize = true };
        pathBox = new TextBox { Location = new Point(14, 74), Size = new Size(440, 23), Text = initialDir ?? "" };
        browseBtn = new Button { Text = "Browse...", Location = new Point(462, 73), Size = new Size(84, 25) };
        installBtn = new Button { Text = "Install", Location = new Point(14, 112), Size = new Size(120, 32) };
        uninstallBtn = new Button { Text = "Uninstall", Location = new Point(142, 112), Size = new Size(120, 32) };
        status = new Label { Location = new Point(14, 154), Size = new Size(532, 50), Text = "" };
        Controls.AddRange(new Control[] { head, lbl, pathBox, browseBtn, installBtn, uninstallBtn, status });

        browseBtn.Click += delegate { Browse(); };
        installBtn.Click += delegate { Run(true); };
        uninstallBtn.Click += delegate { Run(false); };
        pathBox.TextChanged += delegate { Refresh2(); };
        AcceptButton = installBtn;
        Refresh2();
    }

    void Refresh2() {
        string d = pathBox.Text.Trim();
        if (!Core.IsGameDir(d)) { status.Text = "Select the game folder (the one containing maid01.exe)."; status.ForeColor = Color.DarkRed; installBtn.Enabled = uninstallBtn.Enabled = false; return; }
        installBtn.Enabled = true;
        bool inst = Directory.Exists(Path.Combine(d, "tl_patch")) || File.Exists(Path.Combine(d, "version.dll"));
        uninstallBtn.Enabled = inst;
        installBtn.Text = inst ? "Reinstall / Update" : "Install";
        status.ForeColor = SystemColors.ControlText;
        status.Text = inst ? "The patch is currently installed in this folder." : "Ready to install.";
        if (!Core.ExeMatches(d)) { status.Text += "\nWarning: maid01.exe is a different version than this patch was made for - it may not work."; status.ForeColor = Color.DarkOrange; }
    }

    void Browse() {
        using (var dlg = new FolderBrowserDialog { Description = "Select the game folder (the one containing maid01.exe)", ShowNewFolderButton = false }) {
            if (Directory.Exists(pathBox.Text)) dlg.SelectedPath = pathBox.Text;
            if (dlg.ShowDialog(this) == DialogResult.OK) pathBox.Text = dlg.SelectedPath;
        }
    }

    void Run(bool install) {
        string d = pathBox.Text.Trim();
        if (Core.GameRunning(d)) { MessageBox.Show(this, "The game is running. Close it first.", Info.Title, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        Cursor = Cursors.WaitCursor; Enabled = false;
        try {
            string msg = install ? Core.Install(d) : Core.Uninstall(d);
            Refresh2();
            status.Text = msg; status.ForeColor = Color.DarkGreen;
            MessageBox.Show(this, msg, Info.Title, MessageBoxButtons.OK, MessageBoxIcon.Information);
        } catch (UnauthorizedAccessException) {
            if (MessageBox.Show(this, "Windows denied write access to the game folder.\nRestart the installer as administrator?", Info.Title,
                    MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes) {
                try {
                    Process.Start(new ProcessStartInfo(Application.ExecutablePath, "\"--dir=" + d + "\"") { Verb = "runas", UseShellExecute = true });
                    Close();
                } catch { }
            }
        } catch (Exception ex) {
            MessageBox.Show(this, "Failed: " + ex.Message, Info.Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
        } finally { Cursor = Cursors.Default; Enabled = true; }
    }
}

static class Core {
    public static bool IsGameDir(string d) {
        try { return !string.IsNullOrEmpty(d) && File.Exists(Path.Combine(d, "maid01.exe")); } catch { return false; }
    }

    static string Sha256(string file) {
        using (var s = File.OpenRead(file)) using (var h = SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(s)).Replace("-", "");
    }
    public static bool ExeMatches(string d) {
        try { return string.Equals(Sha256(Path.Combine(d, "maid01.exe")), Info.ExeSha256, StringComparison.OrdinalIgnoreCase); } catch { return false; }
    }

    public static bool GameRunning(string d) {
        string exe = Path.GetFullPath(Path.Combine(d, "maid01.exe"));
        foreach (var p in Process.GetProcessesByName("maid01")) {
            try { if (string.Equals(p.MainModule.FileName, exe, StringComparison.OrdinalIgnoreCase)) return true; }
            catch { return true; }   // can't inspect (e.g. elevated) -> be safe
        }
        return false;
    }

    public static string FindGameDir() {
        var cands = new List<string>();
        string self = Path.GetDirectoryName(Application.ExecutablePath);
        cands.Add(self); cands.Add(Path.GetDirectoryName(self));
        foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })
            foreach (var root in new[] { @"Software\Microsoft\Windows\CurrentVersion\Uninstall", @"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall" }) {
                try {
                    using (var k = hive.OpenSubKey(root)) {
                        if (k == null) continue;
                        foreach (var n in k.GetSubKeyNames()) {
                            using (var s = k.OpenSubKey(n)) {
                                if (s == null) continue;
                                var loc = s.GetValue("InstallLocation") as string;
                                if (!string.IsNullOrEmpty(loc)) cands.Add(loc.Trim('"'));
                                var un = s.GetValue("UninstallString") as string;
                                if (!string.IsNullOrEmpty(un)) { try { cands.Add(Path.GetDirectoryName(un.Trim().Trim('"').Split('"')[0])); } catch { } }
                            }
                        }
                    }
                } catch { }
            }
        foreach (var c in cands) if (IsGameDir(c)) return c;
        return null;
    }

    static IEnumerable<KeyValuePair<string, byte[]>> Payload() {
        var asm = Assembly.GetExecutingAssembly();
        using (var raw = asm.GetManifestResourceStream("payload"))
        using (var z = new DeflateStream(raw, CompressionMode.Decompress))
        using (var r = new BinaryReader(z)) {
            int count = r.ReadInt32();
            for (int i = 0; i < count; i++) {
                string name = Encoding.UTF8.GetString(r.ReadBytes(r.ReadInt32()));
                byte[] data = r.ReadBytes(r.ReadInt32());
                yield return new KeyValuePair<string, byte[]>(name, data);
            }
        }
    }

    public static string Install(string d) {
        string dll = Path.Combine(d, "version.dll"), bak = dll + ".bak", patch = Path.Combine(d, "tl_patch");
        var files = new List<KeyValuePair<string, byte[]>>(Payload());   // read fully before touching anything
        byte[] ourDll = null;
        foreach (var f in files) if (f.Key == "version.dll") ourDll = f.Value;

        // back up a foreign version.dll (another mod) once; never back up our own
        if (File.Exists(dll) && !File.Exists(bak) && !Directory.Exists(patch)) {
            byte[] cur = File.ReadAllBytes(dll);
            if (!Same(cur, ourDll)) File.Move(dll, bak);
        }
        if (Directory.Exists(patch)) Directory.Delete(patch, true);
        Directory.CreateDirectory(patch);
        int n = 0;
        foreach (var f in files) {
            if (f.Key == "version.dll") File.WriteAllBytes(dll, f.Value);
            else { File.WriteAllBytes(Path.Combine(patch, f.Key), f.Value); n++; }
        }
        return "Installed: version.dll + " + n + " patch files.\nStart the game normally. Run this installer again and choose Uninstall to remove it.";
    }

    public static string Uninstall(string d) {
        string dll = Path.Combine(d, "version.dll"), bak = dll + ".bak", patch = Path.Combine(d, "tl_patch"), log = Path.Combine(d, "krkrtl.log");
        if (Directory.Exists(patch)) Directory.Delete(patch, true);
        if (File.Exists(dll)) File.Delete(dll);
        bool restored = false;
        if (File.Exists(bak)) { File.Move(bak, dll); restored = true; }
        if (File.Exists(log)) File.Delete(log);
        return "English patch removed." + (restored ? " Previous version.dll restored." : "") + "\nThe game is back to Japanese.";
    }

    static bool Same(byte[] a, byte[] b) {
        if (a == null || b == null || a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
        return true;
    }
}

static class Program {
    [STAThread]
    static void Main(string[] args) {
        Application.EnableVisualStyles();
        string dir = null;
        bool silentInstall = false, silentUninstall = false;
        foreach (var a in args) {
            if (a.StartsWith("--dir=")) dir = a.Substring(6);
            else if (a == "--install") silentInstall = true;
            else if (a == "--uninstall") silentUninstall = true;
        }
        if (dir == null) dir = Core.FindGameDir();
        if (silentInstall || silentUninstall) {   // unattended: exit code 0 ok, 1 no game dir, 2 game running, 3 error
            if (!Core.IsGameDir(dir)) Environment.Exit(1);
            if (Core.GameRunning(dir)) Environment.Exit(2);
            try { if (silentInstall) Core.Install(dir); else Core.Uninstall(dir); Environment.Exit(0); }
            catch { Environment.Exit(3); }
        }
        Application.Run(new MainForm(dir));
    }
}
