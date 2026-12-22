# SPDX-License-Identifier: GPL-3.0-or-later
"""音频水印工具安装程序。"""
import os
import shutil
import subprocess
import sys
import tempfile
from watermark import parse_patterns, run
from pathlib import Path

def install():
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog

    root = tk.Tk()
    root.title("音频水印工具 - 安装程序")
    root.geometry("560x460")
    root.resizable(False, False)
    root.configure(bg="#f0f2f5")

    # 样式
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Title.TLabel", font=("Microsoft YaHei UI", 14, "bold"), background="#f0f2f5")
    style.configure("Desc.TLabel", font=("Microsoft YaHei UI", 9), foreground="#555", background="#f0f2f5")
    style.configure("Install.TButton", font=("Microsoft YaHei UI", 11, "bold"), padding=(30, 8))

    # 获取内嵌的程序包
    if getattr(sys, "frozen", False):
        pkg_dir = Path(sys._MEIPASS) / "AudioWatermark"
        if not (pkg_dir / "AudioWatermark.exe").exists():
            messagebox.showerror("错误", f"程序包损坏，找不到 AudioWatermark.exe\n\n{pkg_dir}")
            return
        bundle = pkg_dir
    else:
        bundle = Path(__file__).resolve().parent / "dist" / "AudioWatermark"

    # Header
    header = tk.Frame(root, bg="#2d3436", height=70)
    header.pack(fill="x")
    header.pack_propagate(False)
    tk.Label(header, text="音频水印工具", font=("Microsoft YaHei UI", 16, "bold"),
             fg="white", bg="#2d3436").pack(side="left", padx=24, pady=18)
    tk.Label(header, text="v4.1.1", font=("Microsoft YaHei UI", 10),
             fg="#b2bec3", bg="#2d3436").pack(side="left", pady=22)

    # 内容
    body = tk.Frame(root, bg="#f0f2f5")
    body.pack(fill="both", expand=True, padx=30, pady=20)

    tk.Label(body, text="安装位置", font=("Microsoft YaHei UI", 11, "bold"),
             bg="#f0f2f5").pack(anchor="w")

    dir_frame = tk.Frame(body, bg="#f0f2f5")
    dir_frame.pack(fill="x", pady=(6, 4))

    default_dir = str(Path.home() / "AudioWatermark")
    dir_var = tk.StringVar(value=default_dir)

    entry = tk.Entry(dir_frame, textvariable=dir_var, font=("Microsoft YaHei UI", 10),
                     relief="solid", borderwidth=1)
    entry.pack(side="left", fill="x", expand=True, ipady=4)

    def browse():
        d = filedialog.askdirectory(title="选择安装目录")
        if d:
            dir_var.set(d)

    tk.Button(dir_frame, text="浏览...", command=browse, font=("Microsoft YaHei UI", 9),
              bg="#dfe6e9", relief="flat", padx=12).pack(side="left", padx=(8, 0))

    tk.Label(body, text="包含音频引擎及运行库，安装后自动验证水印读写。", font=("Microsoft YaHei UI", 8),
             fg="#999", bg="#f0f2f5").pack(anchor="w")

    # 选项
    opt_frame = tk.Frame(body, bg="#f0f2f5")
    opt_frame.pack(fill="x", pady=(16, 4))

    desktop_var = tk.BooleanVar(value=True)
    tk.Checkbutton(opt_frame, text="创建桌面快捷方式", variable=desktop_var,
                   font=("Microsoft YaHei UI", 9), bg="#f0f2f5",
                   activebackground="#f0f2f5", selectcolor="#f0f2f5").pack(anchor="w")

    startmenu_var = tk.BooleanVar(value=True)
    tk.Checkbutton(opt_frame, text="创建开始菜单快捷方式", variable=startmenu_var,
                   font=("Microsoft YaHei UI", 9), bg="#f0f2f5",
                   activebackground="#f0f2f5", selectcolor="#f0f2f5").pack(anchor="w")

    # 进度
    progress_var = tk.StringVar(value="")
    progress_label = tk.Label(body, textvariable=progress_var,
                              font=("Microsoft YaHei UI", 9), fg="#0984e3", bg="#f0f2f5")
    progress_label.pack(pady=(12, 0))

    progress_bar = ttk.Progressbar(body, mode="indeterminate")

    def do_install():
        if not dir_var.get().strip():
            return messagebox.showerror("错误", "请选择安装目录")
        target = Path(dir_var.get()).resolve()
        if target == bundle.resolve() or bundle.resolve() in target.parents or target in bundle.resolve().parents:
            return messagebox.showerror("错误", "安装目录与程序包目录重叠")
        if target.exists() and not target.is_dir():
            return messagebox.showerror("错误", "安装位置不是文件夹")
        exe = target / "AudioWatermark.exe"

        if target.exists():
            existing = list(target.iterdir())
            if existing:
                if not messagebox.askyesno("目录非空",
                        f"目录 {target} 不为空，\n是否覆盖已有文件？"):
                    return

        if not bundle.exists():
            messagebox.showerror("错误", f"找不到程序包:\n{bundle}")
            return

        # 禁用按钮
        install_btn.config(state="disabled")
        progress_bar.pack(fill="x", pady=(8, 0))
        progress_bar.start()
        progress_var.set("正在安装...")

        try:
            root.update()

            # 复制文件
            target.mkdir(parents=True, exist_ok=True)
            shutil.copytree(bundle, target, dirs_exist_ok=True)
            progress_var.set("复制完成，正在检测环境...")
            root.update()

            # ── 环境自检 ──
            hc_results = health_check(target)
            passes = [r for r in hc_results if r["status"] == "pass"]
            failures = [r for r in hc_results if r["status"] == "fail"]

            progress_bar.stop()
            progress_bar.pack_forget()

            if failures:
                # 构建自检报告
                report_lines = [f"自检完成：{len(passes)} 项通过，{len(failures)} 项失败\n"]
                report_lines.append("─" * 44)
                for i, f in enumerate(failures, 1):
                    report_lines.append(f"{i}. {f['step']} — {f['detail']}")
                    if f.get("fix"):
                        report_lines.append(f"   → 解决方案：{f['fix']}")
                report = "\n".join(report_lines)

                messagebox.showerror("安装自检失败", report)
                install_btn.config(state="normal")
                progress_var.set("自检失败，请检查安装目录")
                return
            else:
                progress_var.set(f"环境自检通过（{len(passes)} 项），正在创建快捷方式...")
            root.update()

            results = []

            # 桌面快捷方式
            if desktop_var.get():
                desktop = Path.home() / "Desktop" / "音频水印工具.lnk"
                desktop.parent.mkdir(parents=True, exist_ok=True)
                _create_shortcut(str(exe), str(desktop), str(target))
                results.append("桌面快捷方式")

            # 开始菜单
            if startmenu_var.get():
                startmenu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "音频水印工具.lnk"
                startmenu.parent.mkdir(parents=True, exist_ok=True)
                _create_shortcut(str(exe), str(startmenu), str(target))
                results.append("开始菜单快捷方式")

            progress_bar.stop()
            progress_bar.pack_forget()
            progress_var.set("安装完成！")

            msg = f"音频水印工具已安装到:\n{target}\n\n"
            if results:
                msg += "已创建: " + "、".join(results)
            msg += "\n\n是否立即运行？"

            if messagebox.askyesno("安装完成", msg):
                os.startfile(str(exe))

            root.destroy()

        except Exception as e:
            progress_bar.stop()
            progress_var.set(f"安装失败: {e}")
            messagebox.showerror("错误", f"安装失败:\n{e}")
            install_btn.config(state="normal")

    install_btn = tk.Button(body, text="开始安装", command=do_install,
                            font=("Microsoft YaHei UI", 11, "bold"),
                            bg="#0984e3", fg="white", relief="flat",
                            activebackground="#0773c5", activeforeground="white",
                            padx=40, pady=8, cursor="hand2")
    install_btn.pack(pady=(20, 0))

    root.mainloop()


def health_check(target: Path) -> list:
    tools = target / "_internal" / "bin"
    try:
        if not (target / "AudioWatermark.exe").is_file():
            raise FileNotFoundError("缺少主程序")
        with tempfile.TemporaryDirectory() as td:
            key = Path(td) / "check.key"
            wav = Path(td) / "source.wav"
            out = Path(td) / "marked.wav"
            tool = tools / "audiowmark.exe"
            payload = "41" * 16
            run(tool, "gen-key", key, timeout=30)
            run(tools / "ffmpeg.exe", "-f", "lavfi", "-i", "anoisesrc=d=60:a=0.2:r=44100", wav, timeout=30)
            run(tool, "add", "--key", key, "--strength", 25, wav, out, payload, timeout=60)
            if parse_patterns(run(tool, "get", "--key", key, out, timeout=90)) != payload:
                raise RuntimeError("未能读回测试水印")
    except Exception as exc:
        return [dict(step="音频处理", status="fail", detail=str(exc),
                     fix="检查 bin 目录内的音频程序及配套 DLL")]
    return [dict(step="音频处理", status="pass", detail="通过")]


def _create_shortcut(target, shortcut, working_dir):
    script = """
$ErrorActionPreference = 'Stop'
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut($env:WM_SHORTCUT)
$s.TargetPath = $env:WM_TARGET
$s.WorkingDirectory = $env:WM_DIRECTORY
$s.Save()
"""
    env = dict(os.environ, WM_TARGET=target, WM_SHORTCUT=shortcut, WM_DIRECTORY=working_dir)
    subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env,
                   check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


if __name__ == "__main__":
    if sys.argv[1:] == ["--verify-bundle"]:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "音频测试 Audio"
            shutil.copytree(Path(sys._MEIPASS) / "AudioWatermark", target)
            if any(row["status"] != "pass" for row in health_check(target)):
                sys.exit(2)
            env = dict(os.environ, LOCALAPPDATA=td, PYINSTALLER_RESET_ENVIRONMENT="1")
            subprocess.run([str(target / "AudioWatermark.exe"), "--self-test"],
                           cwd=target, env=env, check=True, timeout=180)
    else:
        install()
