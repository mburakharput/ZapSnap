# PySide6 Aşama 9 — Cihaz formatı gezgini

Bu aşama 8. aşamayı temel alır. Cihaz Formatları ekranına üretici/şema araması,
"Yalnız okunabilir" filtresi, görünür şema özeti ve UTF-8 CSV raporu eklendi.
Sütunlarda cihaza yazma durumu ve şema sınırları açık biçimde gösterilir.
Dosya uzantısı veya marka adına bakarak doğrulanmamış formatlar destekli ilan edilmez.

CSV dışa aktarması cihaz dosyalarına dokunmaz. Formül enjeksiyonuna karşı
Excel'de formül olarak yorumlanabilecek hücre başları kaçışlıdır.

Test: `python -m unittest discover -s tests/unit -p test_device_capability_report.py -v`.
Gerçek Windows PySide6 arayüz testi ve PackPilot derlemesi bu aşamada yapılmamıştır.
