using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("LinkDesk")]
[assembly: AssemblyDescription("万能解析 · Windows 本地版")]
[assembly: AssemblyVersion("1.1.0.0")]
class Launcher {
    [STAThread] static int Main() {
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string py = Path.Combine(root, "runtime", "pythonw.exe");
            string app = Path.Combine(root, "app", "main.py");
            if (!File.Exists(py) || !File.Exists(app)) throw new Exception("请解压完整文件夹，保留 runtime、tools 和 app 目录。");
            var start = new ProcessStartInfo(py, "-I -B -X utf8 \"" + app + "\"");
            start.WorkingDirectory=root;
            start.UseShellExecute=false;
            start.CreateNoWindow=true;
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                return child.ExitCode;
            }
        } catch (Exception ex) {
            MessageBox.Show(ex.Message, "LinkDesk", MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
