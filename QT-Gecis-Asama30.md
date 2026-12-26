# Aşama 30 — Dünya uydu frekans denetimi

- [Cihaz destek tablosu](docs/CIHAZ-DESTEK-TABLOSU.md): mevcut okuma kapsamı ve model/şema bazlı açıklar.
- Uydu kataloğunda fiziksel E/W yörüngesi, ham kaynak konumu, belirtilen bant, FEC, modülasyon ve MIS/PLS/T2-MI alanları ayrı gösterilir.
- Açık kanal listesi, dünya kataloğuyla yörünge, polarizasyon, frekans ve sembol hızı temelinde salt okunur karşılaştırılır. Yakın aday penceresi ±2 MHz ve ±250 ksym/s; bilinmeyen akış bilgisi veya birden fazla aday varsa kesin RF eşleşmesi gösterilmez.
- Sonuçlar süzülebilir ve CSV raporu alınabilir. Cihaz dosyası, kanal sırası ve frekanslar değiştirilmez.

## Kaynak ve sınırlar

OpenPLi satellites.xml, sabit commit 177431b55402f597bc735967667390b199a9d3e1; kaynak tarihi 26.12.2026 08:34:03. 209 kaynak uydu/bant girdisi, 146 fiziksel yörünge, 3.293 transponder (628 DVB-S, 2.665 DVB-S2). C: 1.260, Ku: 982, Ka: 28, belirtilmemiş: 1.023. Kaynakta bulunmayan bant tahmin edilmez. Bu katalog frekans verisidir, bütün TV/radyo servislerinin adları veya RF sinyalinin gerçek zamanlı doğrulanması değildir. RF eşleşmesi servis kimliği eşleşmesi anlamına gelmez. Dünya XML dosyası kaynak pakete yeniden dağıtılmaz; mevcut isteğe bağlı indirme/yerel dosya iş akışı kullanılır.

Yerel sabit kaynak doğrulaması: `python -m zapsnap_world_catalog_regression <satellites.xml>`.

## Yerel doğrulama

70/70 gerçek cihaz örneği ve dünya XML SHA-256/sayım regresyonu geçti. Genel unittest: 446 test, 429 başarılı, 11 atlandı (PySide6 dahil eksik ortam), 6 eski Tk testi DISPLAY yokluğu nedeniyle çalışamadı; mantıksal assertion hatası yok. Windows Qt görsel doğrulaması bekliyor.
