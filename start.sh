#!/bin/bash
PROJECT_ROOT=$(pwd)
export PYTHONPATH=$PYTHONPATH:$PROJECT_ROOT
source venv/bin/activate
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 &
cd ../frontend
streamlit run app.py