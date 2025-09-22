# NeuroBoost Chatbot Backend

Backend для умного чат-бота NeuroBoost на FastAPI.

## Установка и запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

Скопируйте файл `env.template` в `.env` и заполните ваши данные:

```bash
cp env.template .env
```

Отредактируйте файл `.env`:

```env
# OpenRouter API Configuration
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-4o

# Server Configuration
HOST=0.0.0.0
PORT=8000
```

### 3. Запуск сервера

```bash
python main.py
```

Или с помощью uvicorn:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Проверка работы

Откройте в браузере: http://localhost:8000/docs

Или проверьте health endpoint: http://localhost:8000/health

## API Endpoints

- `POST /chat` - Основной эндпоинт для чата
- `GET /health` - Проверка состояния API
- `GET /services` - Получение списка услуг
- `GET /faq` - Получение FAQ

## Функционал

1. **Локальная база знаний** - отвечает на вопросы о услугах и FAQ из файла `data/data.json`
2. **OpenRouter API** - для общих вопросов использует GPT-4o
3. **Умное определение** - автоматически определяет тип вопроса и выбирает источник ответа
4. **CORS** - настроен для работы с фронтендом

## Структура данных

Файл `data/data.json` содержит:
- `services` - список услуг с описаниями и ценами
- `faq` - часто задаваемые вопросы и ответы
- `company_info` - информация о компании

## Деплой на Railway

1. Создайте новый проект на Railway и подключите репозиторий с этой папкой (или загрузите как шаблон).
2. В Settings → Variables добавьте переменные окружения:
   - `OPENROUTER_API_KEY` — ключ OpenRouter
   - (опционально) `OPENROUTER_BASE_URL` — по умолчанию `https://openrouter.ai/api/v1`
   - (опционально) `OPENROUTER_MODEL` — по умолчанию `openai/gpt-4o`
   - `ALLOWED_ORIGINS` — список доменов через запятую: `https://neuroboostfinal.netlify.app,https://neuro-boost.space`
3. Убедитесь, что в корне есть `Procfile`:
   ```
   web: uvicorn main:app --host 0.0.0.0 --port ${PORT}
   ```
4. Нажмите Deploy. Railway установит зависимости из `requirements.txt` и запустит сервис.
5. После выдачи домена проверьте `/health` или откройте `/docs`.
6. Разрешите домен фронтенда (Netlify) в `ALLOWED_ORIGINS` при необходимости добавить новые источники.

### Интеграция с фронтом (пример fetch)

```js
fetch("https://<your-railway-domain>.up.railway.app/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message: "Привет!" })
})
  .then(r => r.json())
  .then(data => console.log(data));
```
