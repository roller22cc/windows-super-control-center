# -*- coding: utf-8 -*-
"""Windows 超级控制中心 v3 | Windows 10/11 | Python 3.9+
标准库即可运行；安装 psutil 可启用更完整的实时硬件监控：pip install psutil
"""
import os, sys, json, time, shutil, platform, subprocess, tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path

APP = 'Windows 超级控制中心'
BASE = Path(os.getenv('APPDATA') or Path.home()) / 'WindowsControlCenter'
BASE.mkdir(parents=True, exist_ok=True)
CONFIG = BASE / 'settings.json'

COMMANDS = [
('系统入口','设置','ms-settings:','打开 Windows 设置主页','运行'),
('系统入口','控制面板','control','打开传统控制面板','运行'),
('系统入口','任务管理器','taskmgr','查看进程、性能和启动应用','运行'),
('系统入口','设备管理器','devmgmt.msc','管理硬件设备和驱动程序','运行'),
('系统入口','磁盘管理','diskmgmt.msc','查看磁盘分区和卷','运行'),
('系统入口','服务管理','services.msc','查看和管理 Windows 服务','运行'),
('系统入口','事件查看器','eventvwr.msc','查看系统和应用程序日志','运行'),
('系统入口','系统信息','msinfo32','查看硬件与系统环境信息','运行'),
('系统入口','网络连接','ncpa.cpl','管理网络适配器','运行'),
('系统入口','程序和功能','appwiz.cpl','卸载或更改已安装程序','运行'),
('系统入口','显示设置','ms-settings:display','打开显示器、分辨率和缩放设置','运行'),
('系统入口','声音设置','ms-settings:sound','打开声音输入和输出设置','运行'),
('系统入口','蓝牙设置','ms-settings:bluetooth','管理蓝牙设备','运行'),
('系统入口','Windows 更新','ms-settings:windowsupdate','检查系统更新','运行'),
('系统入口','启动应用设置','ms-settings:startupapps','管理开机启动应用','运行'),
('系统入口','存储设置','ms-settings:storagesense','查看存储空间和存储感知','运行'),
('文件与维护','临时文件夹','%TEMP%','打开当前用户临时文件目录；请手动确认后再删除','运行'),
('文件与维护','下载文件夹','shell:downloads','打开下载目录','运行'),
('文件与维护','当前用户启动文件夹','shell:startup','打开当前用户启动文件夹','运行'),
('文件与维护','磁盘清理','cleanmgr','启动 Windows 磁盘清理工具','运行'),
('文件与维护','资源监视器','resmon','查看 CPU、内存、磁盘和网络资源','运行'),
('网络诊断','查看 IP 配置','ipconfig /all','查看网卡、IP、网关、DNS 等详细信息','终端'),
('网络诊断','测试网络连通性','ping 目标地址','测试本机到目标主机的网络连通性，替换目标地址','终端'),
('网络诊断','DNS 查询','nslookup 域名','查询域名的 DNS 解析结果','终端'),
('网络诊断','网络路由跟踪','tracert 目标地址','查看到目标主机的网络路径','终端'),
('网络诊断','查看网络端口','netstat -ano','查看网络连接、监听端口和进程 PID','终端'),
('系统诊断','系统文件检查','sfc /scannow','扫描并尝试修复 Windows 受保护系统文件；需管理员终端','终端'),
('系统诊断','磁盘检查','chkdsk','检查文件系统状态；修复操作可能需要管理员权限','终端'),
('系统诊断','电池健康报告','powercfg /batteryreport','生成电池使用情况报告','终端'),
('系统诊断','列出电源计划','powercfg /list','查看系统可用电源方案','终端'),
('系统诊断','查看系统版本','winver','查看 Windows 版本与内部版本号','运行'),
('系统诊断','当前用户','whoami','显示当前登录账户','终端'),
('快捷键','锁定电脑','Win + L','立即锁定 Windows 会话','说明'),
('快捷键','打开设置','Win + I','打开 Windows 设置','说明'),
('快捷键','文件资源管理器','Win + E','打开文件资源管理器','说明'),
('快捷键','显示桌面','Win + D','最小化所有窗口，再按一次恢复','说明'),
('快捷键','运行窗口','Win + R','打开运行对话框','说明'),
('快捷键','任务视图','Win + Tab','查看窗口和虚拟桌面','说明'),
('快捷键','截图','Win + Shift + S','截取屏幕指定区域','说明'),
('快捷键','剪贴板历史','Win + V','查看剪贴板历史，首次可能需要启用','说明'),
('快捷键','表情符号','Win + .','打开表情和符号面板','说明'),
('快捷键','快速链接菜单','Win + X','打开设备管理器、终端、磁盘管理等入口','说明'),
('快捷键','切换应用','Alt + Tab','在已打开应用之间切换','说明'),
('快捷键','任务管理器','Ctrl + Shift + Esc','直接打开任务管理器','说明'),
('快捷键','新建虚拟桌面','Win + Ctrl + D','创建虚拟桌面','说明'),
('快捷键','切换虚拟桌面','Win + Ctrl + 左/右','切换相邻虚拟桌面','说明'),
('快捷键','新建文件夹','Ctrl + Shift + N','在资源管理器中新建文件夹','说明'),
('快捷键','重命名','F2','重命名选中文件或文件夹','说明'),
('快捷键','恢复关闭标签页','Ctrl + Shift + T','恢复最近关闭的浏览器标签页','说明'),
]

try:
    import psutil
except Exception:
    psutil = None

class ControlCenter:
    def __init__(self, root):
        self.root=root; self.root.title(APP + ' V3'); self.root.geometry('1280x820'); self.root.minsize(1020,680)
        self.dark=False; self.cfg=self.load_config(); self.favorites=set(self.cfg.get('favorites', [])); self.custom=self.cfg.get('custom', [])
        self.style=ttk.Style(); self.style.theme_use('clam')
        self.build(); self.apply_theme(); self.refresh_commands(); self.update_monitor()

    def load_config(self):
        try: return json.loads(CONFIG.read_text(encoding='utf-8'))
        except Exception: return {}
    def save_config(self):
        CONFIG.write_text(json.dumps({'favorites':sorted(self.favorites),'custom':self.custom},ensure_ascii=False,indent=2),encoding='utf-8')
    def build(self):
        self.header=tk.Frame(self.root,bg='#17243a',height=82); self.header.pack(fill='x'); self.header.pack_propagate(False)
        tk.Label(self.header,text='Windows 超级控制中心',font=('Microsoft YaHei UI',21,'bold'),fg='white',bg='#17243a').pack(anchor='w',padx=22,pady=(12,0))
        tk.Label(self.header,text='系统监控  ·  快捷操作  ·  指令库  ·  维护工具',font=('Microsoft YaHei UI',10),fg='#c7d2e2',bg='#17243a').pack(anchor='w',padx=24)
        top=tk.Frame(self.root,bg='#f2f4f7'); top.pack(fill='x',padx=16,pady=10)
        ttk.Button(top,text='切换深浅色',command=self.toggle_theme).pack(side='right')
        self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=16,pady=(0,12))
        self.dashboard=tk.Frame(self.tabs); self.library=tk.Frame(self.tabs); self.maintenance=tk.Frame(self.tabs)
        self.processes=tk.Frame(self.tabs)
        self.tabs.add(self.dashboard,text='系统概览'); self.tabs.add(self.library,text='指令中心'); self.tabs.add(self.maintenance,text='维护与工具'); self.tabs.add(self.processes,text='进程查看')
        self.build_dashboard(); self.build_library(); self.build_maintenance(); self.build_processes()
        self.status=tk.StringVar(value='就绪'); tk.Label(self.root,textvariable=self.status,anchor='w',bg='#e4e7ec',fg='#475467',padx=14,pady=6).pack(fill='x')
    def build_dashboard(self):
        f=self.dashboard
        tk.Label(f,text='设备实时状态',font=('Microsoft YaHei UI',16,'bold')).pack(anchor='w',padx=20,pady=(18,8))
        self.metrics=tk.Frame(f); self.metrics.pack(fill='x',padx=18)
        self.metric_labels={}
        for key,title in [('cpu','CPU 使用率'),('memory','内存使用率'),('disk','系统盘使用率'),('network','网络状态')]:
            card=tk.LabelFrame(self.metrics,text=title,padx=14,pady=12); card.pack(side='left',fill='both',expand=True,padx=5,pady=6)
            val=tk.Label(card,text='读取中…',font=('Microsoft YaHei UI',19,'bold')); val.pack(anchor='w')
            sub=tk.Label(card,text='',font=('Microsoft YaHei UI',9)); sub.pack(anchor='w')
            self.metric_labels[key]=(val,sub)
        info=tk.LabelFrame(f,text='系统信息',padx=14,pady=12); info.pack(fill='x',padx=23,pady=14)
        self.sysinfo=tk.Label(info,text='',justify='left',font=('Microsoft YaHei UI',10)); self.sysinfo.pack(anchor='w')
        tk.Label(f,text='提示：安装 psutil 后可显示更完整的 CPU、内存、磁盘与网络数据。',fg='#667085').pack(anchor='w',padx=24)
    def build_library(self):
        bar=tk.Frame(self.library); bar.pack(fill='x',padx=12,pady=12)
        self.query=tk.StringVar(); e=ttk.Entry(bar,textvariable=self.query,width=32); e.pack(side='left',ipady=5); self.query.trace_add('write',lambda *_:self.refresh_commands())
        self.cat=tk.StringVar(value='全部分类'); self.catbox=ttk.Combobox(bar,textvariable=self.cat,state='readonly',width=18,values=['全部分类']+sorted({x[0] for x in COMMANDS})); self.catbox.pack(side='left',padx=8); self.catbox.bind('<<ComboboxSelected>>',lambda _:self.refresh_commands())
        self.fav_only=tk.BooleanVar(value=False); ttk.Checkbutton(bar,text='只看收藏',variable=self.fav_only,command=self.refresh_commands).pack(side='left',padx=8)
        ttk.Button(bar,text='添加自定义命令',command=self.add_custom).pack(side='right')
        cols=('category','name','command','purpose','kind'); self.tree=ttk.Treeview(self.library,columns=cols,show='headings',height=20)
        for c,t,w in [('category','分类',105),('name','名称',150),('command','快捷键 / 指令',220),('purpose','用途',390),('kind','类型',70)]: self.tree.heading(c,text=t); self.tree.column(c,width=w,anchor='w')
        self.tree.pack(fill='both',expand=True,padx=12,pady=(0,8)); self.tree.bind('<<TreeviewSelect>>',self.select_command); self.tree.bind('<Double-1>',lambda _:self.open_selected())
        foot=tk.Frame(self.library); foot.pack(fill='x',padx=12,pady=8)
        ttk.Button(foot,text='复制指令',command=self.copy_selected).pack(side='left'); ttk.Button(foot,text='打开 / 执行安全入口',command=self.open_selected).pack(side='left',padx=8); ttk.Button(foot,text='收藏 / 取消收藏',command=self.favorite_selected).pack(side='left')
        self.detail=tk.StringVar(value='选择一条指令查看详情。终端命令默认只复制，不会自动执行。'); tk.Label(self.library,textvariable=self.detail,anchor='w',justify='left',wraplength=1050).pack(fill='x',padx=14,pady=8)
    def build_maintenance(self):
        f=self.maintenance
        tk.Label(f,text='常用维护入口',font=('Microsoft YaHei UI',16,'bold')).pack(anchor='w',padx=20,pady=(18,10))
        grid=tk.Frame(f); grid.pack(fill='x',padx=16)
        actions=[('打开 Windows 更新','ms-settings:windowsupdate','检查并安装系统更新'),('打开存储设置','ms-settings:storagesense','查看存储占用和清理建议'),('打开启动应用管理','ms-settings:startupapps','管理开机启动应用'),('打开磁盘清理','cleanmgr','启动系统磁盘清理工具'),('打开临时文件夹','%TEMP%','手动检查临时文件；本工具不会自动删除'),('打开任务管理器','taskmgr','查看进程和性能'),('打开设备管理器','devmgmt.msc','检查设备和驱动'),('打开网络设置','ms-settings:network','查看网络状态和连接'),('导出诊断报告','__export_report__','将基础系统信息导出为文本报告')]
        for i,(title,cmd,desc) in enumerate(actions):
            box=tk.LabelFrame(grid,text=title,padx=12,pady=10); box.grid(row=i//2,column=i%2,sticky='nsew',padx=7,pady=7)
            tk.Label(box,text=desc,anchor='w',justify='left').pack(fill='x',pady=(0,8)); ttk.Button(box,text='执行',command=(self.export_diagnostics if cmd=='__export_report__' else lambda c=cmd:self.launch(c))).pack(anchor='e')
        grid.columnconfigure(0,weight=1); grid.columnconfigure(1,weight=1)
        warning=tk.LabelFrame(f,text='安全说明',padx=14,pady=12); warning.pack(fill='x',padx=23,pady=12)
        tk.Label(warning,text='本版本不会自动清理文件、修改注册表、关闭服务或执行高风险命令。系统修复、磁盘修复等命令请在确认用途后，手动以管理员身份运行。',wraplength=1000,justify='left',fg='#9a3412').pack(anchor='w')
    def build_processes(self):
        f=self.processes
        bar=tk.Frame(f); bar.pack(fill='x',padx=14,pady=12)
        tk.Label(bar,text='运行进程（只读）',font=('Microsoft YaHei UI',15,'bold')).pack(side='left')
        ttk.Button(bar,text='刷新进程',command=self.refresh_processes).pack(side='right')
        self.process_tree=ttk.Treeview(f,columns=('pid','name','cpu','memory','status'),show='headings')
        for col,title,width in [('pid','PID',90),('name','进程名称',300),('cpu','CPU %',100),('memory','内存 MB',120),('status','状态',130)]:
            self.process_tree.heading(col,text=title); self.process_tree.column(col,width=width,anchor='w')
        self.process_tree.pack(fill='both',expand=True,padx=14,pady=(0,10))
        self.process_note=tk.StringVar(value='进程列表为只读视图；本工具不会结束进程或更改进程优先级。')
        tk.Label(f,textvariable=self.process_note,anchor='w',fg='#9a3412').pack(fill='x',padx=16,pady=8)
        self.refresh_processes()
    def refresh_processes(self):
        if not hasattr(self,'process_tree'): return
        self.process_tree.delete(*self.process_tree.get_children())
        if not psutil:
            self.process_note.set('需要安装 psutil 才能读取进程列表：python -m pip install psutil')
            return
        entries=[]
        try:
            for proc in psutil.process_iter(['pid','name','memory_info','status']):
                try:
                    info=proc.info; mem=info.get('memory_info')
                    entries.append((info.get('pid',0),info.get('name') or '未知',mem.rss/1024**2 if mem else 0,info.get('status') or '未知'))
                except (psutil.NoSuchProcess,psutil.AccessDenied):
                    continue
            for pid,name,mem,status in sorted(entries,key=lambda x:x[2],reverse=True)[:300]:
                self.process_tree.insert('','end',values=(pid,name,'—',f'{mem:.1f}',status))
            self.process_note.set(f'显示内存占用最高的 {min(len(entries),300)} 个进程（只读）；部分系统进程信息可能因权限而不可见。')
        except Exception as ex:
            self.process_note.set(f'读取进程失败：{ex}')
    def export_diagnostics(self):
        from tkinter import filedialog
        target=filedialog.asksaveasfilename(title='导出系统诊断报告',defaultextension='.txt',filetypes=[('文本文件','*.txt')],initialfile='windows_diagnostics.txt')
        if not target: return
        lines=[APP+' V3 系统诊断报告','',f'系统：{platform.platform()}',f'设备：{platform.node()}',f'Python：{platform.python_version()}']
        if psutil:
            try:
                m=psutil.virtual_memory(); d=psutil.disk_usage(os.getenv('SystemDrive','C:')+'\\' if sys.platform=='win32' else '/')
                lines += [f'CPU 核心数：{psutil.cpu_count(logical=True)}',f'内存：{m.used/1024**3:.2f}/{m.total/1024**3:.2f} GB ({m.percent:.1f}%)',f'系统盘：{d.used/1024**3:.2f}/{d.total/1024**3:.2f} GB ({d.percent:.1f}%)']
            except Exception as ex: lines.append('硬件数据读取失败：'+str(ex))
        try:
            Path(target).write_text('\n'.join(lines)+'\n',encoding='utf-8')
            messagebox.showinfo('导出完成','诊断报告已保存。报告仅包含基础设备与资源数据。')
        except Exception as ex: messagebox.showerror('导出失败',str(ex))
    def refresh_commands(self):
        if not hasattr(self,'tree'): return
        self.tree.delete(*self.tree.get_children()); self.rows=[]; q=self.query.get().lower().strip(); cat=self.cat.get()
        rows=COMMANDS+[(x['category'],x['name'],x['command'],x['purpose'],x['kind']) for x in self.custom]
        for i,row in enumerate(rows):
            key=row[1]+'|'+row[2]
            if cat!='全部分类' and row[0]!=cat: continue
            if self.fav_only.get() and key not in self.favorites: continue
            if q and q not in ' '.join(row).lower(): continue
            self.rows.append(row); self.tree.insert('','end',iid=str(len(self.rows)-1),values=row)
        self.status.set(f'指令库：{len(self.rows)} 条匹配 / {len(rows)} 条总计')
    def selected(self):
        s=self.tree.selection()
        return self.rows[int(s[0])] if s else None
    def select_command(self,_=None):
        r=self.selected()
        if r:self.detail.set(f'{r[1]}  |  {r[2]}  |  用途：{r[3]}')
    def copy_selected(self):
        r=self.selected()
        if not r: messagebox.showinfo('提示','请先选择一条指令'); return
        self.root.clipboard_clear(); self.root.clipboard_append(r[2]); self.status.set('已复制：'+r[2])
    def open_selected(self):
        r=self.selected()
        if not r: messagebox.showinfo('提示','请先选择一条指令'); return
        if r[4]=='说明': messagebox.showinfo(r[1],f'快捷键：{r[2]}\n用途：{r[3]}'); return
        if r[4]=='终端':
            self.root.clipboard_clear(); self.root.clipboard_append(r[2]); messagebox.showinfo('已复制终端命令',f'命令已复制：\n{r[2]}\n\n为避免误操作，本软件不会自动执行终端命令。'); return
        self.launch(r[2])
    def launch(self,cmd):
        try:
            # Validate before showing any confirmation UI. Only dispatch known,
            # catalogued launch targets; never pass arbitrary custom text to
            # ShellExecute/os.startfile where file associations may invoke handlers.
            if not isinstance(cmd, str) or not cmd.strip() or len(cmd) > 2048:
                raise ValueError('打开目标无效。')
            if any(ord(char) < 32 or ord(char) == 127 for char in cmd):
                raise ValueError('打开目标包含非法控制字符。')
            target = cmd.strip()
            allowed = {entry[2] for entry in COMMANDS if entry[4] == '运行'}
            if target not in allowed:
                raise ValueError('打开目标不在内置安全白名单中。')
            if not messagebox.askyesno('确认打开',f'将通过 Windows 打开以下入口：\n\n{target}\n\n继续吗？'):
                return
            if sys.platform != 'win32':
                messagebox.showwarning('平台限制','此操作仅支持 Windows 10/11')
                return
            if target.startswith('ms-settings:'):
                os.startfile(target)
            elif target.startswith('shell:') or target.startswith('%'):
                subprocess.Popen(['explorer.exe', target], shell=False)
            elif target.lower() in {'control', 'taskmgr', 'cleanmgr', 'resmon', 'winver'} or target.lower().endswith(('.msc', '.cpl')):
                subprocess.Popen([target], shell=False)
            else:
                subprocess.Popen([target], shell=False)
            self.status.set('已发送打开请求：'+target)
        except Exception as ex:
            messagebox.showerror('打开失败',str(ex))
    def favorite_selected(self):
        r=self.selected()
        if not r: return
        key=r[1]+'|'+r[2]
        if key in self.favorites:self.favorites.remove(key); msg='已取消收藏'
        else:self.favorites.add(key); msg='已加入收藏'
        self.save_config(); self.status.set(msg); self.refresh_commands()
    def add_custom(self):
        name=simpledialog.askstring('新增命令','命令名称：',parent=self.root)
        if not name:return
        cmd=simpledialog.askstring('新增命令','命令或快捷键：',parent=self.root)
        if not cmd:return
        purpose=simpledialog.askstring('新增命令','用途说明：',parent=self.root) or '自定义命令'
        kind='终端' if any(cmd.lower().startswith(x) for x in ['ipconfig','ping','sfc','chkdsk','netstat','powercfg','tasklist','whoami','dir','tracert','nslookup']) else '运行'
        self.custom.append({'category':'自定义','name':name,'command':cmd,'purpose':purpose,'kind':kind}); self.save_config()
        cats=list(self.catbox['values'])
        if '自定义' not in cats:self.catbox['values']=cats+['自定义']
        self.cat.set('自定义'); self.refresh_commands()
    def update_monitor(self):
        if psutil:
            cpu=psutil.cpu_percent(interval=None); mem=psutil.virtual_memory(); disk=psutil.disk_usage(os.getenv('SystemDrive','C:')+'\\' if sys.platform=='win32' else '/')
            net=psutil.net_io_counters()
            self.metric_labels['cpu'][0].config(text=f'{cpu:.0f}%'); self.metric_labels['cpu'][1].config(text=f'{psutil.cpu_count(logical=True)} 个逻辑处理器')
            self.metric_labels['memory'][0].config(text=f'{mem.percent:.0f}%'); self.metric_labels['memory'][1].config(text=f'{mem.used/1024**3:.1f} / {mem.total/1024**3:.1f} GB')
            self.metric_labels['disk'][0].config(text=f'{disk.percent:.0f}%'); self.metric_labels['disk'][1].config(text=f'{disk.used/1024**3:.1f} / {disk.total/1024**3:.1f} GB')
            self.metric_labels['network'][0].config(text='在线接口'); self.metric_labels['network'][1].config(text=f'累计接收 {net.bytes_recv/1024**2:.0f} MB')
        else:
            for k in ('cpu','memory','disk'):
                self.metric_labels[k][0].config(text='未启用'); self.metric_labels[k][1].config(text='安装 psutil 启用实时监控')
            self.metric_labels['network'][0].config(text='可用'); self.metric_labels['network'][1].config(text='网络监控需安装 psutil')
        self.sysinfo.config(text=f'操作系统：{platform.system()} {platform.release()}    版本：{platform.version()}\n设备名称：{platform.node()}    Python：{platform.python_version()}\n程序配置目录：{BASE}')
        self.root.after(1800,self.update_monitor)
    def toggle_theme(self): self.dark=not self.dark; self.apply_theme()
    def apply_theme(self):
        bg='#101828' if self.dark else '#f2f4f7'; fg='#f2f4f7' if self.dark else '#344054'
        self.root.configure(bg=bg)
        for w in (self.dashboard,self.library,self.maintenance,self.processes): w.configure(bg=bg)
        self.style.configure('TNotebook',background=bg); self.style.configure('TNotebook.Tab',padding=(16,8))
        self.style.configure('Treeview',background='#1d2939' if self.dark else 'white',fieldbackground='#1d2939' if self.dark else 'white',foreground=fg)
        self.style.configure('Treeview.Heading',background='#344054' if self.dark else '#e4e7ec',foreground=fg)
        self.status.set('深色主题' if self.dark else '浅色主题')

if __name__=='__main__':
    root=tk.Tk(); ControlCenter(root); root.mainloop()
