from fastapi import FastAPI

app = FastAPI(title="Interview Feedback")

@app.get("/health")
def health():
    return {"status": "ok"}