# Черновики страниц оборудования

Пять отдельных страниц по аппаратам и профессиональным уходам:

- `bbl-hero.html` — BBL HERO, Sciton;
- `sylfirm-x.html` — Sylfirm X, Viol;
- `revixan-quatro.html` — Revixan MIDI PLUS Quatro LONG;
- `hydratouch-h2.html` — HydraTouch H2;
- `sothys.html` — профессиональные уходы Sothys.

Открывайте `index.html` — это каталог черновиков. Страницы не включены в
основную навигацию, `sitemap.xml`, `robots.txt` и сборку `site/`.

## Как пересобрать

Из корня проекта:

```bash
python build_equipment_drafts.py
```

Исходники: `src/equipment/`. Общий layout и стили черновиков:
`src/equipment/layout.html` и `src/equipment/draft.css`. Изображения:
`src/equipment/img/`.

## Что проверить у клиники

- Какие аппараты и уходы действительно используются.
- Актуальные цены и длительность процедур.
- Формулировки противопоказаний и реабилитации.
- Фотографии аппаратов и процедур, права на публикацию.
- Мобильный номер: `+7 (962) 485-38-18` или вариант из DOCX.

После подтверждения страницы можно перенести в `src/pages/`, добавить в
навигацию и основную сборку. Для публикации также нужен реальный endpoint
формы в `src/layout.html`.
