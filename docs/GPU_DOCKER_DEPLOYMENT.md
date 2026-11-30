# GPU и Docker

## Зачем нужен GPU

GPU ускоряет только локальные тяжёлые шаги:

- `faster-whisper` — транскрипция для субтитров;
- Seed-VC и локальные анимации;
- пакетную обработку видео.

Монтаж ffmpeg, стоковый пайплайн, Edge TTS и API работают на CPU. Если вы
используете облачные LLM/TTS и Pexels, GPU не обязателен.

## Docker (CPU)

```bash
docker compose up -d
```

| Сервис | Контейнер | Порт |
|---|---|---|
| API + собранный UI | `storybeam-api` | `8080` |
| Streamlit legacy | `storybeam-webui` | `8501` |

Конфиг монтируется из `./config.toml`, storage — из `./storage`.

## Docker (GPU, Whisper)

Требуется:

- NVIDIA GPU и драйвер;
- NVIDIA Container Toolkit;
- `docker compose` v2.

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

В `config.toml`:

```toml
[app]
subtitle_provider = "whisper"

[whisper]
device = "cuda"
compute_type = "float16"
model_size = "large-v3"
```

Проверка внутри контейнера:

```bash
docker exec -it storybeam-api nvidia-smi
```

## Локальный GPU без Docker

1. Установите CUDA-совместимый PyTorch (не CPU-колесо).
2. Проверьте:

```bash
.venv/bin/python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

3. Включите Whisper на GPU:

```toml
[whisper]
device = "cuda"
compute_type = "float16"
```

Если `torch.cuda.is_available()` возвращает `False`, переустановите PyTorch
под вашу версию CUDA, например:

```bash
.venv/bin/pip install --force-reinstall torch \
  --index-url https://download.pytorch.org/whl/cu124
```

## Память и параллелизм

| VRAM | Рекомендуемое число задач |
|---|---|
| 4 GB | 1–2 |
| 6 GB | 2–3 |
| 8 GB | 3–4 |
| 12 GB+ | 5 |

Ограничение задаётся `[app].max_concurrent_tasks` (по умолчанию `5`).

## Файлы

| Файл | Назначение |
|---|---|
| `Dockerfile` | CPU-образ |
| `Dockerfile.gpu` | GPU-образ на базе NVIDIA CUDA |
| `docker-compose.yml` | CPU-развёртывание |
| `docker-compose.gpu.yml` | GPU-override |

## Troubleshooting

### Образ `nvidia/cuda` не скачивается (403)

Некоторые зеркала Docker Hub отдают 403 для `nvidia/cuda`. Используйте
официальный Docker Hub или другое зеркало.

### `Cannot uninstall blinker`

В `Dockerfile.gpu` пакет `python3-blinker` удаляется через `apt-get remove`;
если ошибка осталась, пересоберите образ без кэша:

```bash
docker compose build --no-cache
```

### `nvidia-smi` не видит GPU в контейнере

- установлен ли NVIDIA Container Toolkit;
- есть ли `nvidia` в `docker info` → Runtimes;
- запущен ли GPU-override (`-f docker-compose.gpu.yml`);
- не занята ли GPU другим процессом (см. `nvidia-smi` на хосте).

### Whisper падает с CUDA-ошибкой

- `device = "cuda"`, не `"CPU"`;
- `compute_type = "float16"`;
- `subtitle_provider = "whisper"`;
- версия PyTorch собрана под установленную CUDA.
