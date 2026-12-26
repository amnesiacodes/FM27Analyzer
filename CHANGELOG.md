# Değişiklik günlüğü

Her sürümde kullanıcıyı etkileyen değişiklikler, en yenisi üstte.

## 1.2.0

### Yeni

- **Diziliş tercihi:** Planlar çıkmadan önce uygulama oynamak istediğin bir diziliş olup olmadığını soruyor. Evet dersen
  topa sahipken ve top rakipteyken dizilişini aramalı listelerden seçiyorsun; Plan A senin seçiminle kuruluyor, Plan B
  uygulamanın kendi önerisi oluyor. Hayır dersen dizilişleri uygulama seçiyor. İki dizilişin birbirine uzaksa planda
  hangi oyuncuların uzağa koşacağı yazıyor.
- **Kesin oynayacak oyuncular:** Bir oyuncunun mutlaka ilk 11'de ve seçtiğin mevkide oynamasını isteyebiliyorsun. Plan A
  buna göre kuruluyor; oyuncunun uyumu düşükse planda yazıyor.
- **Takımın yıldızları:** İlk 11 ve diziliş hesabında oyuncunun yeteneği, maaşı, değeri ve statüsü de sayılıyor. En çok üç
  yıldız sayfanın üstündeki kutuda görünüyor, oradan ekleyip çıkarabiliyorsun. Yıldız olmak avantaj sağlıyor ama ilk 11'i
  garanti etmiyor.

### Düzeltilen

- **10 numaralar boşta kalmıyor:** Kadroda ilk 11 seviyesinde en az 4 tane 10 numara varsa, uygun seçenek oldukça planlar
  10 numaralı dizilişlerden seçiliyor. Kanat ve 10 numara bolluğu artık ayrı ayrı sayılıyor.
- **Yan mevkiler dizilişi tek başına belirlemiyor:** Dosyada "En İyi Mev" sütunu varsa bir oyuncu kadro derinliğinde en iyi
  mevkisinde tam, yan mevkilerinde yarım sayılıyor.
- **Mevki dışı oyuncular:** "En İyi Mev" sütunu varsa oyuncu en iyi mevkisi dışında oynatılınca biraz puan kaybediyor. Hiç
  oynayamadığı mevkide kayıp eskisinden daha büyük.

### Değişen

- **Planlar Onayla'dan sonra çıkıyor:** Kadro açılınca önce diziliş sorusunu cevaplayıp **Onayla**'ya basman gerekiyor.
- **Özellik ağırlıkları mevkiye göre:** Aynı özellik artık her mevkide farklı sayılıyor. Rakamlar oyunun resmi editöründeki
  mevki ağırlıkları; FM27 için yayımlanmış tablo bulunamadığından FM21 tablosu kullanılıyor. Fizik, topa sahipken de
  hesaba giriyor.
- **Sonuçlar 1.1.0'dan farklı:** Hesap yenilendiği için aynı kadroda uyum yüzdeleri, ilk 11 ve önerilen planlar değişebilir.
  Yeni yüzdeleri 1.1.0'dakilerle birebir karşılaştırma.

## 1.1.0

### Yeni

- **Yeni tasarım:** Arayüz siyaha yakın, sade bir görünüme geçti. Yazı tipi, düğmeler, uygulama simgesi ve açılıştaki
  küçük pencere de yenilendi.
- **Plan özeti tek bakışta:** Oyun sistemi, iki diziliş ve zihniyet artık yan yana duruyor. "Neden bu taktik?" ve
  "Zayıf bölgeler" ayrı renkli kartlarda.
- **Zayıf bölgeler haritada:** Zayıf bölgelerdeki oyuncuların halkası saha haritasında mavi görünüyor.
- **Dışa aktarma adımları sol panelde:** Kadroyu oyundan almanın kısa adımları hep görünüyor. Transferden sonra kadroyu
  yeniden dışa aktarman gerektiği de yazıyor.

### Düzeltilen

- **İki rol adı oyunla aynı oldu** (top rakipteyken): kenar orta sahada "Dış Kanat Orta Saha" yerine
  **Çalışkan Kanat Oyuncusu**, bekte "Bek" yerine **Standart Bek**.

### Değişen

- **Çalışkan Kanat Oyuncusu'nun puanlaması:** Rol artık oyundaki dört önemli özelliğe göre puanlanıyor: Karar Alma,
  Takım Oyunu, Çalışkanlık ve Hızlanma. Bu yüzden aynı kadroda bazı uyum yüzdeleri ve önerilen planlar 1.0.0'dakinden
  farklı çıkabilir.

## 1.0.0

İlk kararlı sürüm. Ayrıntılar [sürüm sayfasında](https://github.com/amnesiacodes/FM27Analyzer/releases/tag/v1.0.0).
