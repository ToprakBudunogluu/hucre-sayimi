# Çekirdek Sayımı arayüz tasarımı

## Tasarım hedefi

Mevcut koyu temayı koruyarak açılıştan sonuca kadar her ekranda bir ana eylem ve belirgin bir odak oluşturmak. Sonuç görünümü üç soruyu cevaplamalı. Kaç çekirdek bulundu? Hangi ayar değişti? Fark görüntünün neresinde?

## Mevcut durum

Ana pencerede TIFF açma, analiz, karşılaştırmalar ve inceleme araçları aynı anda yer alıyor. Çekirdek sayısı, yöntem bilgisi ve fark birbirine yakın boyutta metin satırları olarak gösteriliyor. Ayrıca işlem adımları, referans değerlendirmesi, nesne alanları ve deney sonuçları ayrı pencerelerde açılıyor. [Masaüstü ana penceresi](../src/hucre_sayimi/desktop/window.py)

## Sayfa akışı

1. **Başlangıç.** Pencerenin tam ortasında yalnızca **TIFF Aç** düğmesi görünür.
2. **TIFF seçildi.** Dosya adı sol üstte, orijinal görüntü sol yarıda görünür. Üstteki çentik biçimli araç çubuğunda **Analiz Et** bulunur. Sağ yarı sonuç için ayrılır.
3. **Analiz tamamlandı.** Sağ yarıda sonuç ve toplam sayım belirir. Üst araç çubuğuna **Karşılaştır**, **İncele** ve **Deney Sonuçları** eklenir. Bir grup seçilince araçları çubuğun altında görünür.
4. **Ayrıntılar.** Karşılaştırmalar, işlem adımları, referans maskesi, nesne alanları ve deney grafikleri ana pencerenin içerik alanına açılır. **Analize Dön**, mevcut görüntü ve sonucu yeniden hesaplamadan geri getirir. Araçlar açılır menülere taşınmaz.

Çalışma alanındaki eylem düğmelerinin sağ ucunda, düğmenin içinde dairesel **i** yer alır. İşaretçinin simge üzerinde beklemesi kısa açıklamayı açar. Simgenin etkileşim alanı ana eylemden ayrı olmalıdır.

## Sonuçların görsel sırası

| Görünüm | Öne çıkan bilgi | Destekleyici bilgi |
| --- | --- | --- |
| Tek TIFF analizi | Büyük **24** ve **tespit edilen çekirdek** ifadesi | Küçük ayar etiketleri **Medyan 3×3**, **Adaptif eşik**, **Watershed açık** |
| Eşikleme karşılaştırması | Panel başlıklarında **Otsu · 2** ve **Adaptif · 5** | **Adaptif eşikleme 3 nesne daha buldu.** Sabit ayarlar aynı satırın altında görünür |
| Referans değerlendirmesi | **Referans 69**, **Tahmin 24**, **45 eksik** | **F1 0,344 · IoU 0,5**, eşleşen, fazla tespit edilen ve kaçırılan nesne sayıları |
| Deney sonuçları | Grafiğin yanında bir cümlelik gözlem | Örneğin yoğun görüntülerde MAE'nin 3,7'den 5,0'a çıktığı. Metrik, ölçek ve veri kaynağı görünür kalır |

Koyu palet ve görüntü panellerinin kontrastı korunur. Yüzey tonları araç çubuğunu ve sonuç bölgesini ayırır. Bir vurgu rengi aktif aracı gösterir. Karşılaştırma renkleri panel başlığında, görüntü katmanında ve açıklama anahtarında aynı anlamı taşır. Yöntem adları her zaman yazıyla da gösterilir. Geçici durum mesajları ve sabit ayarlar, ana metrikle yarışmayacak ağırlıkta verilir.

## Farkın görüntü üzerindeki yeri

- **Eşikleme.** **Farkı Göster** görünümü, yalnızca Otsu'nun ve yalnızca adaptif eşiğin seçtiği ön plan bölgelerini iki renkle işaretler.
- **Watershed.** Birleşik ön plan bölgesi içindeki yeni ayrım sınırını vurgular. Bitişik sentetik örnekte ön plan tek parça kalabilir ve sonuç iki etikete ayrılabilir.
- **Filtre.** İki filtre çıktısını aynı parlaklık ölçeğinde yan yana gösterir. Kullanıcı gürültü ve kenar değişimini sayımla ilişkilendirebilir.

Referans maskesi bulunmadığında açıklama sayım farkıyla sınırlı kalır. Bir nesnenin doğru bulunduğu ancak referansla eşleşmesi üzerinden söylenir.

## Uygulama sırası

İlk olarak **Açılış → TIFF seçimi → Analiz → Otsu/adaptif karşılaştırması** akışını tasarlayın. Eşitsiz parlaklık örneğinde kullanıcı hangi yöntemin kaç nesne bulduğunu, hangi ayarların sabit kaldığını ve farkın hangi bölgelerde oluştuğunu tek bakışta görebilmeli. Bu düzen doğrulandıktan sonra aynı görsel sıra diğer karşılaştırmalara, referans değerlendirmesine ve deney grafiklerine uygulanır. [Demo ve çalıştırma bilgileri](../README.md)
