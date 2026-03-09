import uvicorn
import os, shutil, tempfile
from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from typing import Optional

import database as db
from errors import Missing, Duplicate
from models import ProductCreate, ShoppingListQuery
from service import product as service
from ocr import scan_receipt

app = FastAPI()
templates = Jinja2Templates(directory="templates")


#################################################################
# UI

@app.get("/", response_class=HTMLResponse)
async def ui_root(request: Request):
	return templates.TemplateResponse("index.html", {"request": request})


#################################################################
# PRODUCTS

@app.get("/products")
def list_products(store: Optional[str] = None, category: Optional[str] = None, location: Optional[str] = None):
	return service.get_all(store=store, category=category, location=location)

@app.get("/products/{id}")
def get_product(id: int):
	try:
		return service.get_one(id)
	except Missing as exc:
		raise HTTPException(status_code=404, detail=exc.msg)

@app.post("/products", status_code=201)
def create_product(data: ProductCreate):
	try:
		return service.create(data)
	except Duplicate as exc:
		raise HTTPException(status_code=409, detail=exc.msg)

@app.put("/products/{id}")
def update_product(id: int, data: ProductCreate):
	try:
		return service.modify(id, data)
	except Missing as exc:
		raise HTTPException(status_code=404, detail=exc.msg)

@app.delete("/products/{id}")
def delete_product(id: int):
	try:
		service.delete(id)
		return {"deleted": id}
	except Missing as exc:
		raise HTTPException(status_code=404, detail=exc.msg)


#################################################################
# METADATA

@app.get("/categories")
def list_categories():
	return db.get_categories()

@app.get("/stores")
def list_stores(location: Optional[str] = None):
	return db.get_stores(location=location)

@app.get("/locations")
def list_locations():
	return db.get_locations()


#################################################################
# SHOPPING

@app.post("/shopping-list")
def generate_shopping_list(query: ShoppingListQuery):
	if query.max_budget <= 0:
		raise HTTPException(status_code=400, detail="Budget must be > 0")
	return service.generate_shopping_list(query)

@app.get("/substitutes/{id}")
def get_substitutes(id: int, location: str):
	return service.suggest_substitutes(id, location)

@app.get("/price-ranges")
def price_ranges(location: str):
	return service.get_price_ranges(location)


#################################################################
# RECEIPT SCAN

@app.post("/scan-receipt")
async def scan_receipt_endpoint(file: UploadFile = File(...)):
	if not file.content_type.startswith("image/"):
		raise HTTPException(status_code=400, detail="File must be an image")
	suffix = os.path.splitext(file.filename or ".jpg")[1]
	with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
		shutil.copyfileobj(file.file, tmp)
		tmp_path = tmp.name
	try:
		items = scan_receipt(tmp_path)
	finally:
		os.unlink(tmp_path)
	return {"scanned_items": items, "count": len(items)}


#################################################################
# HTMX PARTIALS

@app.get("/ui/products", response_class=HTMLResponse, include_in_schema=False)
async def ui_products(request: Request, store: Optional[str] = None, category: Optional[str] = None, location: Optional[str] = None):
	return templates.TemplateResponse("partials/products.html", {
		"request": request,
		"products":         service.get_all(store=store, category=category, location=location),
		"categories":       db.get_categories(),
		"stores":           db.get_stores(),
		"locations":        db.get_locations(),
		"filter_store":     store,
		"filter_category":  category,
		"filter_location":  location,
	})

@app.post("/ui/products/add", response_class=HTMLResponse, include_in_schema=False)
async def ui_add_product(
	request:          Request,
	name:             str   = Form(...),
	category:         str   = Form(...),
	store:            str   = Form(...),
	location:         str   = Form(...),
	price:            float = Form(...),
	unit:             str   = Form("each"),
	typical_quantity: float = Form(1.0),
	priority:         int   = Form(4),
):
	error = None
	try:
		service.create(ProductCreate(
			name=name, category=category, store=store, location=location,
			price=price, unit=unit, typical_quantity=typical_quantity, priority=priority,
		))
	except Duplicate as e:
		error = e.msg
	except Exception as e:
		error = str(e)
	return templates.TemplateResponse("partials/products.html", {
		"request": request,
		"products":   service.get_all(),
		"categories": db.get_categories(),
		"stores":     db.get_stores(),
		"locations":  db.get_locations(),
		"error":      error,
	})

@app.delete("/ui/products/{id}", response_class=HTMLResponse, include_in_schema=False)
async def ui_delete_product(id: int, request: Request):
	try: service.delete(id)
	except Missing: pass
	return templates.TemplateResponse("partials/products.html", {
		"request": request,
		"products":   service.get_all(),
		"categories": db.get_categories(),
		"stores":     db.get_stores(),
		"locations":  db.get_locations(),
	})

@app.post("/ui/shopping-list", response_class=HTMLResponse, include_in_schema=False)
async def ui_shopping_list(
	request:        Request,
	location:       str   = Form(...),
	min_budget:     float = Form(...),
	max_budget:     float = Form(...),
	store:          str   = Form(""),
	categories:     str   = Form(""),
	exclude:        str   = Form(""),
	priority_focus: str   = Form(""),
):
	error  = None
	result = None
	try:
		cats = [c.strip() for c in categories.split(",") if c.strip()] or None
		excl = [e.strip() for e in exclude.split(",")    if e.strip()] or None
		pf   = int(priority_focus) if priority_focus.strip() else None
		result = service.generate_shopping_list(ShoppingListQuery(
			location=location, min_budget=min_budget, max_budget=max_budget,
			store=store or None, categories=cats, exclude=excl, priority_focus=pf,
		))
	except Exception as e:
		error = str(e)
	return templates.TemplateResponse("partials/shopping_list.html", {
		"request": request, "result": result, "error": error,
	})

@app.post("/ui/set-staple", response_class=HTMLResponse, include_in_schema=False)
async def ui_set_staple(request: Request, category: str = Form(...), is_staple: str = Form("")):
	db.set_staple(category, is_staple == "1")
	flag = "staple ✓" if is_staple == "1" else "not staple"
	return HTMLResponse(f'<span style="color:var(--green);">{category} marked as {flag}</span>')

@app.post("/ui/scan-receipt", response_class=HTMLResponse, include_in_schema=False)
async def ui_scan_receipt(request: Request, file: UploadFile = File(...)):
	error = None
	items = []
	if not file.content_type.startswith("image/"):
		error = "File must be an image (PNG or JPG)."
	else:
		suffix = os.path.splitext(file.filename or ".jpg")[1]
		with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
			shutil.copyfileobj(file.file, tmp)
			tmp_path = tmp.name
		try:
			items = scan_receipt(tmp_path)
		except RuntimeError as e:
			error = str(e)
		except Exception as e:
			error = f"Scan failed: {e}"
		finally:
			os.unlink(tmp_path)
	return templates.TemplateResponse("partials/scan_results.html", {
		"request": request, "items": items, "error": error,
	})


if __name__ == "__main__":
	uvicorn.run("main:app", reload=True)
