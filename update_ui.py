"""Small UI adapters; network and hashing run outside the UI thread."""
import queue,threading

def install_tk(root,config,updater):
    import tkinter as tk
    from tkinter import ttk,messagebox
    button=ttk.Button(root,text='Güncellemeleri denetle')
    button.pack(side='bottom',anchor='e',padx=10,pady=4)
    events=queue.Queue()
    def worker(fn):
        try: events.put((True,fn()))
        except Exception as exc: events.put((False,str(exc)))
    def start(fn,kind):
        button.configure(state='disabled');threading.Thread(target=worker,args=(fn,),daemon=True).start()
        root.after(100,lambda:poll(kind))
    def poll(kind):
        try:ok,value=events.get_nowait()
        except queue.Empty:root.after(100,lambda:poll(kind));return
        button.configure(state='normal')
        if not ok:messagebox.showerror('Güncelleme',value,parent=root);return
        if kind=='check':
            if value is None:messagebox.showinfo('Güncelleme','Daha yeni yayımlanmış sürüm bulunamadı.',parent=root);return
            if messagebox.askyesno('Yeni sürüm',value['version']+' sürümü bulundu. Doğrulanmış kurulumu indirmek ister misin?',parent=root):
                start(lambda:updater.download(config,value),'download')
        elif messagebox.askyesno('Kurulum hazır','Çalışmanı kaydet ve uygulamayı kapat. Kurulum sihirbazı açılsın mı?',parent=root):
            updater.launch(value)
    button.configure(command=lambda:start(lambda:updater.check(config),'check'))
    return button
