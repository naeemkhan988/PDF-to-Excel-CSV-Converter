import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Application configuration"""
    
    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # File paths
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    OUTPUT_FOLDER = os.path.join(BASE_DIR, 'outputs')
    TEMP_FOLDER = os.path.join(BASE_DIR, 'temp_processing')
    CACHE_DIR = os.path.join(BASE_DIR, 'cache')
    LOG_DIR = os.path.join(BASE_DIR, 'logs')
    OCR_MODELS_DIR = os.path.join(BASE_DIR, 'ocr_models')
    
    # File settings
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB
    ALLOWED_EXTENSIONS = {'pdf'}
    FILE_RETENTION_HOURS = 24
    
    # Processing settings
    MAX_PAGES_PER_PDF = 10000
    MAX_ROWS_PER_SHEET = 1000000
    CHUNK_SIZE = 50
    
    # UI Theme - Modern Professional
    THEME = {
        'primary': '#4F46E5',      # Indigo
        'primary_dark': '#4338CA', # Darker Indigo
        'secondary': '#10B981',    # Emerald
        'dark': '#1F2937',         # Gray-800
        'light': '#F9FAFB',        # Gray-50
        'accent': '#8B5CF6',       # Violet
        'success': '#10B981',
        'warning': '#F59E0B',
        'error': '#EF4444',
        'info': '#3B82F6',
        'text': '#374151',
        'text_light': '#6B7280',
        'background': '#FFFFFF',
        'card': '#FFFFFF',
        'border': '#E5E7EB',
        'gradient': 'linear-gradient(135deg, #4F46E5 0%, #8B5CF6 100%)'
    }
    
    # Server settings
    HOST = os.environ.get('HOST', '0.0.0.0')
    PORT = int(os.environ.get('PORT', 5000))
    DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'
    
    # Session settings
    PERMANENT_SESSION_LIFETIME = timedelta(hours=1)
    
    @staticmethod
    def init_app(app):
        """Initialize application with configuration"""
        pass

class DevelopmentConfig(Config):
    DEBUG = True
    TESTING = False

class ProductionConfig(Config):
    DEBUG = False
    TESTING = False
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024  # 200MB in production

# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}