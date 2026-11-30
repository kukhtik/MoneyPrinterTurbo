# Storybeam — Verification

Дата проверки: **2026-12-01**. Окружение: WSL2, Python 3.11.15, Node.js 22.22.2,
FFmpeg 8.0.1, GPU отсутствует.

Проверялись только бесплатные контуры: Pexels, Edge TTS, локальный ffmpeg и
React-интерфейс. Платные провайдеры (Gemini, Veo, ElevenLabs, Luma, MiniMax,
Kling, Viggle) не вызывались.

## Автоматические тесты

```bash
env -u PYTHONPATH .venv/bin/python -m pytest test -q
```

Результат: **149 passed, 3 skipped, 7 subtests passed** за 26.46 с.

Новые тесты, добавленные при ребрендинге и исправлениях:

| Файл | Что проверяет |
|---|---|
| `test/services/test_edge_tts_endpoint.py` | Патч Edge TTS на актуальный WebSocket endpoint |
| `test/services/test_media_token.py` | HMAC-подпись media-URL, TTL, подделка, stream/download |
| `test/services/test_spa_fallback.py` | Deep links `/library`, `/prompts`, `/settings`; API 404 не маскируется |
| `test/services/test_file_state.py` | Сохранение задач в JSON, удаление, повреждённый файл |

`npm run typecheck` и `npm run build` завершаются без ошибок; сборка пишется в
`resource/public/`.

## API

| Проверка | Результат |
|---|---|
| `GET /docs` | 200 |
| `GET /api/v1/config` без ключа | 401 |
| `GET /api/v1/config` с `X-Api-Key` | 200 |
| `GET /api/v1/genres` | 200, 8 жанров |
| `GET /api/v1/voices` | 200, 363 голоса, включая `ru-RU-DmitryNeural` |
| `POST /api/v1/media-token` | 200, подписанный URL |
| `GET` по подписанному `/api/v1/stream/...` | 206, `video/mp4`, Range работает |
| `GET /api/v1/tasks` | 200, `videos` — публичные `/tasks/...`, не `/home/...` |
| Повторный запуск API | задача и видео остаются в Library (`storage/state/tasks.json`) |

## Интерфейс

Проверено в браузере на `http://127.0.0.1:8080`:

- `ApiKeyGate`: без ключа показывается форма, с ключом — приложение.
- Прямой переход на `/library` отдаёт React-приложение (200), а не 404.
- Library показывает название задачи, статус `Completed`, превью-кадр.
- Кнопки `Play`, `Download`, `Translate to all languages`, `Delete` доступны.
- Модальный плеер открывает видео по подписанному URL.
- После перезапуска API список задач сохраняется.

## Бесплатный e2e-рендер

Задача `3c850b4a-1ea1-4feb-9b01-9c03df4ff652`, payload:

```json
{
  "video_subject": "Осенний парк",
  "video_script": "Осенний парк усыпан листьями. Ветер кружит их над дорожкой. Тихо и спокойно.",
  "video_terms": ["autumn park", "falling leaves", "golden trees"],
  "video_source": "pexels",
  "video_aspect": "9:16",
  "video_clip_duration": 2,
  "video_count": 1,
  "voice_name": "ru-RU-DmitryNeural",
  "subtitle_enabled": true,
  "bgm_type": "random"
}
```

Результат: `state = 1`, `progress = 100`.

| Параметр | Значение |
|---|---|
| Файл | `storage/tasks/3c850b4a-1ea1-4feb-9b01-9c03df4ff652/final-1.mp4` |
| Размер | 3.3 МБ (3 456 530 байт) |
| Длительность | 8.28 с |
| Видео | H.264, 1080×1920, 30 fps |
| Аудио | AAC, mono |
| Субтитры | Вшиты, русский текст |
| Стоимость | 0 ₽ (Pexels free tier, Edge TTS, локальный ffmpeg) |

Полный прогон с более длинным текстом (17.4 с, 16 МБ) также завершился
успешно; кадры проверены визуально.

## Известные ограничения

- Edge TTS требует локального патча endpoint: Microsoft отключила старый
  `speech.platform.bing.com` для legacy-клиентов. Патч находится в
  `app/services/voice.py` и покрыт тестом.
- Очередь задач — потоки внутри процесса. После рестарта незавершённая
  генерация не продолжается; метаданные завершённых задач сохраняются.
- Платные провайдеры и публикация в YouTube/Upload-Post не проверялись.
- GPU не требуется, но Whisper и Seed-VC на CPU работают медленнее.
