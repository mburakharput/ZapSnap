"""Main-menu update checks, quiet startup checks and safe install handoff."""
import queue,threading

def install_tk(root,config,updater,close_for_update=None,auto_check=True,auto_delay_ms=5000):
    import tkinter as tk
    from tkinter import ttk,messagebox
    events=queue.Queue();state=dict(busy=False,alive=True,item=None,announced=set());timers=set()
    button=ttk.Button(root,text='Güncellemeleri kontrol et');button.pack(side='bottom',anchor='e',padx=10,pady=4)
    current=root.cget('menu');bar=root.nametowidget(current) if current else tk.Menu(root)
    if not current:root.configure(menu=bar)
    menu=tk.Menu(bar,tearoff=False);bar.add_cascade(label='Güncellemeler',menu=menu);menu_index=bar.index('end')
    menu.add_command(label='Güncellemeleri kontrol et',command=lambda:check(False))
    menu.add_command(label='Güncelleştir',command=lambda:offer(state['item']),state='disabled')
    def schedule(delay,fn):
        if not state['alive']:return
        handle=None
        def run():timers.discard(handle);fn() if state['alive'] else None
        handle=root.after(delay,run);timers.add(handle)
    def refresh():
        item=state['item'];enabled=not state['busy']
        button.configure(state='normal' if enabled else 'disabled',text=('Güncelleştir · '+item['version']) if item else 'Güncellemeleri kontrol et')
        menu.entryconfigure(0,state='normal' if enabled else 'disabled')
        menu.entryconfigure(1,state='normal' if enabled and item else 'disabled',label=('Güncelleştir · '+item['version']) if item else 'Güncelleştir')
        bar.entryconfigure(menu_index,label='Güncellemeler · Yeni sürüm' if item else 'Güncellemeler')
    def start(fn,kind,background=False):
        if state['busy'] or not state['alive']:return
        state['busy']=True;refresh()
        def worker():
            try:events.put((True,fn()))
            except Exception as exc:events.put((False,str(exc)))
        threading.Thread(target=worker,daemon=True).start();schedule(80,lambda:poll(kind,background))
    def offer(item):
        if not item or state['busy']:return
        if messagebox.askyesno('Güncelleme mevcut',item['version']+' sürümüne güncelleştirilsin mi? Çalışmanı kaydet. Uygulama güvenli biçimde kapanacak ve güncelleme tamamlanınca yeniden açılacak.',parent=root):
            start(lambda:updater.download_for_install(config,item),'install')
    def apply(command):
        launched=[False]
        def destroyed(event):
            if event.widget is not root or launched[0]:return
            launched[0]=True
            try:updater.launch_prepared(command)
            except Exception:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,'Güncelleme başlatılamadı. Uygulamayı yeniden açıp tekrar deneyin.','Güncelleme',16)
        binding=root.bind('<Destroy>',destroyed,add='+')
        try:
            accepted=close_for_update() if close_for_update else root.destroy()
            if accepted is False or (accepted is not True and state['alive']):
                root.unbind('<Destroy>',binding)
        except Exception as exc:
            if state['alive']:
                root.unbind('<Destroy>',binding);messagebox.showwarning('Güncelleme',str(exc),parent=root)
    def poll(kind,background):
        try:ok,value=events.get_nowait()
        except queue.Empty:schedule(80,lambda:poll(kind,background));return
        state['busy']=False
        if not ok:
            refresh()
            if not background:messagebox.showerror('Güncelleme',value,parent=root)
            return
        if kind=='install':refresh();apply(value);return
        state['item']=value;refresh()
        if value:
            if background:
                if value['version'] not in state['announced']:
                    state['announced'].add(value['version']);messagebox.showinfo('Güncelleme mevcut',value['version']+' sürümü hazır. Ana menüde Güncellemeler → Güncelleştir seçeneğini kullanabilirsin.',parent=root)
            else:offer(value)
        elif not background:messagebox.showinfo('Güncelleme','Daha yeni yayımlanmış sürüm bulunamadı.',parent=root)
    def check(background=False):start(lambda:updater.check(config),'check',background)
    def automatic():
        check(True);schedule(6*60*60*1000,automatic)
    def cleanup(event):
        if event.widget is not root:return
        state['alive']=False
        for handle in list(timers):
            try:root.after_cancel(handle)
            except tk.TclError:pass
        timers.clear()
    root.bind('<Destroy>',cleanup,add='+');button.configure(command=lambda:offer(state['item']) if state['item'] else check(False))
    if auto_check:schedule(auto_delay_ms,automatic)
    return button

