# Storybeam

**Storybeam** — استوديو مفتوح المصدر لإنشاء فيديوهات قصيرة. أدخل موضوعاً أو نصاً جاهزاً، وسيجمع التطبيق فيديو عمودياً كاملاً: مقاطع من Pexels/Pixabay، تعليق صوتي، ترجمة، موسيقى، وتركيب عبر ffmpeg.

## المسار المجاني

مرّر `video_script` و`video_terms` جاهزين — عندها لا يُستدعى أي LLM ولا أي API مدفوع. يعمل التطبيق باستخدام Pexels/Pixabay وEdge TTS وffmpeg فقط.

## التشغيل السريع

```bash
git clone https://github.com/kukhtik/MoneyPrinterTurbo.git
cd MoneyPrinterTurbo
python3.11 -m venv .venv
.venv/bin/pip install -e .
cp config.example.toml config.toml
# ضع api_key ومفتاح Pexels في config.toml
cd frontend && npm ci && npm run build && cd ..
./start_storybeam.sh
```

- الواجهة: <http://127.0.0.1:8080>
- API: <http://127.0.0.1:8080/docs>

## التوثيق

- [English README](README-en.md)
- [Русский README](README.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API](docs/API.md)
- [Configuration](docs/CONFIGURATION.md)
- [Verification](docs/VERIFICATION.md)

## الترخيص

MIT — انظر [`LICENSE`](LICENSE).
