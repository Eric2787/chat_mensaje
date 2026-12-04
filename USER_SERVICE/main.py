from fastapi import FastAPI

app = FastAPI(
    title="User Service",
    version="1.0"
)

@app.get("/")
def inicio():
    return {
        "service": "User Service",
        "vm": "VM6",
        "status": "running"
    }