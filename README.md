# Risk Analysis API

FastAPI backend for the **Risk Analysis** application, built with Python 3.11.  
This service exposes a modern REST API with automatically generated documentation (Swagger / ReDoc) provided by FastAPI, ideal for analysis, testing, or production deployment.

---

## 🚀 Features
- **FastAPI** framework (asynchronous and high-performance)
- **Uvicorn** ASGI server
- Clean and extensible project structure (routers, models, services)
- Automatic OpenAPI documentation (Swagger UI / ReDoc)
- Ready for both development and production environments (Windows or Linux)

---

## 🧩 Prerequisites
- **Python 3.11+**
- **pip** (latest version)
- *(Optional)* Virtual environment recommended

---

## ⚙️ Installation

1. **Clone the repository**
   ```bash
   git clone https://workixulabs-admin@bitbucket.org/desarrolloIxulabs/analisis-de-riesgo.git
   cd analisis-de-riesgo
   
2. **Create and activate a virtual environment**

    ```bash
    Copiar código
    python -m venv env311
    # On Windows:
    env311\Scripts\activate
    # On Linux/Mac:
    source env311/bin/activate

3. **Install dependencies**

    ```bash
    Copiar código
    pip install -r requirements.txt

## ▶️ Running the API
Start the API using Uvicorn:

    
    Copiar código
    uvicorn main:app --host 0.0.0.0 --port 8000
    Then open your browser at:

    Swagger UI: http://127.0.0.1:8000/docs

    ReDoc: http://127.0.0.1:8000/redoc

## 🗂️ Project Structure
```

    ANALISIS-DE-RIESGO/
    │
    ├── env311/                # Virtual environment (not tracked by git)
    │
    ├── main.py                # Main FastAPI application entry point
    ├── requirements.txt       # Project dependencies
    ├── README.md              # Project documentation
    └── .gitignore             # Ignored files and folders
```

