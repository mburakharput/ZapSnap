# Aşama 18 — Panasonic SVL ve salt okunur dosya incelemesi

Aşama 17'nin GitHub'daki doğrulanmış commit'i 10fb3158c0dbcb10c2c9e2ab9e74c03743e7e87e temel alınmıştır.

- Panasonic'in CRC-32 doğrulamalı iki SVL zarfı ve bunların DVB-S/C SVL/TSL SQLite şeması için bağımsız, bellekte çalışan okuyucu eklendi.
- Cihaz matrisi, biçim belgeleri, iki örnek için gerçek regresyon beklentileri ve CRC tanılama kodu güncellendi.
- Qt Cihaz Formatları sayfasına arka planda çalışan salt okunur dosya incelemesi eklendi. Kanal adı önizlemesi varsayılan kapalı; mevcut düzenleme listesi değiştirilmez.
- Gerçek cihaz dosyaları/yardımcı dosyalar depoya veya kaynak paketine katılmadı. Geri yazma kapalıdır.

## Doğrulama

- Kablo yedeği: 465 dijital kanal, 161 radyo; uydu yedeği: 1.187 dijital kanal, 159 radyo. İki örnekte 100'er boş analog yer tutucusu hariç tutuldu.
- 21/21 gerçek örnek regresyonu geçti: 19 okunabilir ana dosya, 2 bağımsız kanal kaynağı olmayan Philips yardımcı dosyası. Dosyalar işlemden sonra SHA-256 ile yeniden doğrulandı.
- 10 yeni test başarılı (8 sentetik cihaz okuma/güvenlik testi, 2 Qt entegrasyon sözleşmesi).
- Yerel genel keşif: 379 test; 364 başarılı, 9 atlama, 6 önceki Tkinter ekran hatası (DISPLAY yok). Yeni hata görülmedi. Gerçek Windows ve PySide6 pencere kabulü bu ortamda yapılmadı.
- Sembol oranı/polarizasyon, diğer Panasonic varyantları ve cihaz yazımı doğrulanmadığı için eklenmedi.

[Panasonic teknik kapsamı](docs/PANASONIC-SVL.md)
