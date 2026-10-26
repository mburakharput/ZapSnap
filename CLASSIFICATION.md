# Ülke ve güvenli kategori eşleştirmeleri

Ülke/bölge yayıncı kimliğini, kategori içerik türünü gösterir. Örneğin TRT WORLD Türkiye kaynaklı bir haber kanalıdır; RUSSIA 1 yabancı bir genel kanaldır. Türkçe ad, şehir sözcüğü, uydu, sağlayıcı veya dil alanı tek başına ülke kanıtı sayılmaz.

## Öncelik ve sınırlar

- Ülke: açık kullanıcı tercihi > dosyadaki anlamlı ülke > tam ad sözlüğü. Belirlenmedi kullanıcı tercihi korunur. Dosyadaki unknown, Bilinmiyor, N/A ve boş değerler sözlük aramasına izin verir.
- TR/TUR/Turkey, DE/DEU/Germany, GB/GBR/UK/United Kingdom, US/USA/United States ve RU/RUS/Russia gösterimde mevcut Türkçe ülke adlarına çevrilir. Tanınmayan dosya değerleri aynen gösterilir.
- TRT ve kaynaklardan gözden geçirilen yayıncı adları ile mevcut şehir sözlüğündeki tam yerel kanal kimlikleri Türkiye olarak eşleşir. Konya TV gibi yalnız şehir ipucu olan yeni adlara ülke atanmaz.
- Ad normalizasyonu yalnız sondaki SD/HD/FHD/UHD/4K/8K/Full HD etiketlerini kaldırır. BBC HD NEWS, BBC NEWS ile aynı ad değildir. SEMERKAND HD TV mevcut bilinen kanalın ayrı, açık takma adıdır.
- Takma adlar sınırlı bir listeden gelir; önek, benzerlik puanı veya alt dizgi eşleştirmesi yapılmaz. TV 5 ve TV5 MONDE EUROPE ayrı kimliklerdir.
- İçerik ipuçları çakışırsa yayın ailesi kuralı devreye girmez. MINIKA EXTRA gibi belirsiz aile uzantıları otomatik çocuk kanalı sayılmaz.
- Sözlük eşleşmesi elle doğrulanmış sayılmaz. Kullanıcı kategori tercihleri ve doğrulamaları önceliğini korur.
- Ülke filtrelerine mevcut sözlükte zaten bulunan Kanada ve Irak eklenmiştir.
- Sınıflandırma salt okunur; kanal nesnesini, kaynak listeyi veya cihaz yedeğini kaydetmez. Testler bellek içi kanallar ve geçici örnek dosyalar kullanır.

## Kaynaklar

26 Ekim 2026 tarihinde gözden geçirildi. Sözlük, yayınların hâlen alınabildiği veya frekanslarının güncel olduğu iddiasında bulunmaz.

- [TRT televizyon yayıncı listesi](https://www.trt.net.tr/kurumsal/televizyon)
- [TRT radyo yayıncı listesi](https://www.trt.net.tr/corporate/radio)
- [TRT radyo kanalları](https://radyo.trt.net.tr/kanallar)
- [Turkuvaz yayıncı listesi](https://www.turkuvazmedyagrubu.com.tr/sayfa/genel-bakis)
- [Demirören görsel ve işitsel medya listesi](https://www.demiroren.com.tr/faaliyet-alanlari/medya/gorsel-ve-isitsel-medya/)
- [Kanal D kuruluş ve adres bilgisi](https://www.kanald.com.tr/kunye)
- [TV5 kuruluş ve adres bilgisi](https://www.tv5.com.tr/kunye)
- [TV5MONDE Europe yayın kimliği](https://europe.tv5monde.com/fr/a-propos/a-propos-de-tv5monde-99086)
- [Semerkand yayın kimliği](https://semerkand.com.tr/semerkand-tv/)

Mevcut yabancı ülke sözlükleri ve yerel şehir kayıtları korunmuştur; bu değişiklik bütün yabancı kayıtların yeniden doğrulandığı anlamına gelmez.
