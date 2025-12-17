from setuptools import setup, find_packages

setup(
    name="pdf-converter",
    version="1.0.0",
    description="Professional PDF to Excel/CSV Converter with AI-powered data extraction",
    author="PDF Converter Team",
    author_email="support@pdfconverter.com",
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        'Flask==2.3.3',
        'pdfplumber==0.10.3',
        'pandas==2.1.3',
        'openpyxl==3.1.2',
        'python-dotenv==1.0.0',
        'Pillow==10.1.0',
        'Werkzeug==2.3.7',
        'pikepdf==8.10.0',
        'XlsxWriter==3.1.9',
        'python-magic==0.4.27',
        'lxml==4.9.3',
        'numpy==1.24.3',
        'flask-cors==4.0.0',
        'beautifulsoup4==4.12.2',
    ],
    classifiers=[
        "Programming Language :: Python :: 3.10",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires='>=3.10',
    entry_points={
        'console_scripts': [
            'pdf-converter=app:main',
        ],
    },
)