from fastapi import FastAPI
app=FastAPI()

@app.get("/customers")
def get_customers(customer_id: int):
    return {"customer_id": 101, "name": "John Doe", "email": "abc@gmail.com"}

