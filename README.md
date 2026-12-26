# FM27 Kadro ve Taktik Analizi

Football Manager kadro dosyanı okur, oyuncuları rollere göre puanlar ve kadrona en uygun iki taktiği
(Plan A ve Plan B) saha haritası, ilk 11 ve takım talimatlarıyla birlikte çıkarır.

## Geliştirme sürüyor

> **Bu program hâlâ geliştiriliyor.** Kullanırken hatalarla ve sorunlarla karşılaşabilirsin.

- **Hata ya da önerin varsa** [issue aç](https://github.com/amnesiacodes/FM27Analyzer/issues/new). Ne yaptığını, ne
  olduğunu yaz, varsa ekran görüntüsü ekle.
- **Kodla katkı vermek istersen** [pull request](https://github.com/amnesiacodes/FM27Analyzer/pulls) gönderebilirsin.

Issue ve pull request'ler aktif olarak inceleniyor.

## Kurulum (Windows)

Kod bilmene ya da komut yazmana gerek yok. İlk kurulum birkaç dakika sürer ve bir kez yapılır.

**1. Python'u kur.** Uygulama bununla çalışıyor.

- [python.org/downloads](https://www.python.org/downloads/) sayfasını aç, sarı **Download** butonuna bas.
- İnen dosyaya çift tıkla ve **Install** de. Pencerede *Add python.exe to PATH* kutusu varsa önce onu işaretle.

**2. Uygulamayı indir.**

- Bu sayfanın üst kısmındaki yeşil **Code** butonuna bas, **Download ZIP** seç.
- İnen ZIP dosyasına sağ tıkla, **Tümünü Ayıkla** de. Yer olarak **Belgeler** klasörünü seçebilirsin.

**3. Uygulamayı aç.**

- Ayıkladığın klasörde **Baslat** dosyasına çift tıkla.
- Küçük bir pencere açılır. İlk seferde gerekli parçaları indirir, bitene kadar kapatma.
- Uygulama kendi penceresinde kendiliğinden açılır. Denemek için soldaki **Örnek Kadroyla Test Et** butonuna bas.

**İstersen kısayol ekle.** Uygulama penceresinin en üstündeki **Masaüstüne kısayol ekle** yazısına bas. Sonraki
açılışlarda masaüstündeki **FM27 Analiz** simgesine çift tıklaman yeter. Kısayol eklenince bu yazı bir sonraki
açılışta kaybolur. Klasörü taşırsan **Baslat** ile açıp kısayolu yeniden ekle.

Uygulamayı kapatmak için penceresini kapat; arka planda bir şey kalmaz.

### Güncelleme

Uygulama kendiliğinden güncellenmez. Nasıl güncelleyeceğin, onu nasıl indirdiğine bağlı:

| Nasıl indirdin? | **Guncelle** dosyası çalışır mı? | Nasıl güncellersin? |
|---|---|---|
| **Git ile** (`git clone`) | ✅ Evet | **Guncelle** dosyasına çift tıkla. Yeni sürümü indirip kurar. |
| **ZIP ile** (Download ZIP) | ❌ Hayır, yalnızca uyarı verir | ZIP'i yeniden indir, ayıkla ve yeni klasördeki **Baslat** dosyasını aç. Eski klasörü silebilirsin. |

ZIP bir kopyadır, GitHub'a bağlı değildir. Bu yüzden **Guncelle** ve `git pull` o klasörde çalışmaz.

Her sürümde nelerin değiştiği [değişiklik günlüğünde](CHANGELOG.md) yazar.

<details>
<summary>Tek tıkla güncelleyebilmek için Git ile kurma</summary>

1. [git-scm.com](https://git-scm.com/downloads/win) adresinden Git'i indirip kur. Seçenekleri değiştirmene gerek yok.
2. **Belgeler** klasörünü aç, üstteki adres çubuğuna `powershell` yazıp Enter'a bas.
3. Açılan pencereye şu satırı yapıştırıp Enter'a bas.

   ```
   git clone https://github.com/amnesiacodes/FM27Analyzer.git
   ```

4. Oluşan **FM27Analyzer** klasöründeki **Baslat** dosyasına çift tıkla.

</details>

### Takılırsan

| Ne görüyorsun? | Ne yapmalısın? |
|---|---|
| "Windows kişisel bilgisayarınızı korudu" | İnternetten inen dosyalarda çıkabilir. **Ek bilgi**, sonra **Yine de çalıştır** de. |
| "Python bulunamadi" | 1. adımı yap, sonra **Baslat** dosyasını yeniden aç. |
| "Uygulama dosyalari bulunamadi" | ZIP'in içinden açmışsın. Önce **Tümünü Ayıkla** de. |
| "Permission denied" ya da "Erişim engellendi" | Klasörü **Belgeler** içine taşı. `Program Files` ve `Windows` klasörlerine yazma izni yoktur. |
| "There is no tracking information" | Klasör ZIP ile indirilmiş. ZIP'i yeniden indirerek güncelle. |
| "WebView2 bileşeni gerekiyor" | Pencere bu ücretsiz Microsoft bileşenini kullanır; Windows 11'de hazır gelir. **İndir**'e bas, inen dosyayı aç, sonra **Tekrar dene** de. |
| "Uygulama penceresi açılamadı" | **Tekrar dene**'ye bas. Olmazsa **Tarayıcıda aç** ile aynı uygulamayı tarayıcında kullanabilirsin. |
| Küçük pencerede hata yazısı | Yazanı yap, sonra **Tekrar dene**'ye bas. Olmazsa **Ayrıntılar**'ın ekran görüntüsünü al. |

<details>
<summary>macOS, Linux ya da terminal kullanmak isteyenler</summary>

Python 3.11 veya üstü gerekir. Uygulamanın klasöründe:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

</details>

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

  Transferden sonra (oyuncu gelince ya da gidince) kadroyu `F8` ile yeniden dışa aktar; uygulama değişikliği
  kendiliğinden görmez.
- macOS (Apple Silicon): [fm27-player-export-macos](https://github.com/oeknudsen/fm27-player-export-macos).

Bu eklentiler oyuna BepInEx ile kod yükler; kurup kurmamak senin kararın.

Dosyada **İsim** ve **Mevki** sütunları ile en az 15 özellik sütunu olmalı. **Tercih Edilen Ayak** sütunu
varsa kanat rolleri ona göre, **En İyi Mev** sütunu varsa mevki puanları ona göre hesaplanır. Başlıklar İngilizce veya Türkçe olabilir. Tanınmayan sütunlar
uygulamadaki "Dosya notları" bölümünde listelenir; yeni bir yazımı `src/parser.py` içindeki sözlüklere
ekleyebilirsin.

## Puanlar nasıl hesaplanıyor?

- **Rol uyumu (0-100):** Her özelliğin ağırlığı mevkiye göre değişir. Örneğin top kapma defansif orta sahada 7, merkez
  orta sahada 3, santraforda 1'dir; dayanıklılık bekte 6, stoperde 3'tür. Rakamlar oyunun resmi editöründeki
  [mevki ağırlıklarıdır](https://www.fmscout.com/a-guide-to-current-ability-in-football-manager.html) (FM21 tablosu, FM27
  için yayımlanmış bir tablo bulunamadı). Rolün anahtar özelliklerine 15 eklenir. Top kapma gibi savunma özellikleri
  yalnızca top rakipteyken, pas gibi hücum özellikleri yalnızca topa sahipken, fizik ise iki fazda da sayılır. 15 sayısı ve
  bu ayrım projenin varsayımıdır. Oyuncunun puanı, topa sahipkenki ve top rakipteykenki rolünün mevkiye göre ağırlıklı ortalamasıdır.
  Oynayamadığı mevkiye yazılan oyuncunun puanı belirgin düşer.
- **En iyi mevki:** Dosyada **En İyi Mev** (Best Pos) sütunu varsa oyuncu, oynayabildiği ama en iyi mevkisi olmayan
  yerde de uzaklığa göre en çok %8 puan kaybeder. Örneğin en iyi mevkisi ofansif orta saha olan oyuncu santraforda %5
  kaybeder. Sütun yoksa oynayabildiği bütün mevkiler eşit sayılır.
- **`-` olan özellikler** 0 yazılır ve "bilinmiyor" sayılır. `12-15` gibi aralıkların ortası alınır.
- **İlk 11:** Toplam uyumu en yüksek yapan dağılım seçilir. Bu yüzden bir oyuncu tek başına en iyi olduğu
  mevki yerine takıma daha çok kazandırdığı mevkiye yazılabilir.
- **Taktik puanı:** %70 ilk 11, %20 kadronun oyun sistemine uygunluğu, %10 yedek kalitesi, artı kadro derinliği
  ve yıldız oyuncu puanı.
- **Kadro derinliği:** En iyi 11 oyuncunun ortalamasına 6 puandan yakın olan oyuncu "ilk 11 seviyesinde" sayılır.
  Forvet, kanat, 10 numara (ofansif orta saha) ve merkez orta sahada bu oyuncuların sayısı beklenenden fazlaysa o
  mevkiyi çok kullanan dizilişler puan kazanır, az kullananlar kaybeder (en çok 4 puan). Birden çok mevkide oynayabilen
  oyuncu en iyi mevkisinde tam, ötekilerde yarım sayılır. Örneğin 3-4 iyi forvet çift forvetli dizilişleri öne çıkarır. Bu seviyede en az 4 tane
  10 numara varsa 10 numarasız dizilişler, başka uygun seçenek varken önerilmez.
- **Takımın yıldızları:** Oyuncunun yeteneği (**Yetenek**), maaşı, piyasa değeri ve statüsü (**Forma Süresi**: Yıldız
  Oyuncu) 0 ile 1 arasında bir öneme çevrilir. İlk 11 ve diziliş seçilirken önemi 1 olan oyuncu, oynayabildiği
  mevkilerde rol puanına 8 puan eklenmiş gibi sayılır. Yani adı büyük oyuncu yakın puanlı rakibinin önüne geçer ama çok
  geride kaldığı bir yere yazılmaz. Bu sütunların en az ikisi yoksa kimse ek puan almaz. Dünya çapındaki ün dosyada
  yazmaz, bu yüzden sayfanın üstündeki **Takımın yıldızları** kutusundan oyuncu ekleyip çıkarabilirsin.
- **Dizilişler:** Her plan, oyundaki "Yeni Taktik Oluştur" ekranının üç adımını verir: oyun sistemi, topa sahipken
  diziliş, top rakipteyken diziliş. Oyundaki 10 sistem, 12 hücum ve 10 savunma dizilişinden birbirine uyanların hepsi
  denenir. Oyunun o sistem için önerdikleri küçük bir pay alır. Aynı 11 oyuncu iki dizilişte de yer alır, bu yüzden
  kimse uzak bir mevkiye gönderilmez ve her yer değişikliği biraz puan düşürür. Savunma özellikleri geride kalan
  kadroda topun arkasında daha kalabalık duran dizilişler öne çıkar.
- **Diziliş tercihin:** Kadro açılınca uygulama oynamak istediğin bir diziliş olup olmadığını sorar. Evet dersen Plan A
  seçtiğin iki dizilişle kurulur; oyun sistemi, ilk 11, roller ve talimatlar onlara göre hesaplanır. Plan B, sen
  karışmasaydın çıkacak olan Plan A'dır. Seçimin onunla aynıysa Plan B'de sıradaki en iyi alternatif görünür. Hiçbir çift
  engellenmez; iki diziliş birbirine uzaksa uzağa koşacak oyuncular planda yazar.
- **Kesin oynayacak oyuncular:** Seçtiğin oyuncu, uyumu düşük olsa da Plan A'nın ilk 11'inde, topa sahipken seçtiğin
  mevkide oynar; kalan 10 kişi ona göre dağıtılır. Diziliş seçmediysen yalnızca o mevkiyi içeren dizilişler denenir. Seçtiğin
  dizilişte o yer yoksa uygulama onaydan önce uyarır. Plan B bu seçimden etkilenmez.
- **Plan B (tercih yoksa):** Sistemi ve topa sahipkenki dizilişi Plan A'dan farklı en iyi seçenektir. Farklı yaklaşımlı bir taktik ona 2 puandan
  yakınsa o tercih edilir.
- **Oyun sistemi:** Sistemin dayandığı yönlerde kadro kendi seviyesinin üstündeyse o sistem puan kazanır. İlk 11'in
  kaldıramayacağı sistemler elenir. Örneğin Catenaccio yalnızca üç stoperli
  dizilişlerde, Gegenpress yalnızca çalışkanlık ve dayanıklılık yeterliyse önerilir. Seçimin nedeni plandaki **Detaylar** bölümünde yazar.
- **Zihniyet:** Oyun sisteminin varsayılan zihniyetinden başlar; ilk 11'in kalitesi ve hücum/savunma
  dengesi onu birer basamak oynatır. Rakibin gücünü bilmez, maça göre sen değiştirebilirsin.
- **Talimatlar:** Oyun sisteminin talimatlarından başlar; sistemin özü olanlar sabit kalır, diğerleri
  ilk 11'e göre değişir ve çelişenler uyumlu hale getirilir. Örneğin yavaş stoperlerle savunma hattı öne
  çekilmez. Değişen talimatın altında nedeni yazar.
  Menü oyundakiyle aynı sekme ve kart sırasını izler, her kartın altındaki "Hepsi" düğmesi bütün
  seçenekleri açar.

Ağırlıklar ve eşikler bu projenin varsayımıdır; Sports Interactive resmi katsayı yayımlamaz. Hepsi
`src/roles_config.py`, `src/analyzer.py` ve `src/tactic_engine.py` içinde değiştirilebilir.

## Roller

FM27'de görev (Savunma/Destek/Hücum) yok. Her oyuncu topa sahipken ve top rakipteyken için ayrı rol alıyor.
İki fazın rolleri ve Türkçe adları oyundan alındı; bek ile kanat bekin, kenar orta saha ile kanadın rolleri
[AssMan rehberine](https://assman.ai/guides/fm-roles-explained) göre ayrıldı. Üçer anahtar özellik
[Wonderkid Finder listesinden](https://wonderkidfinder.com/fm27/roles/) geliyor; oyundaki rol ekranı farklı bir liste gösteriyorsa ekran esas alınıyor
(şimdilik Çalışkan Kanat Oyuncusu). Dizilişler oyunun "Hepsi" sekmeleriyle
aynıdır. Oyun sistemlerinin varsayılan ayarları, takım talimatlarının İngilizce adları ve seçenekleri
[FM27 taktik rehberi](https://allthings.how/fm27-how-tactics-work/), [FootballGPT](https://footballgpt.co/fm/fm27/tactics)
ve [FM26 talimat rehberi](https://www.fmscout.com/a-fm26-team-instructions-guide.html) ile karşılaştırıldı.

Rol adları `src/roles_config.py` içindeki `TURKISH` sözlüğünden değiştirilebilir. Talimat seçenekleri
`data/team_instructions.json` dosyasında. `src/instructions_config.py` içindeki adlar onların yerine geçer; bunlar FM27
ekran görüntülerinden, orada görülmeyenler [FMMatchLens](https://github.com/osnsyc/FMMatchLens) çevirisinden alındı.

## Proje yapısı

```
Baslat.bat              Windows'ta başlatıcıyı açar
Guncelle.bat            Windows'ta git ile günceller
app.py                  Streamlit arayüzü
data/icon.ico           Başlatıcının simgesi
data/sample_squad.html  22 kurgu oyunculu örnek kadro
data/team_instructions.json  Oyundaki takım talimatları ve seçenekleri
src/launcher.pyw        Kuran, uygulama penceresini açan ve kapatan başlatıcı
src/exports.py          Oyunun dışa aktarma klasöründeki en yeni dosya
src/parser.py           Dosya okuma, başlık ve mevki çözümleme
src/roles_config.py     Roller, ağırlıklar, dizilişler
src/instructions_config.py  Takım Talimatları menüsünün kartları ve adları
src/analyzer.py         Oyuncu puanları ve takım profili
src/tactic_engine.py    Plan A/B, ilk 11, talimatlar
src/visualizer.py       İki fazın saha haritası
src/style.css           Arayüzün renkleri ve kutuları (temanın geri kalanı .streamlit/config.toml)
static/                 Arayüzün yazı tipi Inter ve lisansı (SIL OFL 1.1)
CHANGELOG.md            Sürümlerde nelerin değiştiği
LICENSE.md              Lisans
tests/                  Testler (pip install pytest && pytest)
```

## Gizlilik

Uygulama yalnızca kendi bilgisayarında çalışır. Kadro dosyan bir sunucuya gönderilmez ve kullanım istatistiği
toplanmaz. İnternet yalnızca kurulum ve güncelleme sırasında gerekir.

## Lisans

[PolyForm Noncommercial 1.0.0](LICENSE.md). Kodu ticari olmayan amaçlarla kullanabilir, değiştirebilir ve
paylaşabilirsin; paylaşırken lisansı ve telif notunu da eklemelisin. **Ticari amaçla kullanamazsın.** Bu bölüm
özettir, geçerli olan lisans metnidir. Kullanılan kütüphaneler kendi lisanslarına tabidir.

Resmi olmayan bir hayran projesidir; Sports Interactive ve SEGA ile bağlantısı yoktur.
