from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Define the data model for automatic validation
class Item(BaseModel):
    name: str
    price: float
    in_stock: bool = True

# In-memory database for demonstration: could this be how redis operates?
items_db = {
    1: {"name": "iphone", "price": 1999.9, "in_stock": True}
}

@app.get("/items")
def get_all_items():
    return items_db

@app.get("/items/{item_id}")
def get_item(item_id: int):
    if item_id not in items_db:
        raise HTTPException(status_code=404, detail="Item not found")
    return items_db[item_id]

@app.post("/items", status_code=201)
def create_item(item: Item):
    new_id = max(items_db.keys(), default=0) + 1
    items_db[new_id] = item.model_dump()
    return {"id": new_id, **items_db[new_id]}

@app.put("/items/{item_id}")
def update_item(item_id: int, item: Item):
    if item_id not in items_db:
        raise HTTPException(status_code=404, detail="Item not found")
    items_db[item_id] = item.model_dump()
    return {"id": item_id, **items_db[item_id]}

@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    if item_id not in items_db:
        raise HTTPException(status_code=404, detail="Item not found")
    del items_db[item_id]
