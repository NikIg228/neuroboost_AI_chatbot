import json
import os
import re
import logging
import time
from typing import Dict, List, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Загружаем переменные окружения
load_dotenv()

app = FastAPI(title="NeuroBoost Chatbot API", version="1.0.0")

# Настройка CORS
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]
is_wildcard = len(allowed_origins) == 1 and allowed_origins[0] == "*"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if is_wildcard else allowed_origins,
    # Важно: wildcard нельзя использовать вместе с credentials
    allow_credentials=False if is_wildcard else True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"]
)

# HTTP middleware для детального логирования запросов/ответов
@app.middleware("http")
async def log_requests(request, call_next):
    start = time.perf_counter()
    method = getattr(request, "method", "?")
    path = getattr(request, "url", request.url if hasattr(request, "url") else "?")
    origin = request.headers.get("origin")
    logger.info(f"HTTP {method} {path} origin={origin or '-'} -> started")
    try:
        response = await call_next(request)
        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.info(f"HTTP {method} {path} status={getattr(response, 'status_code', '?')} in {duration_ms}ms")
        return response
    except Exception as e:
        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.error(f"HTTP {method} {path} failed in {duration_ms}ms: {e}")
        raise

# Модели данных
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    reply: str
    source: str  # "local" или "openrouter"

# Загружаем локальную базу знаний
def load_knowledge_base():
    try:
        with open("data/data.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"services": [], "faq": [], "company_info": {}}

knowledge_base = load_knowledge_base()

# Инициализация OpenAI клиента
def get_openai_client():
    api_key = os.getenv("OPENROUTER_API_KEY")
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    site_url = os.getenv("OPENROUTER_SITE_URL", "https://www.neuroboost.kz")
    app_title = os.getenv("OPENROUTER_APP_TITLE", "NeuroBoost Chatbot")
    
    if not api_key:
        raise HTTPException(status_code=500, detail="API ключ не настроен")
    
    # Отладочная информация
    logger.info(f"API ключ длина: {len(api_key) if api_key else 0}")
    logger.info(f"Base URL: {base_url}")
    logger.info(f"Site URL: {site_url}")
    logger.info(f"App Title: {app_title}")
    
    try:
        # Создаем клиент и сразу передаем заголовки
        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            default_headers={
                "HTTP-Referer": site_url,
                "X-Title": app_title
            }
        )
        return client
    except Exception as e:
        logger.error(f"Ошибка создания OpenAI клиента: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Ошибка инициализации OpenAI клиента: {str(e)}")

# Функция для определения, связан ли вопрос с сайтом
def is_website_related(message: str) -> bool:
    """Определяет, связан ли вопрос с услугами компании или общими вопросами"""
    message_lower = message.lower()
    
    # Исключаем общие вопросы
    general_questions = [
        "как дела", "что делаешь", "привет", "пока", "спасибо", "пожалуйста",
        "как погода", "какое время", "какая дата", "расскажи анекдот",
        "как тебя зовут", "кто ты", "что ты умеешь", "помоги", "помощь"
    ]
    
    for question in general_questions:
        if question in message_lower:
            return False
    
    # Ключевые слова, связанные с услугами
    service_keywords = [
        "услуг", "сервис", "цена", "стоимость", "заказ", "купить",
        "ии", "искусственный интеллект", "машинное обучение", "нейросеть",
        "чат-бот", "автоматизация", "аналитика", "рекомендации",
        "recruiter", "контент", "документ", "голос", "мошенничество",
        "внедрение", "поддержка", "интеграция", "безопасность",
        "масштабирование", "обучение", "гарантия", "оплата"
    ]
    
    return any(keyword in message_lower for keyword in service_keywords)

# Функция для поиска релевантной информации в локальной базе
def find_relevant_info(message: str) -> str:
    """Ищет релевантную информацию в локальной базе знаний"""
    message_lower = message.lower()
    relevant_info = []
    
    # Поиск в FAQ
    for faq_item in knowledge_base.get("faq", []):
        question_words = set(faq_item["question"].lower().split())
        message_words = set(message_lower.split())
        
        # Если есть пересечение слов (минимум 2)
        if len(question_words.intersection(message_words)) >= 2:
            relevant_info.append(f"Q: {faq_item['question']}\nA: {faq_item['answer']}")
    
    # Поиск в услугах
    for service in knowledge_base.get("services", []):
        service_words = set(service["name"].lower().split())
        message_words = set(message_lower.split())
        
        if len(service_words.intersection(message_words)) >= 1:
            benefits = ", ".join(service["benefits"])
            relevant_info.append(
                f"Услуга: {service['name']}\n"
                f"Описание: {service['description']}\n"
                f"Цена: {service['price']}\n"
                f"Преимущества: {benefits}"
            )
    
    # Информация о компании
    company_info = knowledge_base.get("company_info", {})
    if any(keyword in message_lower for keyword in ["компания", "о нас", "neuroboost", "опыт", "клиент"]):
        relevant_info.append(
            f"О компании {company_info.get('name', 'NeuroBoost')}:\n"
            f"{company_info.get('description', '')}\n"
            f"Опыт: {company_info.get('experience', '')}\n"
            f"Клиенты: {company_info.get('clients', '')}"
        )
    
    return "\n\n".join(relevant_info) if relevant_info else ""

# Функция для вызова OpenRouter API
async def call_openrouter_api(message: str) -> str:
    """Вызывает OpenRouter API для получения ответа.

    Важно: При ошибке больше не возвращаем «успешный» ответ. Генерируем HTTP 503,
    чтобы фронтенд видел реальный статус.
    """
    try:
        client = get_openai_client()
        model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o")
        t0 = time.perf_counter()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "Ты умный помощник компании NeuroBoost, специализирующейся на решениях ИИ. Отвечай дружелюбно и профессионально на языке вопроса. Используй эмодзи для красочности ответа, но в меру"
                },
                {
                    "role": "user",
                    "content": message
                }
            ],
            max_tokens=10000,
            temperature=0.7
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        reply_text = (response.choices[0].message.content or "").strip()
        logger.info(
            f"OpenRouter model={model} tokens≈? duration={duration_ms}ms reply_len={len(reply_text)}"
        )
        return reply_text

    except HTTPException as http_err:
        # Пробрасываем уже сформированную HTTP ошибку (например, нет API ключа)
        raise http_err
    except Exception as e:
        # Сообщаем об ошибке корректным статусом, без утечки секретов
        raise HTTPException(status_code=503, detail=f"OpenRouter недоступен: {str(e)}")

# Основной эндпоинт чата
@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Основной эндпоинт для обработки сообщений чат-бота"""
    message = request.message.strip()
    logger.info(f"Получено сообщение: '{message}'")
    
    if not message:
        raise HTTPException(status_code=400, detail="Сообщение не может быть пустым")
    
    # Простые локальные ответы на приветствия/смолток
    small_talk_map = {
        "привет": "Привет! Чем могу помочь?",
        "здравствуй": "Здравствуйте! Подскажите, какой у вас вопрос?",
        "hi": "Hi! How can I help you?",
        "hello": "Hello! How can I assist you today?",
        "пока": "До свидания! Если появятся вопросы — пишите."
    }
    if message.lower() in small_talk_map:
        logger.info(f"Используем локальный ответ для: '{message}'")
        return ChatResponse(reply=small_talk_map[message.lower()], source="local")

    # Определяем, связан ли вопрос с сайтом
    if is_website_related(message):
        # Ищем информацию в локальной базе
        local_info = find_relevant_info(message)
        
        if local_info:
            # Формируем ответ на основе локальной информации
            logger.info(f"Найдена локальная информация для: '{message}'")
            reply = f"Вот информация по вашему вопросу:\n\n{local_info}\n\nЕсли у вас есть дополнительные вопросы, я с радостью помогу!"
            return ChatResponse(reply=reply, source="local")
        else:
            # Если не нашли в локальной базе, используем OpenRouter
            try:
                logger.info(f"Пытаемся использовать OpenRouter для: '{message}'")
                reply = await call_openrouter_api(message)
                logger.info(f"Ответ готов source=openrouter len={len(reply)}")
                return ChatResponse(reply=reply, source="openrouter")
            except HTTPException as e:
                logger.error(f"OpenRouter недоступен: {e.detail}")
                fallback = "Извините, ИИ сейчас недоступен. Задайте, пожалуйста, вопрос про наши услуги — отвечу из локальной базы."
                return ChatResponse(reply=fallback, source="error")
    else:
        # Для общих вопросов используем OpenRouter; при недоступности вернём вежливый локальный ответ
        try:
            logger.info(f"Пытаемся использовать OpenRouter для общего вопроса: '{message}'")
            reply = await call_openrouter_api(message)
            logger.info(f"Ответ готов source=openrouter len={len(reply)}")
            return ChatResponse(reply=reply, source="openrouter")
        except HTTPException as e:
            logger.error(f"OpenRouter недоступен для общего вопроса: {e.detail}")
            fallback = "Извините, ИИ сейчас недоступен. Задайте, пожалуйста, вопрос про наши услуги — отвечу из локальной базы."
            return ChatResponse(reply=fallback, source="error")

# Обработчик для OPTIONS запросов
@app.options("/{path:path}")
async def options_handler(path: str):
    """Обработка OPTIONS запросов для CORS"""
    return {"message": "OK"}

# Эндпоинт для проверки здоровья API
@app.get("/health")
async def health_check():
    """Проверка состояния API"""
    return {"status": "healthy", "message": "NeuroBoost Chatbot API работает"}

# Эндпоинт для получения информации о сервисах
@app.get("/services")
async def get_services():
    """Получение списка всех услуг"""
    return {"services": knowledge_base.get("services", [])}

# Эндпоинт для получения FAQ
@app.get("/faq")
async def get_faq():
    """Получение списка часто задаваемых вопросов"""
    return {"faq": knowledge_base.get("faq", [])}

# Диагностика конфигурации (без раскрытия секретов)
@app.get("/debug")
async def debug_config():
    has_api_key = bool(os.getenv("OPENROUTER_API_KEY"))
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-5")
    site_url = os.getenv("OPENROUTER_SITE_URL", "https://www.neuroboost.kz")
    app_title = os.getenv("OPENROUTER_APP_TITLE", "NeuroBoost Chatbot")
    api_key_length = len(os.getenv("OPENROUTER_API_KEY", "")) if os.getenv("OPENROUTER_API_KEY") else 0
    
    return {
        "has_api_key": has_api_key,
        "api_key_length": api_key_length,
        "base_url": base_url,
        "model": model,
        "allowed_origins": [origin for origin in allowed_origins],
        "site_url": site_url,
        "app_title": app_title,
        "env_file_exists": os.path.exists(".env"),
        "knowledge_base_loaded": bool(knowledge_base.get("services"))
    }

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
