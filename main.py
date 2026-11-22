from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
def health():
  return {"status":"ok"}

@app.get("/")
def home():
  return {"message": "Clearwater quotes API"}

@app.get("/about")
def about():
  return {"company": "Clearwater Production LLC", "events": "250"}