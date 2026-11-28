# Launcher değişiklikleri — 28 Kasım 2026 (v2026.21)

Bugün launcher arayüzünde yapılan tüm değişikliklerin özeti. Son durum **v2026.21 / sıralı geçiş** tasarımıdır.

## Zaman çizelgesi

| Saat | Timestamp | Değişiklik | Yedek klasörü |
|---|---|---|---|
| 19:46 | `20261128_194616` | İlk UI yedeği (pre-EXE) | `backup_ui_20261128_194616` |
| 19:51 | `20261128_195121` | İlk EXE rebuild | `backup_exe_20261128_195121` |
| 20:01 | `20261128_200152` | `files (5).zip` → SIFIRDAN tasarım | `backup_ui_20261128_200152`, `backup_exe_20261128_200152` |
| 20:14 | `20261128_201446` | `WIC_Launcher_PREMIUM_Tasarim.zip` → PREMIUM v2 | `backup_ui_20261128_201446`, `backup_exe_20261128_201446` |
| 20:18 | `20261128_201813` | Genel UI ölçeği %90 (`html{zoom:.9!important}`) | `backup_ui_20261128_201813`, `backup_exe_20261128_201813` |
| 20:25 | `20261128_202514` | `files (7).zip` uygulandı; operasyon listesi, sıralı geçiş çubuğu ve “Son güncelleme” kartı kaldırıldı; arkaplan tek statik fotoğraf | `backup_ui_20261128_202514`, `backup_exe_20261128_202514` |
| 20:30 | `20261128_203008` | Arkaplan fotoğraflarının **sıralı geçişi geri getirildi** (4 fotoğraf, 7.5 sn) | `backup_ui_20261128_203008`, `backup_exe_20261128_203008` |

## Son durum (v2026.21)

- PREMIUM v2 arayüz + sinematik “Mr Alaattin sunar” intro’su.
- Operasyon listesi ve “Son güncelleme” kartı **yok**.
- Arkaplan 4 fotoğraf arasında 7.5 saniyede bir crossfade + hafif zoom ile sırayla geçiyor:
  `sf_1_nvg.jpg → sf_2_cqb.jpg → sf_3_heli.jpg → sf_4_bordo.jpg`
- UI ölçeği %90, pencere boyutu aynı (1240×740).
- pywebview API’si ve tüm element ID’leri korundu.
- EXE onefile olduğu için her adımda yeniden derlendi; gömülü `index.html` hash’i kaynakla birebir doğrulandı.

### Hash’ler

- Son UI: `a08e421807f60c406b08d8607485f921ded12836bf9976c559132b7507a1b846`
- Son EXE: `5c573c1f188c8a80825de8e392483ff41487336e518d7fc1dffd9890afd07601`

## Geri alma

`launcher/GERI_AL.bat` (UI) ve `launcher/GERI_AL_EXE.bat` (EXE) dosyaları, en yeni `backup_*` klasörünü kullanır. Tüm eski yedekler korundu.

## Release

- Tam paket: `WIC_Launcher_FILES7_SIRALI_GECIS_20261128_203008.zip` (~144 MB)
- EXE güncelleme: `WIC_Launcher_EXE_Guncelleme_v2026.21.zip` (EXE + `LAUNCHER_GUNCELLE.bat`)

`manifest.json` bu manual release için değiştirilmedi; launcher’ın otomatik güncelleyicisi mevcut v2026.20 akışını kullanmaya devam ediyor.
