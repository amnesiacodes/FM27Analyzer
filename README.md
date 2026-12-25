# FM27 Kadro ve Taktik Analizi

Football Manager kadro dosyanı okur, oyuncuları rollere göre puanlar ve kadrona en uygun iki taktiği
(Plan A ve Plan B) saha haritası, ilk 11 ve takım talimatlarıyla birlikte çıkarır.

## Kurulum

Python 3.11 veya üstü gerekir.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` açılır. Denemek için soldaki **Örnek Kadroyla Test Et** butonuna bas.

## Kadroyu oyundan alma

**FM24 ve öncesi:** Kadro ekranında `Ctrl+P` ve ardından *Web Sayfası*.

**FM27:** Oyunda yerleşik kadro dışa aktarma yok
([FM Scout](https://fmscout.com/index.php?al=football-manager-2027-new-features&c=news&e=page)).
Bunu resmi olmayan topluluk eklentileri yapıyor:

- Windows ve Linux: [FM27 Print Screen Export](https://www.fmscout.com/a-fm27-exporter.html).
  Dışa aktarma yalnızca ekrandaki sütunları yazar, bu yüzden önce özellikleri görünüme ekle:
  1. **Kadro** ekranında görünüm menüsünden *Create Copy Of Current View* seç.
  2. Görünüme elle bir özellik sütunu ekle.
  3. `Ctrl+F8` ile 47 özelliğin tamamını ekle, sonra hiçbir oyuncuyu seçmeden `F8`'e bas.
  4. Dosya `Belgeler/Sports Interactive/Football Manager 27/exports` klasörüne yazılır.

  İlk iki adım ve `Ctrl+F8` bir kereliktir; sonra bu görünüm açıkken `F8` yeterlidir. Uygulama oyunla aynı
  bilgisayardaysa **Oyundan Son Kadroyu Al** butonu klasördeki en yeni dosyayı kendisi açar. Klasörün farklı
  yerdeyse yolunu `FM27_EXPORTS` ortam değişkenine yaz.
- macOS (Apple Silicon): [fm27-player-export-macos](https://github.com/oeknudsen/fm27-player-export-macos).

Bu eklentiler oyuna BepInEx ile kod yükler; kurup kurmamak senin kararın.

Dosyada **İsim** ve **Mevki** sütunları ile en az 15 özellik sütunu olmalı. **Tercih Edilen Ayak** sütunu
varsa kanat rolleri ona göre puanlanır. Başlıklar İngilizce veya Türkçe olabilir. Tanınmayan sütunlar
uygulamadaki "Dosya notları" bölümünde listelenir; yeni bir yazımı `src/parser.py` içindeki sözlüklere
ekleyebilirsin.

## Puanlar nasıl hesaplanıyor?

- **Rol uyumu (0-100):** Anahtar özellikler 3x, tercih edilenler 1.5x ağırlıkla ortalanır ve 20'ye bölünür.
  Doğal mevkisi dışında oynayan oyuncunun puanı düşer.
- **`-` olan özellikler** 0 yazılır ve "bilinmiyor" sayılır. `12-15` gibi aralıkların ortası alınır.
- **İlk 11:** Toplam uyumu en yüksek yapan dağılım seçilir. Bu yüzden bir oyuncu tek başına en iyi olduğu
  mevki yerine takıma daha çok kazandırdığı mevkiye yazılabilir.
- **Taktik puanı:** %70 ilk 11, %20 kadronun oyun tarzına uygunluğu, %10 yedek kalitesi.
- **Plan B:** Farklı dizilişler arasında ikinci en iyi seçenektir. Farklı yaklaşımlı bir taktik ona 2 puandan
  yakınsa o tercih edilir.
- **Talimatlar:** Şablondan başlar, ilk 11 kaldırmıyorsa değişir. Örneğin yavaş stoperlerle savunma hattı
  öne çekilmez. Değişen talimatın altında nedeni yazar.

Ağırlıklar ve eşikler bu projenin varsayımıdır; Sports Interactive resmi katsayı yayımlamaz. Hepsi
`src/roles_config.py`, `src/analyzer.py` ve `src/tactic_engine.py` içinde değiştirilebilir.

## Görevler ve FM27

Savunma/Destek/Hücum görevleri FM26 ile oyundan kalktı
([resmi duyuru](https://www.footballmanager.com/tr/fm26/features/topa-sahipken-top-rakipteyken-fm26nin-yeni-taktiksel-evrimi)).
Oyuncular artık topa sahipken ve top rakipteyken için ayrı rol alıyor. Uygulama rol ve görevi gösterir,
yanına da oyunda seçeceğin en yakın iki rolü yazar. Rol adları [FM27 rol listesinden](https://footballgpt.co/fm/fm27/tactics),
talimat adları [FM26 talimat rehberinden](https://www.fmscout.com/a-fm26-team-instructions-guide.html) alındı.
Eşleştirmenin kendisi resmi değildir.

## Proje yapısı

```
app.py                  Streamlit arayüzü
data/sample_squad.html  22 kurgu oyunculu örnek kadro
src/exports.py          Oyunun dışa aktarma klasöründeki en yeni dosya
src/parser.py           Dosya okuma, başlık ve mevki çözümleme
src/roles_config.py     Roller, ağırlıklar, dizilişler
src/analyzer.py         Oyuncu puanları ve takım profili
src/tactic_engine.py    Plan A/B, ilk 11, talimatlar
src/visualizer.py       Saha haritası
tests/                  Testler (pip install pytest && pytest)
```
