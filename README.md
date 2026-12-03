# Çekirdek Sayımı

Floresan mikroskop görüntülerinde klasik görüntü işleme yöntemleriyle çekirdek tespiti ve sayımı. Deney tasarımı ve ölçümler [CONTEXT.md](CONTEXT.md) dosyasında.

## Masaüstü uygulaması

Python 3.12 veya üzeri bir sanal ortamı etkinleştirip proje kökünden çalıştırın.

```sh
python -m pip install -e ".[desktop]"
python -m hucre_sayimi.desktop
```

**TIFF Aç…** ile tek kanallı bir TIFF seçin. **Analiz Et** orijinali ve çekirdek sınırlarını gösterir. **Watershed Karşılaştır** aynı filtre ve eşikle watershed açık ve kapalı sonuçları yan yana gösterir.

**Analiz Et** tamamlandıktan sonra **İşlem Adımları** ile orijinal görüntüyü, filtre çıktısını, temizlenmiş ikili maskeyi, uzaklık haritasını, watershed işaretçilerini ve son çekirdek sınırlarını sırayla inceleyebilirsiniz.

**Eşikleme Karşılaştır** medyan filtreyi ve watershed'i sabit tutarak Otsu ile adaptif eşiklemeyi karşılaştırır. **İkili Maskeyi Göster**, iki paneli de morfolojik temizleme sonrası ve watershed öncesi maskeye geçirir. [Eşitsiz parlaklık örneğinde](demo/04-esitsiz-parlaklik.tif) Otsu 2, adaptif eşikleme 5 çekirdek bulur.

**Filtre Karşılaştır** adaptif eşiklemeyi ve watershed'i sabit tutarak Gauss (σ=1) ile 3×3 medyan filtreyi karşılaştırır. **Filtrelenmiş Görüntüyü Göster** iki paneli de eşikleme öncesindeki filtre çıktısına geçirir. [Gürültülü sentetik örnekte](demo/05-gurultulu-goruntu.tif) üç çekirdek var. Gauss kullanılan hat 20 nesne, medyan kullanılan hat 3 nesne bulur.

| Sentetik örnek | Açık | Kapalı |
| --- | ---: | ---: |
| [Ayrı çekirdekler](demo/01-ayri-cekirdekler.tif) | 3 | 3 |
| [Bitişik çekirdekler](demo/02-bitisik-cekirdekler.tif) | 2 | 1 |
| [Boş görüntü](demo/03-bos-goruntu.tif) | 0 | 0 |

## Deneyler ve birim testleri

Masaüstü uygulamasındaki **Deney Sonuçları**, [CONTEXT.md §12.11](CONTEXT.md#1211-test-kümesi-sonuçları-ölçüldü-2026-11-30-tek-koşum) tablosunda kayıtlı 160 görüntülük test özetini gösterir. MAE sayım hatasını, mikro F1 ise seçilen IoU eşiğindeki segmentasyon başarısını gösterir. Ekran bu ölçümleri yeniden hesaplamaz.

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
