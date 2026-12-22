#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Audio Watermark GUI — 批量音频水印桌面工具 v4.1.1"""
import sys, os, threading, subprocess, zipfile, re, queue
from tkinter import Canvas
from watermark import DATA, DEFAULT_KEY, component, detect, embed, ensure_key, hex_to_name, read_names
from pathlib import Path
from tkinter import Frame, Label, Button, Entry, filedialog, messagebox
from tkinter import ttk, StringVar, IntVar, BooleanVar
from tkinter import HORIZONTAL, DISABLED, NORMAL, LEFT, RIGHT, BOTH, X, Y, W, END, VERTICAL
from tkinter import Text as TkText
from tkinter.font import Font
import tkinterdnd2

AUDIO_EXTS = {'.wav','.mp3','.flac','.ogg','.aiff','.aif','.m4a','.wma','.opus','.wv','.ape','.aac'}

def remote_prefix(remote, path):
    path = path.strip().replace(chr(92), "/").strip("/")
    if any(part in (".", "..") for part in path.split("/")):
        raise ValueError("远程目录不能包含相对路径标记")
    return remote + ":" + (path + "/" if path else "")


def pack(folder, files):
    target = folder.parent / (folder.name + ".zip")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(folder))
    for path in files:
        path.unlink()
    for path in sorted(folder.rglob("*"), reverse=True):
        if path.is_dir():
            path.rmdir()
    folder.rmdir()
    return target


class App:
    def __init__(self):
        self.root = tkinterdnd2.Tk()
        self.root.title("Audio Watermark")
        self.root.geometry("880x780")
        self.root.minsize(720, 620)
        self.root.configure(bg="#f5f6f8")

        self.busy = False
        self.closing = False
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.events = queue.SimpleQueue()
        self.root.after(50, self._poll)
        self._init_style()

        # 嵌入板块数据
        self.fans_path = StringVar()
        self.fan_names = []            # 解析后的名单
        self.embed_audio = []          # [(path, iid), ...]
        self.fmt_var = StringVar(value='mp3')
        self.out_var = StringVar(value=str(Path.home() / 'AudioWatermark-output'))
        self.delivery_name = StringVar(value='水印音频')
        self.extra_level_name = StringVar(value='')
        self.compress_var = BooleanVar(value=True)
        self.compress_source_var = BooleanVar(value=True)
        self.compress_extra_var = BooleanVar(value=False)

        # 网盘上传（rclone）
        self.cloud_enabled = BooleanVar(value=False)
        self.cloud_remote = StringVar(value='')
        self.cloud_path = StringVar(value='')

        # 线程控制
        self._pause_event = threading.Event()
        self._stop_event = threading.Event()

        # 检测板块数据
        self.detect_audio = []         # [(path, iid), ...]

        self._build_ui()

    def _init_style(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Card.TFrame', background='white', relief='solid', borderwidth=1)
        style.configure('Browse.TButton', font=('Microsoft YaHei UI', 9), padding=(14, 4))
        style.configure('Delete.TButton', font=('Microsoft YaHei UI', 9), padding=(6, 2))
        style.configure('Small.TButton', font=('Microsoft YaHei UI', 9), padding=(10, 3))
        style.configure('Heading.TLabel', font=('Microsoft YaHei UI', 11, 'bold'), foreground='#2d3436', background='white')
        style.configure('Sub.TLabel', font=('Microsoft YaHei UI', 9), foreground='#636e72', background='white')

    def _build_ui(self):
        # ── 顶部标题栏 ──
        top = Frame(self.root, bg='#2d3436', height=50)
        top.pack(fill=X)
        top.pack_propagate(False)
        Label(top, text="  Audio Watermark", font=('Microsoft YaHei UI', 14, 'bold'),
              fg='white', bg='#2d3436').pack(side=LEFT, padx=20, pady=11)

        self.key_path = StringVar(value=str(DEFAULT_KEY))
        self.legacy = BooleanVar(value=False)
        ttk.Button(top, text="选择密钥", command=self._choose_key).pack(side=RIGHT, padx=6)
        ttk.Button(top, text="默认密钥", command=lambda: self.key_path.set(str(DEFAULT_KEY))).pack(side=RIGHT)
        Label(top, textvariable=self.key_path, bg="#2d3436", fg="white", anchor="e").pack(side=RIGHT, fill=X, expand=True)

        # ── 垂直分割面板（Tab区 / 日志区），可拖拽调节 ──
        self.main_pane = ttk.PanedWindow(self.root, orient=VERTICAL)
        self.main_pane.pack(fill=BOTH, expand=True, padx=14, pady=(10, 10))

        # ── 上半：Tab 切换 ──
        self.notebook = ttk.Notebook(self.main_pane)
        self.main_pane.add(self.notebook, weight=3)

        self.tab_embed = ttk.Frame(self.notebook)
        self.tab_detect = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_embed, text="  嵌入水印  ")
        self.notebook.add(self.tab_detect, text="  检测水印  ")

        self._build_embed_tab()
        self._build_detect_tab()

        # ── 下半：日志区 ──
        bottom = Frame(self.main_pane, bg='#f5f6f8')
        self.main_pane.add(bottom, weight=1)

        self.progress = ttk.Progressbar(bottom, mode='determinate')
        self.progress.pack(fill=X, pady=(0, 4))

        log_label = Frame(bottom, bg='#f5f6f8')
        log_label.pack(fill=X)
        Label(log_label, text="运行日志", font=('Microsoft YaHei UI', 9, 'bold'),
              fg='#2d3436', bg='#f5f6f8').pack(side=LEFT)
        self.file_status = StringVar(value="就绪")
        Label(log_label, textvariable=self.file_status, font=('Microsoft YaHei UI', 9),
              fg='#0984e3', bg='#f5f6f8').pack(side=RIGHT)

        log_frame = Frame(bottom, bg='#f5f6f8')
        log_frame.pack(fill=BOTH, expand=True)
        self.log = TkText(log_frame, height=8, font=('Consolas', 9), bg='#2d3436', fg='#dfe6e9',
                          relief='flat', borderwidth=0, padx=10, pady=8, state=DISABLED)
        self.log.pack(side=LEFT, fill=BOTH, expand=True)
        log_sb = ttk.Scrollbar(log_frame, orient=VERTICAL, command=self.log.yview)
        log_sb.pack(side=RIGHT, fill=Y)
        self.log.configure(yscrollcommand=log_sb.set)

    # ═══════════════════ 嵌入水印 Tab ═══════════════════
    def _build_embed_tab(self):
        pane = ttk.PanedWindow(self.tab_embed, orient=HORIZONTAL)
        pane.pack(fill=BOTH, expand=True)

        # ── 左列 ──
        left = Frame(pane, bg='#f5f6f8')
        pane.add(left, weight=3)

        self._build_fans_card(left)
        self._build_audio_card(left, "embed")

        # ── 右列 ──
        right = Frame(pane, bg='#f5f6f8')
        pane.add(right, weight=1)



        # 按钮行
        btn_frame = Frame(right, bg='#f5f6f8')
        btn_frame.pack(side="bottom", fill=X, pady=(6, 0))

        self.start_btn = Button(
            btn_frame, text="  开始嵌入  ", font=('Microsoft YaHei UI', 14, 'bold'),
            fg='white', bg='#0984e3', activeforeground='white', activebackground='#0773c5',
            relief='flat', cursor='hand2', padx=10, pady=14, borderwidth=0,
            command=self._start
        )
        self.start_btn.pack(side=LEFT, fill=X, expand=True, padx=(0, 3))

        self.pause_btn = Button(
            btn_frame, text="  暂停  ", font=('Microsoft YaHei UI', 14, 'bold'),
            fg='white', bg='#e17055', activeforeground='white', activebackground='#d35400',
            relief='flat', cursor='hand2', padx=10, pady=14, borderwidth=0,
            state=DISABLED, command=self._pause
        )
        self.pause_btn.pack(side=LEFT, padx=3)

        self.stop_btn = Button(
            btn_frame, text="  终止  ", font=('Microsoft YaHei UI', 14, 'bold'),
            fg='white', bg='#d63031', activeforeground='white', activebackground='#c0392b',
            relief='flat', cursor='hand2', padx=10, pady=14, borderwidth=0,
            state=DISABLED, command=self._stop
        )
        self.stop_btn.pack(side=LEFT, padx=(3, 0))

        canvas = Canvas(right, highlightthickness=0, width=390, height=300)
        bar = ttk.Scrollbar(right, command=canvas.yview)
        bar.pack(side=RIGHT, fill=Y)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(fill=BOTH, expand=True)
        panel = Frame(canvas)
        window = canvas.create_window(0, 0, window=panel, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        panel.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        self._build_settings_card(panel)

    def _choose_key(self):
        path = filedialog.askopenfilename(initialdir=str(DATA), title="选择水印密钥")
        if path:
            self.key_path.set(path)

    def _build_fans_card(self, parent):
        card = ttk.Frame(parent, style='Card.TFrame')
        card.pack(fill=X, pady=(0, 6))

        ttk.Label(card, text="标识名单", style='Heading.TLabel').pack(anchor='w', padx=14, pady=(12, 0))
        ttk.Label(card, text="选择文本文件，每行一个标识为水印", style='Sub.TLabel').pack(anchor='w', padx=14, pady=(0, 2))
        Label(card, text="名字上限 8 个中文字或 16 个英文字符，超长请修改",
              font=('Microsoft YaHei UI', 9), fg='#e17055', bg='white').pack(anchor='w', padx=14, pady=(0, 4))

        row = ttk.Frame(card)
        row.pack(fill=X, padx=14, pady=(0, 6))
        ttk.Entry(row, textvariable=self.fans_path, font=('Consolas', 10)).pack(side=LEFT, fill=X, expand=True)
        ttk.Button(row, text="浏览...", style='Browse.TButton', command=self._browse_fans).pack(side=LEFT, padx=(8, 0))

        # 名单预览
        ttk.Label(card, text="名单预览", font=('Microsoft YaHei UI', 9, 'bold'), foreground='#2d3436',
                  background='white').pack(anchor='w', padx=14, pady=(0, 2))
        self.fans_preview = TkText(card, height=3, font=('Microsoft YaHei UI', 9), bg='#f8f9fa',
                                   fg='#2d3436', relief='flat', borderwidth=1, padx=8, pady=6, state=DISABLED)
        self.fans_preview.pack(fill=X, padx=14, pady=(0, 12))

    def _build_audio_card(self, parent, tag):
        card = ttk.Frame(parent, style='Card.TFrame')
        card.pack(fill=BOTH, expand=True, pady=(0, 6))

        # 拖入支持
        card.drop_target_register('DND_Files')
        card.dnd_bind('<<Drop>>', self._on_embed_drop)

        ttk.Label(card, text="音频文件", style='Heading.TLabel').pack(anchor='w', padx=14, pady=(12, 0))
        ttk.Label(card, text="添加需嵌入水印的音频 | 支持单曲删除 | 支持拖入",
                  style='Sub.TLabel').pack(anchor='w', padx=14, pady=(0, 6))

        btn_row = ttk.Frame(card)
        btn_row.pack(fill=X, padx=14, pady=(0, 4))
        ttk.Button(btn_row, text="+ 添加文件", style='Small.TButton', command=self._add_embed_audio).pack(side=LEFT)
        ttk.Button(btn_row, text="+ 添加文件夹", style='Small.TButton', command=self._add_embed_folder).pack(side=LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="清空", style='Delete.TButton', command=self._clear_embed_audio).pack(side=LEFT, padx=(4, 0))
        self.embed_count_label = ttk.Label(btn_row, text="", style='Sub.TLabel')
        self.embed_count_label.pack(side=RIGHT)

        list_frame = ttk.Frame(card)
        list_frame.pack(fill=BOTH, expand=True, padx=14, pady=(0, 12))
        cols = ('name', 'size', 'watermark')
        self.embed_listbox = ttk.Treeview(list_frame, columns=cols, show='headings', height=6, selectmode='extended')
        self.embed_listbox.heading('name', text='文件名')
        self.embed_listbox.heading('size', text='大小')
        self.embed_listbox.heading('watermark', text='水印内容')
        self.embed_listbox.column('name', width=320, minwidth=140)
        self.embed_listbox.column('size', width=80, minwidth=60, anchor='center')
        self.embed_listbox.column('watermark', width=150, minwidth=80)
        self.embed_listbox.pack(side=LEFT, fill=BOTH, expand=True)

        sb = ttk.Scrollbar(list_frame, orient=VERTICAL, command=self.embed_listbox.yview)
        sb.pack(side=RIGHT, fill=Y)
        self.embed_listbox.configure(yscrollcommand=sb.set)

        # 右键菜单
        from tkinter import Menu
        self.embed_menu = Menu(self.embed_listbox, tearoff=0, font=('Microsoft YaHei UI', 9))
        self.embed_menu.add_command(label="删除", command=self._delete_embed_selected)
        self.embed_listbox.bind('<Button-3>', lambda e: self.embed_menu.tk_popup(e.x_root, e.y_root))
        self.embed_listbox.bind('<Delete>', lambda e: self._delete_embed_selected())

    def _build_settings_card(self, parent):
        card = ttk.Frame(parent, style='Card.TFrame')
        card.pack(fill=X, pady=(0, 6))

        ttk.Label(card, text="输出设置", style='Heading.TLabel').pack(anchor='w', padx=14, pady=(12, 6))

        # 格式
        ttk.Label(card, text="输出格式", font=('Microsoft YaHei UI', 10), background='white').pack(anchor='w', padx=14, pady=(0, 2))
        fm = ttk.Frame(card)
        fm.pack(fill=X, padx=14, pady=(0, 10))
        for txt, val in [('WAV ', 'wav'), ('MP3 ', 'mp3'), ('FLAC ', 'flac')]:
            ttk.Radiobutton(fm, text=txt, value=val, variable=self.fmt_var).pack(side=LEFT, padx=(0, 12))

        # 输出目录
        ttk.Label(card, text="输出目录", font=('Microsoft YaHei UI', 10), background='white').pack(anchor='w', padx=14, pady=(0, 2))
        or2 = ttk.Frame(card)
        or2.pack(fill=X, padx=14, pady=(0, 8))
        ttk.Entry(or2, textvariable=self.out_var, font=('Consolas', 9)).pack(side=LEFT, fill=X, expand=True)
        ttk.Button(or2, text="...", width=3, command=self._browse_out).pack(side=LEFT, padx=(4, 0))

        # 输出文件夹名称
        ttk.Label(card, text="输出文件夹名称", font=('Microsoft YaHei UI', 10), background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ttk.Label(card, text="输出根目录名称，添加文件夹时取其名", font=('Microsoft YaHei UI', 8),
                  foreground='#b2bec3', background='white').pack(anchor='w', padx=14, pady=(0, 2))
        nm = ttk.Frame(card)
        nm.pack(fill=X, padx=14, pady=(0, 8))
        ttk.Entry(nm, textvariable=self.delivery_name, font=('Microsoft YaHei UI', 10)).pack(side=LEFT, fill=X, expand=True)
        ttk.Button(nm, text="选择...", style='Browse.TButton', command=self._browse_source).pack(side=LEFT, padx=(6, 0))

        # 输出文件夹层级名称
        ttk.Label(card, text="输出文件夹层级名称", font=('Microsoft YaHei UI', 10), background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ttk.Label(card, text="水印名文件夹与来源文件夹之间的中间层级，留空则不创建", font=('Microsoft YaHei UI', 8),
                  foreground='#b2bec3', background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ex = ttk.Frame(card)
        ex.pack(fill=X, padx=14, pady=(0, 8))
        ttk.Entry(ex, textvariable=self.extra_level_name, font=('Microsoft YaHei UI', 10)).pack(side=LEFT, fill=X, expand=True)
        ttk.Button(ex, text="选择...", style='Browse.TButton', command=self._browse_extra).pack(side=LEFT, padx=(6, 0))

        # 选项
        ttk.Label(card, text="压缩选项", font=('Microsoft YaHei UI', 10, 'bold'), foreground='#2d3436',
                  background='white').pack(anchor='w', padx=14, pady=(6, 2))
        ttk.Checkbutton(card, text="单曲打包为 ZIP（可不选）", variable=self.compress_var).pack(anchor='w', padx=14, pady=(2, 0))
        ttk.Checkbutton(card, text="来源文件夹层级打包为 ZIP（推荐）", variable=self.compress_source_var).pack(anchor='w', padx=14, pady=(2, 0))
        ttk.Checkbutton(card, text="中间层级打包为 ZIP（推荐）", variable=self.compress_extra_var).pack(anchor='w', padx=14, pady=(0, 6))
        ttk.Label(card, text="（勾选中间层级：将自定义层级整体压缩为一个 ZIP，需填写层级名称）", font=('Microsoft YaHei UI', 8),
                  foreground='#b2bec3', background='white').pack(anchor='w', padx=30, pady=(0, 12))

        # 网盘上传
        ttk.Separator(card, orient='horizontal').pack(fill=X, padx=14, pady=(0, 8))
        ttk.Label(card, text="网盘自动上传（rclone）", font=('Microsoft YaHei UI', 10, 'bold'),
                  foreground='#2d3436', background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ttk.Label(card, text="每完成一个标识即自动上传网盘，保留本地文件",
                  font=('Microsoft YaHei UI', 8), foreground='#b2bec3', background='white').pack(anchor='w', padx=14, pady=(0, 6))
        ttk.Checkbutton(card, text="启用网盘自动上传", variable=self.cloud_enabled).pack(anchor='w', padx=14, pady=(0, 6))

        ttk.Label(card, text="rclone remote 名称", font=('Microsoft YaHei UI', 9),
                  background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ttk.Label(card, text="填写已配置的远程名称（需先在命令行用 rclone config 配置）",
                  font=('Microsoft YaHei UI', 8), foreground='#b2bec3', background='white').pack(anchor='w', padx=14, pady=(0, 2))
        re = ttk.Frame(card)
        re.pack(fill=X, padx=14, pady=(0, 6))
        ttk.Entry(re, textvariable=self.cloud_remote, font=('Consolas', 9)).pack(side=LEFT, fill=X, expand=True)

        ttk.Label(card, text="远程路径", font=('Microsoft YaHei UI', 9),
                  background='white').pack(anchor='w', padx=14, pady=(0, 2))
        ttk.Label(card, text="如 Watermark/水印（留空则上传到远程根目录）",
                  font=('Microsoft YaHei UI', 8), foreground='#b2bec3', background='white').pack(anchor='w', padx=14, pady=(0, 2))
        rp = ttk.Frame(card)
        rp.pack(fill=X, padx=14, pady=(0, 12))
        ttk.Entry(rp, textvariable=self.cloud_path, font=('Consolas', 9)).pack(side=LEFT, fill=X, expand=True)

    # ═══════════════════ 检测水印 Tab ═══════════════════
    def _build_detect_tab(self):
        main = Frame(self.tab_detect, bg='#f5f6f8')
        main.pack(fill=BOTH, expand=True)

        card = ttk.Frame(main, style='Card.TFrame')
        card.pack(fill=BOTH, expand=True)

        # 拖入支持
        card.drop_target_register('DND_Files')
        card.dnd_bind('<<Drop>>', self._on_detect_drop)

        ttk.Checkbutton(card, text="按旧版重复填充格式解码", variable=self.legacy).pack(anchor="w")
        ttk.Label(card, text="检测音频水印", style='Heading.TLabel').pack(anchor='w', padx=14, pady=(12, 0))
        ttk.Label(card, text="添加音频文件，检测其中嵌入的水印内容| 支持拖入",
                  style='Sub.TLabel').pack(anchor='w', padx=14, pady=(0, 6))

        btn_row = ttk.Frame(card)
        btn_row.pack(fill=X, padx=14, pady=(0, 4))
        ttk.Button(btn_row, text="+ 添加文件", style='Small.TButton', command=self._add_detect_audio).pack(side=LEFT)
        ttk.Button(btn_row, text="+ 添加文件夹", style='Small.TButton', command=self._add_detect_folder).pack(side=LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="清空", style='Delete.TButton', command=self._clear_detect_audio).pack(side=LEFT, padx=(4, 0))
        self.detect_count_label = ttk.Label(btn_row, text="", style='Sub.TLabel')
        self.detect_count_label.pack(side=RIGHT)

        list_frame = ttk.Frame(card)
        list_frame.pack(fill=BOTH, expand=True, padx=14, pady=(0, 8))
        cols = ('name', 'size', 'watermark')
        self.detect_listbox = ttk.Treeview(list_frame, columns=cols, show='headings', height=12, selectmode='extended')
        self.detect_listbox.heading('name', text='文件名')
        self.detect_listbox.heading('size', text='大小')
        self.detect_listbox.heading('watermark', text='水印内容')
        self.detect_listbox.column('name', width=380, minwidth=120)
        self.detect_listbox.column('size', width=70, minwidth=55, anchor='center')
        self.detect_listbox.column('watermark', width=140, minwidth=80)
        self.detect_listbox.pack(side=LEFT, fill=BOTH, expand=True)

        sb2 = ttk.Scrollbar(list_frame, orient=VERTICAL, command=self.detect_listbox.yview)
        sb2.pack(side=RIGHT, fill=Y)
        self.detect_listbox.configure(yscrollcommand=sb2.set)

        # 右键
        from tkinter import Menu
        self.detect_menu = Menu(self.detect_listbox, tearoff=0, font=('Microsoft YaHei UI', 9))
        self.detect_menu.add_command(label="检测水印", command=self._detect_all)
        self.detect_menu.add_command(label="删除", command=self._delete_detect_selected)
        self.detect_listbox.bind('<Button-3>', lambda e: self.detect_menu.tk_popup(e.x_root, e.y_root))
        self.detect_listbox.bind('<Delete>', lambda e: self._delete_detect_selected())

        # 操作按钮
        btn_row2 = ttk.Frame(card)
        btn_row2.pack(before=list_frame, fill=X, padx=14, pady=(0, 12))
        self.detect_btn = Button(
            btn_row2, text="检测", font=('Microsoft YaHei UI', 11, 'bold'),
            fg='white', bg='#6c5ce7', activeforeground='white', activebackground='#5a4bd1',
            relief='flat', cursor='hand2', padx=24, pady=10, borderwidth=0,
            command=self._detect_all
        )
        self.detect_btn.pack(side=LEFT)
        self.detect_status = StringVar(value="")
        Label(btn_row2, textvariable=self.detect_status, font=('Microsoft YaHei UI', 9),
              fg='#636e72', bg='white').pack(side=LEFT, padx=(12, 0))

    # ── 拖入 ──
    def _parse_drop_files(self, data):
        return [os.path.normpath(p) for p in self.root.tk.splitlist(data)]

    def _handle_drop(self, paths, data_list, listbox, count_label, tag):
        """通用拖入处理：分类文件/文件夹，添加音频"""
        all_paths = []
        for p in paths:
            if not os.path.exists(p):
                continue
            if os.path.isdir(p):
                # 递归扫描文件夹
                for root, dirs, files in os.walk(p):
                    for f in files:
                        if Path(f).suffix.lower() in AUDIO_EXTS:
                            all_paths.append(os.path.join(root, f))
            elif os.path.isfile(p) and Path(p).suffix.lower() in AUDIO_EXTS:
                all_paths.append(p)

        if all_paths:
            self._add_to_list(all_paths, data_list, listbox, count_label, tag)
            self._log(f"[拖入] 添加了 {len(all_paths)} 个文件到{tag}")

    def _on_embed_drop(self, event):
        paths = self._parse_drop_files(event.data)
        self._handle_drop(paths, self.embed_audio, self.embed_listbox, self.embed_count_label, "嵌入列表")

    def _on_detect_drop(self, event):
        paths = self._parse_drop_files(event.data)
        self._handle_drop(paths, self.detect_audio, self.detect_listbox, self.detect_count_label, "检测列表")

    # ── 日志 ──
    def _log(self, msg):
        self.log.configure(state=NORMAL)
        self.log.insert(END, msg + '\n')
        self.log.see(END)
        self.log.configure(state=DISABLED)


    # ── 标识名单操作 ──
    def _browse_fans(self):
        path = filedialog.askopenfilename(title="选择标识名单", filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if path:
            self.fans_path.set(path)
            self._load_fans_preview(path)

    def _load_fans_preview(self, path):
        try:
            self.fan_names = read_names(path)
        except (OSError, ValueError) as exc:
            self.fan_names = []
            messagebox.showerror("名单错误", str(exc))
        self.fans_preview.configure(state=NORMAL)
        self.fans_preview.delete(1.0, END)
        if self.fan_names:
            self.fans_preview.insert(END, '、'.join(self.fan_names))
            self.status_var_set(f"已加载 {len(self.fan_names)} 个标识")
        else:
            self.fans_preview.insert(END, "(空)")
        self.fans_preview.configure(state=DISABLED)

    # ── 嵌入音频列表 ──
    def _add_embed_audio(self):
        paths = filedialog.askopenfilenames(
            title="选择歌曲", filetypes=[("音频文件", "*.wav *.mp3 *.flac *.ogg *.aiff *.aif *.m4a *.wma *.opus"), ("所有文件", "*.*")])
        self._add_to_list(paths, self.embed_audio, self.embed_listbox, self.embed_count_label, "嵌入列表")

    def _add_embed_folder(self):
        paths = self._scan_folder()
        if paths:
            self._add_to_list(paths, self.embed_audio, self.embed_listbox, self.embed_count_label, "嵌入列表")
            self._log(f"从文件夹添加了 {len(paths)} 个文件")

    def _clear_embed_audio(self):
        self.embed_audio.clear()
        self.embed_listbox.delete(*self.embed_listbox.get_children())
        self.embed_count_label.configure(text="")

    def _delete_embed_selected(self):
        self._delete_from_list(self.embed_listbox, self.embed_audio, self.embed_count_label)

    # ── 检测音频列表 ──
    def _add_detect_audio(self):
        paths = filedialog.askopenfilenames(
            title="选择音频", filetypes=[("音频文件", "*.wav *.mp3 *.flac *.ogg *.aiff *.aif *.m4a *.wma *.opus"), ("所有文件", "*.*")])
        self._add_to_list(paths, self.detect_audio, self.detect_listbox, self.detect_count_label, "检测列表")

    def _add_detect_folder(self):
        paths = self._scan_folder()
        if paths:
            self._add_to_list(paths, self.detect_audio, self.detect_listbox, self.detect_count_label, "检测列表")

    def _clear_detect_audio(self):
        self.detect_audio.clear()
        self.detect_listbox.delete(*self.detect_listbox.get_children())
        self.detect_count_label.configure(text="")

    def _delete_detect_selected(self):
        self._delete_from_list(self.detect_listbox, self.detect_audio, self.detect_count_label)

    # ── 通用列表操作 ──
    def _scan_folder(self):
        folder = filedialog.askdirectory(title="选择音频文件夹")
        if not folder:
            return []
        paths = []
        for root, dirs, files in os.walk(folder):
            for f in files:
                if Path(f).suffix.lower() in AUDIO_EXTS:
                    paths.append(os.path.join(root, f))
        if not paths:
            messagebox.showinfo("提示", "所选文件夹中未找到音频文件")
        return paths

    def _add_to_list(self, paths, data_list, listbox, count_label, tag):
        existing = {os.path.normpath(p) for p, _ in data_list}
        added = 0
        for p in paths:
            p = os.path.normpath(p)
            if p in existing:
                continue
            size_mb = os.path.getsize(p) / 1_048_576
            iid = listbox.insert('', END, values=(Path(p).name, f"{size_mb:.1f} MB", ""))
            data_list.append((p, iid))
            existing.add(p)
            added += 1
        count_label.configure(text=f"共 {len(data_list)} 首")

    def _delete_from_list(self, listbox, data_list, count_label):
        selected = listbox.selection()
        if not selected:
            return
        for iid in selected:
            listbox.delete(iid)
        data_list[:] = [(p, i) for (p, i) in data_list if i not in selected]
        count_label.configure(text=f"共 {len(data_list)} 首")

    def _close(self):
        if not self.busy:
            self.root.destroy()
        elif not self.closing and messagebox.askyesno("退出", "停止任务并在当前步骤完成后退出？"):
            self.closing = True
            self._stop()

    def _poll(self):
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "result":
                iid, result = value
                if self.detect_listbox.exists(iid):
                    self.detect_listbox.set(iid, "watermark", result)
            elif kind == "progress":
                self.progress["value"] = value
            elif kind == "done":
                self.busy = False
                if self.closing:
                    self.root.destroy()
                    return
                self._pause_event.clear()
                self.start_btn.configure(state=NORMAL, text="开始嵌入")
                self.detect_btn.configure(state=NORMAL)
                self.pause_btn.configure(state=DISABLED, text="暂停")
                self.stop_btn.configure(state=DISABLED)
                self.file_status.set(value)
                self._log(value)
            else:
                self._log(value)
        self.root.after(50, self._poll)

    def _launch(self, work, *args):
        if self.busy:
            return
        self.busy = True
        self._stop_event.clear()
        self._pause_event.clear()
        self.start_btn.configure(state=DISABLED)
        self.detect_btn.configure(state=DISABLED)
        self.progress["value"] = 0
        self.file_status.set("处理中")
        key = Path(self.key_path.get())

        def worker():
            try:
                status = work(ensure_key(key), *args)
            except Exception as exc:
                status = f"任务失败 {exc}"
            self.events.put(("done", status))

        threading.Thread(target=worker, daemon=True).start()

    def _detect_all(self):
        if not self.detect_audio:
            return messagebox.showinfo("提示", "请先添加音频文件")
        if not Path(self.key_path.get()).is_file():
            return messagebox.showerror("缺少密钥", "请先选择嵌入时使用的密钥。")
        self._launch(self._detect, list(self.detect_audio), self.legacy.get())

    def _detect(self, key, items, legacy):
        errors = 0
        for idx, (src, iid) in enumerate(items, 1):
            if self._cancelled():
                return "检测已终止"
            try:
                payload = detect(src, key)
                result = hex_to_name(payload, legacy) if payload else "未检出"
            except Exception as exc:
                result = "检测失败"
                errors += 1
                self.events.put(("log", str(exc)))
            self.events.put(("result", (iid, result)))
            self.events.put(("progress", idx * 100 / len(items)))
            self.events.put(("log", f"{Path(src).name} → {result}"))
        return f"检测结束，失败 {errors} 项"

    def _browse_out(self):
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self.out_var.set(path)

    def _browse_source(self):
        path = filedialog.askdirectory(title="选择文件夹（其名称作为输出文件夹名称）")
        if path:
            self.delivery_name.set(os.path.basename(path))

    def _browse_extra(self):
        path = filedialog.askdirectory(title="选择文件夹（其名称作为输出文件夹层级名称）")
        if path:
            self.extra_level_name.set(os.path.basename(path))

    def status_var_set(self, msg):
        self.file_status.set(msg)

    # ═══════════════════ 嵌入流程 ═══════════════════
    def _start(self):
        if self._pause_event.is_set():
            self._pause_event.clear()
            self.pause_btn.configure(state=NORMAL)
            self.start_btn.configure(state=DISABLED, text="开始嵌入")
            self.file_status.set("处理中")
            return
        if self.busy:
            return
        try:
            names = read_names(self.fans_path.get())
            if not self.embed_audio or not self.out_var.get().strip():
                raise ValueError("请选择音频和输出目录")
            delivery = component(self.delivery_name.get().strip() or "水印音频")
            extra = self.extra_level_name.get().strip()
            if extra or self.compress_extra_var.get():
                component(extra)
            groups = {}
            seen = set()
            for src, _ in self.embed_audio:
                path = Path(src).resolve()
                group = component(path.parent.name or "音频")
                identity = (group.casefold(), component(path.stem).casefold())
                if identity in seen:
                    raise ValueError(f"输出文件重名，请重命名 {path}")
                seen.add(identity)
                groups.setdefault(group, []).append(path)
            remote = ""
            if self.cloud_enabled.get():
                remote = self.cloud_remote.get().strip()
                if not re.fullmatch(r"[\w][\w .-]*", remote):
                    raise ValueError("请检查 rclone 远程名称")
                remote = remote_prefix(remote, self.cloud_path.get())
            folder = Path(self.out_var.get().strip()) / f"{delivery}_{len(names)}个标识"
        except (ValueError, OSError) as exc:
            return messagebox.showerror("无法开始", str(exc))
        self.pause_btn.configure(state=NORMAL)
        self.stop_btn.configure(state=NORMAL)
        self._launch(self._process, names, groups, folder, extra, self.fmt_var.get(),
                     self.compress_var.get(), self.compress_source_var.get(),
                     self.compress_extra_var.get(), remote)

    def _pause(self):
        self._pause_event.set()
        self.pause_btn.configure(state=DISABLED)
        self.start_btn.configure(state=NORMAL, text="继续")
        self.file_status.set("当前步骤结束后暂停")

    def _stop(self):
        self._stop_event.set()
        self._pause_event.clear()
        self.start_btn.configure(state=DISABLED)
        self.pause_btn.configure(state=DISABLED)
        self.file_status.set("当前步骤结束后终止")

    def _cancelled(self):
        while self._pause_event.is_set():
            if self._stop_event.wait(0.1):
                return True
        return self._stop_event.is_set()

    def _process(self, key, names, groups, folder, extra, fmt, single, grouped, outer, remote):
        total = len(names) * sum(map(len, groups.values()))
        done = ok = upload_errors = 0
        root = folder
        counter = 1
        while True:
            try:
                root.mkdir(parents=True)
                break
            except FileExistsError:
                counter += 1
                root = folder.with_name(f"{folder.name}_{counter}")
        self.events.put(("log", f"输出目录 {root}"))
        for name in names:
            base = root / name / extra
            outputs = []
            complete = True
            for group, tracks in groups.items():
                folder = base / group
                folder.mkdir(parents=True)
                files = []
                for src in tracks:
                    if self._cancelled():
                        return "任务已终止"
                    dest = folder / f"{src.stem}.{fmt}"
                    self.events.put(("log", f"{name} → {src.name}"))
                    try:
                        embed(src, dest, name, key)
                        if single:
                            target = dest.with_suffix(".zip")
                            with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
                                archive.write(dest, dest.name)
                            dest.unlink()
                            dest = target
                        files.append(dest)
                        ok += 1
                    except Exception as exc:
                        complete = False
                        self.events.put(("log", f"处理失败 {exc}"))
                    done += 1
                    self.events.put(("progress", done * 100 / total))
                if self._cancelled():
                    return "任务已终止"
                outputs.extend([pack(folder, files)] if grouped and files else files)
            if outer and complete:
                pack(base, outputs)
            if self._cancelled():
                return "任务已终止"
            if remote and complete:
                try:
                    subprocess.run(["rclone", "copy", str(root / name), f"{remote}{name}",
                                    "--immutable"], check=True, timeout=300,
                                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    self.events.put(("log", "已上传，本地文件保留"))
                except (OSError, subprocess.SubprocessError) as exc:
                    upload_errors += 1
                    self.events.put(("log", f"上传失败 {exc}"))
        return f"生成 {ok}/{total}，上传失败 {upload_errors} 次"


def main():
    app = App()
    if sys.argv[1:] == ["--self-test"]:
        import tempfile
        from watermark import FFMPEG, run, name_to_hex
        app.root.withdraw()
        app.root.update()
        try:
            with tempfile.TemporaryDirectory() as td:
                source = Path(td) / "原始音频.wav"
                run(FFMPEG, "-f", "lavfi", "-i", "anoisesrc=d=60:r=44100:a=0.2:seed=101", source)
                key = ensure_key()
                for ext in ("wav", "flac", "mp3"):
                    out = Path(td) / ("水印样本." + ext)
                    embed(source, out, "测试测试", key)
                    if detect(out, key) != name_to_hex("测试测试"):
                        raise RuntimeError(f"{ext} 回读失败")
        finally:
            app.root.destroy()
        return
    app.root.mainloop()

if __name__ == "__main__":
    main()
