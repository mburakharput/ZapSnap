# Aşama 23 — Dünya uydu kataloğu

Uydu Kataloğu → Dünya uydu transponderleri penceresi, ayrı RF kataloğunu daha kullanılabilir hale getirir:

- Uydu/bant, DVB sistemi, polarizasyon ve çok sözcüklü metin araması birlikte uygulanır.
- Görünen kayıt sayısı, sayısal sıralama ve tek tıkla filtre temizleme.
- Filtrelenmiş ve sıralanmış kayıtları CSV olarak dışa aktarma; kHz, symbol/s ve ek XML öznitelikleri korunur. Formül hücreleri etkisizleştirilir; mevcut dosyanın üzerine yazılmaz.
- Önbellekte SHA-256 ile ilişkilendirilmiş kaynak ve yerel kontrol zamanı. Eski önbellekler okunabilir; kaynak bilgisi tahmin edilmez.
- XML üretim tarihi, kaynağın saat dilimi belirtilmemiş beyanı olarak gösterilir. Geçerli tarih olmadan güncellik iddia edilmez.
- Önceki doğrulanmış OpenPLi önbelleğinden daha eski tarihli veya transponder/uydu-bant sayısı %30'dan fazla azalan çevrimiçi güncelleme reddedilir. Bozuk XML önceki önbelleği değiştirmez.
- Sabit HTTPS kaynak, yönlendirme reddi. Kullanıcı isterse pencere açıkken ve yeniden açıldığında 24 saatte bir güncellemeyi kontrol eder. Varsayılan kapalı; uygulama/pencere kapalıyken ağ işlemi yapılmaz.

## Gerçek kaynak doğrulaması

[OpenPLi/tuxbox-xml, 177431b55402f597bc735967667390b199a9d3e1](https://github.com/OpenPLi/tuxbox-xml/blob/177431b55402f597bc735967667390b199a9d3e1/xml/satellites.xml), XML üretim beyanı 26.12.2026 08:34:03.
209 uydu/bant, 3.293 transponder (628 DVB-S, 2.665 DVB-S2; H: 1.415, V: 1.312, R: 292, L: 274).
Türksat 42.0E Ku/Ka bantları 57 transponder içerir. Bu sayılar bu kaynak sürümüne aittir, tüm gerçek dünya yayınlarının kapsandığı anlamına gelmez.

Örnek XML yeniden dağıtılmaz. Sabit SHA-256 ve sayım manifestiyle yerel kopya doğrulanabilir:

```text
python -m zapsnap_world_catalog_regression /yerel/satellites.xml
```

Küresel TV/radyo hizmet listesi (isim, SID, şifreleme), ayrı yetkili veri kaynağı gerektirir. Mevcut Türksat hizmet kataloğuna ya da açık kanal dosyalarına yazılmaz. Samsung SCM 1001/1101 formatları için doğrulanabilir gerçek örnek bulunmadığından bu aşamada okuyucu eklenmedi. 
