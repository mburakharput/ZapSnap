# TV Kanal Düzenleyici v0.4.6

Python ve Tkinter ile M3U/M3U8, JSON ve CSV kanal listelerini düzenleyen masaüstü prototipi.

## Çalıştırma

Windows üzerinde Python 3.10 veya üzeri gerekir; ek paket gerekmez.

```powershell
python kanal_editor_v046.py
```

Uygulamada **Aç** ile kendi listenizi veya `Turksat_42E_Tum_Kayitlar_v03.json` örnek verisini seçin. Kanal bilgilerini, kategorileri, favorileri ve sıralamayı düzenleyebilirsiniz.

JSON ve CSV teknik meta verileri korur. M3U dışa aktarma için yayın URL'si gerekir. Uydu alıcılarının cihaz veritabanına geri yazma desteklenmez. Mevcut bir hedef dosyaya kaydetmeden önce zaman damgalı `.bak` yedeği oluşturulur.

## Sürümler ve doğrulama

`kanal_editor_v046.py` özgün v0.4.6 dosyasıdır; kaynak kodu değiştirilmeden korunmuştur. Önceki Python sürümleri, eski README, test dosyası ve örnek veri de yedekleme amacıyla saklanır.

v0.4 testleri, v0.4.6 modülü ve yerel örnek veri kullanılarak çalıştırıldı: veri kontrolleri, JSON/CSV kaydetme ve yeniden okuma, bilinmeyen şifreleme/radyo sınıflandırması başarılıdır. Eski test dosyası doğrudan çalıştırıldığında v0.4 modülünü ve eski bir veri yolunu kullanır.

Bu kontroller arayüzün tamamını veya tüm kanal sınıflandırmalarının doğruluğunu doğrulamaz. Önceki kullanıcı geri bildirimlerinde sınıflandırma sorunları bildirilmiştir.
