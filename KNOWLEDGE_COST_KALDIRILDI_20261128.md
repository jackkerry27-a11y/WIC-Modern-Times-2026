# Knowledge üretim maliyeti kaldırıldı — 28 Kasım 2026 (v2026.22)

## Ne değişti

`unitrules.xml` dosyalarındaki `<COST>` ve `<SUPPORT>` etiketlerinin içinden sadece `\d+k` (Knowledge) parçaları silindi.

- Mod dosyası: **175 `k` masrafı**, **142 birim** etkilendi.
- Oyun ana klasörü (`Data\unitrules.xml`): **9 `k` masrafı** temizlendi.
- Diğer kaynaklar (food, timber, metal, wealth, oil) aynen korundu.
- University binası ve Scholar birimi değiştirilmedi.

### Örnekler

```
10f/12m/10g/6k   -> 10f/12m/10g
2o/1m/2k support  -> 2o/1m support
25k/35m/70g      -> 35m/70g
```

## Yedek / geri alma

Yerel yedek klasörü:

`Data\backup_rebalance_original\remove_knowledge_cost_20261128_205340`

Bu klasörde `GERI_AL.py` / `GERI_AL.bat` ve orijinal iki `unitrules.xml` dosyası var. Tam paket ZIP'i: `WIC_KNOWLEDGE_COST_KALDIRILDI_20261128_205340.zip`.

## Doğrulama

- Aktif dosyalarda `<COST>`/`<SUPPORT>` içinde `k` kalmadı.
- XML parse testi geçti; bozuk/malformed maliyet satırı yok.
- GERI_AL scripti geçici klasörde test edildi.
