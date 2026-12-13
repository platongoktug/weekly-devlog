# weekly-devlog

Bu haftaki git commit'lerini elle yazacağın metinlere çevirir: mentoruna ya da yöneticine
ilerleme raporu, CV / LinkedIn maddeleri ve kendi kaydın için kısa bir özet. Metinler İngilizce
veya Türkçe olabilir.

[English](README.md)

<p align="center">
  <img src="assets/screenshots/report.png" alt="Rapor sayfası: mentora haftalık rapor, CV maddeleri ve Türkçe özet; her birinde Kopyala düğmesi" width="760">
</p>
<p align="center"><sub>Demo veri. Her metin kopyalanmadan önce düzenlenebilir.</sub></p>

## Bu ne?

Stajyerler, takım projesi yapan öğrenciler, bootcamp katılımcıları ve freelance çalışanlar her
hafta aynı soruya cevap veriyor: *Bu hafta ne yaptın?* Cevap zaten git'te, ama birkaç repoya ve
dala dağılmış durumda. Bunu elle toplamak yarım saat sürüyor. Sonuç da ya çok genel kalıyor
("backend üzerinde çalıştım") ya da commit mesajlarının ham bir listesi oluyor.

weekly-devlog bu geçmişi senin yerine okur ve cevabı her okuyucu için ayrı hazırlar:

| Kime | Çıktı | Örnek kullanım |
|---|---|---|
| Mentor, yönetici, müşteri | **İlerleme raporu**: özet, yapılanlar, sonraki adımlar, engeller | Haftalık staj veya proje raporu |
| İşe alımcılar | **CV / LinkedIn maddeleri** | CV'yi boş sayfadan başlamadan güncel tutmak |
| Kendin | **Kısa özet** | İş günlüğü, portfolyo kaydı |

Üç kurala dayanır:

1. **Verin bilgisayarında kalır.** Git geçmişi yerelde okunur. İsteğe bağlı yapay zekâ modeli de
   Ollama ile yerelde çalışır. Hiçbir şey dışarı yüklenmez, şirket ve private repolarda güvenle
   kullanılır.
2. **Yapmadığın işi yazmaz.** Metinler sadece commit mesajlarından, değişiklik sayılarından ve senin
   notlarından üretilir. Planlar ve engeller tahminden değil, senin yazdığın not dosyasından gelir.
3. **Her okuyucu sadece kendini ilgilendireni görür.** Her rapor kendi repolarını ve notlarını
   kullanır. Mentora giden raporda yan projelerin geçmez.

## Nasıl çalışır?

```mermaid
flowchart LR
  A[Yerel git repoları] -->|git log, tüm dallar| B[Seçilen haftadaki<br/>senin commit'lerin]
  N[notes.txt<br/>sonraki adımlar, engeller] --> C
  B --> C[Rapor başına bilgiler<br/>mesajlar, konular, alanlar, sayılar]
  C -->|Ollama açık| D[Yerel model sadece<br/>bu bilgileri yazıya döker]
  C -->|Ollama yok| E[Şablonlar]
  D --> F[Markdown + HTML sayfa<br/>Kopyala düğmeleriyle]
  E --> F
```

- Commit'ler bütün yerel ve uzak dallardan okunur, yani birleştirilmemiş işler de sayılır.
- Merge commit'leri iş maddesi olarak değil, birleştirilmiş pull request olarak sayılır.
- Kilit dosyaları, build çıktıları ve büyük veri dosyaları (tek commit'te 3.000 satırdan fazla
  değişen dosyalar) satır sayısına katılmaz. Böylece 130 bin satırlık bir veri seti bir haftalık
  kod yazmış gibi görünmez.
- `Alan: değişiklik` (veya `feat(alan): değişiklik`) biçimindeki commit başlıkları *Admin*,
  *Calendar* gibi konulara dönüşür. Bu da CV maddelerini gerçek işler gibi okutur.

## Başlangıç

Python 3.9+ ve Git yeterli. pip paketi gerekmez.

- **Windows:** `start.bat` dosyasına çift tıkla. Masaüstünde ve Başlat menüsünde **Weekly Devlog**
  kısayolu istersen `install-windows.bat` dosyasını bir kez çalıştır.
- **macOS:** `start.command` dosyasına çift tıkla (ilk sefer: sağ tık → Aç)
- **Linux:** `sh start.sh`

İlk açılışta projelerinin bulunduğu klasörü sorar, içindeki git repolarını bulur ve commit'lerde
hangi isimlerin sana ait olduğunu sorar (birden fazla isimle commit atmış olabilirsin). Ardından
`devlog.json` ve `notes.txt` dosyalarını oluşturur. Sonraki her açılışta son 7 günün raporunu
hazırlar ve tarayıcıda açar. Her metnin yanında **Copy** düğmesi vardır.

Raporlar `reports/` klasörüne Markdown ve HTML olarak kaydedilir. `devlog.json`, `notes.txt` ve
`reports/` git'e eklenmez, yani kişisel ayarların repoya gitmez.

## Komut satırı

```
python scripts/devlog.py init --scan C:\Users\sen\Documents\GitHub   # ilk kurulum
python scripts/devlog.py                           # son 7 gün
python scripts/devlog.py --week last --open        # geçen pazartesi–pazar
python scripts/devlog.py --since 2026-12-01 --until 2026-12-07
python scripts/devlog.py --report mentor           # tek bir rapor
python scripts/devlog.py --no-ai                   # sadece şablon
python scripts/devlog.py --fetch                   # önce her repoda git fetch
```

Commit'ler bütün yerel ve uzak dallardan okunur, yani henüz birleştirilmemiş dallardaki işler de
sayılır. Takım arkadaşının push'larını da görmek için `--fetch` (veya `"fetch": true`) kullan.

## Ayarlar (`devlog.json`)

Örnek: [`devlog.example.json`](devlog.example.json).

| Anahtar | Anlamı |
|---|---|
| `authors` | Commit'lerde görünen isim ve e-postaların. Boş liste = herkes. |
| `repos` | `id → {path, name, description, ignore}`. Göreli yollar `devlog.json`'a göredir. `ignore`, satır sayısına katılmayacak dosya kalıplarıdır (ör. `"data/*"`). Kilit dosyaları, build çıktıları ve tek commit'te 3.000 satırdan fazla değişen dosyalar zaten sayılmaz. |
| `reports` | Her biri `id`, `title`, `repos` (`"all"` veya id listesi) ve `outputs` içerir. |
| `outputs` | `progress:en`, `progress:tr`, `cv:en`, `cv:tr`, `summary:en`, `summary:tr` |
| `reports[].authors` | İsteğe bağlı. O rapor için `authors` yerine geçer; `[]` = herkes (takım raporu). |
| `reports[].notes_file` | İsteğe bağlı. O rapora özel not dosyası; bir projenin planları diğerine karışmaz. |
| `ollama` | `enabled`, `url`, `model` (varsayılan `qwen2.5:7b`), `timeout` (saniye) |

## Not dosyası (`notes.txt`)

Planlarını ve neyi beklediğini git bilemez. Bunları buraya yazarsan "Sonraki adımlar" ve
"Engeller" bölümlerine girer:

```
Sonraki:
- Admin paneli: giriş ve form başvuruları listesi
Engeller:
- DNS erişimi bekleniyor
```

İngilizce başlıklar da olur: `Next:`, `Blockers:`, `Notes:`.

## Ollama ile yerel yapay zekâ

1. https://ollama.com adresinden Ollama'yı kur
2. `ollama pull qwen2.5:7b` (veya `devlog.json`'da elindeki başka bir modeli yaz)
3. Raporu çalıştır. O model yoksa ama başka boyutu ya da başka bir Qwen modeli kuruluysa onu
   kullanır ve sayfada hangisini kullandığını yazar. Ollama yoksa araç bunu söyler ve şablona geçer.
   Modelin "İşte raporun:" gibi giriş cümleleri cevaptan silinir.

## Geliştirme

```
python -m unittest discover -s tests -v
```

Testler geçici git repoları ve sahte bir Ollama sunucusu kurar, internet gerekmez.

## Lisans

MIT
