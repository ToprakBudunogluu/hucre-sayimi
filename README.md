# Çekirdek Sayımı

Floresan mikroskop görüntülerinde klasik görüntü işleme yöntemleriyle çekirdek tespiti ve sayımı. Deney tasarımı ve ölçümler [CONTEXT.md](CONTEXT.md) dosyasında.

## Masaüstü uygulaması

Python 3.12 veya üzeri bir sanal ortamı etkinleştirip proje kökünden çalıştırın.

```sh
python -m pip install -e ".[desktop]"
python -m hucre_sayimi.desktop
```

Açılışta **TIFF Aç** ile tek kanallı bir görüntü seçin. Dosya adı üstte, orijinal görüntü solda görünür. **Analiz Et** sonucu, çekirdek sayısını ve kullanılan ayarları sağda gösterir. Analiz sonrası açılan araçların içindeki **i** simgesi kısa açıklama sunar. Araçlar aynı pencerenin içerik alanında açılır.

**İncele → İşlem Adımları** ile orijinal görüntüyü, filtre çıktısını, temizlenmiş ikili maskeyi, uzaklık haritasını, watershed işaretçilerini ve son çekirdek sınırlarını sırayla inceleyebilirsiniz.

**İncele → Referans Maskesi Aç…** son tek görüntü analizini aynı boyuttaki bir PNG etiket maskesiyle karşılaştırır. Her çekirdeğin kendi renk veya piksel değeri olmalıdır. Uygulama sayım farkını, seçilen IoU eşiğindeki F1'i ve eşleşen, fazla tespit edilen ve kaçırılan nesne sayılarını gösterir. Demo için [bitişik çekirdek TIFF’i](demo/02-bitisik-cekirdekler.tif) ile [referans maskesini](demo/02-bitisik-cekirdekler-referans.png) birlikte kullanabilirsiniz.

**İncele → Nesne Alanları**, son tek görüntü analizindeki nesnelerin piksel alanlarını gösterir. Başlangıç eşiği üst çeyrek artı çeyrekler arası açıklığın 1,5 katıdır. Eşiği değiştirdiğinizde turuncu sınırlar ve işaretlenen nesne sayısı güncellenir. Analiz sonucundaki nesne etiketleri korunur.

**Karşılaştır → Watershed**, açık ve kapalı sonuçları yan yana gösterir. **Farkı Göster**, watershed ile aynı ön plan bölgesinin içinde oluşan yeni ayrım sınırını vurgular.

**Karşılaştır → Eşikleme**, Otsu ile adaptif eşiklemeyi karşılaştırır. **İkili Maskeyi Göster** morfolojik temizleme sonrası maskeleri, **Farkı Göster** ise her yönteme özgü ön plan bölgelerini gösterir. [Eşitsiz parlaklık örneğinde](demo/04-esitsiz-parlaklik.tif) Otsu 2, adaptif eşikleme 5 çekirdek bulur.

**Karşılaştır → Filtre**, adaptif eşiklemeyi ve watershed'i sabit tutarak Gauss (σ=1) ile 3×3 medyan filtreyi karşılaştırır. **Filtrelenmiş Görüntüyü Göster** iki paneli de aynı parlaklık ölçeğindeki filtre çıktısına geçirir. [Gürültülü sentetik örnekte](demo/05-gurultulu-goruntu.tif) üç çekirdek var. Gauss kullanılan hat 20 nesne, medyan kullanılan hat 3 nesne bulur.

| Sentetik örnek | Açık | Kapalı |
| --- | ---: | ---: |
| [Ayrı çekirdekler](demo/01-ayri-cekirdekler.tif) | 3 | 3 |
| [Bitişik çekirdekler](demo/02-bitisik-cekirdekler.tif) | 2 | 1 |
| [Boş görüntü](demo/03-bos-goruntu.tif) | 0 | 0 |

## Deneyler ve birim testleri

Masaüstü uygulamasındaki **Deney Sonuçları**, [CONTEXT.md §12.11](CONTEXT.md#1211-test-kümesi-sonuçları-ölçüldü-2026-11-30-tek-koşum) tablosunda kayıtlı 160 görüntülük test özetini gösterir. **Yöntemler** sekmesinde MAE ve seçilen IoU eşiğindeki mikro F1 karşılaştırılır. **Zorluk Düzeyleri** sekmesinde son yapılandırmanın yoğunluk ve parlaklık gruplarındaki kayıtlı sonuçları gösterilir.

BBBC039 görüntü ve maskelerini [veri yerleşimine](CONTEXT.md#4-veri) göre `data/bbbc039/` altına açın. Komutları proje kökünden çalıştırın. Deney betikleri sürümlenen `experiments/split.json` bölmesini kullanır.

```sh
python -m pip install -e ".[experiments,test]"
python -m pytest
python -m experiments.run_baseline
python -m experiments.run_watershed_grid coarse
python -m experiments.run_watershed_grid fine
python -m experiments.select_watershed
python -m experiments.run_filter_grid
python -m experiments.run_test
python -m experiments.make_figures
```

Filtre taraması kayıtlı watershed ayarıyla çalışır. Test kümesi koşumu filtre taramasının CSV'sini, şekil betiği de test koşumunun CSV'lerini okur. Birim testleri sentetik girdiler kullanır.

## Sunum demosu

1. [Bitişik sentetik çekirdekleri](demo/02-bitisik-cekirdekler.tif) açıp **Analiz Et → İncele → İşlem Adımları** ile tek ön plan bölgesinin iki ayrı çekirdeğe dönüşmesini gösterin.
2. [A02_s1 görüntüsünü](demo/bbbc039/IXMtest_A02_s1_w1051DAA7C-7042-435F-99F0-1E847D9B42CB.tif) analiz edin ve [referans maskesini](demo/bbbc039/IXMtest_A02_s1_w1051DAA7C-7042-435F-99F0-1E847D9B42CB.png) açın. Sayım 110/110 iken IoU eşiği 0,5’ten 0,9’a çıktığında F1 0,955’ten 0,682’ye düşer.
3. [Zor örnek A12_s7’yi](demo/bbbc039/IXMtest_A12_s7_w1EAEEA614-51ED-43B3-A4FF-088730911E4C.tif) ve [maskesini](demo/bbbc039/IXMtest_A12_s7_w1EAEEA614-51ED-43B3-A4FF-088730911E4C.png) açın. Referansta 69 çekirdek varken analiz 24 nesne bulur. **Nesne Alanları** ekranında eşiği 1000 piksel² yapınca 10 nesne işaretlenir. Ardından **Deney Sonuçları → Zorluk Düzeyleri** sekmesine geçin.

Gerçek demo görüntüleri ve maskeleri Caicedo ve diğerlerinin BBBC039v1 veri kümesinden alınmıştır ve CC0 kapsamındadır. [Broad Bioimage Benchmark Collection — BBBC039](https://bbbc.broadinstitute.org/BBBC039)

## macOS paketi

```sh
python -m pip install -e ".[desktop,bundle]"
python -m PyInstaller --windowed --collect-all skimage \
  --collect-submodules scipy._external \
  --exclude-module pandas --exclude-module matplotlib --exclude-module pytest \
  --name Cekirdek-Sayimi --workpath build/work --specpath build \
  --distpath build/release scripts/desktop_entry.py
mkdir -p dist/Cekirdek-Sayimi.app
rsync -a --delete build/release/Cekirdek-Sayimi.app/ dist/Cekirdek-Sayimi.app/
```

Açılabilir paket `dist/Cekirdek-Sayimi.app` konumunda oluşur.

## Klasörler

| Yol | Sorumluluk |
| --- | --- |
| `src/hucre_sayimi/` | Görüntü işleme hattı, metrikler ve masaüstü arayüzü |
| `experiments/` | Rapor koşumları, veri bölmesi ve deney yardımcıları |
| `explore/` | Veri keşfi ve tanılama |
| `tests/`, `demo/` | Birim testleri ve sentetik demo girdileri |
| `data/`, `results/` | Yerel veri seti ve üretilen deney çıktıları |
| `scripts/`, `build/`, `dist/` | Paketleme giriş noktası, ara dosyalar ve dağıtım paketleri |
