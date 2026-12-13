# weekly-devlog

Bu haftaki git commit'lerini elle yazacağın metinlere çevirir: mentoruna ya da yöneticine
ilerleme raporu, CV / LinkedIn maddeleri ve kendi kaydın için kısa bir özet. Metinler İngilizce
veya Türkçe olabilir.

[English](README.md)

- **Sadece yerel çalışır.** Bilgisayarındaki git geçmişini okur. GitHub token'ı gerekmez, hiçbir
  şey dışarı yüklenmez ve private repolarda da çalışır.
- **Yerel yapay zekâ isteğe bağlı.** [Ollama](https://ollama.com) açıksa yerel bir model
  bilgileri doğal cümlelere çevirir. Açık değilse yine şablonlardan düzgün metinler çıkar.
- **Uydurma iş yazmaz.** Model yalnızca commit mesajlarını, satır sayılarını ve senin notlarını
  görür, bunların dışına çıkmaması söylenir. Planlar ve engeller tahminden değil, not dosyandan
  gelir.
- **Her okuyucuya ayrı rapor.** Örneğin mentor raporunda sadece staj reposu, portfolyo raporunda
  bütün repolar yer alır.

## Başlangıç

Python 3.8+ ve Git yeterli. pip paketi gerekmez.

- **Windows:** `start.bat` dosyasına çift tıkla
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
3. Raporu çalıştır. Ollama yoksa araç bunu söyler ve şablona geçer.

## Lisans

MIT
