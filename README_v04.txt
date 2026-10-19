TV KANAL DÜZENLEYİCİ v0.4
========================
Gereksinim: Windows + Python 3.10 veya üzeri (ek paket gerekli değil).
Başlat: kanal_editor_v04.py dosyasını Python ile çalıştırın.

GERÇEK TÜRKSAT TESTİ
1. TV Kanal Düzenleyici v0.4'ü açın.
2. Aç -> Turksat_42E_Tum_Kayitlar_v03.json dosyasını seçin.
3. Şifre durumu: Tümü / Şifresiz / Şifreli / Bilinmiyor.
4. Şifre sistemi: BISS, NDS, Irdeto vb. veri kaynağındaki değerler.
5. Uydu sütunu ve Frekans sütunu kutucukları ile gösterimi özelleştirin.
6. Kanala tıklayın; sağ panelde Uydu, Frekans (MHz), Polarizasyon, Sembol oranı, FEC, PID, şifreleme bilgileri görünür.

ÖNEMLİ
- Şifreleme türü dışa aktarılan frekans listesinden gelir. Uydu verisi yoksa boş değer gösterilir.
- Format HD gerçek 1920x1080 çözünürlük ölçümü değildir. Radyo RD olarak sınıflandırılır.
- M3U dosyasına uydu frekansı yazmak cihaz veritabanı oluşturmaz. Harici alıcı dosyalarına geri yazma henüz desteklenmiyor.
- JSON ve CSV teknik meta verileri korur. M3U yalnızca yayın URL'si olan listeler için uygundur.
- Her kaydetme hedefinin üzerine yazılmasından önce zaman damgalı .bak yedeği oluşturulur.
- Çalışan önceki v0.3'ü ayrı saklayın.
- Otomatik logo güncelleme ve kategori işlevleri v0.3'ten taşınmıştır.

Test: python test_tv_v04.py
