# ZapSnap uydu kataloğu — güncelleme protokolü

Bu modül **yerel, salt okunur** uydu/frekans kataloğunu görüntüler. Başlangıçta paket içindeki Türksat verileri gösterilir; bunlar **canlı veya güncel olduğu doğrulanmış veriler değildir**.

## Güncelleme

- **Uydu Kataloğu → JSON kataloğu içe aktar:** Açık onayla seçilen yerel JSON sürümünü yükler.
- **Ayarlar → Uydu kataloğu güncellemeleri:** Bir JSON adresi tanımlanabilir. Yalnızca `https://raw.githubusercontent.com/mburakharput/.../*.json` adresleri kabul edilir.
- **Çevrimiçi güncelle:** Ağ çağrısı arka planda yapılır; doğrulama tamamlanmadan önbellek değişmez.
- **24 saatte bir kontrol et:** Kullanıcı tarafından açılır; varsayılan olarak **kapalıdır**. Uygulama açıkken kontrol eder; uygulama kapalıyken arka plan hizmeti oluşturmaz.
- Yeni katalog doğrulanmazsa önceki kayıtlar korunur. **Kanal düzenleyicide açık dosyalar hiçbir durumda otomatik değiştirilmez.**
- Düzenleyicide açık kanal listesinin uydu+kanal adına göre benzersiz eşleşen frekans farkları **yalnızca öneri olarak** gösterilir.

## JSON veri sözleşmesi

```json
{
  "schema": "zapsnap-satellite-catalog-v1",
  "generated_at": "2025-12-01T12:00:00Z",
  "source": "Örnek veri kaynağı — gerçek frekans olarak kullanmayın",
  "records": [
    {
      "name": "Örnek TV",
      "satellite": "Örnek Uydu",
      "orbital_position": "13.0E",
      "frequency_mhz": "11747",
      "polarization": "H",
      "symbol_rate": "27500",
      "fec": "3/4",
      "broadcast_format": "DVB-S2",
      "encryption": "",
      "sid": "",
      "tsid": "",
      "onid": "",
      "language": "",
      "country": "",
      "source": "",
      "checked_at": ""
    }
  ]
}
```

Yukarıdaki kayıt **yalnızca şema örneğidir**, herhangi bir gerçek uydu yayını temsil etmez. Üretim akışını sağlayan kişi, tüm kayıtların doğruluğundan, güncelliğinden ve yeniden dağıtım izninden sorumludur.

Veri sınırları: 32 MiB JSON ve en çok 150.000 kayıt. Kaynak şeması, tarih, zorunlu alanlar ve sayısal frekans doğrulanır. İndirme esnasında yönlendirmeler reddedilir; indirme yetkisi kod çalıştırma veya cihaz dosyası yazma yetkisine dönüşmez. Yerel önbellek atomik değiştirilir, kişisel uygulama veri dizinindedir.

## Dünya transponder kataloğu (Aşama 19–23)

**Uydu Kataloğu → Dünya uydu transponderleri…** ayrı bir salt okunur pencere açar.
- Yerel Enigma2 `satellites.xml` içe aktarımı veya kullanıcı isteğiyle [OpenPLi/tuxbox-xml](https://github.com/OpenPLi/tuxbox-xml) kaynağından güncelleme.
- Kaynak XML verisindeki uydu/bant adı, konum kodu, frekans, polarizasyon, sembol hızı, DVB sistemi, FEC ve modülasyon kodları korunur. Multistream gibi ek öznitelikler ayrıştırıcıda kaybolmaz.
- 26 Aralık 2026 tarihinde alınan OpenPLi örneği: 209 uydu/bant kaydı, 3.293 transponder; SHA-256: `5a503e218e814cc6afb50758b0f15d1adf9cfd8a4f65e91a6378e1589f9cb0c9`.
- İkinci doğrulanmış açık kaynak (27 Aralık 2026 kontrol edildi): [oe-alliance/oe-alliance-tuxbox-common](https://github.com/oe-alliance/oe-alliance-tuxbox-common) (`source='oe-alliance'`): 209 uydu/bant kaydı, 3.325 transponder; SHA-256 öneki: `67b2b17c77ac...` (XML yorumunda üretim tarihi bulunmaz).
- Katalog kaynak verileri paketle birlikte dağıtılmaz; ağ çağrısı kullanıcı tıkladığında veya aşağıdaki isteğe bağlı kontrol etkinse gerçekleşir.
- Uydu/bant, DVB-S/S2/S2X ve polarizasyon filtreleri ile çok sözcüklü RF araması birlikte uygulanır. Görünen transponderler kaynak kHz ve symbol/s birimlerini ve ek XML alanlarını koruyan CSV olarak dışa aktarılabilir; mevcut dosyaya yazılmaz.
- XML üretim tarihi kaynak beyanıdır; saat dilimi ve saha doğruluğu garantisi değildir. SHA-256 ile bağlı yerel kaynak/kontrol metadatası uyuşmazsa kaynak bilinmiyor gösterilir.
- Varsayılan kapalı **Bu pencere açıkken 24 saatte bir kontrol et** seçeneği yeniden açılışta ve açık kaldığında saatlik olarak süreyi kontrol eder; uygulama veya pencere kapalıyken ağ çağrısı yapmaz. Manuel güncelleme her zaman mümkündür. Başarısız girişimler de tekrar deneme aralığına dahildir.
- Önceki OpenPLi sürümünden daha eski tarihli veya kayıt/bant sayısı %30’dan fazla düşen çevrimiçi veri otomatik değiştirme için reddedilir; açıkça seçilen yerel XML içe aktarımı bu karşılaştırmayı geçersiz kılabilir.
- En çok 16 MiB ve 100.000 kayıt; DTD/entity ve yönlendirme kabul edilmez. Hatalı güncelleme önceki önbelleği korur. Kanal JSON önbelleğinden ayrı tutulur.
- Konum kodları kaynakta bant ayrımı için bitişik değerler içerebilir; kesin orbital konum iddiası değildir. Frekanslar kaynakta kHz, tabloda MHz; sembol hızı kaynakta symbol/s, tabloda kSym/s.
- Transponder bir taşıyıcıdır; TV/radyo kanal adı, SID veya şifreleme bilgisi bu XML’den çıkarılamaz. Bu pencere kanal kataloğu yerine geçmez.

## Henüz tamamlanmayanlar

- Dünyadaki **bütün** TV/radyo hizmet adları, şifreleme ve servis kimlikleri için lisanslı, yetkili üretim veri kaynağı mevcut değildir. Özel JSON akış URL'si bilerek boş bırakılmıştır; RF transponder akışı ayrı çalışır.
- SatNOGS uydu/verici API'si bir astronomi ve amatör radyo kaynağıdır; global TV kanal kataloğunun eşdeğeri değildir.
- Çevrimiçi güncellemeler mevcut veriyi yeniye göre doğrular; saha ölçümü yerine geçmez.
- Windows gerçek GUI testi, Qt kurulu test ortamı ve PackPilot kurulum kabulü gerekir.
