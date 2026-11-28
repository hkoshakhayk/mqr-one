# MQR.ONE

Bilingual (English / Arabic, RTL) static website for **MQR · مقر**, U Walk, Riyadh.

- `src/home.html`: bilingual source for the home page (EN + AR in one file)
- `src/posts.py`: Journal articles (EN + AR)
- `src/build.py`: generates the site into `docs/` (served by GitHub Pages at https://mqr.one)
- `assets/`: brand assets (MQR Brand Package v1.0), renders, tenant logos

Build: `pip install beautifulsoup4 && python3 src/build.py`

Contact: admin@mqr.one
