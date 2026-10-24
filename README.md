# Kanal-i-zasyon v0.5.4

Yumuşak renkler ve sade kontrollerle Windows kanal listesi düzenleyicisi.

![Kanal-i-zasyon logosu](assets/kanal-i-zasyon.png)

## Hazır uygulama

Depodaki **Kanal-i-zasyon-v0.5.4.zip** paketini indirip klasöre çıkarın, `Kanal-i-zasyon.exe` dosyasına çift tıklayın. Python kurulumu gerekmez. Bu sürümde beyaz yüzeyler, adaçayı vurgular, açık mavi tablo satırları ve dar pencerede sekmeli araçlar bulunur.

## Kaynaktan çalıştırma

Python 3.13 önerilir (SQLite bellek okuyucuları için Python 3.11+ gerekir).

```powershell
python -m pip install -r requirements.txt
python kanal_editor_v046.py
```

Giriş dosyasının adı geçmiş sürümlerle uyum için korunmuştur; uygulama başlığında v0.5.4 görünür. Önceki v0.4 kaynakları arşiv amacıyla depoda durur.

## İşlevler ve sınırlar

- Dosyayı pencereye bırakarak veya Dosya Aç ile yükleyin; desteklenen içerikler uzantıdan bağımsız tanınır.
- Kaydırılabilir kanal tablosu, sütun gizleme/gösterme, arama ve filtreler.
- Küçük pencerede liste/kategori/ayrıntı sekmeleri ve ayrı araç sekmeleri; geniş pencerede üç panel.
- M3U/M3U8, uygulama JSON/CSV, lamedb v4 ve seçili Samsung, LG, TCL, Hisense, Sony, Sharp, VDR biçimleri. Tam sınırlar **DESTEKLENEN-BICIMLER.md** içinde.
- Kaynak cihaz yedeğine yazılmaz. Cihaza geri yüklenebilir yedek üretme desteklenmez. JSON/CSV çalışma kopyalarıdır.
- Otomatik gruplama ve sıralama düğmeleri isteğe bağlıdır; elle düzenlenmiş aktif listenize uygulamayın.

## Doğrulama

15 herkese açık cihaz dışa aktarımıyla okuyucu testleri; JSON/CSV kaydetme ve yeniden açma; arşiv yolu/XML güvenlik kontrolleri; 640–1908 piksel aralığında panel yerleşim geçişleri. Kaynak dosyaların okuma öncesi/sonrası SHA-256 özetleri aynı. EXE açılışı ayrıca kontrol edilir.

Cihaz üzerinde geri yükleme testi yapılmamıştır. Kaynak/test/paketleme dosyalarının tam düzeni **Kanal-i-zasyon-Kaynak-v0.5.4.zip** içinde saklanır. Bu kaynak paketi kişisel cihaz yedeği veya aktif kanal listesi içermez.

## Sonraya bırakılan işler

Diğer model/firmware biçimleri, salt okunur çalışma modu, gelişmiş favori eşlemesi ve USB picon/logo paketi. Cihaz formatında geri yazma ayrıca doğrulanmadan eklenmeyecek.

## v0.5.4 seçim ve filtreler

Kanal tablosunda Ctrl+A yalnızca görünen satırları seçer; metin kutularındaki Ctrl+A davranışı korunur. Altı filtrede de birden fazla değer işaretlenebilir. Aynı filtrede VEYA, filtreler arasında VE uygulanır. Filtreleri Sıfırla tümünü gösterir. İlişkili üst düğmeler ortak menülerde toplandı, uydu/frekans sütun kontrolleri Sütunlar menüsünde birleştirildi.

Filtreler v0.5.4 itibarıyla ana pencere içinde açılır; aynı anda yalnızca tek filtre listesi görünür. Dışarı tıklama veya Esc ile açık liste kapatılır. Güven başlığı Kategori Eşleşmesi olarak değiştirildi.

Filtreler v0.5.4: Düğmenin hemen altında yalnızca işaretlenebilir seçenekler açılır. Başlık, açıklama, Uygula/Vazgeç düğmeleri kaldırıldı; işaretleme anında uygulanır ve başka seçenekler de işaretlenebilsin diye liste açık kalır. Tümü filtreyi temizler.
