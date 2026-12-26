# ZapSnap Qt geçişi — aşama 8

- Uydu kataloğuna **uyduya göre filtreleme**, geçerli sözdizimi korunarak arama hata bildirimi ve sayısal frekans/sembol oranı sıralaması eklendi.
- Katalog özetinde uydu, transponder, toplam ve görünür kayıt sayıları var. Bunlar yalnız yüklenen yerel katalog için geçerlidir.
- Frekans karşılaştırmasında uydu kimliği zorunlu, eşleşen servis ID/polarizasyon gibi ek alanlarda çelişkiler reddediliyor, eşdeğer sayısal frekanslar değişiklik sayılmıyor.
- Bu değişiklikler **kullanıcı dosyalarını değiştirmez** ve tüm dünya uydularının güncel verisinin bulunduğunu iddia etmez.
- Kaynak seçimi ve otomatik indirme mevcut güven sınırını korur; doğrulanmış canlı dünya kataloğu hâlâ eksiktir.
- Tkinter başlangıcı korunur. Windows/PackPilot son kabul testleri bu ortamda gerçekleştirilmemiştir.
