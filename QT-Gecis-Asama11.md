# ZapSnap Qt Geçişi — Aşama 11

## Yeni: güvenli toplu sınıflandırma uygulama

- Qt sınıflandırma sayfasında **Önerileri uygula…** düğmesi ve güven düzeyi seçimi eklendi.
- Varsayılan olarak yalnız **Onaylı / Sözlük / Biçim** önerileri uygulanır; belirsiz önerileri kullanmak ayrı seçim ve onay gerektirir.
- İşlemden önce değişecek/atlanacak kanal sayısı gösterilir; varsayılan düğme **Hayır**dır.
- Önceki rapor geçersizse liste değiştirilmez, raporun yenilenmesi istenir.
- Tüm değişiklikler **tek geri al / ileri al** adımıdır. Özgün cihaz dosyasına yazılmaz.
- `Başlat.bat`, eski Tkinter sürümü ve güncelleme doğrulaması korunmuştur.

## Doğrulama

Python birim testleri ve sözdizimi yerel ortamda kontrol edilebilir. Qt'nin gerçek Windows pencere testi ve PackPilot kabul testi bu ortamda henüz doğrulanmış değildir. Bu aşama bütün ürün yol haritasının tamamlandığı anlamına gelmez.
