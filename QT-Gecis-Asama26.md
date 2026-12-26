# Aşama 26 — Philips ChannelMap 30 ikili kanal listeleri

- Orijinal adlarıyla `CableDb.bin` (156 bayt kayıt) ve `SatelliteDb.bin` (212 bayt kayıt) doğrudan salt okunur içe aktarılır.
- Başlık, kayıt boyutu ve sınırları, benzersiz kayıt kimliği ve sıra numarası, sayısal alanlar doğrulanır. Ham kayıtlar korunur; cihaz biçiminde geri yazma kapalıdır.
- DVB-C/S, TV/radyo, frekans, sembol oranı, servis/taşıma/ağ kimlikleri, kilit, şifreleme bayrağı; ayrıca DVB-S için uydu adı, yörünge ve polarizasyon. Tip 3 kayıtların güvenilir olmayan isimleri adsız servis olarak görünür.
- Favori bilgisi bilinmiyor; eşlik eden veritabanları, dolu karasal ve analog örnekler, diğer ikili sürümler ve çoklu dosya geri yazması doğrulanmadı. CRC doğrulaması iddia edilmez; bu profilde doğrulanan yapısal kontroller kullanılır.
- Gerçek örnekler: 449 kablo (135 radyo), 797 uydu (89 radyo), boş karasal dosyanın reddi. Kablo eşlikçi SQLite tablosunda 450 kayıt bulunması nedeniyle 449 kayıtlı ikili dosya bağımsız okunur; çoklu dosya toplamı veya senkronizasyonu iddia edilmez.
- Örnekler ChanSort açık test korpusunun `8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987` sürümünden doğrulandı; örnek dosyalar depoya eklenmez. SHA-256 manifesti: `data/philips-binary-regression.json`.

Yerel örnek klasöründe manifestteki göreli yolları koruyarak:

```sh
python -m zapsnap_real_fixture_regression --root PATH --philips-binary
python -m unittest tests.devices.test_philips_binary -v
```

Yerel doğrulama: cihaz regresyonu 61/61, dünya uydu kataloğu 209 uydu/bant ve 3.293 transponder, yeni birim testleri 5/5. Genel test paketi 427: 411 başarılı, 10 atlandı, ekran ortamı eksikliği nedeniyle önceki 6 Tk testi hata verdi. Gerçek Windows Qt arayüz testi ve fiziksel cihaz geri yazması yapılmadı.
