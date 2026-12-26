# Güvenlik Politikası

## Desteklenen sürümler

Güvenlik düzeltmeleri yalnızca en son sürüme gelir. Eski bir sürüm kullanıyorsan önce
[güncelle](README.md#güncelleme), sorun hâlâ duruyorsa bildir.

## Güvenlik açığı bildirme

**Güvenlik açığını herkese açık issue olarak yazma.** Düzeltilmeden önce herkes görmüş olur.

1. [Özel bildirim formunu](https://github.com/amnesiacodes/FM27Analyzer/security/advisories/new) aç. GitHub hesabı gerekir.
2. Şunları yaz:
   - Kullandığın sürüm ve işletim sistemi
   - Sorunun ne olduğu ve neye yol açabileceği
   - Sorunu yeniden oluşturmak için adımlar

Bildirimi yalnızca sen ve projenin yöneticileri görür. Sorun doğrulanırsa düzeltmesi yeni bir sürümle yayınlanır.

Sorunu gösteren bir kadro dosyası ekleyeceksen kendi kadron yerine mümkünse `data/sample_squad.html` dosyasını
değiştirerek hazırla. Ekran görüntülerinde ve günlüklerde kullanıcı adın ya da klasör yolların görünebilir, göndermeden
önce kontrol et.

## Neler güvenlik açığı sayılır?

- Hazırlanmış bir kadro dosyasının bilgisayarında kod çalıştırması ya da başka dosyaları okuması
- Kadro bilgilerinin bilgisayarının dışına gönderilmesi
- Uygulamaya ağdaki başka bir cihazdan ya da açtığın bir web sitesinden erişilebilmesi
- Başlatıcının ya da güncelleme dosyasının beklenmeyen bir şey indirmesi veya çalıştırması

Yanlış taktik önerisi, okunmayan kadro dosyası ya da açılmayan pencere gibi hatalar için
[issue açabilirsin](https://github.com/amnesiacodes/FM27Analyzer/issues/new).

Kadroyu oyundan dışa aktaran eklentiler bu projeye ait değildir. Onlardaki sorunları kendi geliştiricilerine bildir.

## Uygulama nasıl çalışır?

- Yalnızca kendi bilgisayarında çalışır (`localhost`). Kadro dosyan bir sunucuya gönderilmez, kullanım istatistiği
  toplanmaz.
- İnternet kurulum ve güncelleme için gerekir. Başlatıcı gerekli Python paketlerini ilk açılışta ve paket listesi
  değiştiğinde indirir.
- Uygulamayı yalnızca [bu depodan](https://github.com/amnesiacodes/FM27Analyzer) indir.
