"""
سكريبت للاختبار المحلي - يقرأ المتغيرات من ملف .env
"""
from dotenv import load_dotenv

# تحميل المتغيرات من .env
load_dotenv()

# استدعاء الملف الرئيسي
from main import main

if __name__ == "__main__":
    main()