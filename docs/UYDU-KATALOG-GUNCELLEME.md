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

## Henüz tamamlanmayanlar

- Dünyadaki **bütün** TV/radyo frekansları için lisanslı, yetkili, doğrulanmış üretim veri kaynağı mevcut değildir. Akış URL'si bilerek boş bırakılmıştır.
- SatNOGS uydu/verici API'si bir astronomi ve amatör radyo kaynağıdır; global TV kanal kataloğunun eşdeğeri değildir.
- Çevrimiçi güncellemeler mevcut veriyi yeniye göre doğrular; saha ölçümü yerine geçmez.
- Windows gerçek GUI testi, Qt kurulu test ortamı ve PackPilot kurulum kabulü gerekir.
