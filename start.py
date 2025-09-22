#!/usr/bin/env python3
"""
Скрипт для запуска NeuroBoost Chatbot Backend
"""

import os
import sys
import subprocess
from pathlib import Path

def check_env_file():
    """Проверяет наличие .env файла"""
    env_path = Path(".env")
    if not env_path.exists():
        print("❌ Файл .env не найден!")
        print("📝 Создайте файл .env на основе env.template:")
        print("   cp env.template .env")
        print("   Затем отредактируйте .env и добавьте ваш OPENROUTER_API_KEY")
        return False
    return True

def check_data_file():
    """Проверяет наличие data.json"""
    data_path = Path("data/data.json")
    if not data_path.exists():
        print("❌ Файл data/data.json не найден!")
        return False
    return True

def install_requirements():
    """Устанавливает зависимости"""
    print("📦 Устанавливаем зависимости...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], 
                      check=True, capture_output=True)
        print("✅ Зависимости установлены")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при установке зависимостей: {e}")
        return False

def start_server():
    """Запускает сервер"""
    print("🚀 Запускаем сервер...")
    try:
        subprocess.run([sys.executable, "main.py"], check=True)
    except KeyboardInterrupt:
        print("\n👋 Сервер остановлен")
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при запуске сервера: {e}")

def main():
    print("🤖 NeuroBoost Chatbot Backend")
    print("=" * 40)
    
    # Проверяем файлы
    if not check_env_file():
        return
    
    if not check_data_file():
        return
    
    # Устанавливаем зависимости
    if not install_requirements():
        return
    
    # Запускаем сервер
    start_server()

if __name__ == "__main__":
    main()
